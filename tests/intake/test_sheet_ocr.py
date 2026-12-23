# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from dataclasses import replace
import hashlib

import numpy as np
import pymupdf as fitz
import pytest

from assistant_x.core import lock
from assistant_x.intake.tools import cuda_ocr, cuda_route, region_ocr, sheet_ocr
from assistant_x.server import page_layout

AREA = [0.1, 0.1, 0.9, 0.9]


def scan():
    crop = np.full((150, 200), 255, np.uint8)
    crop[[0, 48, 104, 149], :] = 0
    crop[:, [0, 48, 151, 199]] = 0
    pair = (crop, 360), (crop.copy(), 300), 0
    return sheet_ocr.Scan(pair, tuple(AREA), 1, "a" * 64, (0, 0, 300, 400), 205, np.full((400, 300), 232, np.uint8), "ready")


def job(data, page=1, area=AREA):
    return "A-10000", page, area, lambda: data, 1


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(lock, "lock_path", lambda: tmp_path / "heavy.lock")
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    log = []
    full = [(0.45, 0.47, 0.53, 0.54, "8,3")]

    def read(png, dpi, psm):
        assert lock.holder()
        if psm == 3:
            log.append(dpi)
            if isinstance(full[0], Exception):
                raise full[0]
            return full, "eng"
        return [(0.45, 0.45, 0.6, 0.53, "83")], "eng"

    monkeypatch.setattr(region_ocr, "tesseract", read)
    return full, log


def test_single_sheet_read_disputes_matching_crops_and_leaves_original_readings(source):
    full, log = source
    data = scan()
    result = page_layout.read_scans([job(data)])[0]
    assert result["status"] == "review_required" and "words" not in result["ocr"]
    cell = result["ocr"]["grid"][1][1]
    assert cell["readings"] == ["83", "83"] and cell["text"] is None
    assert cell["sheet"]["cpu"] == dict(text="8,3", region=list(full[0][:4]))
    meta = result["ocr"]["sheet_check"]
    assert meta["image_sha256"] == hashlib.sha256(data.pixels).hexdigest()
    assert meta["crop_sha256"] == [hashlib.sha256(p[0]).hexdigest() for p in data.pair[:2]]
    assert meta["cpu"]["psm"] == 3 and log == [205] and not lock.holder()
    old = page_layout.read_scans([job(data.pair)])[0]["ocr"]
    assert "sheet_check" not in old and old["grid"][1][1]["text"] == "83"
    assert log == [205]


@pytest.mark.parametrize("agree", [True, False])
def test_selective_checks_only_disputed_crops_and_reuses_cpu_sheet(source, monkeypatch, tmp_path, agree):
    full, log = source
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    monkeypatch.setenv("AX_OCR_MODELS", str(tmp_path))
    monkeypatch.setenv("AX_OCR_COMPARE_SCOPE", "selective")
    sent = []
    if agree:
        full[0] = (*full[0][:4], "83")

    class Worker:
        def __init__(self, folder):
            assert lock.holder()

        def send(self, pixels, timeout):
            sent.append(pixels.shape)
            raise TimeoutError()

        def close(self):
            sent.append("closed")

    monkeypatch.setattr(cuda_route, "Worker", Worker)
    data = scan()
    one, two = [x["ocr"] for x in page_layout.read_scans([job(data), job(data)])]
    assert log == [205] and two["sheet_check"]["cached"]
    for result in (one, two):
        assert result["sheet_check"]["gpu_check"]["reason"] == "cpu_sheet"
        assert result["grid"][1][1]["sheet"]["cpu"]["text"] == full[0][-1]
    if agree:
        assert sent == [] and one["gpu_check"]["reason"] == "no_trigger"
    else:
        assert sent == [(150, 200), "closed"]
        assert one["gpu_check"]["reason"] == "sheet_disagreement" and one["gpu_check"]["status"] == "timeout"
        assert two["gpu_check"]["status"] == "disabled_after_failure"
        assert two["grid"][1][1]["text"] is None


@pytest.mark.parametrize("failure", ["overlap", "two", "open", "timeout", "limit"])
def test_ambiguous_sheet_boxes_or_unavailable_sheet_never_replace_the_crop(source, failure):
    full, _ = source
    data = scan()
    if failure == "overlap":
        full[0] = (0.27, 0.47, 0.52, 0.54, "8,3")
    elif failure == "two":
        full.append((0.41, 0.47, 0.43, 0.54, "-"))
    elif failure == "open":
        for pixels, _ in data.pair[:2]:
            pixels[49:103, 48] = 255
    elif failure == "timeout":
        full[0] = sheet_ocr.proc.TimeoutExpired("ocr", 30)
    else:
        full *= sheet_ocr.MAX_WORDS + 1
    out = page_layout.read_scans([job(data)])[0]["ocr"]
    cell = out["grid"][1][1]
    assert "sheet" not in cell
    assert cell["text"] == (None if failure == "open" else "83")
    if failure in ("timeout", "limit"):
        assert out["sheet_check"]["cpu"]["status"] == failure


@pytest.mark.parametrize("left", [True, False])
def test_vertical_support_may_drift_one_pixel_outward_but_not_into_a_digit(left):
    mask = np.zeros((60, 40), dtype=bool)
    mask[5:22, 20] = True
    delta = -1 if left else 1
    mask[22:55, 20 - delta] = True
    assert region_ocr._side(mask, (20, 21), 5, 55, left=left) < 0.75
    mask[22:55, 20 + delta] = True
    assert region_ocr._side(mask, (20, 21), 5, 55, left=left) > 0.75
    mask[30:36, 20 + delta] = False
    assert region_ocr._side(mask, (20, 21), 5, 55, left=left) < 0.75


@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize("variant", ["rule", "digit", "minus", "ink", "broken", "wide", "short"])
def test_only_a_verified_empty_margin_of_a_rule_can_be_ignored(side, variant):
    pixels = np.full((100, 100), 255, np.uint8)
    region = [0.25, 0.3, 0.75, 0.7]
    box = [0.21, 0.3, 0.26, 0.7]
    pixels[30:70, 23] = 0
    if variant == "ink":
        pixels[55, 25] = 10
    if variant == "broken":
        pixels[40:50, 23] = 255
    if variant == "wide":
        box[2] = 0.29
    if variant == "short":
        box[3] = 0.45
    if side == "right":
        pixels = pixels[:, ::-1]
        box[0], box[2] = 1 - box[2], 1 - box[0]
    token = {"digit": "1", "minus": "-"}.get(variant, "|")
    boxes = [(box, token), ([0.36, 0.36, 0.59, 0.59], "3,8")]
    rows = [[dict(state="conflict", region=region)]]
    assert not sheet_ocr.cell_gpu.enclosed(boxes, rows)
    matches = sheet_ocr.cell_gpu.enclosed(boxes, rows, outside_rule=lambda b, r: sheet_ocr._outside_rule(pixels, b, r))
    if variant == "rule":
        assert matches[0, 0]["text"] == "3,8"
    else:
        assert not matches


@pytest.mark.parametrize("right", [False, True])
def test_faint_fringe_must_be_outside_the_cell_and_dark_ink_always_blocks(right):
    pixels = np.full((100, 100), 255, np.uint8)
    pixels[30:70, 23] = 0
    pixels[50, 25] = 196

    def check(boundary):
        if right:
            return sheet_ocr._outside_rule(pixels[:, ::-1], [0.73, 0.3, 0.79, 0.7], [0.25, 0.3, 1 - boundary, 0.7])
        return sheet_ocr._outside_rule(pixels, [0.21, 0.3, 0.27, 0.7], [boundary, 0.3, 0.75, 0.7])

    assert check(0.258) and not check(0.252)
    pixels[50, 25] = 60
    assert not check(0.258)


def test_only_reuse_matching_snapshot_frame_page_rotation_and_pixels_inside_one_job(source):
    _, log = source
    data = scan()
    more = [
        data,
        data,
        replace(data, page=2),
        data,
        replace(data, pdf_sha256="b" * 64),
        replace(data, pixels=data.pixels.copy() - 1),
        replace(data, pair=(*data.pair[:2], 90)),
        replace(data, frame=(0, 0, 310, 400)),
        replace(data, dpi=206),
    ]
    results = page_layout.read_scans([job(d, d.page) for d in more])
    assert [o["ocr"]["sheet_check"]["cached"] for o in results] == [False, True] + [False] * 7
    assert log == [205] * 7 + [206]
    assert not page_layout.read_scans([job(data)])[0]["ocr"]["sheet_check"]["cached"]
    assert len(log) == 9


def test_unbound_source_mismatch_and_grid_failure_skip_sheet_ocr(source):
    _, log = source
    data = scan()
    unbound = replace(data, status="unbound", pixels=None)
    assert page_layout.read_scans([job(unbound)])[0]["ocr"]["sheet_check"] == {"status": "unbound"}
    assert page_layout.read_scans([job(data, 2), job(data, area=[0, 0, 1, 1])]) == [{"status": "source_mismatch"}] * 2
    data.pair[1][0][:] = 255
    result = page_layout.read_scans([job(data)])[0]
    assert result["status"] == "review_required" and not log
    assert result["ocr"]["sheet_check"] == {"status": "no_aligned_grid"}


def test_render_only_from_a_bound_snapshot_and_keep_displayed_rotation():
    with fitz.open() as doc:
        page = doc.new_page(width=250, height=350)
        page.set_rotation(90)
        assert page_layout.raster(page, AREA, sheet_sha256="").status == "unbound"
        found = page_layout.raster(page, AREA, sheet_sha256="f" * 64)
        assert found.page == 1 and found.pair[2] == 90 and found.frame == tuple(page.rect)
        assert found.pixels.shape[0] < found.pixels.shape[1] and found.pixels.size <= sheet_ocr.MAX_PIXELS


@pytest.mark.parametrize("wrong", [False, True])
def test_gpu_sheet_rejects_a_response_from_the_crop(source, monkeypatch, tmp_path, wrong):
    full, _ = source
    full[0] = (*full[0][:4], "83")
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    monkeypatch.setenv("AX_OCR_MODELS", str(tmp_path))
    data = scan()
    calls = []

    class Worker:
        def __init__(self, folder):
            assert lock.holder() and folder == tmp_path

        def send(self, pixels, timeout):
            calls.append(pixels.shape)
            sheet = pixels is data.pixels
            box = [135, 180, 165, 210] if sheet else [90, 70, 110, 82]
            sha = hashlib.sha256(data.pair[0][0] if wrong else pixels).hexdigest()
            line = dict(text="8,3" if sheet else "83", box=box, confidence=1)
            return dict(sha256=sha, lines=[line], device="cuda:0", model=cuda_ocr.MODEL_ID, rotation=0)

        def close(self):
            calls.append("done")

    monkeypatch.setattr(cuda_route, "Worker", Worker)
    result = page_layout.read_scans([job(data)])[0]["ocr"]
    cell = result["grid"][1][1]
    assert calls == [(150, 200), (400, 300), "done"]
    assert cell["sheet"]["cpu"]["text"] == cell["gpu"]["text"] == "83"
    if wrong:
        assert result["sheet_check"]["gpu_check"]["status"] == "unavailable_or_invalid"
        assert "gpu" not in cell["sheet"] and cell["text"] == "83"
    else:
        assert cell["sheet"]["gpu"]["text"] == "8,3" and cell["text"] is None


def test_repeat_across_regions_remaps_boxes_and_keeps_source_isolation(source, monkeypatch):
    from types import SimpleNamespace
    from assistant_x.server import scan_cache
    from assistant_x.intake import config

    monkeypatch.setattr(config, "load", lambda: {})
    full, log = source
    ctx = SimpleNamespace(request_context=SimpleNamespace(session=SimpleNamespace()))

    def inspect(data, path="doc"):
        repeat = scan_cache.Repeat(ctx)
        area = list(data.region)
        repeat.lookup(data.pdf_sha256, path, "A-10000", 1, area, 1, True)
        return page_layout.read_scans([job(data, area=area)], repeat=repeat)[0]["ocr"]

    data = scan()
    one = inspect(data)
    one["grid"][1][1]["sheet"]["cpu"]["region"][0] = 0.1
    narrow = replace(data, region=(0.05, 0.05, 0.35, 0.35))
    two = inspect(narrow)
    assert two["sheet_check"]["cached"] and two["sheet_check"]["cpu"]["seconds"] == 0
    assert "sheet" not in two["grid"][1][1]
    assert inspect(data)["grid"][1][1]["sheet"]["cpu"]["region"] == list(full[0][:4])
    assert log == [205]
    assert not inspect(data, "new")["sheet_check"]["cached"]
    data.pixels[0, 0] = 0
    assert not inspect(data, "new")["sheet_check"]["cached"]
    ctx.request_context.session = SimpleNamespace()
    assert not inspect(data, "new")["sheet_check"]["cached"]
    monkeypatch.setattr(scan_cache, "TTL", -1)
    assert not inspect(data)["sheet_check"]["cached"]
    assert not inspect(data)["sheet_check"]["cached"]
    monkeypatch.setattr(scan_cache, "TTL", 60)
    full[0] = RuntimeError()
    assert inspect(data)["sheet_check"]["status"] == "unavailable"
    assert not inspect(data)["sheet_check"]["cached"]
