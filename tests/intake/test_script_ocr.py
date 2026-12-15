# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from copy import deepcopy

import numpy as np
import pytest

from assistant_x.intake.tools import region_ocr, script_ocr


def sample(*, position="raised", sign=False):
    image = np.full((50, 90), 255, dtype=np.uint8)
    image[14:38, 10:17] = 0
    image[14:38, 22:35] = 0
    top, bottom = {"raised": (7, 22), "lowered": (30, 45), "plain": (14, 38), "mid": (20, 34)}[position]
    start = 51 if sign else 40
    if sign:
        image[14:16, 39:47] = 0
    image[top:bottom, start : start + 9] = 0
    return image


def box(text):
    return (0, 0, 1, 1, text)


@pytest.mark.parametrize("text", ["103", "10\u00b0", "10\u00b3", "10^3"])
def test_displaced_suffix_is_a_cue_not_a_digit(text):
    pixels = sample()
    original = pixels.copy()
    mark = script_ocr.locate(pixels, box(text))
    assert mark["kind"] == "raised" and mark["base_digits"] == 2 and not mark["possible_sign"]
    assert mark["symbol"] == pytest.approx([40 / 90, 7 / 50, 49 / 90, 22 / 50])
    assert "text" not in mark
    assert np.array_equal(original, pixels)


def test_lowered_index_and_horizontal_sign_are_distinct():
    assert script_ocr.locate(sample(position="lowered"), box("103"))["kind"] == "lowered"
    for text in ("10-3", "10\u22123", "103"):
        mark = script_ocr.locate(sample(sign=True), box(text))
        assert mark["kind"] == "raised" and mark["possible_sign"]
        assert mark["symbol"][0] == pytest.approx(39 / 90)


def test_no_guess_from_digits_alone_or_detached_noise():
    for position in ("plain", "mid"):
        assert not script_ocr.locate(sample(position=position), box("103"))
    for text in ("10", "1,03", "10.3", "10/3", "mg/dm3", "mg/dm\u00b3", "A103", "10" * 100):
        assert not script_ocr.locate(sample(), box(text))
    gap = sample()
    gap[:, 65:74] = gap[:, 40:49]
    gap[:, 40:49] = 255
    assert not script_ocr.locate(gap, box("103"))
    for blank in (np.zeros((20, 20)), np.full((30, 60), 255), np.zeros((10, 10))):
        assert not script_ocr.locate(blank, box("103"))


def test_unruled_scan_keeps_verbatim_word_and_absolute_region(monkeypatch):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box("10\u00b0")], "eng"))
    area = [0.5, 0.1, 0.95, 0.6]
    result = region_ocr.read(sample(), 300, area)
    assert result["status"] == "review_required"
    data = result["ocr"]
    assert data["words"] == [{"text": "10\u00b0", "region": area}]
    assert data["scripts"][0]["symbol"] == pytest.approx([0.7, 0.17, 0.745, 0.32])
    normal = region_ocr.read(sample(position="plain"), 300, area)
    assert normal["status"] == "ocr_candidates" and "scripts" not in normal["ocr"]


def test_agreement_cannot_clear_a_displaced_number_in_a_table(monkeypatch):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box("103")], "eng"))
    monkeypatch.setattr(region_ocr, "_geometry", lambda image: (image, [(0, 1), (89, 90)], [(0, 1), (30, 31), (49, 50)]))
    region = [0, 0, 1, 1]
    monkeypatch.setattr(region_ocr, "_grid", lambda *args: [[dict(region=region, state="candidate", text="103")]])
    raw = region_ocr.read(sample(), 300, region)
    out = region_ocr.compare(raw, deepcopy(raw), 0)
    cell = out["ocr"]["grid"][0][0]
    assert out["status"] == "review_required" and cell["script_check"] == "raised"
    assert cell["text"] is None and cell["readings"] == ["103", "103"]
    assert out["ocr"]["scripts"][0]["text"] == "103"
