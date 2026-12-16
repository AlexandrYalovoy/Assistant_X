# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Revisit short ratios with an isolated raised mark or a damaged terminal glyph."""

import re

from assistant_x.core.textmap import UNIT_RATIO
from assistant_x.intake.tools import cell_ocr, script_ocr

RATIO = re.compile(r"([^\W\d_]{1,4})/([^\W\d_]{1,4})([23>\u00ae\u00b0?]?)")
DAMAGED = re.compile(r"(?:[>\u00ae\u0417\u0437]$|^[a-z]+[A-Z][a-z]*/[A-Z]{1,3}[23]$|^[A-Z]{2,3}/[A-Z]?M[23]$)")
SUFFIX = re.compile(r"[>\u00ae\u0417\u0437\u00b0?23\u00b2\u00b3]$")
MISSING = re.compile(r"(?<=[m\u043c])(?:[\u00b0?]\\(?=/)|[\u00b0?\x60%\u2018\u2019\u201c\u201d](?=/|$))")
UNUSUAL = re.compile(r"(?<=[m\u043c])[014-9*]$|(?<=\u043c)[\u0417\u0437](?=/)")
EXTRA_LETTER = re.compile(r"(?<=[m\u043c])[^\W\d_][014-9]$")
BROKEN = re.compile(r"[mM\u043c\u041c][iI23?\u00b0]/[^\W_]{1,4}")
OPERATOR = re.compile(r"(?<=[23\u00b2\u00b3])[:-](?=[^\W\d_])")
DAMAGED_POWER = re.compile(r"(?<=[m\u043c])[\u00b0\u00ae?*](?=[/:\u00b7\u22c5*-]|\))")
PRESSURE = re.compile(r"(?<![^\W\d])(?:([Mm])Pa|([\u041c\u043c])\u041f\u0430)(?![^\W\d])")


def pressure_prefixes(text):
    """Keep order and case. A missing prefix in another reading is also a reason to check the image."""
    return tuple("mega" if (latin or cyrillic).isupper() else "milli" for latin, cyrillic in PRESSURE.findall(text))


def _pressure_case(pixels, word, prefix):
    """Request a separate reading only when the three aligned letters contradict the OCR prefix."""
    h, w = pixels.shape
    x, y, u, v = (round(n * size) for n, size in zip(word[:4], (w, h, w, h)))
    if not (0 <= x < u <= w and 0 <= y < v <= h and 14 <= v - y <= 180 and u - x <= 640):
        return None
    boxes = script_ocr._glyphs(pixels[y:v, x:u] < 155)
    i = prefix.start()
    if len(boxes) < i + 3 or (i and (i != 2 or word[4][:i] != "1/")):
        return None
    left, cap, end = boxes[i : i + 3]
    height = cap[3] - cap[1]
    if height < 13 or not 0.5 * height <= end[3] - end[1] <= 0.86 * height:
        return None
    if max(abs(g[3] - cap[3]) for g in (left, end)) > 0.1 * height:
        return None
    if max(cap[0] - left[2], end[0] - cap[2]) > 0.3 * height:
        return None
    if any(not 0.22 * height <= g[2] - g[0] <= 1.5 * height for g in (left, cap, end)):
        return None
    # Compare against both a capital and a lowercase letter in the same word, never the whole formula.
    low = abs(left[1] - end[1]) <= 0.07 * height and left[1] - cap[1] >= 0.18 * height
    high = abs(left[1] - cap[1]) <= 0.07 * height and end[1] - left[1] >= 0.18 * height
    if not (low if prefix[0][0].isupper() else high):
        return None
    top = min(g[1] for g in (left, cap, end))
    bottom = max(g[3] for g in (left, cap, end))
    return dict(
        case_check="required",
        case_region=[(x + left[0]) / w, (y + top) / h, (x + end[2]) / w, (y + bottom) / h],
        reread_letters=True,
    )


def joined(left, right, shape):
    """Consider two close pieces of a damaged ratio on the same line. Keep the source words separate."""
    if not re.fullmatch(r"[m\u043c][23]", left[4]) or not re.fullmatch(r"/[^\W\d_]{1,4}", right[4]):
        return None
    if UNIT_RATIO.fullmatch(left[4] + right[4]):
        return None
    h, w = shape
    x, y, u, v = left[:4]
    a, b, c, d = right[:4]
    height = min(d - b, v - y)
    if not 0 <= (a - u) * w <= 0.18 * height * h or min(v, d) - max(y, b) < 0.82 * height:
        return None
    return x, min(y, b), c, max(v, d), left[4] + right[4]


def _crop(pixels, region, rect):
    a, b, c, d = region
    h, w = pixels.shape
    x, y, u, v = rect
    return pixels[
        round((y - b) * h / (d - b)) : round((v - b) * h / (d - b)),
        round((x - a) * w / (c - a)) : round((u - a) * w / (c - a)),
    ]


def _adjacent(pixels, y, u, v, neighbors):
    """A clipped denominator can end just before a detached digit. Never borrow another word's ink."""
    import numpy as np

    h, w = pixels.shape
    size = v - y
    top = y - size // 2
    right = u + round(0.75 * size)
    if top < 0 or right > w:
        return None
    mask = pixels[top:v, u:right] < 155
    rows, cols = np.nonzero(mask)
    if not len(rows):
        return None
    a, b, c, d = map(int, (cols.min(), rows.min(), cols.max() + 1, rows.max() + 1))
    if not (1 <= a <= 0.18 * size and b >= 1 and c <= mask.shape[1] - 0.1 * size and mask[:, a:c].any(axis=0).all()):
        return None
    if not (0.4 * size <= d - b <= 0.72 * size and 0.28 * (d - b) <= c - a <= 0.88 * (d - b)):
        return None
    if top + b > y - 0.1 * size or top + d > y + 0.5 * size:
        return None
    rect = [(u + a) / w, (top + b) / h, (u + c) / w, (top + d) / h]
    if any(x < rect[2] and r > rect[0] and t < rect[3] and bottom > rect[1] for x, t, r, bottom, _ in neighbors):
        return None
    return dict(side="denominator", symbol=rect, reread_letters=False, outside_word=True)


def _compound(pixels, word, raw):
    """Recognize a damaged unit skeleton for review without inferring either power."""
    if review := _operator(pixels, word, raw):
        return review
    if UNIT_RATIO.fullmatch(raw):
        return None
    skeleton, count = DAMAGED_POWER.subn("", raw)
    if count and UNIT_RATIO.fullmatch(re.sub(r"[:-]", "*", skeleton)):
        return dict(compound_check="required")
    return None


def _operator(pixels, word, raw):
    """Report a possible centered dot only when the ink fits a single dot between aligned factors."""
    mark = OPERATOR.search(raw)
    if not mark:
        return None
    candidate = OPERATOR.sub("\u00b7", raw, count=1)
    if not UNIT_RATIO.fullmatch(candidate):
        return None
    review = dict(side="denominator", operator_check="required")
    h, w = pixels.shape
    x, y, u, v = (round(p * s) for p, s in zip(word[:4], (w, h, w, h)))
    if not (0 <= x < u <= w and 0 <= y < v <= h and 18 <= v - y <= 180 and u - x <= 640):
        return review
    mask = pixels[y:v, x:u] < 155
    boxes = script_ocr._glyphs(mask)
    if len(boxes) == len(raw) + 1 and raw != word[4] and boxes[-1][1] > 0.6 * (v - y):
        boxes.pop()
    if len(boxes) != len(raw):
        return review
    i = mark.start()
    _, top, left, bottom = boxes[i - 1]
    a, b, c, d = boxes[i]
    right, t, _, s = boxes[i + 1]
    height = bottom - top
    if height < 14 or max(abs(t - top), abs(s - bottom)) > 0.18 * height or max(a - left, right - c) > 0.48 * height:
        return review
    if not (0.32 * height <= (b + d) / 2 - top <= 0.64 * height and 0.07 * height <= d - b <= 0.23 * height):
        return review
    ink = mask[b:d, a:c]
    if 0.7 * (d - b) <= c - a <= 1.35 * (d - b) and ink.all(axis=0).any() and ink.mean() >= 0.55:
        review.update(operator_candidate=candidate, symbol=[(x + a) / w, (y + b) / h, (x + c) / w, (y + d) / h])
    return review


def _unusual(pixels, word, raw, match):
    """Flag an unusual length power even if a separate glyph cannot be isolated."""
    if UNUSUAL.search(raw, match.end()) or not UNIT_RATIO.fullmatch(UNUSUAL.sub("", raw)):
        return None
    numerator = match.end() < len(raw)
    review = dict(side="numerator" if numerator else "denominator", power_check="required")
    h, w = pixels.shape
    x, y, u, v = (round(p * s) for p, s in zip(word[:4], (w, h, w, h)))
    if not (0 <= x < u <= w and 0 <= y < v <= h and 14 <= v - y <= 180 and u - x <= 640):
        return review
    boxes = script_ocr._glyphs(pixels[y:v, x:u] < 155)
    if len(boxes) == len(raw) + 1:
        # Sometimes the OCR word box includes a period that was omitted from the text.
        left, top, right, bottom = boxes[-1]
        size = v - y
        period = top >= 0.72 * size and max(right - left, bottom - top) <= 0.13 * size and left - boxes[-2][2] <= 0.26 * size
        if (word[4] != raw and top > 0.6 * size) or period:
            boxes.pop()
    if len(boxes) != len(raw):
        return review
    a, b, c, d = boxes[match.start()]
    if raw.endswith("*"):
        # A baseline star can be an operator. Even a raised one could be a footnote.
        prev = boxes[-2]
        if b > 0.16 * (v - y) or prev[3] - d < 0.23 * (v - y) or a - prev[2] > 0.32 * (v - y):
            return review
    if 0.35 * (v - y) <= d - b and 0.25 * (d - b) <= c - a <= 0.95 * (d - b):
        review.update(reread_letters=False, symbol=[(x + a) / w, (y + b) / h, (x + c) / w, (y + d) / h])
    return review


def locate(pixels, word, neighbors=()):
    """Check a pressure prefix or a short ratio. Never change an OCR word."""
    raw = word[4].rstrip(".,;")
    if prefix := PRESSURE.search(raw):
        return _pressure_case(pixels, word, prefix)
    if "/" not in raw:
        return None
    if "/(" in raw:
        return _compound(pixels, word, raw)
    if suspect := UNUSUAL.search(raw):
        return _unusual(pixels, word, raw, suspect)
    if EXTRA_LETTER.search(raw) and UNIT_RATIO.fullmatch(raw[:-2]):
        return dict(side="denominator", power_check="required")
    stripped = MISSING.sub("", raw)
    known = UNIT_RATIO.fullmatch(stripped)
    broken = not known and BROKEN.fullmatch(raw)
    parts = RATIO.fullmatch(stripped)
    if not (parts or broken) or len(MISSING.findall(raw)) > 1:
        return None
    damaged = DAMAGED.search(raw)
    if not broken and not damaged and (not known or parts[3]):
        return None
    height, width = pixels.shape
    x, y, u, v = (round(p * s) for p, s in zip(word[:4], (width, height, width, height)))
    if not (0 <= x < u <= width and 0 <= y < v <= height and 14 <= v - y <= 180 and u - x <= 640):
        return None
    boxes = script_ocr._glyphs(pixels[y:v, x:u] < 155)
    if stripped != raw and len(boxes) == 3:
        # A faint bridge at the slash may merge a raised digit with the following letter.
        separated = script_ocr._glyphs(pixels[y:v, x:u] < 115)
        if len(separated) == len(stripped) + 1:
            boxes = separated
    h = v - y
    if boxes and raw != word[4] and boxes[-1][1] > 0.35 * h and boxes[-1][2] - boxes[-1][0] < 0.28 * h:
        boxes.pop()
    if len(boxes) < 3:
        return None
    raised = [g for g in boxes if g[1] <= 0.16 * h and 0.3 * h <= g[3] - g[1] <= 0.68 * h and g[3] < 0.72 * h]
    if not raised and known and raw == word[4] == stripped and raw.endswith(("m", "\u043c")):
        return _adjacent(pixels, y, u, v, neighbors)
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
    if i == len(boxes) - 1 and not broken and (damaged or parts[2].endswith(("m", "\u043c"))):
        if not damaged and not any(g[3] - g[1] >= 0.6 * h for g in boxes[:i]):
            return None
        side = "denominator"
    elif (
        not damaged
        and 1 <= len(boxes) - i - 2 <= len(raw.split("/")[1])
        and ((broken and i == 1) or (not broken and parts[1].endswith(("m", "\u043c"))))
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
        reread_letters=bool(damaged or broken),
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
        letters = letters.rstrip(".,;")
        if not letters:
            return retry
        if letters[-1].isdigit() and letters[-1] != digit:
            return retry
        if entry["side"] == "numerator":
            first = raw.split("/")[0].strip()
            if first[-1].isdigit() and first[-1] != digit:
                return retry
            base = letters
        else:
            base = SUFFIX.sub("", letters)
    elif entry.get("power_check"):
        base = UNUSUAL.sub("", raw)
    else:
        base = MISSING.sub("", raw)
    if digit not in ("2", "3") or not UNIT_RATIO.fullmatch(base):
        return retry
    pos = base.index("/") if entry["side"] == "numerator" else len(base)
    candidate = base[:pos] + digit + base[pos:]
    if base[pos - 1] in ("m", "\u043c") and UNIT_RATIO.fullmatch(candidate):
        retry["candidate"] = candidate
        if base == raw and not entry.get("outside_word"):
            retry["status"] = "candidate"
    return retry


def _letters(pixels, region, entry):
    """Cut the raised glyph out of the temporary numerator before rereading the unit letters."""
    import numpy as np

    image = _crop(pixels, region, entry["region"])
    if entry["side"] == "numerator":
        start, _, stop, _ = entry["region"]
        x, _, u, _ = entry["symbol"]
        if not start < x < u < stop:
            return None
        i, j = (round((p - start) * image.shape[1] / (stop - start)) for p in (x, u))
        image = np.hstack((image[:, :i], image[:, j:]))
    return _resize(image, 32)


def prepare(pixels, region, entries):
    """Collect glyphs and optional word images without separating pairs for a bounded retry."""
    images = []
    pending = []
    for entry in entries:
        if "case_region" in entry:
            if len(images) >= cell_ocr.MAX_CELLS:
                entry["retry"] = dict(status="limit")
            elif (tile := _resize(_crop(pixels, region, entry["case_region"]), 40)) is not None:
                pending.append((entry, len(images)))
                images.append(tile)
            continue
        if "symbol" not in entry or "operator_check" in entry:
            continue
        if len(images) + 1 + int(entry["reread_letters"]) > cell_ocr.MAX_CELLS:
            entry["retry"] = dict(status="limit")
            continue
        tiles = [_resize(_crop(pixels, region, entry["symbol"]), 42)]
        if entry["reread_letters"]:
            tiles.insert(0, _letters(pixels, region, entry))
        if any(tile is None for tile in tiles):
            continue
        images.extend(tiles)
        pending.append((entry, len(images) - 1))
    return images, pending


def apply_retry(pending, status, values):
    """Preserve conflicting readings and leave the original words intact."""
    for entry, i in pending:
        if status != "checked" or not values[i]:
            entry["retry"] = dict(status=status if status != "checked" else "unread")
        elif "case_region" in entry:
            entry["retry"] = dict(status="conflict", text=values[i])
        else:
            entry["retry"] = _result(entry, values[i], values[i - 1] if entry["reread_letters"] else None)
