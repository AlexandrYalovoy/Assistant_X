# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Read selected PDFs with a shared CUDA worker and targeted CPU checks in an isolated folder."""

import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time

from assistant_x.core import lock
from assistant_x.core.common import split_pages
from assistant_x.core.workspace import Workspace
from assistant_x.intake.ocr_redo import library_pdf
from assistant_x.intake.tools import cuda_ocr, cuda_route, ocr_strips

SCHEMA = "ax-ocr-review-1"
MAX_PAGES = 2000
MAX_SIDE = 2400


def digest(data):
    return sha256(data).hexdigest()


def encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")


def publish(path, data):
    """Do not follow links or use a predictable scratch filename."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".review-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def load_page(path, identity):
    try:
        if path.is_symlink() or path.stat().st_size > 32_000_000:
            return None
        record = json.loads(path.read_bytes())
        data = record["page"]
        if record["sha256"] == digest(encoded(data)) and data["source"] == identity:
            return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def prepare(page, base, models):
    import numpy as np
    import pymupdf as fitz

    start = time.monotonic()
    side = max(page.rect.width, page.rect.height)
    if not math.isfinite(side) or not 1 <= side <= MAX_SIDE * 6:
        raise ValueError("Unsupported PDF dimensions")
    dpi = max(12, min(320, round(72 * MAX_SIDE / side)))
    pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), colorspace=fitz.csGRAY, alpha=False, annots=False)
    pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    checksum = digest(pixels.tobytes())
    raw = cuda_route.request(pixels, models)
    if raw.get("error") or raw.get("sha256") != checksum:
        raise ValueError("Missing GPU result or mismatched pixels")
    cuda_route.reading(raw, pixels.shape, allow_empty=True)
    result, png = ocr_strips.prepare(pixels, base, raw, models)
    result.update(width=pix.width, height=pix.height, dpi=dpi, prepare_seconds=round(time.monotonic() - start, 4))
    return result, png


def source(workspace, code):
    if not re.fullmatch(r"[A-Z]-\d{5}(?:-\d{2,3})?", code, re.ASCII):
        raise ValueError("Expected a document code")
    pdf = library_pdf(workspace, code)
    index = (workspace.texts / (code + ".md")).resolve(strict=True)
    if (
        not pdf
        or not pdf.resolve(strict=True).is_relative_to(workspace.library)
        or not index.is_relative_to(workspace.texts)
    ):
        raise ValueError(f"Missing or out-of-scope source for {code}")
    return pdf.resolve(), index


def document(workspace, code, folder, models, pool):
    import pymupdf as fitz

    pdf, index = source(workspace, code)
    if pdf.stat().st_size > 256 * 1024**2 or index.stat().st_size > 32 * 1024**2:
        raise ValueError("Document exceeds the review limit")
    content, md = pdf.read_bytes(), index.read_bytes()
    pages = split_pages(md.decode("utf-8-sig"))
    identity = dict(
        schema=SCHEMA, code=code, pdf=digest(content), index=digest(md), model=cuda_ocr.MODEL_ID, decimal_retry=1
    )
    prefix = code + "-" + digest(encoded(identity))[:16]
    pending = deque()
    files = []
    reused = unavailable = 0

    def flush():
        nonlocal unavailable
        path, key, future = pending.popleft()
        result = future.result()
        result["source"] = key
        unavailable += int(result["status"].startswith("cpu_"))
        publish(path, encoded(dict(page=result, sha256=digest(encoded(result)))))

    with fitz.open(stream=content, filetype="pdf") as doc:
        if not doc.is_pdf or doc.needs_pass or not 1 <= len(doc) <= MAX_PAGES:
            raise ValueError("Expected a readable PDF within the review limit")
        if [p for p, _ in pages] != list(range(1, len(doc) + 1)):
            raise ValueError(f"Page order differs from the index for {code}")
        for number, text in pages:
            key = dict(identity, page=number)
            path = folder / f"{prefix}-{number:04d}.json"
            files.append(path.name)
            cached = load_page(path, key)
            if cached and cached.get("status") in ("checked", "no_checks"):
                reused += 1
                continue
            if len(pending) >= 3:
                flush()
            try:
                args = prepare(doc[number - 1], text, models)
            except (Exception, KeyboardInterrupt):
                while pending:
                    flush()
                raise
            pending.append((path, key, pool.submit(ocr_strips.confirm, *args)))
        while pending:
            flush()
    return dict(source=identity, files=files, reused=reused, cpu_failures=unavailable)


def review(root, codes, output, models, resume=False):
    workspace = Workspace(root)
    output = Path(output).resolve()
    if not codes or len(set(codes)) != len(codes) or len(codes) > 100:
        raise ValueError("Specify 1 to 100 unique document codes")
    if not models.is_absolute() or any(
        output.is_relative_to(p) for p in (workspace.root, workspace.library, workspace.index, models.resolve())
    ):
        raise ValueError("Use an absolute model path and a separate review directory")
    started = time.monotonic()
    docs = []
    with lock.heavy_task("Isolated OCR review"):
        marker = output / ".ax-ocr-review"
        if resume:
            if marker.is_symlink() or marker.read_text(encoding="utf-8") != SCHEMA:
                raise ValueError("Not a review folder")
        else:
            output.mkdir(parents=True, exist_ok=False)
            publish(marker, SCHEMA.encode())
        try:
            with ThreadPoolExecutor(2) as pool:
                for code in codes:
                    result = document(workspace, code, output, models, pool)
                    docs.append(result)
                    print(
                        code,
                        len(result["files"]),
                        "pages,",
                        result["reused"],
                        "cached,",
                        result["cpu_failures"],
                        "CPU failures",
                        flush=True,
                    )
        finally:
            cuda_route.close()
        summary = dict(schema=SCHEMA, documents=docs, seconds=round(time.monotonic() - started, 4))
        publish(output / "review.json", encoded(summary))
        return summary


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("codes", nargs="+")
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cuda-models", type=Path, required=True)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args(argv)
    try:
        result = review(args.workspace, args.codes, args.out, args.cuda_models, args.resume)
    except lock.Busy:
        return 3
    except (ValueError, RuntimeError, OSError, TypeError, KeyError) as exc:
        p.error(str(exc))
    print("Review seconds", result["seconds"])
    return 1 if any(doc["cpu_failures"] for doc in result["documents"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
