# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Optional GPU checks for the exact raster already inspected by the CPU."""

from contextlib import closing
import hashlib
from pathlib import Path
import time

from assistant_x.core import env, lock, proc


def _boxes(data, pixels, region, *, sheet=False):
    """Validate before mapping any detector coordinates onto the displayed sheet."""
    from assistant_x.intake.tools import cuda_route
    from assistant_x.intake.tools.region_ocr import _rect

    rotation = data.get("rotation", 0)
    if type(rotation) is not int or rotation not in ((0, 90, 180, 270) if sheet else (0,)):
        raise ValueError("Unexpected rotation")
    if data.get("error") or data["sha256"] != hashlib.sha256(pixels.tobytes()).hexdigest():
        raise ValueError("Unaligned GPU reading")
    # The worker has already mapped quarter turns back into the submitted image.
    cuda_route.reading(data, pixels.shape, allow_empty=sheet)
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


def _reason(primary, alternate, sheet):
    """Select a crop from CPU observations before the optional cell retry."""
    from assistant_x.intake.tools import unit_ocr

    if any(data.get("scripts") or data.get("uncertain_units") for data in (primary, alternate)):
        return "unit_or_power"
    if primary.get("sheet_check", {}).get("status", "checked") != "checked":
        return "sheet_unavailable"
    for i, row in enumerate(primary["grid"]):
        for j, cell in enumerate(row):
            other = alternate["grid"][i][j]
            if "open_border" in (cell["state"], other["state"]):
                continue
            if cell["state"] != other["state"] or cell["text"] != other["text"]:
                return "scale_disagreement"
            if cell["state"] == "uncertain":
                return "uncertain_cell"
            full = sheet.get((i, j), {}).get("cpu")
            if full and full["text"] != cell["text"]:
                return "sheet_disagreement"
            text = cell["text"]
            if unit_ocr.pressure_prefixes(text) or any(c in text for c in "+-<>\u2212\u00b1\u2264\u2265"):
                return "sensitive_symbol"
    return None


class Session:
    """One lazy worker per locked job. A timed-out pipe must never serve the next region."""

    def __init__(self):
        folder = env.get("OCR_MODELS")
        self.enabled = env.get("OCR_ENGINE", "cpu").lower() == "compare"
        self.selective = self.enabled and env.get("OCR_COMPARE_SCOPE", "full").lower() == "selective"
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

    def inspect(self, pixels, region, primary, alternate=None, sheet=None):
        reason = None
        if self.selective and alternate is not None:
            reason = _reason(primary, alternate, sheet or {})
            if not reason:
                primary["gpu_check"] = dict(status="skipped_by_scope", reason="no_trigger")
                return {}
        matches = enclosed(self.boxes(pixels, region, primary), primary["grid"])
        if reason:
            primary["gpu_check"]["reason"] = reason
        return matches

    def boxes(self, pixels, region, primary, *, sheet=False):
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
            # A completed, digest-bound refusal concerns this image only. A broken pipe still ends the session.
            if data == {"error": "inference_failed", "sha256": hashlib.sha256(pixels).hexdigest()}:
                meta.update(status="inference_failed", image_sha256=data["sha256"])
                return []
            readings = _boxes(data, pixels, region, sheet=sheet)
            status = "checked" if any(text for _, text in readings) else "unread"
            meta.update(status=status, model=data["model"], image_sha256=data["sha256"], device=data["device"])
            if sheet:
                meta["rotation"] = data.get("rotation", 0)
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


def inspect(pixels, region, primary, session=None, *, alternate=None, sheet=None):
    """Use only inside a machine lock. Single reads release their own GPU lease immediately."""
    if session is not None:
        return session.inspect(pixels, region, primary, alternate, sheet)
    with closing(Session()) as single:
        return single.inspect(pixels, region, primary, alternate, sheet)
