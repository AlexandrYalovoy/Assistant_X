# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Independent review grid for nested headers, wrapped labels and spanning cells."""

from assistant_x.intake.tools import region_ocr, sheet_grid


def _rules(mask):
    """Locate long continuous strokes even when they end at a merged cell."""
    import numpy as np

    # Allow a pixel of drift perpendicular to a stroke, including on scanned sheets.
    thick = mask.copy()
    thick[1:] |= mask[:-1]
    thick[:-1] |= mask[1:]
    stride = max(8, mask.shape[1] // 40)
    count = mask.shape[1] // stride
    if count < 6:
        return []
    blocks = thick[:, : count * stride].reshape(len(mask), count, stride).mean(axis=2) >= 0.93
    runs = blocks[:, :-4].copy()
    for i in range(1, 5):
        runs &= blocks[:, i : i + runs.shape[1]]
    return sheet_grid._bands(np.any(runs, axis=1))


def _edges(mask, lines, perpendicular):
    """Classify a boundary locally. An interrupted stroke cannot establish a join."""
    import numpy as np

    for line, (start, end) in enumerate(lines):
        for col, ((_, left), (right, _)) in enumerate(zip(perpendicular, perpendicular[1:])):
            if right - left < 8 or end - start > 64:
                continue
            stroke = mask[start:end, left:right]
            density = stroke.any(axis=0).mean()
            if density >= 0.93:
                yield (line, col), True
            elif density < 0.18 or (
                density < 0.46
                and len(stroke[0]) >= 32
                and not (stroke[:, :2].any() and stroke[:, -2:].any())
                and np.diff(np.flatnonzero(~np.r_[False, stroke.any(axis=0), False])).max() - 1 < 0.35 * stroke.shape[1]
            ):
                yield (line, col), False


def _rectangles(mask, rows, cols):
    across = dict(_edges(mask, rows, cols))
    down = dict(_edges(mask.T, cols, rows))
    height, width = len(rows) - 1, len(cols) - 1
    for i in range(height):
        for j in range(width):
            if not (across.get((i, j)) and down.get((j, i))):
                continue
            end, stop = i + 1, j + 1
            while end < height and across.get((end, j)) is False:
                end += 1
            while stop < width and down.get((stop, i)) is False:
                stop += 1
            # Reject L-shaped components, open sides and any disputed interior edge.
            if not all(across.get((k, c)) == (k in (i, end)) for k in range(i, end + 1) for c in range(j, stop)):
                continue
            if not all(down.get((k, r)) == (k in (j, stop)) for k in range(j, stop + 1) for r in range(i, end)):
                continue
            x, y, u, v = cols[j][1], rows[i][1], cols[stop][0], rows[end][0]
            inside = mask[y + 2 : v - 2, x + 2 : u - 2]
            if any(inside.mean(axis=k).max() > 0.93 for k in (0, 1)):
                continue
            yield (i + 1, j + 1, end, stop), (x, y, u, v)


def _interior(boxes, rect):
    # Detector padding may touch a rule. Keep the core of every word on one side.
    x, y, u, v = rect
    indexes = []
    for index, ((a, b, c, d), text) in enumerate(boxes):
        dx, dy = (c - a) * 0.21, (d - b) * 0.21
        if c - dx <= x or a + dx >= u or b + dy >= v or d - dy <= y:
            continue
        if not text.strip() or not (x <= a + dx < c - dx <= u and y <= b + dy < d - dy <= v):
            return []
        indexes.append(index)
        if len(indexes) > 32:
            return []
    return indexes


def locate(scan, result):
    """Keep this coordinate system separate from the strict single-cell map."""
    mask = scan.pixels < 193
    rows, cols = _rules(mask), _rules(mask.T)
    if not (3 <= len(rows) <= 65 and 3 <= len(cols) <= 65 and (len(rows) - 1) * (len(cols) - 1) <= sheet_grid.MAX_CELLS):
        return []
    h, w = mask.shape
    cells = []
    for bounds, (x, y, u, v) in _rectangles(mask, rows, cols):
        rect = region_ocr._rect(scan.region, (x / w, y / h, u / w, v / h))
        cell = dict(bounds=list(bounds), region=rect)
        for view in ("sheet", "detail"):
            words = _interior(result[view].get("boxes", ()), rect)
            if words:
                cell[view] = words
        cells.append(cell)
    return cells


def paths(result, view):
    """Index only enclosing cells. A peer that overlaps part of a span is not a parent."""
    cells = [c for c in result.get("spans", ()) if c.get(view)]
    by_word = {word: cell for cell in cells for word in cell[view]}

    def path(index):
        target = by_word.get(index)
        if not target:
            return None
        r, c, end, stop = target["bounds"]
        left, above = [], []
        for cell in cells:
            if cell.get("band") != target.get("band"):
                continue
            i, j, k, l = cell["bounds"]
            if i <= r <= end <= k and l < c:
                left.append(cell)
            elif j <= c <= stop <= l and k < r:
                above.append(cell)
        return target, sorted(left, key=lambda a: a["bounds"][1]), sorted(above, key=lambda a: a["bounds"][0])

    return path
