# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Shaded page photos, sparse engineering labels and ambiguous page orientation."""

import pymupdf
import pytest

from assistant_x.intake.tools import ocr_page


@pytest.mark.parametrize("color, size, expected", [(200, 900, True), (255, 900, False), (0, 900, False), (200, 180, False)])
def test_detect_paper_shadows(color, size, expected):
    pix = pymupdf.Pixmap(pymupdf.csGRAY, (0, 0, size, size))
    pix.clear_with(color)
    assert ocr_page.shaded_photo(pix) is expected


@pytest.mark.parametrize(
    "portrait, known, guess, scores, expected",
    [
        (False, 0, 90, [36, 31], 180),
        (False, 0, 0, [31, 32], 0),
        (False, 0, 0, [12, 16, 14, 43], 270),
        (True, 0, 90, [24, 43], 270),
        (True, 90, 90, [47], 90),
    ],
)
def test_photo_angles_are_bounded_and_small_gains_do_not_flip_text(
    monkeypatch, tmp_path, portrait, known, guess, scores, expected
):
    turns = []
    pix = pymupdf.Pixmap(pymupdf.csGRAY, (0, 0, 100, 200 if portrait else 50))
    monkeypatch.setattr(ocr_page, "turn", lambda _, angle, path: turns.append(angle))
    values = iter(scores)

    def recognize(*args, psm):
        assert psm == 11
        return {"m": {"score": next(values)}}

    monkeypatch.setattr(ocr_page, "recognise", recognize)
    tried = {"200": {"m": {"score": 24 if len(scores) == 4 else 30}}}
    key, angle = ocr_page.photo_trials(pix, "gray.png", 200, "eng", tmp_path, tried, known, guess)
    assert len(tried) == 1 + len(scores)
    assert angle == expected and key in tried
    if angle:
        assert angle in turns


def test_confirmed_sparse_chart_keeps_caption_layout(monkeypatch, tmp_path):
    tried = {"200": {"m": {"score": 25}}, "rotate 180": {"m": {"score": 33, "tokens": 120}}}
    monkeypatch.setattr(ocr_page, "binarise", lambda *_: None)
    monkeypatch.setattr(ocr_page, "recognise", lambda *_: {"m": {"score": 39}})
    result = ocr_page.photo_trials(None, "gray.png", 200, "eng", tmp_path, tried, 180, 180)
    assert result == ("b/w rotate 180", 180)
