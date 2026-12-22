# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Find possible printed title frames by their rules, independently of either OCR engine."""

from assistant_x.intake.tools.cuda_ocr import rotate_box


def _runs(line):
    import numpy as np

    edges = np.flatnonzero(np.diff(line, prepend=False, append=False))
    return edges.reshape(-1, 2)


def _frames(mask):
    """Anchor a ruled block to a long horizontal stroke near the edge of the sheet."""
    import numpy as np

    h, w = mask.shape
    joined = mask.copy()
    joined[:, 1:-1] |= mask[:, :-2] & mask[:, 2:]
    anchors = []
    for y in np.flatnonzero(joined.sum(axis=1) >= w * 0.115):
        if 0.43 * h < y < 0.57 * h:
            continue
        for x, u in _runs(joined[y]):
            if 0.115 * w <= u - x <= 0.68 * w and u - x >= 65:
                anchors.append((int(x), int(y), int(u)))
                if len(anchors) > 500:
                    return
    for x, y, u in anchors:
        width = u - x
        depth = round(0.42 * width)
        for step in (-1, 1):
            top, end = sorted((y, y + step * depth))
            top, end = max(0, top), min(h - 1, end)
            if end - top < 0.14 * width:
                continue
            strip = mask[top : end + 1, x:u]
            rules = _runs(strip.mean(axis=1) > 0.62)
            if not 3 <= len(rules) <= 15:
                continue
            start, stop = int(rules[0, 0]), int(rules[-1, 1])
            height = stop - start
            if not 0.15 <= height / width <= 0.44 or height > h * 0.35:
                continue
            if not ((step == 1 and start <= 2) or (step == -1 and len(strip) - stop <= 2)):
                continue
            block = strip[start:stop]
            vertical = _runs(block.mean(axis=0) > 0.68)
            if not 6 <= len(vertical) <= 13:
                continue
            positions = vertical.mean(axis=1) / width
            if positions[0] > 0.08 or positions[-1] < 0.92:
                continue
            # A revision panel has narrow fields beside a wider identification field.
            gaps = np.diff(positions)
            if gaps.max() < 0.18 or gaps.max() < 1.65 * np.median(gaps):
                continue
            t, b = top + start, top + stop
            margin = min(t, h - b) / h
            if margin > 0.235:
                continue
            left = int((positions < 0.41).sum())
            right = int((positions > 0.59).sum())
            if max(left, right) < 5 or min(x, w - u) > 0.25 * w or gaps.max() < 0.27 or width > 0.62 * w:
                continue
            score = min(8, len(vertical)) + min(6, len(rules)) + 0.4 * abs(left - right) - margin * 12
            yield float(score), [x / w, t / h, u / w, b / h], left < right


def find(pixels):
    """Return a displayed frame and a reading turn. Do not claim a title on weak or tied evidence."""
    import numpy as np

    h, w = pixels.shape
    n = max(1, round(max(h, w) / 1300))
    ink = pixels < 170
    # A page-spanning matrix can mimic a rotated revision panel in a small window.
    if all(len(_runs(ink.mean(axis=k) > 0.64)) >= 12 for k in (0, 1)):
        return None
    small = np.logical_or.reduceat(np.logical_or.reduceat(ink, np.arange(0, h, n), axis=0), np.arange(0, w, n), axis=1)
    candidates = []
    for turn in (0, 90):
        for score, box, reverse in _frames(np.rot90(small, turn // 90)):
            if not turn and reverse:
                continue
            x, y, u, v = rotate_box(box, 1, 1, turn)
            angle = (turn + 180 * reverse) if turn else 0
            candidates.append((score, [x, y, u, v], angle))
    if not candidates:
        return None
    score, box, turn = max(candidates)
    if score < 9:
        return None
    x, y, u, v = box
    for value, (a, b, c, d), _ in candidates:
        if value > score - 1 and (a >= u or b >= v or c <= x or d <= y):
            return None
    padx, pady = (0.52, 0.09) if turn else (0.09, 0.52)
    dx, dy = (u - x) * padx, (v - y) * pady
    area = [max(0, x - dx), max(0, y - dy), min(1, u + dx), min(1, v + dy)]
    return dict(region=[round(t, 6) for t in area], frame=[round(t, 6) for t in box], turn=turn)
