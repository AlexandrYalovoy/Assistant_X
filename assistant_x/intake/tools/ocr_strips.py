# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Recheck selected GPU lines in one bounded Tesseract image per page."""

import base64
import hashlib
import re
import time

from assistant_x.core import proc
from assistant_x.intake.tools import cuda_route, ocr_evidence as evidence, region_ocr


def png(pixels):
    import pymupdf as fitz

    h, w = pixels.shape
    return fitz.Pixmap(fitz.csGRAY, w, h, pixels.tobytes(), False).tobytes("png")


def enhance(strip):
    """Stretch the local grayscale range. Suppress long grid rules only along the outer edges."""
    import numpy as np

    lo, hi = np.percentile(strip, (3, 70))
    if hi - lo >= 16:
        strip = np.clip((strip.astype(np.float32) - lo) * (255 / (hi - lo)), 0, 255).astype(np.uint8)
    for matrix in (strip, strip.T):
        edge = max(1, min(6, len(matrix) // 6))
        for side in (matrix[:edge], matrix[-edge:]):
            side[(side < 155).mean(axis=1) > 0.79] = 255
    return strip


def raised_suffix(strip):
    """Flag a short raised run beside tall digits. Never infer the actual tolerance or exponent."""
    import numpy as np

    mask = strip < 155
    mask[mask.mean(axis=1) > 0.8] = False
    positions = np.flatnonzero(mask.any(axis=0))
    groups = np.split(positions, np.where(np.diff(positions) > 1)[0] + 1)
    edges = []
    for group in groups:
        if len(group) < 2:
            continue
        ink = np.flatnonzero(mask[:, group].any(axis=1))
        if ink[-1] - ink[0] >= 3:
            edges.append((int(ink[0]), int(ink[-1])))
    if len(edges) < 3:
        return False
    height = max(b - a for a, b in edges)
    tall = [b for a, b in edges[:-1] if b - a >= 0.8 * height]
    top, bottom = edges[-1]
    return bool(len(tall) >= 2 and bottom - top < 0.72 * height and bottom < np.median(tall) - 0.25 * height)


def decimal_check(crop, text, models):
    """Reread one malformed decimal. No correction by string replacement or numeric inference."""
    import numpy as np

    match = re.fullmatch(r"([+\-\u2212]?\d{1,16})(?:[.,]{2})(\d{1,12})", text.strip())
    if not match:
        return None
    h, w = crop.shape
    scale = min(84 / h, 1600 / w, 5)
    sh, sw = max(1, round(h * scale)), max(1, round(w * scale))
    enhanced = enhance(crop.copy())
    pixels = np.pad(enhanced[np.arange(sh) * h // sh, :][:, np.arange(sw) * w // sw], 24, constant_values=255)
    try:
        raw = cuda_route.request(pixels, models)
        if raw.get("error") or raw["sha256"] != hashlib.sha256(pixels.tobytes()).hexdigest():
            raise ValueError
        cuda_route.reading(raw, pixels.shape, allow_empty=True)
        lines = [line for line in raw["lines"] if line["text"].strip() and line["confidence"] >= 0.5]
        result = dict(status="unresolved", reading=raw)
        if len(lines) == 1 and lines[0]["confidence"] >= 0.85 and raw.get("rotation", 0) == 0:
            value = lines[0]["text"].strip()
            parsed = re.fullmatch(r"([+\-\u2212]?\d+)[.,](\d+)", value)
            if parsed and parsed.groups() == match.groups():
                result.update(status="candidate", text=value)
        return result
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, MemoryError):
        return dict(status="unavailable")


def prepare(pixels, indexed, gpu, models=None):
    """Build on the rendering thread. Only pass encoded PNG bytes to the CPU worker."""
    import numpy as np

    rotation = gpu.get("rotation", 0)
    if rotation not in (0, 90, 180, 270):
        raise ValueError("Invalid page angle")
    h, w = pixels.shape
    lines = gpu["lines"]
    text = "\n".join(line["text"] for line in lines if line["text"].strip())
    delta = evidence.difference(indexed, text)
    checks = evidence.prioritize(lines, delta)
    result = dict(indexed=indexed, gpu=gpu, delta=delta, checks=checks, status="no_checks")
    if not checks:
        return result, None
    # Give each line the same height budget, with generous vertical separation.
    strips = []
    for item in checks:
        line = lines[item["line"]]
        x, y, u, v = line["box"]
        if not (0 <= x < u <= w and 0 <= y < v <= h):
            raise ValueError("Invalid line coordinates")
        box = [max(0, x - 2), max(0, y - 2), min(w, u + 2), min(h, v + 2)]
        x, y, u, v = box
        crop = np.rot90(pixels[y:v, x:u], -(rotation // 90))
        if models is not None and item["reason"] == "punctuation":
            extra = decimal_check(crop, line["text"], models)
            if extra:
                item["decimal_check"] = extra
        ch, cw = crop.shape
        scale = min(48 / ch, 2000 / cw, 3)
        sh, sw = max(1, round(scale * ch)), max(1, round(scale * cw))
        strip = crop[np.arange(sh) * ch // sh, :][:, np.arange(sw) * cw // sw]
        strips.append(enhance(strip))
        item["raised"] = any(c.isdigit() for c in line["text"]) and raised_suffix(strips[-1])
        item.update(box=box, normalized=evidence.normalized(line["text"]), image=base64.b64encode(png(crop)).decode("ascii"))
    sheet = np.full((80 * len(strips), max(s.shape[1] for s in strips) + 40), 255, dtype=np.uint8)
    for i, strip in enumerate(strips):
        height, width = strip.shape
        top = 80 * i + (80 - height) // 2
        sheet[top : top + height, 20 : 20 + width] = strip
    data = png(sheet)
    result.update(status="pending", sheet_sha256=hashlib.sha256(data).hexdigest())
    return result, data


def confirm(result, data):
    if data is None:
        return result
    start = time.monotonic()
    checks = result["checks"]
    try:
        words, language = region_ocr.tesseract(data, 300, 6)
        if len(words) > region_ocr.MAX_WORDS or sum(len(w[4]) for w in words) > 6000:
            raise ValueError("Excessive CPU response")
        rows = [[] for _ in checks]
        crossed = set()
        for x, y, u, v, text in words:
            i = int((y + v) * len(rows) / 2)
            if not (0 <= y < v <= 1 and 0 <= x < u <= 1 and 0 <= i < len(rows)):
                raise ValueError("Out of bounds")
            if y * len(rows) < i or v * len(rows) > i + 1:
                crossed.update(range(int(y * len(rows)), min(len(rows), int(v * len(rows)) + 1)))
            else:
                rows[i].append((x, text))
        for i, (item, row) in enumerate(zip(checks, rows, strict=True)):
            gpu = result["gpu"]["lines"][item["line"]]["text"]
            cpu = " ".join(word for x, word in sorted(row)) if i not in crossed else ""
            state = evidence.compare(gpu, cpu)
            item.update(cpu=cpu, cpu_normalized=evidence.normalized(cpu), state="ambiguous" if i in crossed else state)
        result.update(status="checked", language=language)
    except proc.TimeoutExpired:
        result.update(status="cpu_timeout")
    except (RuntimeError, OSError, ValueError):
        result.update(status="cpu_unavailable")
    result["cpu_seconds"] = round(time.monotonic() - start, 4)
    return result
