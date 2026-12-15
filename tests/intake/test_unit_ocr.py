# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import numpy as np
import pytest

from assistant_x.intake.tools import cell_ocr, region_ocr, unit_ocr
from assistant_x.server import page_layout

REGION = [0.15, 0.25, 0.65, 0.75]
BASE = "\u043c\u0433/\u0434\u043c"


def sample(first=False, flat=False):
    pixels = np.full((40, 90), 255, dtype=np.uint8)
    pixels[15:38, 1:23] = 0
    i = 24 if first else 70
    pixels[0 : 21 if not flat else 38, i : i + 14] = 0
    j = 40 if first else 28
    pixels[7:39, j : j + 6] = 0
    pixels[15:38, j + 10 : 68] = 0
    return pixels


def inspect(monkeypatch, pixels, raw, result):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0, 0, 1, 1, raw)], "rus+eng"))
    saved = pixels.copy()

    def batch(images, image_lock, *, numeric):
        assert numeric == (len(result) == 1)
        assert [i.shape[0] for i in images] == ([42] if len(result) == 1 else [32, 42])
        return "checked", result

    monkeypatch.setattr(cell_ocr, "batch", batch)
    out = page_layout._read_region("test", 1, REGION, lambda: ((pixels, 360), None, 0), 0, None, None)
    assert out["status"] == "review_required"
    assert np.array_equal(pixels, saved)
    assert out["ocr"]["words"] == [dict(text=raw, region=REGION)]
    return out["ocr"]["uncertain_units"][0]


@pytest.mark.parametrize(
    "raw,digit,side,expected",
    [
        ("kg/m;", "3", "denominator", "kg/m3"),
        ("m/g.", "2", "numerator", "m2/g"),
        ("m/h", "3", "numerator", "m3/h"),
        (BASE, "3", "denominator", BASE + "3"),
    ],
)
def test_only_restore_the_displaced_digit(monkeypatch, raw, digit, side, expected):
    entry = inspect(monkeypatch, sample(side == "numerator"), raw, [digit])
    assert entry["side"] == side
    assert entry["retry"] == dict(status="candidate", digit=digit, candidate=expected)


@pytest.mark.parametrize(
    "raw,retry", [("mr/gm>", BASE + "\u00ae"), ("mAb/CD3", BASE + "\u0417"), (BASE + "\u0417", BASE + "\u0417")]
)
def test_changed_letters_remain_in_conflict(monkeypatch, raw, retry):
    entry = inspect(monkeypatch, sample(flat=True), raw, [retry, "3"])
    assert entry["text"] == raw
    assert entry["retry"] == dict(status="conflict", text=retry, digit="3", candidate=BASE + "3")


@pytest.mark.parametrize("readings", [("kg/m2", "3"), ("KG/M", "2"), ("kg/m", "0"), (None, "2"), ("kg/m", None)])
def test_no_guess_when_retries_disagree_or_fail(monkeypatch, readings):
    entry = inspect(monkeypatch, sample(), "mr/gm>", list(readings))
    assert "candidate" not in entry["retry"]


@pytest.mark.parametrize(
    "raw", ["kg/m3", "mg/dm\u00b3", "10\u00b0", "kg/\u00b0C", "m/s", "A/m", "12/34", "file/path", "kg/m-3"]
)
def test_leave_clean_or_unrelated_words_alone(raw):
    assert unit_ocr.locate(sample(), (0, 0, 1, 1, raw)) is None
    assert unit_ocr.locate(sample(flat=True), (0, 0, 1, 1, "kg/m")) is None


@pytest.mark.parametrize("raw,first,expected", [("m\u00b0/h", True, "m3/h"), ("kg/m?", False, "kg/m3")])
def test_placeholder_needs_matching_geometry_and_review(monkeypatch, raw, first, expected):
    entry = inspect(monkeypatch, sample(first), raw, ["3"])
    assert entry["retry"] == dict(status="conflict", digit="3", candidate=expected)
    assert not unit_ocr.locate(sample(not first), (0, 0, 1, 1, raw))
    assert not unit_ocr.locate(sample(first), (0, 0, 1, 1, "m?/m?"))


def test_one_bounded_batch_with_timeout(monkeypatch):
    entries = [dict(text="kg/m", region=REGION, symbol=REGION, reread_letters=False) for _ in range(19)]
    out = dict(seconds=0, uncertain_units=entries)
    calls = []

    def batch(images, image_lock, *, numeric):
        calls.append(len(images))
        return "ocr_timeout", [None] * len(images)

    monkeypatch.setattr(cell_ocr, "batch", batch)
    region_ocr.recheck(sample(), REGION, out)
    assert calls == [16]
    assert [item["retry"]["status"] for item in entries] == ["ocr_timeout"] * 16 + ["limit"] * 3
