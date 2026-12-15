# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib

import numpy as np
import pytest

from assistant_x.intake.tools import cell_gpu, cuda_ocr, cuda_route, region_ocr
from assistant_x.server import page_layout


def response(pixels, text, box=(70, 55, 130, 90)):
    return dict(
        lines=[dict(box=box, text=text, confidence=0.999)],
        device="cuda:0",
        model=cuda_ocr.MODEL_ID,
        rotation=0,
        sha256=hashlib.sha256(pixels.tobytes()).hexdigest(),
    )


def table():
    pixels = np.full((150, 200), 255, np.uint8)
    pixels[[0, 48, 104, 149], :] = 0
    pixels[:, [0, 48, 151, 199]] = 0
    return (pixels, 300), (pixels.copy(), 250), 0


@pytest.fixture
def service(monkeypatch, tmp_path):
    from assistant_x.core import lock

    monkeypatch.setattr(lock, "lock_path", lambda: tmp_path / "machine.lock")
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    monkeypatch.setenv("AX_OCR_MODELS", str(tmp_path))
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0.4, 0.4, 0.6, 0.6, "-3.4")], "eng"))
    log = []

    class Worker:
        def __init__(self, path):
            assert path == tmp_path and lock.holder()
            log.append("start")

        def send(self, pixels, timeout):
            assert timeout == 30
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply

        def close(self):
            log.append("closed")

    monkeypatch.setattr(cuda_route, "Worker", Worker)

    def call(reply, header_rows=1):
        Worker.reply = reply
        result = page_layout.read_scan("A-10000", 2, [0.1, 0.2, 0.9, 0.8], table, header_rows)
        assert lock.holder() is None
        return result

    return call, log


def test_compare_never_promotes_a_conflict_and_propagates_a_disputed_header(service):
    call, log = service
    data = response(table()[0][0], "3.4")
    data["lines"].append(dict(box=[60, 7, 110, 35], text="mm2", confidence=0.99))
    out = call(data)
    assert log == ["start", "closed"]
    assert out["status"] == "review_required" and "words" not in out["ocr"]
    cell = out["ocr"]["grid"][1][1]
    assert cell["gpu"] == dict(text="3.4", region=[0.38, 0.42, 0.62, 0.56])
    assert cell["text"] is None and cell["state"] == "conflict"
    assert cell["readings"] == ["-3.4", "-3.4"] and cell["header_check"] == "required"
    assert out["ocr"]["gpu_check"]["matched_cells"] == 2
    assert out["ocr"]["gpu_check"]["image_sha256"] == data["sha256"]


def test_same_cell_agreement_is_only_a_candidate(service):
    call, _ = service
    out = call(response(table()[0][0], "-3.4"))
    cell = out["ocr"]["grid"][1][1]
    assert cell["state"] == "candidate" and cell["text"] == cell["gpu"]["text"]


@pytest.mark.parametrize("cause", ["cross", "merged", "multiple", "other_row", "outside"])
def test_never_assign_one_number_from_another_cell_or_crossing_boxes(service, cause):
    call, _ = service
    data = response(table()[0][0], "11")
    if cause == "multiple":
        data["lines"].append(dict(text="-", box=[56, 55, 62, 90], confidence=1))
    else:
        data["lines"][0]["box"] = dict(
            cross=[71, 55, 132, 108], merged=[15, 55, 140, 84], other_row=[60, 115, 110, 141], outside=[0, 1, 7, 8]
        )[cause]
    cell = call(data)["ocr"]["grid"][1][1]
    assert "gpu" not in cell and cell["text"] == "-3.4"


@pytest.mark.parametrize(
    "bad",
    [
        dict(sha256="wrong"),
        dict(rotation=90),
        dict(device="cpu"),
        dict(model="other"),
        dict(error="oom"),
        dict(lines=[]),
        dict(lines=[dict(text="1", box=[0, 0, 2000, 10], confidence=1)]),
    ],
)
def test_reject_entire_invalid_response_and_keep_cpu(service, bad):
    call, log = service
    out = call(dict(response(table()[0][0], "100"), **bad))
    assert log[-1] == "closed"
    assert out["ocr"]["gpu_check"]["status"] == "unavailable_or_invalid"
    assert out["ocr"]["grid"][1][1]["text"] == "-3.4"


@pytest.mark.parametrize(
    "error,reason", [(BlockingIOError(), "busy"), (TimeoutError(), "timeout"), (OSError(), "unavailable_or_invalid")]
)
def test_worker_failure_releases_resources(service, error, reason):
    call, log = service
    out = call(error)
    assert out["ocr"]["gpu_check"]["status"] == reason
    assert out["ocr"]["grid"][1][1]["text"] == "-3.4" and log == ["start", "closed"]


def test_compare_requires_explicit_local_configuration(service, monkeypatch):
    call, log = service
    monkeypatch.delenv("AX_OCR_MODELS")
    assert call({})["ocr"]["gpu_check"]["status"] == "not_configured"
    monkeypatch.setenv("AX_OCR_MODELS", "relative")
    assert call({})["ocr"]["gpu_check"]["status"] == "not_configured"
    monkeypatch.delenv("AX_OCR_ENGINE")
    assert "gpu_check" not in call({})["ocr"]
    assert not log


def test_open_border_is_never_evidence():
    pixels = table()[0][0]
    assert not cell_gpu.project(response(pixels, "1"), pixels, [0, 0, 1, 1], [[dict(state="open_border")]])


def request(page, loader=table):
    return "A-10000", page, [0.1, 0.2, 0.9, 0.8], loader, 1


def test_batch_reuses_a_worker_inside_the_lock_and_keeps_separate_results(service, monkeypatch):
    from assistant_x.core import lock

    _, log = service
    replies = iter(["-3.4", "3.4"])

    def send(self, pixels, timeout):
        assert lock.holder() and timeout == 30
        return response(pixels, next(replies))

    def missing():
        raise FileNotFoundError

    monkeypatch.setattr(cuda_route.Worker, "send", send)
    a, b, c, d = page_layout.read_scans([request(1), request(2, missing), request(3, lambda: None), request(4)])
    assert log == ["start", "closed"] and not lock.holder()
    assert a["pdf_page"] == 1 and a["ocr"]["grid"][1][1]["text"] == "-3.4"
    assert b == {"status": "ocr_unavailable"} and c["status"] == "limit"
    assert d["pdf_page"] == 4 and d["ocr"]["grid"][1][1]["text"] is None
    assert [x["ocr"]["gpu_check"]["reused"] for x in (a, d)] == [False, True]
    assert all(x["ocr"]["gpu_check"]["seconds"] >= 0 for x in (a, d))


def test_batch_timeout_discards_the_worker_and_preserves_cpu_results(service, monkeypatch):
    _, log = service
    monkeypatch.setattr(cuda_route.Worker, "reply", TimeoutError(), raising=False)
    results = page_layout.read_scans([request(1), request(2)])
    assert [x["ocr"]["gpu_check"]["status"] for x in results] == ["timeout", "disabled_after_failure"]
    assert all(x["ocr"]["grid"][1][1]["text"] == "-3.4" for x in results)
    assert log == ["start", "closed"]


def test_batch_size_lock_and_unexpected_exception_cleanup(service, monkeypatch):
    from assistant_x.core import lock

    _, log = service
    for n in (0, 17):
        with pytest.raises(ValueError):
            page_layout.read_scans([request(1)] * n)
    with lock.heavy_task("other job"):
        assert page_layout.read_scans([request(1)] * 2) == [{"status": "busy"}] * 2
    assert not log
    monkeypatch.setattr(cuda_route.Worker, "reply", response(table()[0][0], "1"), raising=False)

    def broken():
        raise RuntimeError("render failed")

    with pytest.raises(RuntimeError, match="render failed"):
        page_layout.read_scans([request(1), request(2, broken)])
    assert log == ["start", "closed"] and not lock.holder()
    assert page_layout.read_scans([request(1, lambda: {"status": "missing"})]) == [{"status": "missing"}]
    assert log == ["start", "closed"]
