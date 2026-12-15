# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Compare a scan region with its own displayed sheet. Keep at most one page of boxes per locked job."""

from contextlib import nullcontext
from dataclasses import dataclass
import hashlib
import re
import time

from assistant_x.core import proc
from assistant_x.intake.tools import cell_gpu, region_ocr

MAX_WORDS = 4096
MAX_PIXELS = 6_000_000


@dataclass(frozen=True)
class Scan:
    pair: tuple
    region: tuple
    page: int
    pdf_sha256: str
    frame: tuple
    dpi: int = 0
    pixels: object = None
    status: str = "unavailable"


def capture(page, region, pair, digest):
    """Render while the same original snapshot and PDF lock still cover both crops."""
    import numpy as np
    import pymupdf as fitz

    args = (pair, tuple(region), page.number + 1, digest, tuple(page.rect))
    if not re.fullmatch("[a-f0-9]{64}", digest or ""):
        return Scan(*args, status="unbound")
    side = max(page.rect.width, page.rect.height)
    dpi = min(320, round(72 * 2400 / side))
    if dpi < 12:
        return Scan(*args, status="limit")
    matrix = fitz.Matrix(dpi / 72, dpi / 72)
    size = (page.rect * matrix).irect
    if min(size.width, size.height) < 16 or size.width * size.height > MAX_PIXELS:
        return Scan(*args, status="limit")
    try:
        pix = page.get_pixmap(matrix=matrix, colorspace=fitz.csGRAY, alpha=False)
        pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    except (ValueError, RuntimeError, OSError, MemoryError):
        return Scan(*args)
    return Scan(*args, dpi, pixels, "ready")


def _cpu(scan, image_lock, meta):
    import pymupdf as fitz

    pixels = scan.pixels
    h, w = pixels.shape
    started = time.monotonic()
    info = meta["cpu"] = dict(psm=3, dpi=max(70, scan.dpi))
    try:
        with image_lock if image_lock is not None else nullcontext():
            png = fitz.Pixmap(fitz.csGRAY, w, h, pixels.tobytes(), False).tobytes("png")
        words, language = region_ocr.tesseract(png, info["dpi"], 3)
        if len(words) > MAX_WORDS or sum(len(t) for *_, t in words) > 80000:
            info.update(status="limit")
            return []
        info.update(status="checked" if words else "unread", language=language)
        return [([x, y, u, v], text) for x, y, u, v, text in words]
    except proc.TimeoutExpired:
        info.update(status="timeout")
    except (OSError, RuntimeError, ValueError, MemoryError):
        info.update(status="unavailable")
    finally:
        info["seconds"] = round(time.monotonic() - started, 3)
    return []


class Cache:
    """Cache successful OCR only inside the batch. Always remap boxes to the current grid."""

    def __init__(self, session):
        self.session = session
        self.key = None

    def read(self, scan, code, primary, image_lock):
        meta = primary["sheet_check"] = dict(status=scan.status)
        if scan.status != "ready":
            return {}
        started = time.monotonic()
        pixels = scan.pixels
        digest = hashlib.sha256(pixels).hexdigest()
        rotation = scan.pair[2]
        key = (code, scan.pdf_sha256, scan.page, rotation, scan.frame, scan.dpi, pixels.shape, digest)
        hit = key == self.key
        meta.update(
            pdf_sha256=scan.pdf_sha256,
            pdf_page=scan.page,
            rotation=rotation,
            frame_points=list(scan.frame),
            dpi=scan.dpi,
            image_sha256=digest,
            size=list(reversed(pixels.shape)),
            crop_sha256=[hashlib.sha256(p[0]).hexdigest() for p in scan.pair[:2]],
            cached=hit,
        )
        if not hit:
            self.key = None
            info = {}
            cpu = _cpu(scan, image_lock, info)
            gpu = self.session.boxes(pixels, [0, 0, 1, 1], info)
            if cpu and (not self.session.enabled or gpu):
                self.key, self.info, self.cpu, self.gpu = key, info, cpu, gpu
        else:
            info, cpu, gpu = self.info, self.cpu, self.gpu
        for name, details in info.items():
            meta[name] = {**details, "seconds": 0.0} if hit else details.copy()
        meta["status"] = "checked" if cpu or gpu else "unavailable"
        matches = {}
        for engine, boxes in (("cpu", cpu), ("gpu", gpu)):
            if boxes:
                for pos, value in cell_gpu.enclosed(boxes, primary["grid"]).items():
                    matches.setdefault(pos, {})[engine] = value
        meta["seconds"] = round(time.monotonic() - started, 3)
        return matches
