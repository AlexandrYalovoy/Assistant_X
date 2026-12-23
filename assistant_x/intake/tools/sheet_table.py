# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Review evidence for whole-page tables in an isolated rebuild. No accepted values or index text."""

import re

from assistant_x.intake.tools import sheet_grid, sheet_spans, region_ocr, sheet_links


def _rows(mask):
    """Short column headers may span only the space between two long vertical rules."""

    hits = mask.mean(axis=1) > 0.55
    for start, end in sheet_spans._rules(mask):
        hits[start:end] = True
    vertical = sheet_grid._bands(mask.mean(axis=0) > 0.35)
    for (_, left), (right, _) in zip(vertical, vertical[1:]):
        if right - left >= max(16, mask.shape[1] * 0.03):
            hits |= mask[:, left:right].mean(axis=1) > 0.96
    return sheet_grid._bands(hits)


def _cores(mask, rows):
    # The stroke detector expands both sides by one pixel to find drifting rules.
    # Remove that padding only where the undilated stroke has a clear core.
    density = mask.mean(axis=1)
    cores = []
    for top, end in rows:
        peak = density[top:end].max()
        if peak > 0.5 and end - top >= 3:
            if density[top] < peak * 0.4:
                top += 1
            if density[end - 1] < peak * 0.4:
                end -= 1
        cores.append((top, end))
    return cores


def _columns(mask, rows):
    """Count vertical strokes that actually reach both horizontal rules, even in a short table."""
    import numpy as np

    counts = np.zeros(mask.shape[1], dtype=int)
    for (top, start), (end, bottom) in zip(rows, rows[1:]):
        if end - start < 12:
            continue
        good = mask[start:end].mean(axis=0) > 0.92
        for line in (mask[top:start], mask[end:bottom]):
            good &= np.convolve(line.any(axis=0), np.ones(17), mode="same") >= 7
        counts += good
    return sheet_grid._bands(counts >= (2 if len(rows) > 6 else 1))


def _slopes(mask):
    """Rank shallow tilts by three or more separate long rules, sampling across the page."""
    import numpy as np

    h, w = mask.shape
    x = np.arange(0, w, max(1, w // 320))
    y = np.arange(h)[:, None]
    peaks = []
    for step in range(-10, 11):
        if not step:
            continue
        slope = step / 200
        source = y - np.rint((x - w / 2) * slope).astype(int)
        profile = (mask[source % h, x] & (source >= 0) & (source < h)).mean(axis=1)
        lines = sheet_grid._bands(profile > 0.28)
        if 3 <= len(lines) <= 65:
            peaks.append((sum(profile[a:b].max() ** 2 for a, b in lines), slope))
    # A horizontal peak alone can favor a tilt that breaks vertical rules.
    if not peaks:
        return []
    best = max(peaks)[1]
    return [s for _, s in peaks if abs(s - best) <= 0.0051]


def _straighten(mask, slope):
    import numpy as np

    h, w = mask.shape
    y, x = np.ogrid[:h, :w]
    a = x + np.rint((y - h / 2) * slope).astype(int)
    b = y - np.rint((x - w / 2) * slope).astype(int)
    return mask[b.clip(0, h - 1), a.clip(0, w - 1)] & (a >= 0) & (a < w) & (b >= 0) & (b < h)


def _inside(x, y, u, v, w, h, slope):
    # Return an inscribed crop on the original sheet. The enclosing box would include adjacent cells.
    a, b = (slope * (t - h / 2) for t in (y, v))
    c, d = (-slope * (t - w / 2) for t in (x, u))
    return x + max(a, b) + 1, y + max(c, d) + 1, u + min(a, b) - 1, v + min(c, d) - 1


def locate(scan, result):
    """Prefer the original grid. Only retry a missing grid with bounded deskew."""
    mask = scan.pixels < 193
    if min(mask.shape) < 24:
        return []
    cells = _locate(mask, scan, result)
    if not cells and mask.any():
        for slope in _slopes(mask):
            candidate = _locate(_straighten(mask, slope), scan, result, slope)
            if len(candidate) >= 4 and len(candidate) > len(cells):
                cells = candidate
    return cells


def _locate(mask, scan, result, slope=0):
    """Keep disconnected vertical bands separate. All four edges still need local confirmation."""
    h, w = mask.shape
    rows = _rows(mask)
    if not 3 <= len(rows) <= 65:
        return []
    cores = _cores(mask, rows)
    breaks = [0, *[i for i in range(1, len(rows)) if rows[i][0] - rows[i - 1][1] > 0.24 * h], len(rows)]
    cells = []
    budget = sheet_grid.MAX_CELLS
    for first, last in zip(breaks, breaks[1:]):
        section = rows[first:last]
        if len(section) < 3:
            continue
        cols = _columns(mask, section)
        if not 3 <= len(cols) <= 65:
            continue
        budget -= (len(section) - 1) * (len(cols) - 1)
        if budget < 0:
            return []
        for (i, j, k, l), (x, y, u, v) in sheet_spans._rectangles(mask, section, cols):
            y, v = cores[first + i - 1][1], cores[first + k][0]
            if slope:
                x, y, u, v = _inside(x, y, u, v, w, h, slope)
                if not (0 <= x < u <= w and 0 <= y < v <= h):
                    continue
            rect = region_ocr._rect(scan.region, (x / w, y / h, u / w, v / h))
            cell = dict(bounds=[i + first, j, k + first, l], region=rect, band=first)
            word_region = rect
            if slope:
                cell["slope"] = slope
                # Padded OCR boxes can touch a stroke. Keep the word core inside its centerlines.
                a, b, c, d = _inside(
                    sum(cols[j - 1]) / 2, sum(section[i - 1]) / 2, sum(cols[l]) / 2, sum(section[k]) / 2, w, h, slope
                )
                word_region = region_ocr._rect(scan.region, (a / w, b / h, c / w, d / h))
                cell["word_region"] = word_region
            for view in ("sheet", "detail"):
                if words := sheet_spans._interior(result[view].get("boxes", ()), word_region):
                    cell[view] = words
            cells.append(cell)
    return cells


def checks(scan, result, session):
    """Check up to four compact ink-bearing fields. Both engines get the same geometry-only selection."""
    import hashlib
    import numpy as np
    import pymupdf as fitz
    from assistant_x.intake.tools import line_frame

    x, y, u, v = scan.region
    h, w = scan.pixels.shape
    pending = []
    for index, cell in enumerate(result["spans"]):
        a, b, c, d = cell["region"]
        l, t, r, s = (
            round((a - x) * w / (u - x)),
            round((b - y) * h / (v - y)),
            round((c - x) * w / (u - x)),
            round((d - y) * h / (v - y)),
        )
        if not (16 <= s - t <= 155 and 16 <= r - l <= 640 and r - l <= 9 * (s - t)):
            continue
        crop = scan.pixels[t:s, l:r]
        ink = crop < 170
        if not 0.008 < ink.mean() < 0.45:
            continue
        # A detached small baseline mark merits a reread even if both page readings look alike.
        runs = np.flatnonzero(ink.any(axis=0))
        groups = np.split(runs, np.flatnonzero(np.diff(runs) > 1) + 1)
        if not 2 <= len(groups) <= 14:
            continue
        small = any(ink[:, g].any(axis=1).sum() <= 0.2 * len(ink) for g in groups)
        pending.append((not small, index, crop))
    out = []
    for _, index, crop in sorted(pending)[:4]:
        pixels, margins = line_frame.prepare(crop)
        height, width = pixels.shape
        item = dict(
            cell=index,
            margins=margins,
            original_sha256=hashlib.sha256(crop.tobytes()).hexdigest(),
            image_sha256=hashlib.sha256(pixels.tobytes()).hexdigest(),
            size=[width, height],
        )
        if mark := line_frame.decimal(pixels):
            item["decimal"] = mark
        if session is None:
            png = fitz.Pixmap(fitz.csGRAY, width, height, pixels.tobytes(), False).tobytes("png")
            words, _ = region_ocr.tesseract(png, scan.dpi, 7)
            item["text"] = " ".join(p[4] for p in words)
        else:
            meta = {}
            parts = session.boxes(pixels, [0, 0, 1, 1], meta, sheet=True)
            if meta.get("gpu_check", {}).get("status") not in ("checked", "unread"):
                raise ValueError("Incomplete field comparison")
            item["text"] = parts[0][1] if len(parts) == 1 else None
        out.append(item)
    return out


# Keep the spelling of compound units. A denominator alone would describe a different quantity.
_COMPOUND = re.compile(
    r"(?<![\w/])(?:[A\u0410]/[\u0447h][\u00b7\u22c5*]\u043a\u0433|[A\u0410][\u00b7\u22c5*][\u0447h]/\u043a\u0433|\u0438\u043c\u043f/\u043a(?:\u0412\u0442|\u0432\u0430\u0440)[\u00b7\u22c5*]?\u0447)(?![\w/])"
)
_RANGE = re.compile(r"^\(?\s*\d+(?:[.,]\d+)?\s*[-\u2013\u2014]\s*\d+(?:[.,]\d+)?\s*\)?\s*(\u0413\u0446|Hz)?$")


def _measurements(text):
    if compounds := _COMPOUND.findall(text):
        return compounds
    if re.search(r"\w[\u00b7\u22c5*\u2013\u2014-]\w", text) and "/" in text:
        return []
    if re.fullmatch(r"\s*[\u0412B]\s*\u043c\u0438\u043b\u043b\u0438\u043c\u0435\u0442\u0440\u0430\u0445\s*", text, re.I):
        return [text.strip()]
    return re.findall(r"(?<![\w/])[\u0412BV][\u0410A](?![\w/])", text) or sheet_links._units(text)


def _coordinate(cells, cell, view, boxes):
    """Treat a numeric header as an axis only with a leading x label and multiple coordinates."""
    row, col, end, stop = cell["bounds"]
    if row != end or col != stop or len(cell.get(view, [])) != 1:
        return False
    peers = sorted((c for c in cells if c["bounds"][0] == row == c["bounds"][2]), key=lambda c: c["bounds"][1])
    if len(peers) < 4 or len(peers[0].get(view, [])) != 1:
        return False
    if boxes[peers[0][view][0]][1].strip().lower() not in ("x", "\u0445"):
        return False
    return all(len(c.get(view, [])) == 1 and sheet_links.NUMBER.fullmatch(boxes[c[view][0]][1]) for c in peers[1:])


def _levels(cells, target, view, boxes):
    """Trace enclosing headers through contiguous data rows. Do not cross a missing or narrower parent."""
    row, col, _, stop = target["bounds"]
    above = {}
    for c in cells:
        i, j, k, l = c["bounds"]
        if k < row and j <= col <= stop <= l:
            above[k] = c
    levels = []
    while row - 1 in above and len(levels) < 4:
        c = above[row - 1]
        i, j, k, l = c["bounds"]
        ids = c.get(view, [])
        name = " ".join(boxes[a][1] for a in ids).strip()
        if levels and (not name or (j, l) == (col, stop) or not any(a.isalpha() for a in name)):
            break
        if not levels and sheet_links.NUMBER.fullmatch(name) and _coordinate(cells, c, view, boxes):
            return [ids]
        if not levels and (
            not name
            or all(
                sheet_links.NUMBER.fullmatch(boxes[a][1].strip()) or boxes[a][1].strip() in ("-", "\u2013", "\u2014")
                for a in ids
            )
        ):
            row = i
            continue
        if not any(a.isalpha() for a in name) and not _RANGE.fullmatch(name):
            break
        if not _RANGE.fullmatch(name) and re.match(r"^\d+[.,]?\d*\s", name):
            break
        levels.insert(0, ids)
        row, col, stop = i, j, l
    return levels


def _nearby_unit(cells, target, boxes):
    """Scope a standalone scale statement to the top of a connected table."""
    first = target["bounds"][0]
    by_end = {c["bounds"][2] for c in cells}
    while first - 1 in by_end:
        first -= 1
    row = [c["region"] for c in cells if c["bounds"][0] == first]
    if not row:
        return []
    top = min(r[1] for r in row)
    left, right = min(r[0] for r in row), max(r[2] for r in row)
    options = []
    for i, ((x, y, u, v), txt) in enumerate(boxes):
        if not (left <= (x + u) / 2 <= right and -0.1 * (v - y) <= top - v <= min(0.018, 2 * (v - y))):
            continue
        if re.fullmatch(r"\s*[\u0412B]\s*\u043c\u0438\u043b\u043b\u0438\u043c\u0435\u0442\u0440\u0430\u0445\s*", txt, re.I):
            options.append(dict(source=i, text=txt))
        elif (
            txt.casefold() == "\u043c\u0438\u043b\u043b\u0438\u043c\u0435\u0442\u0440\u0430\u0445"
            and i
            and boxes[i - 1][1] in ("\u0412", "B")
        ):
            a, b, c, d = boxes[i - 1][0]
            if 0 <= x - c <= v - y and min(d, v) > max(b, y):
                options.append(dict(source=i, prefix=i - 1, text=boxes[i - 1][1] + " " + txt))
        elif "(%)" in txt and (u - x) > 0.5 * (right - left):
            options.append(dict(source=i, text="%"))
    return options if len(options) == 1 else []


def _row_label(ids, values, boxes, idx):
    """Match a shared label or one explicitly delimited list item to its printed value."""

    def lines(indices):
        return sheet_links._lines([sheet_links._Token(i, *boxes[i]) for i in indices])

    rows = lines(ids)
    if len(rows) == 1:
        row = rows[0]
        if any(a.box[2] > b.box[0] for a, b in zip(row, row[1:])):
            return []
        name = " ".join(t.text for t in row)
        if any(c.isalpha() for c in name) or "\u00d7" in name:
            return [t.index for t in row]
        return []
    starts = [i for i, row in enumerate(rows) if re.match(r"^[-\u2013\u2014\u2022](?:\s|$)", row[0].text.strip())]
    if not starts:
        return None
    numbers = lines(values)
    if len(starts) != len(numbers) or starts[0] != 1 or not rows[0][-1].text.rstrip().endswith(":"):
        return []
    selected = []
    for i, end, number in zip(starts, starts[1:] + [len(rows)], numbers):
        if len(number) != 1 or not sheet_links.NUMBER.fullmatch(number[0].text):
            return []
        word = max(rows[i], key=lambda t: t.height)
        if abs(word.y - number[0].y) > 0.55 * max(word.height, number[0].height):
            return []
        if number[0].index == idx:
            selected = [t.index for row in [rows[0], *rows[i:end]] for t in row]
    return selected


def _condition_axis(cells, target, boxes):
    """Recognize a separate numeric axis only below an explicit two-unit caption."""
    first = min(c["bounds"][0] for c in cells)
    lead = [c["region"] for c in cells if c["bounds"][0] == first]
    if target["bounds"][0] <= first or not any(b[1] < target["region"][1] for b in lead):
        return
    x, _, u, _ = target["region"]
    top = min(b[3] for b in lead)
    left, right = min(b[0] for b in lead), max(b[2] for b in lead)
    tokens = [
        sheet_links._Token(i, b, text)
        for i, (b, text) in enumerate(boxes)
        if left <= (b[0] + b[2]) / 2 <= right and 0 <= top - b[3] <= 0.08 and text.strip()
    ]
    rows = sheet_links._lines(tokens)
    if len(rows) < 2:
        return
    caption, axis = rows[-2:]
    if len(axis) < 3 or not all(sheet_links.NUMBER.fullmatch(t.text) for t in axis):
        return
    if sum(any(a <= t.x <= c and b <= t.y <= d for t in axis) for a, b, c, d in lead) < 2:
        return
    if top - max(t.box[3] for t in axis) > 0.025 or max(t.box[3] for t in caption) > min(t.box[1] for t in axis):
        return
    hit = [t for t in axis if x <= t.box[0] < t.box[2] <= u]
    if len(hit) != 1 or caption[-1].box[2] - caption[0].box[0] < (right - left) * 0.45:
        return
    title = " ".join(t.text for t in caption)
    parts = re.split(r"(?i)\b(?:at|\u043f\u0440\u0438)\b", title)
    if len(parts) != 2 or "," not in parts[0]:
        return
    measured, condition = map(_measurements, parts)
    if len(measured) != 1 or len(condition) != 1 or measured == condition:
        return
    sources = [t.index for t in caption if measured[0] in _measurements(t.text)]
    scales = [t.index for t in caption if condition[0] in _measurements(t.text)]
    if len(sources) == len(scales) == 1:
        return dict(
            column_levels=[[t.index for t in caption], [hit[0].index]],
            conditions=[hit[0].index],
            condition_units=[dict(source=scales[0], text=condition[0])],
            units=[dict(source=sources[0], text=measured[0])],
        )


def bind(result, view):
    """Retain word references at a single scale. A printed condition is not the measured unit."""
    boxes = result[view]["boxes"]
    cells = result["spans"]
    owners = {i: c for c in cells for i in c.get(view, ())}
    bands = {}
    for c in cells:
        bands.setdefault(c["band"], []).append(c)
    for link in result["links"][view]["values"]:
        idx = link["source"]
        if link["kind"] != "number":
            continue
        target = owners.get(idx)
        if not target:
            continue
        band = bands[target["band"]]
        levels = _levels(band, target, view, boxes)
        row, col, end, _ = target["bounds"]
        left = [c for c in band if c["bounds"][0] <= row <= end <= c["bounds"][2] and c["bounds"][3] < col and c.get(view)]
        # Keep a row identifier apart from cells with multiple text lines.
        keys = []
        label = _row_label(left[0][view], target[view], boxes, idx) if left else None
        for c in left:
            ids = c[view]
            if c is left[0] and label is not None:
                keys.extend(label)
            elif len(target[view]) > 1:
                b = boxes[idx][0]
                aligned = [i for i in ids if abs(sum(boxes[i][0][1::2]) - b[1] - b[3]) <= 0.7 * (b[3] - b[1])]
                if len(aligned) == 1 and (
                    c is left[0]
                    or (
                        sheet_links.NUMBER.fullmatch(boxes[aligned[0]][1])
                        and any(
                            re.search(
                                r"(?i)\u043d\u043e\u043c\u0438\u043d\u0430\u043b\u044c\u043d|nominal",
                                " ".join(boxes[j][1] for j in level).replace("- ", ""),
                            )
                            for level in _levels(band, c, view, boxes)
                        )
                    )
                ):
                    if boxes[ids[0]][1].rstrip().endswith(":") and ids[0] != aligned[0]:
                        keys.append(ids[0])
                    keys.extend(aligned)
        if keys:
            link["row_keys"] = list(dict.fromkeys(link.get("row_keys", []) + keys))
        if not levels:
            if not link.get("units") and not link.get("unit_conflict") and len(target[view]) == 1:
                if axis := _condition_axis(band, target, boxes):
                    link.update(axis)
                    # Numeric peers under the same measurement axis are not row identifiers.
                    link["row_keys"] = [i for i in link.get("row_keys", []) if not sheet_links.NUMBER.fullmatch(boxes[i][1])]
                    link["check_power"] |= bool(re.search(r"[23\u00b2\u00b3]", axis["units"][0]["text"]))
            continue
        link["column_levels"] = levels
        units = []
        conditions = []
        for level in reversed(levels):
            title = " ".join(boxes[i][1] for i in level)
            if re.search(r"\w[\u2013\u2014-]\w", title) and "/" in title:
                link["check_notation"] = True
                link["unit_conflict"] = True
                break
            if _RANGE.fullmatch(title):
                conditions.extend(level)
                scales = [dict(source=i, text=unit) for i in level for unit in _measurements(boxes[i][1])]
                if scales:
                    link["condition_units"] = scales
                continue
            units = [dict(source=i, text=unit) for i in level for unit in _measurements(boxes[i][1])]
            if units:
                break
        if not units and not link.get("check_notation"):
            units = _nearby_unit(band, target, boxes)
        if not units and not conditions and not link.get("check_notation") and label:
            i = label[-1]
            text = " ".join(boxes[j][1] for j in label)
            if re.search(r",\s*[\u0410A\u0412V]\s*$", text) and not re.search(r"\d", text):
                units = [dict(source=i, text=s) for s in _measurements(boxes[i][1])]
        inline = _measurements(boxes[idx][1])
        if inline:
            units = [dict(source=idx, text=s) for s in inline]
        if conditions:
            link["conditions"] = conditions
        if any("/" in s["text"] and "\u00b7" in s["text"] for s in units):
            link["check_notation"] = True
        if len({u["text"] for u in units}) > 1:
            link["unit_conflict"] = True
            link["unit_candidates"] = units
            units = []
        link["units"] = units
        link["check_power"] |= any(re.search(r"[23\u00b2\u00b3]", u["text"]) for u in units)
