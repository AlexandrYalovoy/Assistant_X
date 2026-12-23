# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Formula geometry is supplementary evidence, never a reconstructed answer."""

import numpy as np
import pymupdf as fitz

from assistant_x.intake.tools import formula_marks as marks, ocr_compare


def test_displaced_digits_share_a_base_but_not_a_baseline():
    with fitz.open() as doc:
        page = doc.new_page(width=160, height=96)
        for pos, c, size in [((12, 65), "X", 52), ((54, 40), "2", 32), ((54, 81), "4", 32)]:
            page.insert_text(pos, c, fontsize=size, fontname="tiro")
        pix = page.get_pixmap(colorspace=fitz.csGRAY)
        pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(96, 160)
    result = marks.inspect(pixels)
    assert {(p["kind"], p["digit"]) for p in result["marks"]} == {("raised", "2"), ("lowered", "4")}
    assert result["marks"][0]["base"] == result["marks"][1]["base"]
    assert not list(marks._indices([(1, 10, 20, 45), (23, 11, 34, 44)], [None, "2"]))


def test_fraction_separates_signed_power_from_numerator(monkeypatch):
    image = np.full((120, 150), 255, dtype=np.uint8)
    image[12:35, 25:46] = image[12:35, 87:110] = 0
    image[48:50, 10:133] = 0
    image[72:108, 25:36] = 0
    image[72:108, 42:63] = 0
    image[75:105, 45:60] = 255
    image[73:75, 70:82] = 0
    image[61:82, 87:100] = 0
    monkeypatch.setattr(
        marks.sheet_scripts, "_digit", lambda glyph: {(36, 11): "1", (36, 21): "0", (21, 13): "5"}.get(glyph.shape)
    )
    found = marks.inspect(image)["marks"]
    assert [p["kind"] for p in found] == ["fraction_bar", "negative_power"]
    assert found[1]["digit"] == "5" and found[1]["sign"] == (70, 73, 82, 75)
    extra = image.copy()
    extra[61:82, 103:114] = 0
    assert not any(m["kind"] == "negative_power" for m in marks.inspect(extra)["marks"])
    image[73:75, 70:82] = 255
    image[90:92, 70:82] = 0
    assert not any(m["kind"] == "negative_power" for m in marks.inspect(image)["marks"])
    image[:40] = 255
    assert not any(m["kind"] == "fraction_bar" for m in marks.inspect(image)["marks"])


def test_complex_or_empty_image_has_no_inferred_digits():
    assert marks.inspect(np.zeros((210, 210), dtype=np.uint8)) == dict(status="limit", marks=[])
    image = np.full((80, 80), 255, dtype=np.uint8)
    assert marks.inspect(image)["marks"] == []
    image[::4, ::4] = 0
    assert marks.inspect(image)["status"] == "limit"
    assert marks._components(np.eye(6, dtype=bool)) == [(0, 0, 6, 6)]


def test_formula_preserves_pixels_and_rejects_even_unanimous_selection(tmp_path, monkeypatch):
    path = tmp_path / "formula.pdf"
    with fitz.open() as doc:
        page = doc.new_page(width=120, height=46)
        page.insert_text((32, 28), "X")
        page.draw_line((0, 2), (120, 2), width=1)
        doc.save(path)
    monkeypatch.setattr(ocr_compare.region_ocr, "tesseract", lambda *_: ([(0, 0, 1, 1, "X2")], "eng"))

    def gpu(items):
        assert "field" not in items[0]
        return [dict(id=items[0]["id"], text="X2", confidence=1.0)]

    row = ocr_compare.review(path, 1, [[0, 0, 1, 1]], "compare", gpu, inspect="formula")["lines"][0]
    assert row["inspection"]["original_sha256"] == row["cpu"]["image_sha256"]
    assert row["inspection"]["formula"]["status"] == "review_required"
    assert row["state"] == "agreement" and row["selected"] is None
