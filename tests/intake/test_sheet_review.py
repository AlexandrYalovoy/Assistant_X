# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import pymupdf as fitz
import pytest

from assistant_x.intake.tools import region_ocr, sheet_review

DIGEST = "a" * 64


def fake_gpu(words):
    return SimpleNamespace(enabled=True, selective=False, boxes=lambda pixels, area, meta: words)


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
