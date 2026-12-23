# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Offline line OCR pilot for explicitly selected PDF regions, without index or intake mutations.

python -m assistant_x.intake.tools.ocr_compare FILE --page 3 --region .08 .12 .33 .18
"""

import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time

from assistant_x.core import lock, proc
from assistant_x.intake.tools import region_ocr
from assistant_x.core.textmap import value_key
from assistant_x.server.page_layout import clip, region_ok


def local_worker(python, directory, digest):
    """Only CLI options select an interpreter and deployment. Nothing from a document selects executable code."""
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Expected the SHA-256 of recognizer.json.")
    script = Path(__file__).with_name("line_worker.py").resolve()

    def execute(items):
        request = dict(folder=str(directory.resolve()), digest=digest, items=items)
        out = proc.run([str(python), "-I", str(script)], input=json.dumps(request).encode(), capture_output=True, timeout=45)
        if out.returncode or len(out.stdout) > 512000:
            raise RuntimeError("worker_exit")
        result = json.loads(out.stdout)
        if result.get("error") == "oom":
            raise MemoryError
        if result.get("error") == "no_cuda_provider":
            raise RuntimeError("no_cuda_provider")
        if "lines" not in result or "error" in result or not isinstance(result["lines"], list):
            raise RuntimeError("worker_failure")
        for row in result["lines"]:
            if (
                not isinstance(row, dict)
                or row.get("device") != "cuda:0"
                or not isinstance(row.get("runtime"), str)
                or not row["runtime"]
                or not re.fullmatch("[0-9a-f]{64}", str(row.get("model_sha256", "")))
            ):
                raise ValueError("Unexpected device or model.")
        return result["lines"]

    return execute


def _fragments(lines):
    """Allow a split phrase within one selected field, never two rows or a column gap."""
    if not 2 <= len(lines) <= 6 or any(not part["text"].strip() or part["confidence"] < 0.9 for part in lines):
        return None
    parts = sorted(lines, key=lambda item: item["box"][0])
    for first, second in zip(parts, parts[1:]):
        _, y, right, bottom = first["box"]
        x, t, _, b = second["box"]
        height = min(bottom - y, b - t)
        if min(bottom, b) - max(t, y) < 0.8 * height or not 0 <= x - right <= 0.35 * height:
            return None
    return dict(text=" ".join(p["text"] for p in parts), confidence=min(p["confidence"] for p in parts))


def cuda_worker(directory):
    """Compare the same gray line as Tesseract. A selection containing several regions needs another crop."""
    import numpy as np
    from assistant_x.intake.tools import cuda_ocr, cuda_route

    def process(items):
        result = []
        for item in items:
            raw = base64.b64decode(item["gray"], validate=True)
            if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                raise ValueError("Different line")
            gray = np.frombuffer(raw, dtype=np.uint8).reshape(item["height"], item["width"])
            response = cuda_route.request(gray, directory)
            if response.get("device") != "cuda:0" or response.get("model") != cuda_ocr.MODEL_ID:
                raise ValueError("Unverified CUDA result")
            lines = response.get("lines", [])
            fragments = None
            if item.get("field"):
                cuda_route.reading(response, gray.shape, allow_empty=True)
            if len(lines) > 1 and item.get("field") and response.get("rotation", 0) == 0:
                fragments = _fragments(lines)
            if len(lines) != 1 and not fragments:
                result.append(dict(id=item["id"], error="select_one_line"))
                continue
            line = fragments or lines[0]
            result.append(
                dict(
                    id=item["id"],
                    text=line["text"],
                    confidence=line["confidence"],
                    device=response["device"],
                    model=response["model"],
                    **(dict(fragments=lines) if fragments else {}),
                )
            )
        return result

    return process


def _run(items, engine, split=True):
    """A failed worker never discards completed CPU evidence. Only an OOM permits a single split."""
    try:
        rows = engine(items)
        if not isinstance(rows, list) or len(rows) != len(items):
            raise ValueError
        checked = {}
        for row in rows:
            if isinstance(row, dict) and row.get("error") == "select_one_line":
                checked[row["id"]] = dict(error="select_one_line")
                continue
            if not isinstance(row, dict) or not isinstance(row.get("text"), str) or len(row["text"]) > 2000:
                raise ValueError
            confidence = row.get("confidence")
            if type(confidence) not in (int, float) or not 0 <= confidence <= 1:
                raise ValueError
            checked[row["id"]] = row
        if set(checked) != {i["id"] for i in items}:
            raise ValueError
        return checked
    except MemoryError:
        if split and len(items) > 1:
            m = len(items) // 2
            return {**_run(items[:m], engine, False), **_run(items[m:], engine, False)}
        reason = "oom"
    except proc.TimeoutExpired:
        reason = "timeout"
    except (RuntimeError, ValueError, OSError, TypeError, KeyError, AttributeError) as e:
        reason = "no_cuda_provider" if str(e) == "no_cuda_provider" else "invalid_or_unavailable_worker"
    return {row["id"]: dict(error=reason) for row in items}


def _inspect(pix, turn, row, kind):
    import numpy as np
    import pymupdf as fitz
    from assistant_x.intake.tools import formula_marks, line_frame

    image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    upright = np.rot90(image, -(turn // 90))
    pixels, margins = line_frame.prepare(upright) if kind == "field" else (upright, [0] * 4)
    row["inspection"] = dict(
        kind=kind,
        width=pixels.shape[1],
        height=pixels.shape[0],
        turn=turn,
        original_sha256=hashlib.sha256(upright.tobytes()).hexdigest(),
        margins=margins,
    )
    if kind == "formula":
        row["inspection"]["formula"] = formula_marks.inspect(pixels)
    elif decimal := line_frame.decimal(pixels):
        row["inspection"]["decimal"] = decimal
    h, w = pixels.shape
    return fitz.Pixmap(fitz.csGRAY, w, h, pixels.tobytes(), False)


def _display(coords, turn):
    """Undo the clockwise turn inside the selected displayed rectangle."""
    x, y, u, v = coords
    if turn == 90:
        return y, 1 - u, v, 1 - x
    if turn == 180:
        return 1 - u, 1 - v, 1 - x, 1 - y
    if turn == 270:
        return 1 - v, x, 1 - y, u
    return coords


def review(file, page, regions, mode="cpu", engine=None, qualified=False, *, inspect=None, turn=0):
    """Compare candidates on one page. An agreement does not establish source validity or correct crop selection."""
    import pymupdf as fitz

    if mode not in ("cpu", "compare", "auto") or not 1 <= len(regions) <= 8 or not all(r and region_ok(r) for r in regions):
        raise ValueError("Use 1 to 8 normalized line regions.")
    if (
        inspect not in (None, "field", "formula")
        or type(turn) is not int
        or turn not in (0, 90, 180, 270)
        or (turn and not inspect)
    ):
        raise ValueError("Select an inspection and a clockwise quarter turn.")
    if inspect and mode == "auto":
        raise ValueError("Raster inspections only provide review evidence.")
    if type(page) is not int or page < 1:
        raise ValueError("Use a positive PDF page number.")
    started = time.monotonic()
    lines = []
    batch = []
    fallback = "not_qualified" if mode == "auto" and not qualified else "not_configured" if engine is None else None
    with fitz.open(file) as doc:
        if not doc.is_pdf or doc.needs_pass or page > doc.page_count:
            raise ValueError("An accessible PDF and page are required.")
        p = doc[page - 1]
        for i, region in enumerate(regions):
            rect = clip(p, region)
            raw = "" if inspect else p.get_text("text", clip=rect * p.derotation_matrix).strip()
            row = dict(index=i, region=region, source_check="not_checked")
            lines.append(row)
            if raw and "\ufffd" not in raw:
                row.update(source="text_layer", state="native", selected=raw[:2000] if len(raw) <= 2000 else None)
                continue
            dpi = min(300, math.floor(72 * math.sqrt(1450000 / rect.get_area())))
            width, height = (rect.height, rect.width) if turn in (90, 270) else (rect.width, rect.height)
            if dpi < 150 or min(rect.width, rect.height) < 2 or width * dpi / 72 > 5998 or height * dpi / 72 > 1198:
                raise ValueError("Select a single smaller printed line.")
            pix = p.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False, clip=rect)
            if inspect:
                pix = _inspect(pix, turn, row, inspect)
            sha = hashlib.sha256(pix.samples).hexdigest()
            identity = hashlib.sha256(json.dumps([page, i, region, p.rotation, sha]).encode()).hexdigest()
            t0 = time.monotonic()
            words, language = region_ocr.tesseract(pix.tobytes("png"), dpi, 7)
            text = " ".join(w[4] for w in words)
            row.update(
                id=identity,
                source="tesseract",
                selected=text or None,
                state="cpu" if mode == "cpu" else fallback,
                cpu=dict(
                    text=text,
                    language=language,
                    dpi=dpi,
                    seconds=round(time.monotonic() - t0, 4),
                    image_sha256=sha,
                    words=[dict(text=w[4], region=region_ocr._rect(region, _display(w[:4], turn))) for w in words],
                ),
            )
            if mode != "cpu" and fallback is None:
                batch.append(
                    dict(
                        id=identity,
                        **(dict(field=True) if inspect == "field" else {}),
                        width=pix.width,
                        height=pix.height,
                        sha256=sha,
                        gray=base64.b64encode(pix.samples).decode("ascii"),
                    )
                )
    t0 = time.monotonic()
    if batch:
        gpu = _run(batch, engine)
        for row in lines:
            if row["source"] != "tesseract":
                continue
            item = gpu[row["id"]]
            if "error" in item:
                row.update(state="cpu_fallback", reason=item["error"])
                continue
            agree = bool(row["selected"]) and row["selected"] == item["text"]
            equivalent = bool(row["selected"]) and value_key(row["selected"]) == value_key(item["text"])
            row.update(gpu=item, state="agreement" if agree else "equivalent" if equivalent else "conflict")
            if mode == "auto" and not equivalent:
                row["selected"] = None
    if inspect:
        for row in lines:
            row.update(selected=None, source_check="review_required")
    return dict(
        mode=mode,
        page=page,
        lines=lines,
        gpu_wall_s=round(time.monotonic() - t0, 4) if batch else None,
        elapsed_s=round(time.monotonic() - started, 4),
        note="Pilot only. Source and region applicability require review.",
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--page", required=True, type=int)
    ap.add_argument("--region", action="append", nargs=4, type=float, required=True)
    ap.add_argument("--mode", choices=("cpu", "compare", "auto"), default="cpu")
    ap.add_argument(
        "--inspect", choices=("field", "formula"), help="Inspect one field or formula per region, without selection"
    )
    ap.add_argument("--turn", type=int, default=0, choices=(0, 90, 180, 270), help="Clockwise inspection angle")
    ap.add_argument("--model-dir", type=Path)
    ap.add_argument("--cuda-models", type=Path, help="Local pinned PP-OCRv5 directory for comparison")
    ap.add_argument("--sha256")
    ap.add_argument("--qualified-sha256")
    ap.add_argument("--gpu-python", type=Path, default=Path(sys.executable))
    a = ap.parse_args(argv)
    if a.gpu_python and not a.gpu_python.is_absolute():
        ap.error("Use an absolute path for --gpu-python.")
    if bool(a.model_dir) != bool(a.sha256):
        ap.error("Supply --model-dir and --sha256 together.")
    if a.cuda_models and (a.model_dir or a.mode != "compare"):
        ap.error("Use --cuda-models with --mode compare and no ONNX model.")
    try:
        engine = local_worker(a.gpu_python, a.model_dir, a.sha256) if a.model_dir and a.mode != "cpu" else None
        if a.cuda_models:
            from assistant_x.intake.tools import cuda_ocr, cuda_route

            engine = cuda_worker(a.cuda_models.resolve())
            a.sha256 = cuda_ocr.MODEL_ID
        with lock.heavy_task("OCR line comparison"):
            report = review(
                a.file,
                a.page,
                a.region,
                a.mode,
                engine,
                qualified=bool(a.sha256 and a.qualified_sha256 == a.sha256),
                inspect=a.inspect,
                turn=a.turn,
            )
        report["bundle_sha256"] = a.sha256
        print(json.dumps(report, ensure_ascii=True, allow_nan=False))
    except (ValueError, OSError, RuntimeError, proc.TimeoutExpired) as e:
        ap.error(f"Comparison incomplete ({type(e).__name__}). Check the local tools, model, file and selected regions.")
    finally:
        if a.cuda_models:
            from assistant_x.intake.tools import cuda_route

            cuda_route.close()


if __name__ == "__main__":
    main()
