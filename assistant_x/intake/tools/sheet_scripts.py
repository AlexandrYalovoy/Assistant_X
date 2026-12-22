# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Check displaced digits on the actual sheet crop, retaining conflicting OCR readings."""

from functools import lru_cache
import re

from assistant_x.intake.tools import region_ocr, script_ocr

POWER = re.compile(
    r"(?P<base>[\w]{0,2}[mM\u043c\u041c])(?P<mark>[23\u00b2\u00b3?*{\x60'\u2019\u201d]?)/(?P<tail>[^\W\d_]{1,6})"
)
DENOMINATOR = re.compile(r"[^\W\d_]{1,6}/[\w]{0,2}[mM\u043c\u041c](?P<mark>[23\u00b2\u00b3?*{\x60'\u2019\u201d]?)")
CHEM = re.compile(r"(?:(?:[inIN])-)?(?:[CHON\u0421\u041d\u041e][\d\u2080-\u2089,?i]{0,2}){1,5}")
LOW = str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089")
MAX_CROPS = 48


def _sample(mask):
    import numpy as np

    h, w = mask.shape
    y, x = ((np.arange(20) + 0.5) * h / 20).astype(int), ((np.arange(14) + 0.5) * w / 14).astype(int)
    return mask[y[:, None], x].astype(np.float32)


@lru_cache(maxsize=1)
def _digits():
    """Render local PDF base fonts once. No external model or font downloads."""
    import numpy as np
    import pymupdf as fitz

    bank = []
    with fitz.open() as doc:
        page = doc.new_page(width=600, height=320)
        for line, font in enumerate(("helv", "tiro", "hebo", "tibo", "cour")):
            for i in range(10):
                page.insert_text((60 * i + 6, 64 * line + 52), str(i), fontname=font, fontsize=54)
        pix = page.get_pixmap(colorspace=fitz.csGRAY, alpha=False)
        ink = np.frombuffer(pix.samples, dtype=np.uint8).reshape(320, 600) < 155
        for line in range(5):
            for i in range(10):
                tile = ink[line * 64 : (line + 1) * 64, i * 60 : (i + 1) * 60]
                y, x = np.nonzero(tile)
                bank.append(_sample(tile[y.min() : y.max() + 1, x.min() : x.max() + 1]))
    return np.stack(bank).reshape(5, 10, 20, 14)


def _digit(mask):
    import numpy as np

    h, w = mask.shape
    if not (10 <= h <= 100 and 0.2 * h <= w <= h):
        return None
    errors = np.abs(_digits() - _sample(mask)).mean(axis=(2, 3)).min(axis=0)
    i, j = errors.argsort()[:2]
    # A coarse raster can flatten the bows of a raised three into horizontal bars.
    # Require both intervening strokes on the right and an unbroken lower bow.
    if errors[3] <= 0.34 and errors[3] - errors[i] < 0.04 and w >= 9:
        rows = _sample(mask)
        if (
            rows[:5].sum(1).max() >= 9
            and rows[8:13].sum(1).max() >= 7
            and rows[-5:].sum(1).max() >= 9
            and rows[5:7, :6].mean() <= 0.05
            and rows[12:15, :6].mean() <= 0.12
            and rows[5:15, 7:].any(1).all()
            and rows[12:15, -3:].mean() >= 0.6
            and rows[-3:, -2:].mean() < 0.3
        ):
            return "3"
    if errors[i] <= 0.29 and errors[j] - errors[i] >= 0.035:
        return str(i)
    return None


def _candidate(mask, text, power):
    boxes = script_ocr._glyphs(mask)
    if power:
        if power.re is DENOMINATOR:
            i = len(boxes) - 1
        else:
            i = len(power["base"])
        if i < 1 or i >= len(boxes) or (power.re is POWER and i + 1 == len(boxes)):
            return
        x, y, u, v = boxes[i]
        _, top, _, base = boxes[i - 1]
        if y <= 0 or not (
            v <= base - 0.4 * (base - top) and y < top and 0.35 * (base - top) <= v - y <= 1.25 * (base - top)
        ):
            return
        digit = _digit(mask[y:v, x:u])
        if digit in ("2", "3"):
            yield i, digit, boxes[i]
        return
    if len(boxes) != len(text):
        return
    for i, letter in enumerate(text):
        if (i < 2 and "-" in text) or letter in "CHON\u0421\u041d\u041e":
            continue
        k = i - 1
        while k > 0 and text[k] not in "CHON\u0421\u041d\u041e":
            k -= 1
        _, top, _, base = boxes[k]
        x, y, u, v = boxes[i]
        h = base - top
        if not (y >= top + 0.3 * h and base + 0.06 * h <= v < base + 0.5 * h and 0.34 * h <= v - y <= 0.83 * h):
            return
        if not (digit := _digit(mask[y:v, x:u])):
            return
        yield i, digit, boxes[i]


def read(scan, boxes):
    """Bind suggestions to the same pixels and word index. Leave uncertain geometry unresolved."""
    import numpy as np

    h, w = scan.pixels.shape
    a, b, c, d = scan.region
    found = []
    tries = 0
    for index, (rect, text) in enumerate(boxes):
        power = POWER.fullmatch(text) or DENOMINATOR.fullmatch(text)
        if not power and not (CHEM.fullmatch(text) and re.search(r"[\d\u2080-\u2089,?i]$", text)):
            continue
        if tries >= MAX_CROPS:
            break
        tries += 1
        x, y, u, v = [
            round((t - lo) * size / (hi - lo)) for t, lo, hi, size in zip(rect, (a, b, a, b), (c, d, c, d), (w, h, w, h))
        ]
        if not (0 <= x < u <= w and 0 <= y < v <= h and 14 <= v - y <= 180 and u - x <= 640):
            continue
        pad = round((v - y) * 0.36)
        start = max(0, y - (pad // 3 if power and power.re is DENOMINATOR else pad))
        ink = scan.pixels[start : v + pad, x:u] < 138
        for line in np.flatnonzero(ink.mean(axis=1) > 0.68):
            ink[max(0, line - 2) : line + 3] = False
        marks = list(_candidate(ink, text, power))
        if not marks:
            continue
        if power:
            digit = marks[0][1]
            suggestion = text[: power.start("mark")] + digit + text[power.end("mark") :]
            same = power["mark"] in (digit, "\u00b2" if digit == "2" else "\u00b3")
        else:
            if len(marks) != len(re.findall(r"[\d\u2080-\u2089,?i]", text[2:] if "-" in text else text)):
                continue
            letters = list(text)
            for i, digit, _ in marks:
                letters[i] = digit.translate(LOW)
            suggestion = "".join(letters)
            same = suggestion == text.translate(LOW)
        symbols = [
            dict(
                digit=value,
                region=region_ocr._rect(scan.region, ((x + l) / w, (start + t) / h, (x + r) / w, (start + bottom) / h)),
            )
            for _, value, (l, t, r, bottom) in marks
        ]
        found.append(
            dict(
                source=index,
                text=text,
                kind="power" if power else "subscript",
                suggestion=suggestion,
                status="consistent" if same else "conflict",
                symbols=symbols,
            )
        )
    return found
