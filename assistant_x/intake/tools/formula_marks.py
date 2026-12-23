# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Localize displaced digits in one selected formula. Never synthesize a complete expression."""

from assistant_x.intake.tools import script_ocr, sheet_scripts


def _components(mask):
    """Eight-connected components, bounded for a small CPU-only inspection without extra dependencies."""
    import numpy as np

    if mask.sum() > 32000:
        return None
    stride = mask.shape[1] + 2
    image = np.pad(mask, 1)
    pending = bytearray(image.tobytes())
    steps = (-stride - 1, -stride, -stride + 1, -1, 1, stride - 1, stride, stride + 1)
    boxes = []
    for first in np.flatnonzero(image).tolist():
        if not pending[first]:
            continue
        if len(boxes) >= 128:
            return None
        pending[first] = 0
        stack = [first]
        top, left = divmod(first, stride)
        bottom, right = top, left
        while stack:
            pos = stack.pop()
            y, x = divmod(pos, stride)
            top, bottom = min(top, y), max(bottom, y)
            left, right = min(left, x), max(right, x)
            for offset in steps:
                near = pos + offset
                if pending[near]:
                    pending[near] = 0
                    stack.append(near)
        boxes.append((left - 1, top - 1, right, bottom))
    return sorted(boxes)


def _signed(mask, boxes, digits):
    """Reuse the signed-power geometry only after checking both base digits independently."""
    for i in range(len(boxes) - 3):
        one, zero, sign, number = boxes[i : i + 4]
        if digits[i : i + 2] != ["1", "0"] or not digits[i + 3]:
            continue
        if not script_ocr._single(mask, (one, zero, sign, number), False):
            continue
        # A following touching or nearby raised glyph could be part of a longer exponent.
        x, y, u, v = number
        if any(a - u < (v - y) * 0.5 and b < v and d > y for a, b, _, d in boxes[i + 4 :]):
            continue
        yield dict(kind="negative_power", base=[one, zero], sign=sign, box=number, digit=digits[i + 3])


def _indices(boxes, digits):
    for (x, y, u, v), digit in zip(boxes, digits, strict=True):
        if not digit:
            continue
        anchors = []
        for left, top, right, bottom in boxes:
            h = bottom - top
            if h < 16 or not 0.4 * h <= v - y <= 0.84 * h or not 0 <= x - right <= 0.28 * h:
                continue
            if top - 0.6 * h <= y < top - 0.1 * h and top + 0.1 * h < v < bottom - 0.3 * h:
                kind = "raised"
            elif top + 0.4 * h < y < bottom and bottom + 0.1 * h < v <= bottom + 0.55 * h:
                kind = "lowered"
            else:
                continue
            anchors.append(dict(kind=kind, base=[left, top, right, bottom], box=[x, y, u, v], digit=digit))
        if len(anchors) == 1:
            yield anchors[0]


def _fraction(mask, boxes):
    """Split only at a single long, isolated bar with substantial ink on both sides."""
    candidates = []
    for x, y, u, v in boxes:
        width = u - x
        if width < max(40, mask.shape[1] * 0.3, 12 * (v - y)) or mask[y:v, x:u].mean() < 0.85:
            continue
        above = [b for b in boxes if x <= b[0] < b[2] <= u and b[3] <= y - 2]
        below = [b for b in boxes if x <= b[0] < b[2] <= u and b[1] >= v + 2]
        if not above or not below:
            continue
        if any(
            max(b[2] for b in group) - min(b[0] for b in group) < width * 0.5 or max(b[3] - b[1] for b in group) < 10
            for group in (above, below)
        ):
            continue
        if mask[y - 2 : y, x:u].any() or mask[v : v + 2, x:u].any():
            continue
        candidates.append(((x, y, u, v), above, below))
    return candidates[0] if len(candidates) == 1 else None


def inspect(pixels):
    """Use upright pixel coordinates. Do not assign a letter or a mathematical operation to a base."""
    mask = pixels < 170
    boxes = _components(mask)
    if boxes is None:
        return dict(status="limit", marks=[])
    marks = []
    groups = [boxes]
    if split := _fraction(mask, boxes):
        bar, above, below = split
        marks.append(dict(kind="fraction_bar", box=bar))
        groups = [above, below, [b for b in boxes if b != bar and b not in above and b not in below]]
    for group in groups:
        digits = [sheet_scripts._digit(mask[y:v, x:u]) for x, y, u, v in group]
        marks.extend(_signed(mask, group, digits))
        marks.extend(_indices(group, digits))
    return dict(status="review_required", marks=marks)
