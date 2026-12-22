# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import pymupdf as fitz
import pytest

from assistant_x.intake.tools import region_ocr, sheet_review

DIGEST = "a" * 64


def fake_gpu(words):
    return SimpleNamespace(enabled=True, selective=False, boxes=lambda pixels, area, meta, *, sheet: words)


def test_rotated_sheet_and_stamp_keep_both_scales(monkeypatch):
    with fitz.open() as doc:
        page = doc.new_page(width=1600, height=2400)
        page.set_rotation(90)
        modes = []

        def read(png, dpi, psm):
            modes.append(psm)
            return [(0.4, 0.4, 0.6, 0.6, str(psm))], "eng"

        monkeypatch.setattr(region_ocr, "tesseract", read)
        result = sheet_review.review(page, DIGEST)
        assert modes == [3, 11]
        assert result["rotation"] == 90 and result["pdf_sha256"] == DIGEST
        assert result["sheet"]["boxes"][0][1] == "3"
        assert result["detail"]["dpi"] > result["sheet"]["dpi"]
        x, y, u, v = result["region"]
        assert result["detail"]["boxes"][0][0][:2] == pytest.approx([x + 0.4 * (u - x), y + 0.4 * (v - y)], abs=0.001)
        assert result["status"] == "review_required"


def test_table_requires_single_enclosed_box():
    with fitz.open() as doc:
        page = doc.new_page(width=300, height=300)
        for n in (30, 150, 270):
            page.draw_line((30, n), (270, n))
            page.draw_line((n, 30), (n, 270))
        words = [([0.2, 0.2, 0.3, 0.3], "-3"), ([0.49, 0.7, 0.72, 0.8], "90")]
        result = sheet_review.review(page, DIGEST, region=[0, 0, 1, 1], session=fake_gpu(words))
        grid = result["detail"]["grid"]
        assert grid[0][0]["text"] == "-3"
        assert grid[1][0]["state"] == grid[1][1]["state"] == "unread"
        assert result["detail"]["boxes"] == words


def test_no_unbound_partial_or_outside_comparison():
    with fitz.open() as doc:
        page = doc.new_page()
        assert sheet_review.review(page, "") == {"status": "unbound"}
        with pytest.raises(ValueError):
            sheet_review.review(page, DIGEST, region=[0, 0, 2, 1])
        with pytest.raises(ValueError):
            sheet_review.review(page, DIGEST, session=SimpleNamespace(enabled=True, selective=True))
        result = sheet_review.review(page, DIGEST, session=fake_gpu([]), region=[0, 0, 0.0001, 0.0001])
        assert result["detail"]["status"] == "limit"
        assert "sheet" in result


@pytest.mark.parametrize("wrong", [False, True])
def test_only_a_bound_image_failure_can_retry_and_reuse_worker(monkeypatch, tmp_path, wrong):
    import hashlib
    from assistant_x.intake.tools import cell_gpu, cuda_ocr, cuda_route

    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    monkeypatch.setenv("AX_OCR_COMPARE_SCOPE", "full")
    monkeypatch.setenv("AX_OCR_MODELS", str(tmp_path))
    calls = []

    class Worker:
        def __init__(self, folder):
            pass

        def send(self, pixels, timeout):
            calls.append(pixels.shape)
            sha = hashlib.sha256(pixels).hexdigest()
            if len(calls) == 1:
                return dict(error="inference_failed", sha256="wrong" if wrong else sha)
            return dict(
                sha256=sha,
                device="cuda:0",
                model=cuda_ocr.MODEL_ID,
                lines=[dict(box=[4, 6, 20, 25], text="37", confidence=1)],
            )

        def close(self):
            calls.append("closed")

    monkeypatch.setattr(cuda_route, "Worker", Worker)
    session = cell_gpu.Session()
    with fitz.open() as doc:
        page = doc.new_page()
        result = sheet_review.review(page, DIGEST, session=session)
    session.close()
    sheet = result["sheet"]
    if wrong:
        assert len(calls) == 2 and calls[-1] == "closed"
        assert result["detail"]["gpu_check"]["status"] == "disabled_after_failure"
    else:
        assert len(calls) == 4 and calls[-1] == "closed"
        assert sheet["first_attempt"]["image_sha256"] == sheet["image_sha256"]
        assert list(reversed(calls[1])) == sheet["retry_size"]
        assert sheet["gpu_check"]["status"] == "checked"
        assert result["detail"]["gpu_check"]["reused"]


@pytest.mark.parametrize("turn,origin", [(90, (0.7, 0.1)), (180, (0.8, 0.7)), (270, (0.2, 0.8))])
def test_operator_turn_only_moves_detail_back_to_display(turn, origin):
    with fitz.open() as doc:
        page = doc.new_page(width=700, height=400)
        result = sheet_review.review(
            page, DIGEST, turn=turn, region=[0, 0, 1, 1], session=fake_gpu([([0.1, 0.2, 0.2, 0.3], "37")])
        )
        assert result["sheet"]["boxes"][0][0][:2] == [0.1, 0.2]
        assert result["detail"]["boxes"][0][0][:2] == pytest.approx(origin, abs=0.001)
        with pytest.raises(ValueError):
            sheet_review.review(page, DIGEST, turn=45)


def test_worker_already_returns_display_boxes_only_for_sheet_review():
    import hashlib
    import numpy as np
    from assistant_x.intake.tools import cell_gpu, cuda_ocr

    pixels = np.zeros((80, 200), dtype=np.uint8)
    data = dict(
        device="cuda:0",
        model=cuda_ocr.MODEL_ID,
        sha256=hashlib.sha256(pixels).hexdigest(),
        rotation=270,
        lines=[dict(box=[160, 10, 190, 70], text="30-42", confidence=0.98)],
    )
    args = (data, pixels, [0, 0, 1, 1])
    assert cell_gpu._boxes(*args, sheet=True) == [([0.8, 0.125, 0.95, 0.875], "30-42")]
    with pytest.raises(ValueError):
        cell_gpu._boxes(*args)
    for bad in (True, 90.0, 45, 360):
        data["rotation"] = bad
        with pytest.raises(ValueError):
            cell_gpu._boxes(*args, sheet=True)
    data.update(rotation=0, lines=[])
    assert cell_gpu._boxes(*args, sheet=True) == []


@pytest.mark.parametrize("variant", ["intact", "plus", "rule", "joined", "tiny"])
def test_printed_lower_bar_is_only_a_review_hint(variant):
    import numpy as np
    from assistant_x.intake.tools import sheet_numbers

    mask = np.zeros((35, 65), dtype=bool)
    mask[3:25, 10:14] = mask[12:16, 1:23] = mask[2:32, 32:36] = True
    if variant != "plus":
        mask[28:32, 1:23] = True
    if variant == "rule":
        mask[28:32, :] = True
    if variant == "joined":
        mask[25:30, 10:13] = True
    if variant == "tiny":
        mask = mask[::4, ::4]
    assert sheet_numbers.lower_bar(mask, [0, 0, 1, 1]) is (variant == "intact")


@pytest.mark.parametrize("case", ["ok", "integer", "overlap", "outside", "two_rows", "divider", "open", "extra"])
def test_only_enclosed_decimal_groups_keep_a_printed_space(case):
    import numpy as np
    from assistant_x.intake.tools import sheet_numbers

    mask = np.zeros((100, 200), dtype=bool)
    cell = dict(state="open_border" if case == "open" else "unread", region=[0.1, 0.1, 0.9, 0.9])
    words = [([0.2, 0.3, 0.4, 0.6], "127"), ([0.48, 0.3, 0.85, 0.6], "806" if case == "integer" else "806,03")]
    if case == "overlap":
        words[1][0][0] = 0.39
    if case == "outside":
        words[1][0][2] = 0.95
    if case == "two_rows":
        words[1][0][1] = 0.54
    if case == "divider":
        mask[30:60, 85] = True
    if case == "extra":
        words.append(([0.12, 0.2, 0.15, 0.3], "-"))
    result = sheet_numbers.grouped(cell, words, mask)
    if case == "ok":
        assert result == dict(text="127 806,03", parts=words, state="grouped_candidate")
    else:
        assert result is None


def test_codes_keep_distinct_scale_and_printed_suffix():
    rows = sheet_review._designations(
        dict(
            region=[0.6, 0.7, 1, 1],
            sheet=dict(
                boxes=[([0.7, 0.8, 0.8, 0.9], "TTP\u201301.02\u2013\u041fT.001_0.dwg"), ([0, 0, 0.4, 0.4], "AX-13.45")]
            ),
            detail=dict(boxes=[([0.7, 0.8, 0.8, 0.9], "TTP-01.02-PT.001"), ([0.7, 0.8, 0.8, 0.9], "11.05.2021")]),
        )
    )
    assert [r["view"] for r in rows] == ["sheet", "detail"]
    assert rows[0]["suffix"] and rows[0]["printed"].endswith("_0.dwg")
    assert rows[0]["key"] == "ttp-01.02-\u043ft.001" and rows[1]["key"] == "ttp-01.02-pt.001"


def test_local_command_binds_original_page_and_reports_unread(tmp_path, monkeypatch, capsys):
    import hashlib
    import json
    from assistant_x.core import lock

    monkeypatch.setattr(lock, "lock_path", lambda: tmp_path / "heavy.lock")
    monkeypatch.setattr(region_ocr, "tesseract", lambda *a: ([], "eng"))
    path = tmp_path / "sheet.pdf"
    with fitz.open() as doc:
        doc.new_page()
        doc.save(path)
    before = path.read_bytes()
    assert sheet_review.main([str(path), "--page", "1"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["pdf_sha256"] == hashlib.sha256(before).hexdigest()
    assert path.read_bytes() == before and result["sheet"]["cpu"]["status"] == "unread"
    with pytest.raises(SystemExit):
        sheet_review.main([str(path), "--page", "0"])
