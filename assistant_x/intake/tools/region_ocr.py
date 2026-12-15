# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Bounded, on-demand Tesseract inspection. No index writes or mandatory GPU dependency."""

from contextlib import nullcontext
import struct
import time

from assistant_x.core import lang, proc
from assistant_x.core.textmap import UNCERTAIN_UNIT
from assistant_x.intake import config
from assistant_x.intake.tools import ocr_page

MAX_PIXELS = 4_000_000
MAX_WORDS = 240


def tesseract(png, dpi, psm):
    """Only local intake settings can select the executable. Do not modify the server process environment."""
    # Our PNG encoder puts dimensions in IHDR. Avoid another decode while other threads use PyMuPDF.
    if len(png) < 24 or png[12:16] != b"IHDR":
        raise ValueError("Expected a PNG image.")
    w, h = struct.unpack_from(">II", png, 16)
    cfg = config.load()
    if not config.can_ocr(cfg):
        raise RuntimeError("Tesseract or required languages unavailable.")
    language = lang.tesseract()
    env = config.tool_env(cfg)
    args = [
        cfg["tesseract"],
        "stdin",
        "stdout",
        *ocr_page.tessdata_args(env),
        "-l",
        language,
        "--oem",
        "1",
        "--dpi",
        str(dpi),
        "--psm",
        str(psm),
        "tsv",
    ]
    out = proc.run(args, input=png, capture_output=True, timeout=30, env=env)
    if out.returncode:
        raise RuntimeError("Tesseract failed.")
    _, _, items = ocr_page.parse_tsv(out.stdout.decode("utf-8", errors="replace"))
    return [
        (x / w, y / h, (x + dx) / w, (y + dy) / h, s)
        for x, y, dx, dy, s, _ in items
        if 0 <= x < x + dx <= w and 0 <= y < y + dy <= h
    ], language


def _rules(mask, axis):
    """Axes of long strokes in a tightly selected, axis-aligned grid. Keep the full stroke widths."""
    import numpy as np

    indices = np.flatnonzero(mask.mean(axis=axis) > 0.47)
    if not len(indices):
        return []
    runs = np.split(indices, np.where(np.diff(indices) > 2)[0] + 1)
    return [(int(b[0]), int(b[-1]) + 1) for b in runs if 1 <= len(b) <= max(3, len(mask) // 36)]


def _rect(region, coords):
    x, y, u, v = region
    return [round(a + b * d, 6) for a, b, d in zip((x, y, x, y), coords, (u - x, v - y) * 2)]


def _grid(mask, columns, lines, words, region):
    height, width = mask.shape
    rows = []
    for top, bottom in zip(lines, lines[1:]):
        row = []
        for left, right in zip(columns, columns[1:]):
            x, y, u, v = left[1], top[1], right[0], bottom[0]
            if u - x < 4 or v - y < 4:
                return []
            rect = [x / width, y / height, u / width, v / height]
            sides = (mask[y:v, s:e].any(axis=1).mean() for s, e in (left, right))
            edges = (mask[s:e, x:u].any(axis=0).mean() for s, e in (top, bottom))
            complete = all(q > 0.75 for q in (*sides, *edges))
            candidates = [w for w in words if x <= (w[0] + w[2]) * width / 2 < u and y <= (w[1] + w[3]) * height / 2 < v]
            text = " ".join(w[4] for w in candidates)
            state = "candidate" if text else "unread"
            if not complete:
                state = "open_border"
            elif UNCERTAIN_UNIT.search(text) or any(
                a * width < x - 2 or c * width > u + 2 or b * height < y - 2 or d * height > v + 2
                for a, b, c, d, _ in candidates
            ):
                state = "uncertain"
            row.append(dict(text=text, state=state, region=_rect(region, rect)))
        rows.append(row)
    return rows


def read(pixels, dpi, region, image_lock=None):
    """A raster result never certifies empty fields, a reading order or a critical engineering value."""
    import pymupdf as fitz

    t0 = time.monotonic()
    if pixels.ndim != 2 or pixels.size > MAX_PIXELS or min(pixels.shape) < 8:
        return {"status": "limit"}
    mask = pixels < 155
    cols, lines = _rules(mask, 0), _rules(mask, 1)
    grid_ok = 3 <= len(cols) <= 25 and 3 <= len(lines) <= 40 and (len(lines) - 1) * (len(cols) - 1) <= 100
    image = pixels.copy()
    if grid_ok:
        for a, b in lines:
            image[a:b, :] = 255
        for a, b in cols:
            image[:, a:b] = 255
    with image_lock if image_lock is not None else nullcontext():
        png = fitz.Pixmap(fitz.csGRAY, image.shape[1], image.shape[0], image.tobytes(), False).tobytes("png")
    try:
        words, language = tesseract(png, dpi, 6 if grid_ok else 11)
    except proc.TimeoutExpired:
        return {"status": "ocr_timeout"}
    except (OSError, RuntimeError, ValueError):
        return {"status": "ocr_unavailable"}
    if len(words) > MAX_WORDS or sum(len(w[4]) for w in words) > 6000:
        return {"status": "limit"}
    cells = _grid(mask, cols, lines, words, region) if grid_ok else []
    meta = dict(
        engine="tesseract",
        language=language,
        dpi=dpi,
        seconds=round(time.monotonic() - t0, 3),
        words=[dict(text=w[4], region=_rect(region, w[:4])) for w in words],
        grid=cells,
        note="OCR candidates only. An unread cell is not an empty cell. Check units, signs and open borders with page_image.",
    )
    return dict(status="ocr_candidates" if words else "image_required", ocr=meta)


def _cell_tile(pixels, region, cell, other):
    from assistant_x.intake.tools import cell_ocr

    if "open_border" in (cell["state"], other["state"]):
        return None
    texts = (cell["text"], other["text"])
    if max(map(len, texts)) > 24 or not any(ch.isdecimal() for text in texts for ch in text):
        return None
    left, top, right, bottom = region
    h, w = pixels.shape
    x, y, u, v = cell["region"]
    x, u = (round((n - left) * w / (right - left)) for n in (x, u))
    y, v = (round((n - top) * h / (bottom - top)) for n in (y, v))
    # Skip residual rule pixels. Reject ink touching the inset instead of clipping signs or units.
    pad = min(5, (u - x) // 12, (v - y) // 12)
    if pad < 1 or not (0 <= x < u <= w and 0 <= y < v <= h):
        return None
    return cell_ocr.tile(pixels[y + pad : v - pad, x + pad : u - pad])


def compare(first, second, header_rows, *, pixels=None, region=None, image_lock=None):
    """Only compare the same grid coordinates. Equal readings are still candidates, never ground truth."""
    primary = first["ocr"]
    alternate = second.get("ocr", {})
    rows = primary["grid"]
    other = alternate.get("grid", [])
    primary["comparison_dpi"] = alternate.get("dpi")
    primary["seconds"] = round(primary["seconds"] + alternate.get("seconds", 0), 3)
    primary["header_rows"] = header_rows
    matched = len(rows) == len(other) and all(
        len(a) == len(b) and all(max(abs(v - w) for v, w in zip(c["region"], d["region"])) < 0.004 for c, d in zip(a, b))
        for a, b in zip(rows, other)
    )
    if not matched:
        first["status"] = "review_required"
        primary.pop("words", None)
        for row in rows:
            for cell in row:
                cell.update(state="unverified", readings=[cell["text"]], text=None)
        primary.update(
            comparison="grid_mismatch" if other else second["status"],
            note="No aligned second reading. Check the selected region on the original.",
        )
        return first
    from assistant_x.intake.tools import cell_gpu, cell_ocr

    started = time.monotonic()
    gpu = cell_gpu.inspect(pixels, region, primary) if pixels is not None else {}
    primary["comparison"] = "aligned"
    pending = []
    review = False
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            c = other[i][j]
            retry = _cell_tile(pixels, region, cell, c) if pixels is not None and i >= header_rows else None
            conflict = cell["text"] != c["text"] or cell["state"] != c["state"]
            match = gpu.get((i, j)) if c["state"] != "open_border" else None
            if match and any(ch.isdecimal() for ch in cell["text"] + c["text"] + match["text"]):
                cell["gpu"] = match
                conflict = conflict or cell["text"] != match["text"]
            if conflict:
                cell.update(state="conflict", readings=[cell["text"], c["text"]], text=None)
            if retry and (retry[1] or cell["state"] in ("conflict", "uncertain")):
                image, repaired = retry
                if cell["text"] is not None:
                    cell.update(state="unverified", readings=[cell["text"], c["text"]], text=None)
                cell["retry"] = dict(dropout=repaired, status="limit", text=None)
                pending.append((not repaired, cell["retry"], image))
            disputed = cell["state"] in ("conflict", "uncertain", "unverified") or UNCERTAIN_UNIT.search(cell["text"] or "")
            if disputed:
                review = True
            if i < header_rows and (disputed or cell["state"] in ("open_border", "unread")):
                for dependent in rows[header_rows:]:
                    dependent[j]["header_check"] = "required"
    if pending:
        chosen = sorted(pending, key=lambda x: x[0])[: cell_ocr.MAX_CELLS]
        status, strings = cell_ocr.batch([image for _, _, image in chosen], image_lock)
        for (_, item, _), text in zip(chosen, strings, strict=True):
            item.update(status=("candidate" if text else "unread") if status == "checked" else status, text=text)
    if "gpu_check" in primary:
        primary["gpu_check"]["matched_cells"] = sum("gpu" in cell for row in rows for cell in row)
    primary["seconds"] = round(primary["seconds"] + time.monotonic() - started, 3)
    if review:
        first["status"] = "review_required"
        primary.pop("words", None)
        primary["note"] = (
            "Disputed or uncertain readings. A retry is only a candidate. Do not choose by confidence or vote. "
            "Inspect row, header, units and cell with page_image before calculating."
        )
    return first
