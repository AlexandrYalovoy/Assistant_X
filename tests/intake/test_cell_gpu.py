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
