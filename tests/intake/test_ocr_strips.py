# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import base64
import numpy as np
import pymupdf as fitz
import pytest

from assistant_x.intake.tools import ocr_strips as strips


def page():
    gray = np.arange(4000, dtype=np.uint8).reshape(40, 100)
    lines = [dict(text=t, confidence=0.75, box=[10, i * 20 + 2, 62, i * 20 + 17]) for i, t in enumerate(["3.,2", "25"])]
    return strips.prepare(gray, "3,2 2,5", dict(lines=lines, rotation=90))


def test_selected_strips_match_their_original_rectangles_and_orientation(monkeypatch):
    result, data = page()

    def engine(png, dpi, psm):
        assert (dpi, psm) == (300, 6)
        assert fitz.Pixmap(png).height == 160
        return [(0, 0.05, 0.5, 0.4, "3,2"), (0.01, 0.6, 0.9, 0.93, "2,5")], "eng"

    monkeypatch.setattr(strips.region_ocr, "tesseract", engine)
    out = strips.confirm(result, data)
    a, b = out["checks"]
    assert out["indexed"] == "3,2 2,5"
    assert a["state"] == "conflict" and b["state"] == "scale"
    image = fitz.Pixmap(base64.b64decode(a["image"]))
    assert (image.width, image.height) == (19, 56)
    assert image.samples[0] == (18 * 100 + 8) % 256
    assert b["cpu_normalized"] == "2.5"


def test_no_reading_can_cross_boundaries(monkeypatch):
    monkeypatch.setattr(strips.region_ocr, "tesseract", lambda *a: ([(0, 0.25, 0.9, 0.6, "wrong")], "eng"))
    out = strips.confirm(*page())
    assert all(i["state"] == "ambiguous" and not i["cpu"] for i in out["checks"])


def test_skips_clear_pages_and_preserves_candidates_on_failure(monkeypatch):
    def fail(*args):
        raise RuntimeError

    monkeypatch.setattr(strips.region_ocr, "tesseract", fail)
    out = strips.confirm(*page())
    assert out["status"] == "cpu_unavailable" and out["gpu"]["lines"][1]["text"] == "25"
    gray = np.zeros((40, 40), np.uint8)
    assert strips.confirm(*strips.prepare(gray, "", dict(lines=[])))["status"] == "no_checks"
    with pytest.raises(ValueError):
        strips.prepare(gray, "", dict(lines=[], rotation=37))


def test_smaller_raised_glyph_requires_visual_review_even_if_both_engines_agree():
    mask = np.full((48, 120), 180, np.uint8)
    for x in (10, 30, 50, 70):
        mask[9:37, x : x + 9] = 100
    mask[9:21, 87:93] = 100
    mask[41, :] = 40
    image = strips.enhance(mask)
    assert strips.raised_suffix(image)
    assert mask[41, 0] == 40
    mask[21:37, 87:93] = 100
    assert not strips.raised_suffix(strips.enhance(mask))
    assert not strips.raised_suffix(np.zeros((8, 8), dtype=np.uint8))
