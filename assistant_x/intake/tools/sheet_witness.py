# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Separate, untrusted spelling witnesses for local sheet review."""

import re

from assistant_x.intake.tools import sheet_links

# Only comparison candidates. Never normalize an arbitrary single letter or change prefix case.
MIXED = (
    (re.compile(r"(?<!\w)[p\u0440][y\u0443]\u0431(?!\w)"), "\u0440\u0443\u0431"),
    (re.compile(r"(?<!\w)[o\u043e][\u0431\u03b4]/\u043c\u0438[H\u043d](?!\w)"), "\u043e\u0431/\u043c\u0438\u043d"),
    (re.compile(r"(?<!\w)[M\u041c\u043c]3/[c\u0441][y\u0443][T\u0442](?!\w)"), "\u043c3/\u0441\u0443\u0442"),
    (re.compile(r"(?<!\w)[M\u041c]3/\u0447(?!\w)"), "\u043c3/\u0447"),
)


def _native(page, region):
    if page.rotation:
        return []
    w, h = page.rect.width, page.rect.height
    clip = tuple(t * s for t, s in zip(region, (w, h, w, h)))
    data = page.get_text("dict", clip=clip, flags=0)
    lines = []
    for block in data["blocks"]:
        for line in block.get("lines", ()):
            if len(lines) >= 1200:
                return []
            x, y, u, v = line["bbox"]
            text = "".join(s["text"] for s in line["spans"]).strip()
            if 0 < len(text) <= 128 and x < u and y < v:
                lines.append(([(x + u) / (2 * w), (y + v) / (2 * h)], text, abs(line["dir"][1]) > 0.99))
    return lines


def _degree(scan, rect):
    """Require a separate small closed ring near the top left of the temperature letter."""
    import numpy as np

    a, b, c, d = scan.region
    h, w = scan.pixels.shape
    x, y, u, v = [round((t - lo) * s / (hi - lo)) for t, lo, hi, s in zip(rect, (a, b, a, b), (c, d, c, d), (w, h, w, h))]
    if not (0 <= x < u <= w and 0 <= y < v <= h and 18 <= v - y <= 160 and 12 <= u - x <= 160):
        return False
    mask = scan.pixels[y:v, x:u] < 150
    # Check for enclosed white space, with limits on ring position and size.
    part = mask[: len(mask) // 2, : mask.shape[1] // 2].copy()
    height, width = part.shape
    for row, col in zip(*np.where(~part)):
        if part[row, col]:
            continue
        stack = [(row, col)]
        part[row, col] = True
        area = []
        while stack:
            j, i = stack.pop()
            area.append((j, i))
            for yy, xx in ((j - 1, i), (j + 1, i), (j, i - 1), (j, i + 1)):
                if 0 <= yy < height and 0 <= xx < width and not part[yy, xx]:
                    part[yy, xx] = True
                    stack.append((yy, xx))
        ys, xs = zip(*area)
        if min(ys) == 0 or min(xs) == 0 or max(ys) == height - 1 or max(xs) == width - 1:
            continue
        dy, dx = max(ys) - min(ys) + 1, max(xs) - min(xs) + 1
        if 0.05 * len(mask) <= dy <= 0.29 * len(mask) and 0.55 * dy <= dx <= 1.6 * dy:
            return True
    return False


def _inside(lines, box):
    x, y, u, v = box
    return [(text, vertical) for (cx, cy), text, vertical in lines if x < cx < u and y < cy < v]


def _options(link, scripts):
    """Keep suggested units separate from literal results, even for unambiguous spelling."""
    for item in link.get("witnesses", ()):
        text = item["text"]
        if item["basis"] == "pdf_vertical":
            # A rotated unit can be split into individual letters by the PDF text layer.
            text = text.rsplit(",", 1)[-1].replace(" ", "")
        for unit in sheet_links._units(text):
            if any(w["text"] == unit for w in link.get("units", ())):
                continue
            yield dict(item, text=unit)
    for source in link.get("script_review", ()):
        check = scripts[source]
        if check["kind"] == "power" and check["status"] == "conflict":
            yield dict(source=source, basis="glyph", text=check["suggestion"])


def attach(page, scan, result):
    """Point to the original box or cell. A text layer must not supply a missing value."""
    lines = _native(page, result["region"])
    boxes = result["detail"]["boxes"]
    scripts = {s["source"]: s for s in result["detail"].get("script_review", ())}
    cache = {}
    rings = {}
    cells = {tuple(c["bounds"]): c for c in result.get("spans", ())}
    vertical_headers = {}
    for link in result["links"]["detail"]["values"]:
        witnesses = []
        for i in dict.fromkeys(link["left"] + link["above"]):
            box, text = boxes[i]
            if i not in cache:
                found = []
                if len(cache) < 256:
                    for original, vertical in _inside(lines, box):
                        if vertical or not any(c.isalpha() for c in original) or original == text:
                            continue
                        # Keep the spelling of labels only. No numeric, sign or power substitution.
                        if re.findall(r"[\d\u00b2\u00b3+\-\u2212]", original) != re.findall(
                            r"[\d\u00b2\u00b3+\-\u2212]", text
                        ):
                            continue
                        if abs(len(original) - len(text)) <= 3:
                            found.append(original)
                cache[i] = found[0] if len(found) == 1 else None
            if cache[i]:
                witnesses.append(dict(source=i, basis="pdf", text=cache[i]))
            for pattern, candidate in MIXED:
                if (match := pattern.search(text)) and match[0] != candidate and candidate != cache[i]:
                    witnesses.append(dict(source=i, basis="mixed_script", text=candidate))
            if text in ("C", "\u0421") and any(
                "\u0442\u0435\u043c\u043f\u0435\u0440" in boxes[j][1].lower() for j in link["left"]
            ):
                if i not in rings and len(rings) < 8:
                    rings[i] = _degree(scan, box)
                if rings.get(i):
                    witnesses.append(dict(source=i, basis="ring", text="\u00b0" + text))
        if bounds := link.get("bounds"):
            r, c, end, stop = bounds
            top = cells.get((1, c, 1, stop))
            if top and r > 1:
                if c not in vertical_headers:
                    vertical_headers[c] = [text for text, vertical in _inside(lines, top["region"]) if vertical]
                rotated = vertical_headers[c]
                if 1 <= len(rotated) <= 6:
                    witnesses.append(dict(bounds=top["bounds"], basis="pdf_vertical", text=" ".join(rotated)))
                    key = cells.get((r, c - 1, end, c - 1), {}).get("detail", [])
                    if len(key) == 1 and re.fullmatch(r"\d+(?:[,.]\d+)?", boxes[key[0]][1]):
                        link["row_keys"] = key
        if witnesses:
            link["witnesses"] = witnesses[:12]
        if candidates := list(_options(link, scripts)):
            link["unit_options"] = candidates[:8]
