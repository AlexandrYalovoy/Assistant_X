# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Look for the same low punctuation in two original, aligned cell images."""

import re

from assistant_x.intake.tools import script_ocr

_NUMBER = re.compile(r"[0-9]{1,8}(?:[.,][0-9]{1,2})?")


def readings(cell):
    """Keep the original alternatives. Never infer a sign or interpret a thousands group."""
    values = [*cell.get("readings", []), cell.get("text")]
    for source in ("retry", "gpu"):
        values.append(cell.get(source, {}).get("text"))
    values.extend(box["text"] for box in cell.get("sheet", {}).values())
    return {s.strip(" |") for s in values if s}


def _ink(pixels):
    """Discard only detached edge rules. Keep any line that touches the printed characters."""
    mask = pixels < 155
    for edge in (mask, mask[::-1]):
        margin = edge[: min(len(edge) // 6, 12)]
        rows = margin.any(axis=1).nonzero()[0]
        if not len(rows) or rows[0] > 2:
            continue
        end = int(rows[0]) + 1
        while end < len(margin) and margin[end].any():
            end += 1
        if end < len(margin) and (end <= 2 or margin[:end].sum() <= 2 or margin[:end].mean(axis=1).max() >= 0.7):
            margin[:end] = False
    return mask


def _mark(pixels, count):
    """Reject fused characters, rule contact, extra marks and baselines from different rows."""
    h, w = pixels.shape
    if not (16 <= h <= 192 and 12 <= w <= 1200):
        return None
    mask = _ink(pixels)
    boxes = script_ocr._glyphs(mask)
    if len(boxes) != count + 1:
        return None
    heights = [v - y for x, y, u, v in boxes]
    size = max(heights)
    i = heights.index(min(heights))
    if size < 14 or i == 0 or not 1 <= count - i <= 2:
        return None
    digits = boxes[:i] + boxes[i + 1 :]
    base = max(b for _, _, _, b in digits)
    for x, y, u, v in digits:
        if x == 0 or u == w or not (0.74 * size <= v - y and base - v <= 0.14 * size and 0.09 * size <= u - x <= size):
            return None
    x, y, u, v = boxes[i]
    if not (2 <= u - x <= 0.37 * size and 2 <= v - y <= 0.56 * size and 0.03 * size <= base - y <= 0.37 * size):
        return None
    if max(x - boxes[i - 1][2], boxes[i + 1][0] - u) > 0.48 * size:
        return None
    if v == h or not mask[y:v, x:u].any(axis=1).all():
        return None
    if 0.10 * size <= v - base <= 0.36 * size and v - y >= 1.25 * (u - x):
        mark = ","
    elif abs(v - base) <= 0.06 * size and 0.65 <= (u - x) / (v - y) <= 1.45:
        mark = "."
    else:
        return None
    return mark, i, (x / w, y / h, u / w, v / h)


def separator(cell, primary, alternate):
    """Return evidence for review, never a replacement for a cell or a verified quantity."""
    values = readings(cell)
    whole = [s for s in values if s.isascii() and s.isdigit()]
    if len(whole) != 1 or not 2 <= len(whole[0]) <= 8:
        return None
    digits = whole[0]
    for s in values:
        # A stray letter can come from the adjacent rule. Never use that reading as a candidate.
        token = s[2:] if len(s) > 2 and s[0].isalpha() and s[1] == " " else s
        if not _NUMBER.fullmatch(token) or token.replace(",", "").replace(".", "") != digits:
            return None
    first = _mark(primary, len(digits))
    if not first:
        return None
    other = _mark(alternate, len(digits))
    if not other or first[:2] != other[:2] or max(abs(x - y) for x, y in zip(first[2], other[2])) > 0.06:
        return None
    mark, i, box = first
    result = dict(mark=mark, after_digits=i, status="review_required")
    reading = digits[:i] + mark + digits[i:]
    if reading in values:
        result["candidate"] = reading
    return result, box
