# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Optional GPU checks for the exact raster already inspected by the CPU."""

from contextlib import closing
import hashlib
from pathlib import Path
import time

from assistant_x.core import env, lock, proc


def _boxes(data, pixels, region):
    """Validate before mapping any detector coordinates onto the displayed sheet."""
    from assistant_x.intake.tools import cuda_route
    from assistant_x.intake.tools.region_ocr import _rect

    if data.get("error") or data.get("rotation", 0) != 0 or data["sha256"] != hashlib.sha256(pixels.tobytes()).hexdigest():
        raise ValueError("Unaligned GPU reading")
    cuda_route.reading(data, pixels.shape)
    h, w = pixels.shape
    boxes = []
    for item in data["lines"]:
        x, y, u, v = item["box"]
        boxes.append((_rect(region, [x / w, y / h, u / w, v / h]), item["text"].strip()))
    return boxes


def project(data, pixels, region, rows):
    return enclosed(_boxes(data, pixels, region), rows)


def enclosed(boxes, rows, *, outside_rule=None):
    """Only attribute a single fully enclosed line to a cell. Ignore a neighboring line's center."""
    matches = {}
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            if cell["state"] == "open_border":
                continue
            left, top, right, bottom = cell["region"]
            hits = [(b, t) for b, t in boxes if b[0] < right and b[2] > left and b[1] < bottom and b[3] > top]
            if outside_rule and len(hits) == 2:
                hits = [(b, t) for b, t in hits if t != "|" or not outside_rule(b, cell["region"])]
            if len(hits) != 1:
                continue
            box, text = hits[0]
            x, y, u, v = box
            if text and len(text) <= 48 and left <= x < u <= right and top <= y < v <= bottom:
                matches[i, j] = dict(text=text, region=box)
    return matches


class Session:
    """One lazy worker per locked job. A timed-out pipe must never serve the next region."""

    def __init__(self):
        folder = env.get("OCR_MODELS")
        self.enabled = env.get("OCR_ENGINE", "cpu").lower() == "compare"
        self.folder = Path(folder) if folder and Path(folder).is_absolute() else None
        self.worker = None
        self.failed = False

    def close(self):
        worker, self.worker = self.worker, None
        if worker is not None:
            try:
                worker.close()
            except (OSError, proc.TimeoutExpired):
                pass

    def inspect(self, pixels, region, primary):
        return enclosed(self.boxes(pixels, region, primary), primary["grid"])

    def boxes(self, pixels, region, primary):
        if not self.enabled:
            return []
        from assistant_x.intake.tools import cuda_route

        meta = primary["gpu_check"] = dict(status="not_configured")
        if not self.folder:
            return []
        if self.failed:
            meta["status"] = "disabled_after_failure"
            return []
        started = time.monotonic()
        meta["reused"] = self.worker is not None
        try:
            if self.worker is None:
                self.worker = cuda_route.Worker(self.folder)
            data = self.worker.send(pixels, timeout=30)
            readings = _boxes(data, pixels, region)
            meta.update(status="checked", model=data["model"], image_sha256=data["sha256"], device=data["device"])
            return readings
        except (lock.Busy, BlockingIOError):
            meta["status"] = "busy"
        except (TimeoutError, proc.TimeoutExpired):
            meta["status"] = "timeout"
        except (OSError, ValueError, RuntimeError, MemoryError, TypeError, KeyError, AttributeError):
            meta["status"] = "unavailable_or_invalid"
        finally:
            meta["seconds"] = round(time.monotonic() - started, 3)
        self.failed = True
        self.close()
        return []


def inspect(pixels, region, primary, session=None):
    """Use only inside a machine lock. Single reads release their own GPU lease immediately."""
    if session is not None:
        return session.inspect(pixels, region, primary)
    with closing(Session()) as single:
        return single.inspect(pixels, region, primary)
