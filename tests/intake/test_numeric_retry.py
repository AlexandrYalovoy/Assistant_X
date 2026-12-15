# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import numpy as np
import pytest

from assistant_x.intake.tools import cell_ocr, region_ocr, script_ocr

AREA = [0, 0, 1, 1]


def inspect(monkeypatch, count, letters, fail=False):
    image = np.zeros((41, 36), dtype=np.uint8)
    monkeypatch.setattr(script_ocr, "_tile", lambda *_: image)
    powers = [dict(text="103") for _ in range(count)]
    unit = dict(text="kg/m", side="denominator", reread_letters=letters, region=AREA, symbol=AREA)
    ocr = dict(seconds=0, scripts=powers, uncertain_units=[unit])
    seen = []

    def batch(images, lock, *, numeric):
        assert len(images) <= cell_ocr.MAX_CELLS
        seen.append((len(images), numeric))
        if fail:
            return "ocr_timeout", [None] * len(images)
        if not numeric:
            return "checked", ["mg/dm?", "3"]
        return "checked", ["103" if tile is image else "2" for tile in images]

    monkeypatch.setattr(cell_ocr, "batch", batch)
    region_ocr.recheck(image, AREA, ocr)
    return seen, powers, unit


@pytest.mark.parametrize("count,expected", [(1, [(2, True)]), (15, [(16, True)]), (16, [(16, True), (1, True)])])
def test_retry_preserves_slots_and_per_kind_limits(monkeypatch, count, expected):
    seen, powers, unit = inspect(monkeypatch, count, False)
    assert seen == expected
    assert all(e["retry"]["candidate"] == "10^3" for e in powers)
    assert unit["retry"]["candidate"] == "kg/m2"


def test_letter_retry_is_not_limited_to_digits(monkeypatch):
    seen, powers, unit = inspect(monkeypatch, 1, True)
    assert seen == [(1, True), (2, False)]
    assert powers[0]["retry"]["candidate"] == "10^3"
    assert unit["retry"]["status"] == "conflict"
    assert unit["retry"]["candidate"] == "mg/dm3"


def test_timeout_stops_both_without_guessing_or_launching_again(monkeypatch):
    seen, powers, unit = inspect(monkeypatch, 1, False, True)
    assert seen == [(2, True)]
    assert powers[0]["retry"] == unit["retry"] == {"status": "ocr_timeout"}


@pytest.mark.parametrize(
    "language,numeric,expected", [("rus+eng", True, "eng"), ("rus+eng", False, "rus+eng"), ("fra+rus", True, "fra+rus")]
)
def test_only_numerals_can_use_a_single_configured_pack(monkeypatch, language, numeric, expected):
    actual = []

    def run(args, **kw):
        actual.append(args[args.index("-l") + 1])
        return SimpleNamespace(returncode=0, stdout=b"header\n")

    monkeypatch.setattr(region_ocr.config, "load", lambda: dict(tesseract="test"))
    monkeypatch.setattr(region_ocr.config, "can_ocr", lambda cfg: True)
    monkeypatch.setattr(region_ocr.config, "tool_env", lambda cfg: {})
    monkeypatch.setattr(region_ocr.lang, "tesseract", lambda: language)
    monkeypatch.setattr(region_ocr.proc, "run", run)
    assert cell_ocr.batch([np.zeros((20, 20), dtype=np.uint8)], numeric=numeric) == ("checked", [None])
    assert actual == [expected]
