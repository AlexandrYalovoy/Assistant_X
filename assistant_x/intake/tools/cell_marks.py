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


def _edge_shape(pixels, count, last):
    """Inspect an end digit of a short printed number. Never split touching glyphs in the source."""
    import numpy as np

    h, w = pixels.shape
    if not (16 <= h <= 192 and 12 <= w <= 1200):
        return None
    mask = _ink(pixels)
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    x, y, u, v = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    width = round((u - x) / count)
    if x == 0 or u == w or y == 0 or v == h or v - y < 18 or not 0.36 <= width / (v - y) <= 0.86:
        return None
    if last:
        x = u - width
    else:
        u = x + width
    occupied = np.flatnonzero(mask[y:v, x:u].any(axis=1))
    if not len(occupied):
        return None
    y, v = y + int(occupied[0]), y + int(occupied[-1]) + 1
    glyph = mask[y:v, x:u]
    height = v - y
    if height < 18 or not glyph.any(axis=1).all():
        return None
    # Look for white space bounded by ink on all four sides. A crossbar interrupts a tall opening.
    inside = ~glyph
    for axis in (0, 1):
        inside &= np.maximum.accumulate(glyph, axis=axis)
        inside &= np.flip(np.maximum.accumulate(np.flip(glyph, axis=axis), axis=axis), axis=axis)
    rows = np.flatnonzero(inside.sum(axis=1) >= max(2, 0.10 * width))
    if not len(rows):
        return None
    # A curved terminal can bound a second band of white space below the upper loop.
    breaks = np.flatnonzero(np.diff(rows) > 1)
    if len(breaks):
        rows = rows[: breaks[0] + 1]
    top, bottom = rows[0] / height, (rows[-1] + 1) / height
    if top <= 0.26 and bottom >= 0.74 and bottom - top >= 0.56:
        shape = "tall_opening"
    elif 0.04 <= top <= 0.26 and 0.34 <= bottom <= 0.66 and bottom - top >= 0.19:
        # A nine curves back to the left below the loop. A four has a crossbar and a straight stem.
        lower = glyph[round(height * 0.65) :, : round(width * 0.45)]
        if lower[: len(lower) // 2].mean() > 0.28 or lower[len(lower) // 2 :].mean() < 0.20:
            return None
        shape = "upper_opening_and_return"
    else:
        return None
    return shape, (x / w, y / h, u / w, v / h)


def edge_digit(cell, primary, alternate):
    """Offer a shape hint only for two complete readings differing at one end."""
    if cell["state"] != "conflict":
        return None
    values = readings(cell)
    full = [s for s in values if re.fullmatch("[0-9]{2,6}", s)]
    if len(full) != 2 or len(full[0]) != len(full[1]):
        return None
    a, b = full
    if a[1:] == b[1:]:
        index = 0
    elif a[:-1] == b[:-1]:
        index = len(a) - 1
    else:
        return None
    # A clipped suffix can locate a leading conflict but cannot support a complete value.
    partial = values.difference(full)
    for s in partial:
        # Preserve an unread leading glyph as uncertainty. Never remove signs or decimal marks.
        suffix = s[1:] if s.startswith(("$", "?")) else s
        if index or not suffix.isascii() or not suffix.isdigit() or not a[1:].endswith(suffix):
            return None
    options = {s[index]: s for s in full}
    if set(options) not in ({"4", "9"}, {"4", "0"}):
        return None
    first = _edge_shape(primary, len(a), index != 0)
    second = _edge_shape(alternate, len(a), index != 0)
    if not first or not second or first[0] != second[0] or max(abs(x - y) for x, y in zip(first[1], second[1])) > 0.06:
        return None
    digit = "0" if first[0] == "tall_opening" else "9"
    if digit not in options:
        return None
    result = dict(status="review_required", position=index + 1, shape=first[0], candidate=options[digit])
    if partial:
        result["partial_readings"] = True
    return result, first[1]
