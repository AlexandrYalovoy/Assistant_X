# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Locate displaced numeric suffixes on the original grayscale word image."""

import re
import unicodedata

NUMBER = re.compile(r"\d{2,12}(?:\^?[+\u2212\u207b\u207a-]?[\d\u00b2\u00b3\u00b9\u2070\u2074-\u2079\u2080-\u2089]|\u00b0)")
POWER = re.compile(r"(?<!\d)10(?:\^?[\u2212-]?([0-9?]{1,2})|\u00b0[0-9?]?|[\u2212-]?)[.,;+]?$")
POSITIVE = re.compile(r"10(?:\^?\+|\*)([1-9][0-9]?)[.,;]?")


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


def _signed(mask, boxes, positive):
    """Require a raised sign and one or two individually separated digits."""
    if len(boxes) < 4:
        return None
    # A trailing comma may share the OCR word but is not part of the power.
    if len(boxes) >= 5 and boxes[-1][1] >= boxes[-2][3] and boxes[-1][3] > boxes[-3][3]:
        boxes = boxes[:-1]
    if parts := _single(mask, boxes, positive):
        return parts
    if len(boxes) < 5 or not (parts := _single(mask, boxes[:-1], positive)):
        return None
    _, top, right, bottom = parts[-1]
    x, y, u, v = boxes[-1]
    height = bottom - top
    if max(abs(y - top), abs(v - bottom)) > 0.15 * height or x - right > 0.5 * height or not 0.2 * height <= u - x <= height:
        return None
    return (*parts, boxes[-1])


def _cross(ink):
    """Require two centered, uninterrupted strokes with four clear corners."""
    height, width = ink.shape
    if min(height, width) < 7 or not 0.75 * height <= width <= 1.3 * height:
        return False
    for grid in (ink, ink.T):
        n = len(grid)
        axes = grid.all(axis=1).nonzero()[0]
        if not len(axes) or axes[-1] - axes[0] + 1 != len(axes) or len(axes) > 0.32 * n:
            return False
        if abs((axes[0] + axes[-1] + 1) / 2 - n / 2) > 0.12 * n:
            return False
    h, w = round(height * 0.3), round(width * 0.3)
    return not any(corner.any() for strips in (ink[:h], ink[-h:]) for corner in (strips[:, :w], strips[:, -w:]))


def _single(mask, boxes, positive):
    one, zero, sign, digit = boxes[-4:]
    left, top, right, bottom = zero
    x, y, u, v = sign
    a, b, c, d = digit
    main = bottom - top
    run = d - b
    if main < 12 or not 0.4 * main <= run <= main or c - a < 3 or right - left < 5:
        return None
    # Some tables raise a full-size numeral. Both edges must be distinctly above the base.
    if run > 0.78 * main and (top - b < 0.33 * main or bottom - d < 0.33 * main):
        return None
    if max(abs(top - one[1]), abs(bottom - one[3])) > 0.14 * main or d >= bottom - 0.25 * main or b > top + 0.08 * main:
        return None
    if max(left - one[2], x - right, a - u) > 0.45 * main or not 0.22 * run <= u - x <= 0.8 * run:
        return None
    if not b + 0.28 * run <= (y + v) / 2 <= b + 0.8 * run:
        return None
    if positive:
        if y < b or v > d or not _cross(mask[y:v, x:u]):
            return None
    elif not (u - x >= 2 * (v - y) and v - y <= 0.2 * run and mask[y:v, x:u].mean() >= 0.7):
        return None
    if mask[(top + bottom) // 2, (left + right) // 2]:
        return None
    return one, zero, sign, digit


def locate(pixels, word):
    """Return a review cue, never the value. Input and output use crop-relative word coordinates."""
    text = word[4]
    punctuation = text.endswith(",") and re.fullmatch(r"\d{2,12},", text)
    raw = unicodedata.normalize("NFKC", text) if "10" in text else ""
    positive = POSITIVE.fullmatch(raw)
    power = positive or POWER.search(raw)
    plain = punctuation or NUMBER.fullmatch(text)
    if not plain and not power:
        return None
    height, width = pixels.shape
    x, y, u, v = (round(p * s) for p, s in zip(word[:4], (width, height, width, height)))
    if not (0 <= x < u <= width and 0 <= y < v <= height and 10 <= v - y <= 240 and u - x <= 1000):
        return None
    mask = pixels[y:v, x:u] < 155
    boxes = _glyphs(mask)
    if power and (parts := _signed(mask, boxes, bool(positive))):
        bar, exponent = parts[2:4]
        if positive and len(positive[1]) != len(parts) - 3:
            return None
        # A short bar can itself be transcribed as a 7. Reject explicit two-digit powers on one glyph.
        if power[1] and len(power[1]) == 2 and len(parts) == 4 and not power[0].startswith("107"):
            return None
        return dict(
            kind="raised",
            base_digits=2,
            possible_sign=True,
            sign_hint="plus" if positive else "minus",
            exponent_digits=len(parts) - 3,
            symbol=[
                (x + bar[0]) / width,
                (y + min(exponent[1], parts[-1][1])) / height,
                (x + parts[-1][2]) / width,
                (y + max(exponent[3], parts[-1][3])) / height,
            ],
        )
    if not plain:
        return None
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


def _level(crop, *, sign=None):
    """Make a temporary baseline for three separated symbols, preserving each aspect ratio."""
    import numpy as np

    groups = _glyphs(crop < 155)
    if sign:
        parts = _signed(crop < 155, groups, sign == "plus")
        if not parts:
            return None
        groups = [*parts[:2], *parts[3:]]
    elif len(groups) != 3:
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
    sign = entry.get("sign_hint")
    if sign not in (None, "minus", "plus"):
        return None
    if entry["kind"] != "raised" or (entry["possible_sign"] and not sign) or entry["base_digits"] != 2:
        return None
    raw = unicodedata.normalize("NFKC", entry["text"])
    if not sign and not re.fullmatch(r"10(?:\^?[1-9]|\u00b0)", raw):
        return None
    a, b, c, d = region
    h, w = pixels.shape
    x, y, u, v = entry["region"]
    return _level(
        pixels[
            round((y - b) * h / (d - b)) : round((v - b) * h / (d - b)),
            round((x - a) * w / (c - a)) : round((u - a) * w / (c - a)),
        ],
        sign=sign,
    )


def prepare(pixels, region, entries):
    """Collect aligned numeric images with their source entries for a bounded retry."""
    from assistant_x.intake.tools import cell_ocr

    pending = []
    for entry in entries:
        if len(pending) >= cell_ocr.MAX_CELLS:
            entry["retry"] = {"status": "limit"}
            continue
        tile = _tile(pixels, region, entry)
        if tile is not None:
            pending.append((entry, tile))
    return [im for _, im in pending], [entry for entry, _ in pending]


def apply_retry(pending, status, strings):
    """Preserve conflicting readings and leave the original words intact."""
    for entry, value in zip(pending, strings, strict=True):
        if status != "checked" or not value:
            entry["retry"] = {"status": status if status != "checked" else "unread"}
            continue
        retry = entry["retry"] = dict(status="conflict", text=value)
        if entry.get("sign_hint") == "plus":
            raw = unicodedata.normalize("NFKC", entry["text"])
            observed = POSITIVE.fullmatch(raw)
            if observed and value == "10" + observed[1] and len(observed[1]) == entry["exponent_digits"]:
                retry.update(scope="power_only", candidate="10^+" + observed[1])
                if "+" in raw:
                    retry["status"] = "candidate"
            continue
        if entry.get("sign_hint") == "minus":
            raw = unicodedata.normalize("NFKC", entry["text"]).rstrip(".,;")
            digits = entry["exponent_digits"]
            if len(value) == 2 + digits and re.fullmatch(r"10[1-9][0-9]?", value):
                # The leveled reading omits the bar. Attach it only to the power, never the full word.
                retry.update(scope="power_only", candidate="10^-" + value[2:])
                observed = POWER.search(raw)
                if (raw.endswith("10\u00b0") and digits == 1) or (observed and observed[1] == value[2:]):
                    retry["status"] = "candidate"
            continue
        # A circular mark could be a degree sign. Never infer a zero power.
        suffix = unicodedata.normalize("NFKC", entry["text"])[-1]
        if re.fullmatch(r"10[1-9]", value) and suffix in ("\u00b0", value[-1]):
            retry.update(status="candidate", candidate="10^" + value[-1])
