# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Locate displaced numeric suffixes on the original grayscale word image."""

import re

NUMBER = re.compile(r"\d{2,12}(?:[\u2212\-^]?\d|\u00b0|\u00b2|\u00b3|\u00b9|[\u2070-\u2079])")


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
    if not NUMBER.fullmatch(text):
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
    return dict(
        kind=kind,
        possible_sign=bar,
        base_digits=len(base),
        symbol=[(x + (p if bar else a)) / width, (y + b) / height, (x + c) / width, (y + d) / height],
    )
