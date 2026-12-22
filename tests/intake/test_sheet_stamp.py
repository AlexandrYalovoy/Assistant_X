# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import numpy as np
import pymupdf as fitz
import pytest

from assistant_x.intake.tools import region_ocr, sheet_review, sheet_stamp


def sample():
    pixels = np.full((650, 1000), 255, np.uint8)
    pixels[60:161:20, 90:411] = 0
    pixels[60:161, [90, 108, 131, 147, 167, 188, 207, 410]] = 0
    return pixels


@pytest.mark.parametrize("turn", [0, 90, 270])
def test_detect_offset_frame_in_both_orientations(turn):
    pixels = np.rot90(sample(), turn // 90)
    result = sheet_stamp.find(pixels)
    assert result and (result["turn"] + turn) % 360 == 0
    assert result["frame"] == pytest.approx(
        sheet_stamp.rotate_box([0.09, 60 / 650, 0.411, 161 / 650], 1, 1, (360 - turn) % 360), abs=0.005
    )


def test_regular_table_blank_and_tied_frames_abstain():
    pixels = np.full_like(sample(), 255)
    assert sheet_stamp.find(pixels) is None
    pixels[60:161:20, 90:411] = 0
    pixels[60:161, 90:411:40] = 0
    assert sheet_stamp.find(pixels) is None
    pixels = sample()
    pixels[:, 550:970] = pixels[:, :420]
    assert sheet_stamp.find(pixels) is None
    matrix = sample()
    matrix[210::30, :] = 0
    matrix[:, 460::35] = 0
    assert sheet_stamp.find(matrix) is None


def test_only_automatic_selection_can_move_the_crop(monkeypatch):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *args: ([], "eng"))
    with fitz.open() as doc:
        page = doc.new_page(width=1000, height=650)
        pix = fitz.Pixmap(fitz.csGRAY, 1000, 650, sample().tobytes(), False)
        page.insert_image(page.rect, pixmap=pix)
        result = sheet_review.review(page, "f" * 64)
        assert result["selection"]["method"] == "located_frame"
        assert result["region"][2] < 0.5
        explicit = sheet_review.review(page, "f" * 64, region=[0.1, 0.2, 0.9, 0.8])
        assert explicit["region"] == [0.1, 0.2, 0.9, 0.8] and explicit["selection"]["method"] == "selected"
