# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Inspect a single field without moving its pixels or reconstructing any glyphs."""


def _edge(mask):
    """Propose a thin, nearly full-length rule close to this edge."""
    import numpy as np

    length, span = mask.shape
    limit = min(length // 4, max(8, span // 5))
    if limit < 3 or span < 20:
        return 0
    profile = mask[:limit].mean(axis=1)
    strong = np.flatnonzero(profile >= 0.65)
    if not len(strong):
        return 0
    start = int(strong[0])
    end = start + 1
    while end < limit and profile[end] > 0.33:
        end += 1
    if end == limit or end - start > max(5, length // 6):
        return 0
    if mask[start:end].any(axis=0).mean() < (0.65 if start == 0 else 0.8):
        return 0
    return end


def _separate(mask, edge, start, end):
    """Expand only through the fading fringe of a rule. Reject contact with the next glyph."""
    if not edge:
        return 0
    side = mask[:, start + (3 if start else 0) : mask.shape[1] - end - (3 if end else 0)]
    if side.shape[1] < 8:
        return 0
    for i in range(edge, min(edge + 4, len(side) - 2)):
        if not side[i : i + 2].any():
            # Also remove the first clear scan line. It can contain faint antialiasing and corner residue.
            return i + 1
        if not side[i].any() or side[i].sum() > side[i - 1].sum() or (side[i] & ~side[i - 1]).any():
            break
    return 0


def prepare(pixels):
    """Whiten separated outside rules only on a copy. Do not shift coordinates."""
    mask = pixels < 170
    h, w = mask.shape
    left, top, right, bottom = map(_edge, (mask.T, mask, mask.T[::-1], mask[::-1]))
    a = _separate(mask.T, left, top, bottom)
    b = _separate(mask, top, left, right)
    c = _separate(mask.T[::-1], right, top, bottom)
    d = _separate(mask[::-1], bottom, left, right)
    out = pixels.copy()
    if mask[b : h - d, a : w - c].sum() < 8:
        return out, [0] * 4
    out[:, :a] = 255
    out[:, w - c :] = 255
    out[:b] = 255
    out[h - d :] = 255
    return out, [a, b, c, d]


def decimal(pixels):
    """Report a detached baseline mark between two separately legible digits. Keep the OCR reading."""
    from assistant_x.intake.tools import script_ocr, sheet_scripts

    mask = pixels < 170
    boxes = script_ocr._glyphs(mask)
    if len(boxes) != 3:
        return None
    (l, t, r, b), (x, y, u, v), (a, c, d, e) = boxes
    height = b - t
    if not (16 <= height <= 100 and max(abs(t - c), abs(b - e), abs(b - v)) <= 0.1 * height):
        return None
    if not (2 <= u - x <= height * 0.24 and 2 <= v - y <= height * 0.24 and 0.5 <= (u - x) / (v - y) <= 1.6):
        return None
    if mask[y:v, x:u].mean() < 0.5 or max(x - r, a - u) > height * 0.3:
        return None
    before = sheet_scripts._digit(mask[t:b, l:r])
    after = sheet_scripts._digit(mask[c:e, a:d])
    if before and after:
        return dict(candidate=before + "." + after, mark=[x, y, u, v])
    return None
