# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Locate displaced numeric suffixes on the original grayscale word image."""

import re
import time
import unicodedata

NUMBER = re.compile(r"\d{2,12}(?:\^?[+\u2212\u207b\u207a-]?[\d\u00b2\u00b3\u00b9\u2070\u2074-\u2079\u2080-\u2089]|\u00b0)")


def _glyphs(mask):
    """Keep punctuation and disconnected strokes. Do not combine broken shapes into a digit."""
    import numpy as np

    ink = np.flatnonzero(mask.any(axis=0))
    breaks = np.flatnonzero(np.diff(ink) > 1)
    if not 2 <= len(breaks) <= 13:
        return []
    boxes = []
    for group in np.split(ink, breaks + 1):
        rows = np.flatnonzero(mask[:, group].any(axis=1))
        boxes.append((int(group[0]), int(rows[0]), int(group[-1]) + 1, int(rows[-1]) + 1))
    return boxes


def locate(pixels, word):
    """Return a review cue, never the value. Input and output use crop-relative word coordinates."""
    text = word[4]
    punctuation = text.endswith(",") and re.fullmatch(r"\d{2,12},", text)
    if not punctuation and not NUMBER.fullmatch(text):
        return None
    height, width = pixels.shape
    x, y, u, v = (round(p * s) for p, s in zip(word[:4], (width, height, width, height)))
    if not (0 <= x < u <= width and 0 <= y < v <= height and 10 <= v - y <= 240 and u - x <= 1000):
        return None
    boxes = _glyphs(pixels[y:v, x:u] < 155)
    if not boxes:
        return None
    # A thin bar at the height of the suffix may be a minus. Never drop it to infer a positive power.
    a, b, c, d = boxes[-1]
    run = d - b
    if run < 5 or c - a < 2:
        return None
    p, q, r, s = boxes[-2]
    bar = len(boxes) >= 4 and r - p >= 2 * (s - q) and b <= (q + s) / 2 <= d
    base = boxes[:-2] if bar else boxes[:-1]
    main = max(v1 - y1 for _, y1, _, v1 in base)
    if main < 9 or not 0.32 * main <= run <= 0.78 * main:
        return None
    if any(v1 - y1 < 0.8 * main or u1 - x1 < 2 for x1, y1, u1, v1 in base):
        return None
    if any(after[0] - before[2] > main * 0.55 for before, after in zip(boxes, boxes[1:])):
        return None
    first = min(g[1] for g in base)
    last = max(g[3] for g in base)
    if last - first > 1.2 * main:
        return None
    if d < last - 0.25 * main and b <= first + 0.1 * main:
        kind = "raised"
    elif b > first + 0.25 * main and d >= last - 0.1 * main:
        kind = "lowered"
    else:
        return None
    # A large lowered numeral can be transcribed as punctuation. Ignore ordinary short commas.
    if punctuation and (kind != "lowered" or run < main * 0.48):
        return None
    return dict(
        kind=kind,
        possible_sign=bar,
        base_digits=len(base),
        symbol=[(x + (p if bar else a)) / width, (y + b) / height, (x + c) / width, (y + d) / height],
    )


def _level(crop):
    """Make a temporary baseline for three separated symbols, preserving each aspect ratio."""
    import numpy as np

    groups = _glyphs(crop < 155)
    if len(groups) != 3:
        return None
    pieces = []
    for x, y, u, v in groups:
        width = round(42 * (u - x) / (v - y))
        if not 4 <= width <= 60:
            return None
        if pieces:
            pieces.append(np.full((42, 5), 255, dtype=np.uint8))
        rows = (np.arange(42) + 0.5) * (v - y) / 42
        cols = (np.arange(width) + 0.5) * (u - x) / width
        pieces.append(crop[y + rows.astype(int)[:, None], x + cols.astype(int)])
    return np.hstack(pieces)


def _tile(pixels, region, entry):
    if entry["kind"] != "raised" or entry["possible_sign"] or entry["base_digits"] != 2:
        return None
    raw = unicodedata.normalize("NFKC", entry["text"])
    if not re.fullmatch(r"10(?:\^?[1-9]|\u00b0)", raw):
        return None
    a, b, c, d = region
    h, w = pixels.shape
    x, y, u, v = entry["region"]
    return _level(
        pixels[
            round((y - b) * h / (d - b)) : round((v - b) * h / (d - b)),
            round((x - a) * w / (c - a)) : round((u - a) * w / (c - a)),
        ]
    )


def recheck(pixels, region, ocr, image_lock=None):
    """Revisit raised marks in a single bounded CPU batch. Never overwrite a word or choose a cell value."""
    from assistant_x.intake.tools import cell_ocr

    start = time.monotonic()
    pending = []
    for entry in ocr["scripts"]:
        if len(pending) >= cell_ocr.MAX_CELLS:
            entry["retry"] = {"status": "limit"}
            continue
        tile = _tile(pixels, region, entry)
        if tile is not None:
            pending.append((entry, tile))
    if pending:
        status, strings = cell_ocr.batch([im for _, im in pending], image_lock)
        for (entry, _), value in zip(pending, strings, strict=True):
            if status != "checked" or not value:
                entry["retry"] = {"status": status if status != "checked" else "unread"}
                continue
            retry = entry["retry"] = dict(status="conflict", text=value)
            # A circular mark could be a degree sign. Never infer a zero power.
            suffix = unicodedata.normalize("NFKC", entry["text"])[-1]
            if re.fullmatch(r"10[1-9]", value) and suffix in ("\u00b0", value[-1]):
                retry.update(status="candidate", candidate="10^" + value[-1])
    ocr["seconds"] = round(ocr["seconds"] + time.monotonic() - start, 3)
