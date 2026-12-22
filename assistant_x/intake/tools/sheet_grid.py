# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Locate OCR evidence between printed rules. A row number is local to this crop."""

import hashlib

from assistant_x.intake.tools import region_ocr, sheet_numbers

MAX_CELLS = 768


def context(region):
    """Include outer rules that the OCR selection may have cut off."""
    x, y, u, v = region
    dx, dy = min(0.09, (u - x) / 3), min(0.04, (v - y) / 3)
    return max(0, x - dx), max(0, y - dy), min(1, u + dx), min(1, v + dy)


def _bands(selected):
    import numpy as np

    indexes = np.flatnonzero(selected)
    if not len(indexes):
        return []
    bands = np.split(indexes, np.where(np.diff(indexes) > 3)[0] + 1)
    return [(int(b[0]), int(b[-1]) + 1) for b in bands]


def _axes(mask):
    """Keep a shaded header as a separator. Repeated digits rarely span two consecutive rows."""
    import numpy as np

    rows = _bands(mask.mean(axis=1) > 0.46)
    if not 3 <= len(rows) <= 65:
        return [], []
    support = np.zeros(mask.shape[1], dtype=int)
    for (_, start), (end, _) in zip(rows, rows[1:]):
        if end - start >= 8:
            support += mask[start:end].mean(axis=0) > 0.93
    cols = _bands(support >= max(2, len(rows) // 4))
    if not 2 <= len(cols) <= 64 or (len(cols) - 1) * (len(rows) - 1) > MAX_CELLS:
        return [], []
    return rows, cols


def _bounds(mask, rows, cols):
    """Check all four sides locally and reject missed internal dividers."""
    h, w = mask.shape
    for i, ((t, y), (v, b)) in enumerate(zip(rows, rows[1:]), 1):
        if v - y < 8:
            continue
        for j, ((l, x), (u, r)) in enumerate(zip(cols, cols[1:]), 1):
            if u - x < 8:
                continue
            sides = (mask[y:v, l:x], mask[y:v, u:r], mask[t:y, x:u].T, mask[v:b, x:u].T)
            if any(side.mean(axis=0).max() < 0.90 for side in sides):
                continue
            inside = mask[y + 2 : v - 2, x + 2 : u - 2]
            if any(inside.mean(axis=k).max() > 0.93 for k in (0, 1)):
                continue
            yield i, j, [x / w, y / h, u / w, v / h]


def _words(boxes, rect):
    """Preserve separate tokens. Never borrow text from a neighbor, including part of a number."""
    x, y, u, v = rect
    hits = []
    for index, (box, word) in enumerate(boxes):
        a, b, c, d = box
        if a >= u or c <= x or b >= v or d <= y:
            continue
        if not word.strip() or not (x <= a < c <= u and y <= b < d <= v):
            return []
        hits.append(index)
        if len(hits) > 64:
            return []
    return hits


def _parts(scan, mask, local, words):
    x, y, u, v = scan.region
    tokens = [
        ([(a - x) / (u - x), (b - y) / (v - y), (c - x) / (u - x), (d - y) / (v - y)], word) for (a, b, c, d), word in words
    ]
    group = sheet_numbers.grouped(dict(state="unread", region=local), tokens, mask)
    return group["text"] if group else None


def locate(scan, result):
    """Reference the immutable OCR boxes, keeping the detail and full sheet independent."""
    pixels = scan.pixels
    mask = pixels < 193
    rows, cols = _axes(mask)
    data = dict(status="no_grid", region=list(scan.region), image_sha256=hashlib.sha256(pixels).hexdigest(), cells=[])
    if not rows:
        return data
    left, top, right, bottom = result["region"]
    data.update(status="review_required", rows=len(rows) - 1, columns=len(cols) - 1)
    for i, j, local in _bounds(mask, rows, cols):
        rect = region_ocr._rect(scan.region, local)
        x, y, u, v = rect
        if x >= right or u <= left or y >= bottom or v <= top:
            continue
        cell = dict(row=i, column=j, region=rect)
        variants = set()
        for view in ("sheet", "detail"):
            boxes = result[view].get("boxes", ())
            indexes = _words(boxes, rect)
            if not indexes:
                continue
            cell[view] = indexes
            words = [boxes[k] for k in indexes]
            if len(words) in (2, 3) and (group := _parts(scan, mask, local, words)):
                cell.setdefault("grouped", {})[view] = group
            variants.add(tuple(t for _, t in words))
        if variants:
            cell["scale_conflict"] = len(variants) > 1
            cell["sign_review"] = [
                k
                for k, s in enumerate(result["detail"].get("sign_review", ()))
                if any(result["detail"]["boxes"][i][0] == s["region"] for i in cell.get("detail", ()))
            ]
            data["cells"].append(cell)
    return data
