# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Bounded second opinions for short printed table entries. Never replace the source pixels."""

from contextlib import nullcontext

from assistant_x.core import proc

MAX_CELLS = 16
PITCH = 80


def _bridge(mask):
    """Join vertically bracketed ink across a common central dropout, only on the review copy."""
    import numpy as np

    h, w = mask.shape
    faint = mask.sum(axis=1) <= max(1, w // 12)
    middle = np.flatnonzero(faint & (np.arange(h) >= h * 0.3) & (np.arange(h) < h * 0.7))
    if not len(middle) or middle[-1] - middle[0] > h * 0.3:
        return False

    # Require broken strokes at separated horizontal positions. Do not close all holes in a glyph.
    spans = []
    for y in range(int(h * 0.18) + 1, middle[-1]):
        for end in range(y + 2, min(y + round(h * 0.35) + 1, int(h * 0.87) + 1)):
            if not faint[y + 1 : end].any():
                continue
            columns = mask[y] & mask[end] & ~mask[y + 1 : end].all(axis=0)
            if columns.any():
                spans.append((y, end, columns))
    if not spans or np.ptp(np.flatnonzero(np.logical_or.reduce([cols for _, _, cols in spans]))) < h / 3:
        return False
    for y, end, columns in spans:
        mask[y + 1 : end, columns] = True
    return True


def tile(pixels):
    """Crop to ink, retaining detached punctuation. Reject edge contact and oversized or empty fields."""
    import numpy as np

    if pixels.ndim != 2 or not 8 <= pixels.shape[0] <= 400 or not 8 <= pixels.shape[1] <= 1200:
        return None
    mask = pixels < 155
    ys, xs = np.nonzero(mask)
    if not len(xs) or min(xs.min(), ys.min()) == 0 or xs.max() == mask.shape[1] - 1 or ys.max() == mask.shape[0] - 1:
        return None
    mask = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    h, w = mask.shape
    if not 9 <= h <= 96 or w < 3 or w > 9 * h:
        return None
    repaired = _bridge(mask)
    scale = min(45 / h, 390 / w, 5)
    rows, cols = (np.arange(round(size * scale)) / scale for size in (h, w))
    image = mask[rows.astype(int), :][:, cols.astype(int)]
    return np.where(image, 0, 255).astype(np.uint8), repaired


def interior(pixels):
    """Try the whole field first. Remove sparse edge noise only on the extra review image."""
    import numpy as np

    clean = tile(pixels)
    if clean is not None:
        return clean
    h, w = pixels.shape
    if not (16 <= h <= 400 and 16 <= w <= 1200):
        return None
    # Rule fragments in the first two rows/columns and remote speckles can span the entire field.
    ink = pixels[2:-2] < 155
    strong = np.flatnonzero(ink.sum(axis=0) >= max(3, h // 10))
    if not len(strong):
        return None
    start, stop = max(0, int(strong[0]) - h), min(w, int(strong[-1]) + h + 1)
    for outside in (ink[:, :start], ink[:, stop:]):
        if outside.size and (outside.sum(axis=1).max() >= 4 or outside.sum(axis=0).max() >= 4):
            return None
    field = pixels[:, start:stop]
    return tile(field) or tile(field[2:-2, 2:-2])


def _split(words, count):
    """TSV boxes must stay in one strip. A crossing invalidates every strip it touches."""
    if len(words) > 240 or sum(len(word[-1]) for word in words) > 6000:
        raise ValueError("Excessive OCR response")
    rows = [[] for _ in range(count)]
    crossed = set()
    for x, y, u, v, text in words:
        if not (0 <= x < u <= 1 and 0 <= y < v <= 1):
            raise ValueError("Invalid word box")
        i = int((y + v) * count / 2)
        if y * count < i or v * count > i + 1:
            crossed.update(range(int(y * count), min(count, int(v * count) + 1)))
        else:
            rows[i].append((x, text))
    return [None if i in crossed else " ".join(s for _, s in sorted(row)) or None for i, row in enumerate(rows)]


def batch(images, image_lock=None, *, numeric=False):
    """One additional CPU process per request. Release the PDF lock before calling Tesseract."""
    import numpy as np
    import pymupdf as fitz
    from assistant_x.intake.tools import region_ocr

    if not 1 <= len(images) <= MAX_CELLS:
        raise ValueError("Invalid cell count")
    sheet = np.full((PITCH * len(images), max(a.shape[1] for a in images) + 48), 255, dtype=np.uint8)
    for i, image in enumerate(images):
        h, w = image.shape
        top = i * PITCH + (PITCH - h) // 2
        sheet[top : top + h, 24 : 24 + w] = image
    with image_lock if image_lock is not None else nullcontext():
        png = fitz.Pixmap(fitz.csGRAY, sheet.shape[1], sheet.shape[0], sheet.tobytes(), False).tobytes("png")
    try:
        words, _ = region_ocr.tesseract(png, 300, 6, numeric=True) if numeric else region_ocr.tesseract(png, 300, 6)
        return "checked", _split(words, len(images))
    except proc.TimeoutExpired:
        status = "ocr_timeout"
    except (OSError, RuntimeError, ValueError):
        status = "ocr_unavailable"
    return status, [None] * len(images)
