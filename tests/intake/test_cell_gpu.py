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


@pytest.mark.parametrize(
    "first,second",
    [
        ("MPa", "mPa"),
        ("\u041c\u041f\u0430", "\u043c\u041f\u0430"),
        ("1/MPa", "1/mPa"),
        ("mPa\u00b7s", "MPa\u00b7s"),
        ("Pressure (MPa)", "Pressure (Pa)"),
        ("Mila", "mPa"),
    ],
)
def test_pressure_header_disputes_propagate_even_without_digits(service, monkeypatch, first, second):
    call, _ = service
    words = [(0.05, 0.06, 0.2, 0.22, "Name"), (0.35, 0.06, 0.55, 0.22, first), (0.4, 0.4, 0.6, 0.6, "2")]
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: (words, "eng"))
    out = call(response(table()[0][0], second, (60, 7, 110, 35)))
    header, body = (row[1] for row in out["ocr"]["grid"][:2])
    assert out["status"] == "review_required"
    assert header["text"] is None and header["state"] == "conflict"
    assert header["readings"] == [first, first] and header["gpu"]["text"] == second
    assert header["case_check"] == body["header_check"] == "required"
    assert body["text"] == "2" and "header_check" not in out["ocr"]["grid"][1][0]


@pytest.mark.parametrize("source", ["cpu", "gpu"])
def test_aligned_sheet_checks_the_unit_even_when_both_crops_agree(source):
    def grid():
        cells = [[dict(region=[0, 0, 1, 1], state="candidate", text="MPa")]]
        return dict(status="ocr_candidates", ocr=dict(grid=cells, seconds=0))

    def sheet(_):
        return {(0, 0): {source: dict(text="mPa", region=[0.1, 0.1, 0.9, 0.9])}}

    out = region_ocr.compare(grid(), grid(), 0, sheet_reader=sheet)
    cell = out["ocr"]["grid"][0][0]
    assert cell["sheet"][source]["text"] == "mPa"
    assert cell["case_check"] == "required" and cell["text"] is None
    assert out["status"] == "review_required"


@pytest.mark.parametrize("text", ["MPa", "mPa", "Name", "MPaLabel", "XMpa", "MPa_sensor"])
def test_pressure_comparison_preserves_agreement_and_ignores_partial_names(service, monkeypatch, text):
    call, _ = service
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0.4, 0.4, 0.6, 0.6, text)], "eng"))
    recognized = text in ("MPa", "mPa")
    out = call(response(table()[0][0], text if recognized else "Title"))
    cell = out["ocr"]["grid"][1][1]
    assert cell["text"] == text and cell["state"] == "candidate" and "case_check" not in cell
    assert ("gpu" in cell) == recognized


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


def test_scope_is_opt_in_and_cannot_start_cuda_in_cpu_mode(service, monkeypatch):
    call, log = service
    monkeypatch.setenv("AX_OCR_COMPARE_SCOPE", "selective")
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    assert "gpu_check" not in call({})["ocr"] and not log
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0.4, 0.4, 0.6, 0.6, "12")], "eng"))
    skipped = call({})["ocr"]
    assert skipped["gpu_check"]["status"] == "skipped_by_scope" and not log
    assert skipped["grid"][1][1]["text"] == "12"
    monkeypatch.setenv("AX_OCR_COMPARE_SCOPE", "unknown")
    assert call(response(table()[0][0], "12"))["ocr"]["gpu_check"]["status"] == "checked"
    assert log == ["start", "closed"]


@pytest.mark.parametrize("value", ["MPa", "mPa", "1/MPa", "-3.4", ">=5", "\u226410", "\u22123"])
def test_selective_comparison_keeps_pressure_and_signed_values(service, monkeypatch, value):
    call, log = service
    monkeypatch.setenv("AX_OCR_COMPARE_SCOPE", "selective")
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0.4, 0.4, 0.6, 0.6, value)], "eng"))
    check = call(TimeoutError())["ocr"]
    assert check["gpu_check"]["reason"] == "sensitive_symbol"
    assert check["gpu_check"]["status"] == "timeout"
    assert check["grid"][1][1]["text"] == value and log == ["start", "closed"]


def test_selection_uses_the_two_scales_and_ocr_warnings():
    def data(value, state="candidate"):
        return {"grid": [[dict(text=value, state=state)]]}

    a = data("7.1")
    assert cell_gpu._reason(a, a, {}) is None
    assert cell_gpu._reason(a, data("71"), {}) == "scale_disagreement"
    assert cell_gpu._reason(a, data("7.1", "uncertain"), {}) == "scale_disagreement"
    for flag in ("scripts", "uncertain_units"):
        assert cell_gpu._reason(a, dict(a, **{flag: [1]}), {}) == "unit_or_power"
    assert cell_gpu._reason(dict(a, sheet_check={"status": "limit"}), a, {}) == "sheet_unavailable"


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
