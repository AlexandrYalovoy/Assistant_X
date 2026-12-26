# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Opt-in GPU page recognition. Keep the standard CPU path independent of the optional model stack."""

import atexit
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import threading
import time

from assistant_x.core import debuglog, env, lock, proc
from assistant_x.intake.tools import cuda_ocr

_worker = None
_mutex = threading.Lock()
_disabled = None


def mode():
    value = env.get("OCR_ENGINE", "cpu").lower()
    return value if value in ("cuda", "compare", "cuda-review") else "cpu"


LEASE_WAIT_S = 900
LEASE_POLL_S = 0.1


def acquire_lease(path, timeout=LEASE_WAIT_S):
    """Wait for the shared CUDA OCR lease instead of silently skipping a page on another intake worker."""
    deadline = time.monotonic() + timeout
    while True:
        lease = lock.exclusive(Path(path))
        if lease is not None:
            return lease
        if time.monotonic() >= deadline:
            raise TimeoutError("GPU OCR lease wait exceeded")
        time.sleep(LEASE_POLL_S)


class Worker:
    def __init__(self, folder):
        self.folder = folder
        self.lease = acquire_lease(Path(lock.lock_path()).with_name("ocr-cuda.lock"))
        try:
            self.child = proc.popen(
                [sys.executable, "-I", str(Path(cuda_ocr.__file__).resolve()), "--worker", str(folder)],
                stdin=proc.PIPE,
                stdout=proc.PIPE,
                stderr=proc.DEVNULL,
                hidden=True,
                env={**os.environ, "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "TRANSFORMERS_OFFLINE": "1"},
            )
        except BaseException:
            self.lease.close()
            raise

    def close(self):
        try:
            if self.child.poll() is None:
                self.child.kill()
            self.child.wait(timeout=5)
            self.child.stdin.close()
            self.child.stdout.close()
        finally:
            self.lease.close()

    def send(self, pixels, timeout=90):
        h, w = pixels.shape
        data = pixels.tobytes()
        if len(data) != h * w or min(h, w) < 16 or len(data) > cuda_ocr.MAX_PIXELS:
            raise ValueError("Invalid grayscale page")
        responses = []

        def exchange():
            try:
                self.child.stdin.write(h.to_bytes(4, "big") + w.to_bytes(4, "big"))
                self.child.stdin.write(data)
                self.child.stdin.flush()
                responses.append(self.child.stdout.readline(1024 * 1024))
            except (ValueError, OSError):
                return

        io = threading.Thread(target=exchange, daemon=True)
        io.start()
        io.join(timeout)
        if io.is_alive():
            raise TimeoutError
        if not responses or not responses[0].endswith(b"\n"):
            raise OSError("Worker stopped")
        response = json.loads(responses[0])
        if not isinstance(response, dict):
            raise ValueError("Invalid response")
        if response.get("error") == "model_unavailable":
            raise OSError("Model unavailable")
        if response.get("sha256") != hashlib.sha256(data).hexdigest():
            raise ValueError("Different page")
        return response


def close():
    global _worker, _disabled
    old, _worker, _disabled = _worker, None, None
    if old:
        try:
            old.close()
        except (OSError, proc.TimeoutExpired):
            pass


atexit.register(close)


def request(pixels, folder):
    global _worker, _disabled
    with _mutex, lock.heavy_task("CUDA OCR", say=lambda _: None):
        for attempt in range(2):
            if _disabled == folder:
                raise OSError("Disabled after repeated worker failure")
            if _worker is not None and _worker.folder != folder:
                close()
            try:
                if _worker is None:
                    _worker = Worker(folder)
                response = _worker.send(pixels)
                if response.get("error") in ("oom", "inference_failed"):
                    if attempt == 0:
                        debuglog.log_error("CUDA OCR response restart", RuntimeError(response["error"]))
                        close()
                        continue
                    _disabled = folder
                return response
            except BlockingIOError:
                raise
            except (OSError, ValueError, RuntimeError, MemoryError) as exc:
                debuglog.log_error(f"CUDA OCR request, attempt {attempt + 1}", exc)
                close()
                if attempt == 0:
                    continue
                _disabled = folder
                raise
        raise OSError("CUDA OCR retry exhausted")


def reading(data, shape, *, allow_empty=False):
    from assistant_x.intake.tools import ocr_page

    height, width = shape
    lines = data["lines"]
    if (
        data["device"] != "cuda:0"
        or data["model"] != cuda_ocr.MODEL_ID
        or not isinstance(lines, list)
        or not (0 if allow_empty else 1) <= len(lines) <= cuda_ocr.MAX_REGIONS
    ):
        raise ValueError
    words, conf = [], []
    blank = False
    for i, line in enumerate(lines):
        x, y, u, v = line["box"]
        p = line["confidence"]
        text = line["text"]
        if (
            not all(type(n) is int for n in (x, y, u, v))
            or not 0 <= x < u <= width
            or not 0 <= y < v <= height
            or type(p) not in (int, float)
            or not 0 <= p <= 1
            or not isinstance(text, str)
            or len(text) > 2000
            or not text.isprintable()
        ):
            raise ValueError
        if not text.strip():
            blank = True
            continue
        words.append((x, y, u - x, v - y, text, (0, 0, i)))
        conf.append(100 * p)
    body = "\n".join(w[4] for w in words)
    if not words and allow_empty:
        return None, 0
    if not words or len(body) > 80000:
        raise ValueError
    result = dict(words=words, size=(width, height), text=body, plain=body, m=ocr_page.measure(body, conf))
    return result, 0 if blank else min(conf)


def reviewable(lines):
    """Require a body of evidence for an explicitly requested, unverified GPU transcript."""
    blocks = [(len(line["text"]), 100 * line["confidence"]) for line in lines if sum(c.isalnum() for c in line["text"]) >= 3]
    if len(blocks) < 8 or sum(score >= 85 for _, score in blocks) < 4:
        return False
    return sum(n * score for n, score in blocks) >= 70 * sum(n for n, _ in blocks)


def select(pixels, cpu):
    """CPU comparison remains authoritative for numbers, ambiguous scans and the comparison mode."""
    from assistant_x.intake.tools import ocr_page
    from assistant_x.core.textmap import value_key

    chosen = mode()
    if chosen == "cpu":
        return cpu(), {}
    trace = dict(requested=chosen, selected="tesseract")
    path = env.get("OCR_MODELS")
    if not path or not Path(path).is_absolute():
        return cpu(), dict(trace, reason="not_configured")
    original = None

    def read_cpu():
        nonlocal original
        if original is None:
            original = cpu()
        return original

    if chosen == "compare" and env.get("OCR_COMPARE_SCOPE", "full").lower() == "selective":
        measures = read_cpu().get("m")
        if measures and not ocr_page.weak(measures):
            return original, dict(trace, reason="skipped_by_scope")
    try:
        data = request(pixels, Path(path))
        if data.get("error") in ("oom", "inference_failed"):
            reason = data["error"]
        else:
            gpu, minimum = reading(data, pixels.shape)
            seconds = data["seconds"]
            if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
                raise ValueError
            rotation = data.get("rotation", 0)
            if type(rotation) is not int or rotation not in (0, 90, 180, 270):
                raise ValueError
            trace.update(
                device="cuda:0", model=cuda_ocr.MODEL_ID, seconds=seconds, regions=len(data["lines"]), rotation=rotation
            )
            if chosen == "cuda-review":
                if reviewable(data["lines"]):
                    return gpu, dict(trace, selected="cuda", review=True)
                reason = "insufficient_evidence"
            elif chosen == "compare":
                reason = "comparison"
            elif rotation:
                reason = "orientation"
            elif minimum < 90 or ocr_page.weak(gpu["m"]):
                reason = "low_confidence"
            elif gpu["m"]["words"] < ocr_page.MIN_WORDS:
                reason = "sparse"
            elif any(c.isdigit() or c in "=±<>^*/\ufffd" for c in gpu["text"]):
                reason = "technical"
            else:
                return gpu, dict(trace, selected="cuda")
            # Never put either reading into diagnostic metadata.
            trace["checked"] = True
    except (lock.Busy, BlockingIOError):
        reason = "busy"
    except TimeoutError as exc:
        debuglog.log_error("CUDA OCR timeout", exc)
        reason = "timeout"
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError, MemoryError) as exc:
        debuglog.log_error("CUDA OCR unavailable or invalid", exc)
        reason = "unavailable_or_invalid"
    original = read_cpu()
    if trace.get("checked"):
        a, b = original["text"], gpu["text"]
        trace.update(verbatim=a == b, conflict=value_key(" ".join(a.split())) != value_key(" ".join(b.split())))
    return original, dict(trace, reason=reason)
