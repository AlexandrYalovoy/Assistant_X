# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""No model, network or GPU required for routing tests."""

import numpy as np
import pytest

from assistant_x.intake.tools import cuda_route as route, cuda_ocr, ocr_page


@pytest.fixture
def page(monkeypatch, tmp_path):
    monkeypatch.setenv("AX_OCR_MODELS", str(tmp_path))
    monkeypatch.setenv("AX_OCR_ENGINE", "cuda")
    monkeypatch.setattr(ocr_page, "measure", lambda t, c: dict(tokens=10, words=10, bad=0, conf=99))
    pixels = np.full((80, 300), 255, dtype=np.uint8)
    response = dict(
        device="cuda:0",
        model=cuda_ocr.MODEL_ID,
        seconds=0.2,
        detection_s=0.1,
        lines=[dict(text="A long enough line of ordinary printed prose for testing", box=[1, 1, 299, 70], confidence=0.99)],
    )
    monkeypatch.setattr(route, "request", lambda *a: response)
    return pixels, response


def test_blanks_retain_a_comparison_and_rotation_requires_cpu(page):
    pixels, response = page
    response["lines"].append(dict(text="", confidence=0, box=[1, 1, 2, 2]))
    _, trace = route.select(pixels, lambda: {"text": "CPU"})
    assert trace["reason"] == "low_confidence" and trace["conflict"]
    response["rotation"] = 180
    _, trace = route.select(pixels, lambda: {"text": "CPU"})
    assert trace["reason"] == "orientation" and trace["rotation"] == 180 and trace["selected"] == "tesseract"
    response["rotation"] = -90
    _, trace = route.select(pixels, lambda: {"text": "CPU"})
    assert "rotation" not in trace and "checked" not in trace


def test_review_mode_needs_multiple_readable_regions_and_marks_technical_results(page, monkeypatch):
    pixels, response = page
    monkeypatch.setenv("AX_OCR_ENGINE", "cuda-review")
    response.update(rotation=90)
    response["lines"][0]["text"] = "250 mg/dm3"
    _, trace = route.select(pixels, lambda: {"text": "CPU"})
    assert trace["selected"] == "tesseract" and "review" not in trace
    response["lines"] *= 8
    gpu, trace = route.select(pixels, lambda: pytest.fail("unexpected CPU"))
    assert trace["review"] and trace["rotation"] == 90 and "250" in gpu["text"]
    response["lines"][0]["confidence"] = 0.55
    _, trace = route.select(pixels, lambda: {"text": "CPU"})
    assert trace["selected"] == "tesseract" and "review" not in trace


def test_default_cpu_never_starts_a_worker(page, monkeypatch):
    monkeypatch.delenv("AX_OCR_ENGINE")
    monkeypatch.setattr(route, "request", lambda *_: pytest.fail("unexpected GPU"))
    assert route.select(page[0], lambda: {"text": "CPU"}) == ({"text": "CPU"}, {})


def test_gpu_first_can_avoid_tesseract_recognition(page):
    result, trace = route.select(page[0], lambda: pytest.fail("unexpected CPU"))
    assert trace["selected"] == "cuda" and result["words"][0][4] == page[1]["lines"][0]["text"]
    assert trace["device"] == "cuda:0" and "text" not in trace


@pytest.mark.parametrize("case", ["wrong_gpu", "wrong_model", "nan", "bounds", "empty", "timeout", "failed", "missing"])
def test_bad_gpu_never_drops_a_page(case, page, monkeypatch):
    pixels, response = page
    if case == "wrong_gpu":
        response["device"] = "cpu"
    if case == "wrong_model":
        response["model"] = "other"
    if case == "nan":
        response["lines"][0]["confidence"] = float("nan")
    if case == "bounds":
        response["lines"][0]["box"][2] = 301
    if case == "empty":
        response["lines"] = []
    if case == "timeout":

        def fail(*a):
            raise TimeoutError

        monkeypatch.setattr(route, "request", fail)
    if case == "failed":
        response.update(error="oom")
    if case == "missing":
        monkeypatch.delenv("AX_OCR_MODELS")
    value, trace = route.select(pixels, lambda: dict(text="original"))
    assert value["text"] == "original" and trace["selected"] == "tesseract"
    assert trace["reason"] and "original" not in str(trace)


@pytest.mark.parametrize("mode", ["cuda", "compare"])
def test_conflicting_readings_keep_cpu_and_require_review(page, monkeypatch, mode):
    monkeypatch.setenv("AX_OCR_ENGINE", mode)
    pixels, response = page
    response["lines"][0]["text"] = "Pressure +125 MPa"
    value, trace = route.select(pixels, lambda: dict(text="Pressure +12,5 MPa"))
    assert trace["selected"] == "tesseract" and trace["conflict"]
    assert value["text"] == "Pressure +12,5 MPa"
    assert "+12" not in str(trace)


def test_plain_unit_spelling_is_not_a_conflict(page, monkeypatch):
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    pixels, response = page
    response["lines"][0]["text"] = "Salt 5,25 mg/dm3"
    value, trace = route.select(pixels, lambda: dict(text="Salt 5,25 mg/dm\u00b3"))
    assert trace["selected"] == "tesseract" and not trace["conflict"] and not trace["verbatim"]
    assert value["text"].endswith("\u00b3")


def test_weak_reading_does_not_override_cpu(page):
    page[1]["lines"][0]["confidence"] = 0.4
    _, trace = route.select(page[0], lambda: dict(text="source"))
    assert trace["selected"] == "tesseract" and trace["reason"] == "low_confidence"


def test_busy_machine_is_not_bypassed(tmp_path, monkeypatch):
    from assistant_x.core import lock

    monkeypatch.setenv("AX_HEAVY_LOCK_FILE", str(tmp_path / "lock"))
    with lock.heavy_task("owner", inherit=False):
        with pytest.raises(lock.Busy):
            route.request(np.ones((20, 20), dtype=np.uint8), tmp_path)


def test_worker_round_trip_and_wrong_page_rejection():
    import io
    import json
    import hashlib
    from types import SimpleNamespace

    pixels = np.ones((16, 32), dtype=np.uint8)
    digest = hashlib.sha256(pixels.tobytes()).hexdigest()
    worker = route.Worker.__new__(route.Worker)
    worker.child = SimpleNamespace(
        stdin=io.BytesIO(), stdout=io.BytesIO((json.dumps(dict(sha256=digest)) + "\n{}\n").encode())
    )
    assert worker.send(pixels)["sha256"] == digest
    assert worker.child.stdin.getvalue()[8:] == pixels.tobytes()
    with pytest.raises(ValueError, match="Different page"):
        worker.send(pixels)


def test_ocr_lease_waits_for_another_intake_worker(tmp_path, monkeypatch):
    lease = object()
    attempts = iter((None, None, lease))
    monkeypatch.setattr(route.lock, "exclusive", lambda path: next(attempts))
    monkeypatch.setattr(route.time, "sleep", lambda seconds: None)
    assert route.acquire_lease(tmp_path / "ocr-cuda.lock") is lease


def test_ocr_lease_wait_has_a_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(route.lock, "exclusive", lambda path: None)
    with pytest.raises(TimeoutError, match="lease wait exceeded"):
        route.acquire_lease(tmp_path / "ocr-cuda.lock", timeout=0)


def test_gpu_worker_failure_is_logged(page, monkeypatch):
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")

    def fail(*args):
        raise OSError("worker stopped")

    monkeypatch.setattr(route, "request", fail)
    calls = []
    monkeypatch.setattr(route.debuglog, "log_error", lambda where, exc: calls.append((where, type(exc).__name__)))
    value, trace = route.select(page[0], lambda: dict(text="source"))
    assert value["text"] == "source" and trace["reason"] == "unavailable_or_invalid"
    assert calls == [("CUDA OCR unavailable or invalid", "OSError")]


def test_failed_worker_is_restarted_once(tmp_path, monkeypatch):
    import hashlib

    monkeypatch.setenv("AX_HEAVY_LOCK_FILE", str(tmp_path / "heavy.lock"))
    pixels = np.ones((16, 32), dtype=np.uint8)
    response = {"sha256": hashlib.sha256(pixels.tobytes()).hexdigest()}
    workers = []

    class FakeWorker:
        def __init__(self, folder):
            self.folder = folder
            workers.append(self)

        def send(self, pixels):
            if len(workers) == 1:
                raise OSError("worker stopped")
            return response

        def close(self):
            pass

    monkeypatch.setattr(route, "Worker", FakeWorker)
    monkeypatch.setattr(route.debuglog, "log_error", lambda *args: None)
    monkeypatch.setattr(route, "_worker", None)
    monkeypatch.setattr(route, "_disabled", None)
    assert route.request(pixels, tmp_path) == response
    assert len(workers) == 2 and route._disabled is None
    route.close()


def test_inference_error_restarts_the_worker_once(tmp_path, monkeypatch):
    import hashlib

    monkeypatch.setenv("AX_HEAVY_LOCK_FILE", str(tmp_path / "heavy.lock"))
    pixels = np.ones((16, 32), dtype=np.uint8)
    response = {"sha256": hashlib.sha256(pixels.tobytes()).hexdigest()}
    workers = []

    class FakeWorker:
        def __init__(self, folder):
            self.folder = folder
            workers.append(self)

        def send(self, pixels):
            return {"error": "inference_failed"} if len(workers) == 1 else response

        def close(self):
            pass

    monkeypatch.setattr(route, "Worker", FakeWorker)
    monkeypatch.setattr(route.debuglog, "log_error", lambda *args: None)
    monkeypatch.setattr(route, "_worker", None)
    monkeypatch.setattr(route, "_disabled", None)
    assert route.request(pixels, tmp_path) == response
    assert len(workers) == 2 and route._disabled is None
    route.close()


def test_selective_scope_skips_a_strong_cpu_page(page, monkeypatch):
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    monkeypatch.setenv("AX_OCR_COMPARE_SCOPE", "selective")
    monkeypatch.setattr(route, "request", lambda *args: pytest.fail("unexpected GPU"))
    value, trace = route.select(
        page[0],
        lambda: dict(text="source", m=dict(tokens=100, words=100, bad=0, conf=99)),
    )
    assert value["text"] == "source" and trace["reason"] == "skipped_by_scope"


def test_selective_scope_compares_a_weak_cpu_page(page, monkeypatch):
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    monkeypatch.setenv("AX_OCR_COMPARE_SCOPE", "selective")
    value, trace = route.select(
        page[0],
        lambda: dict(text="source", m=dict(tokens=100, words=100, bad=0, conf=0)),
    )
    assert value["text"] == "source" and trace["reason"] == "comparison" and trace["checked"]
