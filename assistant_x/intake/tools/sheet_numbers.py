# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Separate review hints for numeric fragments. Never rewrite an engine transcript."""

import re


def lower_bar(mask, box):
    """Look for a separate lower bar under the first plus, bounded to the OCR word."""
    import numpy as np

    h, w = mask.shape
    x, y, u, v = [round(f * n) for f, n in zip(box, (w, h, w, h))]
    if not (12 <= v - y <= 192 and 12 <= u - x <= 960):
        return False
    word = mask[y:v, x:u]
    columns = np.flatnonzero(word.any(axis=0))
    gaps = np.flatnonzero(np.diff(columns) > 1)
    if not len(gaps):
        return False
    glyph = word[:, columns[0] : columns[gaps[0]] + 1]
    width = glyph.shape[1]
    if not 7 <= width <= v - y:
        return False
    bands = np.flatnonzero(glyph.mean(axis=1) > 0.76)
    if not len(bands):
        return False
    runs = np.split(bands, np.flatnonzero(np.diff(bands) > 1) + 1)
    if len(runs) != 2 or max(map(len, runs)) > 0.30 * width:
        return False
    mid, bar = runs
    above = glyph[: mid[0]]
    below = glyph[mid[-1] + 1 : bar[0]]
    if not 0.45 * width <= bar[0] - mid[0] <= 1.15 * width or not len(below) or below[-1].any():
        return False
    for side in (above, below):
        count = side.sum(axis=0)
        if count.max() < 0.2 * width or not 0.32 * width <= count.argmax() <= 0.68 * width:
            return False
    return not glyph[bar[-1] + 1 :].any()


def grouped(cell, boxes, mask):
    """Keep the printed gaps, require decimal places and reject ambiguous cells or disjoint rows."""
    if cell["state"] != "unread":
        return None
    x, y, u, v = cell["region"]
    pieces = sorted((b, t) for b, t in boxes if b[0] < u and b[2] > x and b[1] < v and b[3] > y)
    if len(pieces) not in (2, 3):
        return None
    text = " ".join(t for _, t in pieces)
    if not re.fullmatch(r"[-+\u2212]?[1-9][0-9]{0,2}(?: [0-9]{3}){1,2}[,.][0-9]{1,6}", text):
        return None
    if not all(x <= a < c <= u and y <= b < d <= v for (a, b, c, d), _ in pieces):
        return None
    h, w = mask.shape
    top = max(b[1] for b, _ in pieces)
    bottom = min(b[3] for b, _ in pieces)
    if bottom - top < 0.65 * max(b[3] - b[1] for b, _ in pieces):
        return None
    for (left, _), (right, _) in zip(pieces, pieces[1:]):
        start, stop = round(left[2] * w), round(right[0] * w)
        if not 1 <= stop - start <= (bottom - top) * h or mask[round(y * h) : round(v * h), start:stop].any():
            return None
    return dict(text=text, parts=pieces, state="grouped_candidate")
