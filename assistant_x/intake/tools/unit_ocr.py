# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Revisit short ratios with an isolated raised mark or a damaged terminal glyph."""

import re
import time

from assistant_x.core.textmap import UNIT_RATIO
from assistant_x.intake.tools import cell_ocr, script_ocr

RATIO = re.compile(r"([^\W\d_]{1,4})/([^\W\d_]{1,4})([23>\u00ae\u00b0?]?)")
DAMAGED = re.compile(r"(?:[>\u00ae\u0417\u0437]$|^[a-z]+[A-Z][a-z]*/[A-Z]{1,3}[23]$)")
SUFFIX = re.compile(r"[>\u00ae\u0417\u0437\u00b0?23\u00b2\u00b3]$")
MISSING = re.compile(r"(?<=[m\u043c])[\u00b0?](?=/|$)")


def _crop(pixels, region, rect):
    a, b, c, d = region
    h, w = pixels.shape
    x, y, u, v = rect
    return pixels[
        round((y - b) * h / (d - b)) : round((v - b) * h / (d - b)),
        round((x - a) * w / (c - a)) : round((u - a) * w / (c - a)),
    ]


def locate(pixels, word):
    """Only inspect a short, unnumbered ratio or a suspect script mix with a separate last glyph."""
    raw = word[4].rstrip(".,;")
    if "/" not in raw:
        return None
    stripped = MISSING.sub("", raw)
    if len(raw) - len(stripped) > 1 or not (parts := RATIO.fullmatch(stripped)):
        return None
    damaged = DAMAGED.search(raw)
    if not damaged and (not UNIT_RATIO.fullmatch(stripped) or parts[3]):
        return None
    height, width = pixels.shape
    x, y, u, v = (round(p * s) for p, s in zip(word[:4], (width, height, width, height)))
    if not (0 <= x < u <= width and 0 <= y < v <= height and 14 <= v - y <= 180 and u - x <= 640):
        return None
    boxes = script_ocr._glyphs(pixels[y:v, x:u] < 155)
    h = v - y
    if boxes and raw != word[4] and boxes[-1][1] > 0.35 * h and boxes[-1][2] - boxes[-1][0] < 0.28 * h:
        boxes.pop()
    if len(boxes) < 3:
        return None
    raised = [g for g in boxes if g[1] <= 0.12 * h and 0.33 * h <= g[3] - g[1] <= 0.68 * h and g[3] < 0.7 * h]
    if len(raised) > 1 or (not raised and not damaged):
        return None
    mark = raised[0] if raised else boxes[-1]
    i = boxes.index(mark)
    a, b, c, d = mark
    if i == 0 or not 0.25 * (d - b) <= c - a <= 0.96 * (d - b):
        return None
    _, top, right, bottom = boxes[i - 1]
    if a - right > 0.32 * h or (raised and bottom - d < 0.23 * h) or bottom - top < 0.3 * h:
        return None
    if i == len(boxes) - 1 and (damaged or parts[2].endswith(("m", "\u043c"))):
        side = "denominator"
    elif (
        not damaged
        and i == len(boxes) - 3
        and parts[1].endswith(("m", "\u043c"))
        and boxes[i + 1][3] - boxes[i + 1][1] >= 0.65 * h
    ):
        side = "numerator"
    else:
        return None
    if stripped != raw and (side == "numerator") != (MISSING.search(raw).end() == raw.index("/")):
        return None
    return dict(
        side=side,
        symbol=[(x + a) / width, (y + b) / height, (x + c) / width, (y + d) / height],
        reread_letters=bool(damaged),
    )


def _resize(tile, height):
    import numpy as np

    h, w = tile.shape
    if not h or not w:
        return None
    width = round(w * height / h)
    if not 3 <= width <= 390:
        return None
    y = ((np.arange(height) + 0.5) * h / height).astype(int)
    x = ((np.arange(width) + 0.5) * w / width).astype(int)
    return tile[y[:, None], x]


def _result(entry, digit, letters):
    raw = entry["text"].rstrip(".,;")
    retry = dict(status="conflict", digit=digit)
    if entry["reread_letters"]:
        retry["text"] = letters
        if not letters:
            return retry
        if letters[-1].isdigit() and letters[-1] != digit:
            return retry
        base = SUFFIX.sub("", letters)
    else:
        base = MISSING.sub("", raw)
    if digit not in ("2", "3") or not UNIT_RATIO.fullmatch(base):
        return retry
    pos = base.index("/") if entry["side"] == "numerator" else len(base)
    candidate = base[:pos] + digit + base[pos:]
    if base[pos - 1] in ("m", "\u043c") and UNIT_RATIO.fullmatch(candidate):
        retry["candidate"] = candidate
        if base == raw:
            retry["status"] = "candidate"
    return retry


def recheck(pixels, region, ocr, image_lock=None):
    """Keep the primary word and the independent digit reading. Never silently change letter case."""
    start = time.monotonic()
    images = []
    pending = []
    for entry in ocr["uncertain_units"]:
        if "symbol" not in entry:
            continue
        sizes = [(entry["symbol"], 42)]
        if entry["reread_letters"]:
            sizes.insert(0, (entry["region"], 32))
        if len(images) + len(sizes) > cell_ocr.MAX_CELLS:
            entry["retry"] = dict(status="limit")
            continue
        tiles = [_resize(_crop(pixels, region, rect), size) for rect, size in sizes]
        if any(tile is None for tile in tiles):
            continue
        images.extend(tiles)
        pending.append((entry, len(images) - 1))
    if images:
        status, values = cell_ocr.batch(images, image_lock)
        for entry, i in pending:
            if status != "checked" or not values[i]:
                entry["retry"] = dict(status=status if status != "checked" else "unread")
            else:
                entry["retry"] = _result(entry, values[i], values[i - 1] if entry["reread_letters"] else None)
    ocr["seconds"] = round(ocr["seconds"] + time.monotonic() - start, 3)
