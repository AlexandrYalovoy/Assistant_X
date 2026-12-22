# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import numpy as np
import pymupdf as fitz
import pytest

from assistant_x.intake.tools import sheet_links, sheet_scripts


def draw(*chunks):
    with fitz.open() as doc:
        page = doc.new_page(width=230, height=120)
        for x, y, text, size in chunks:
            page.insert_text((x, y), text, fontsize=size)
        pix = page.get_pixmap(colorspace=fitz.csGRAY)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(120, 230)
    return SimpleNamespace(pixels=img, region=[0, 0, 1, 1])


@pytest.mark.parametrize(
    "actual,raw,status",
    [
        ("2", "m2/kg", "consistent"),
        ("3", "m\u00b3/kg", "consistent"),
        ("3", "m2/kg", "conflict"),
        ("2", "m3/kg", "conflict"),
        ("3", "m/kg", "conflict"),
    ],
)
def test_raised_digit_survives_clipped_word_without_overwriting_it(actual, raw, status):
    scan = draw((12, 90, "m", 50), (60, 58, actual, 32), (86, 90, "/kg", 48))
    box = [0.02, 0.37, 0.85, 0.86]
    words = [(box, raw)]
    (check,) = sheet_scripts.read(scan, words)
    assert check["suggestion"] == "m" + actual + "/kg"
    assert check["status"] == status and check["symbols"][0]["region"][1] < box[1]
    assert words == [(box, raw)]


def test_lowered_digits_must_be_complete_and_in_order():
    scan = draw((10, 72, "C", 52), (56, 84, "4", 32), (87, 72, "H", 52), (134, 84, "10", 32))
    (check,) = sheet_scripts.read(scan, [([0, 0.15, 1, 0.8], "C4H19")])
    assert check["status"] == "conflict" and check["suggestion"] == "C\u2084H\u2081\u2080"
    assert [a["digit"] for a in check["symbols"]] == list("410")


@pytest.mark.parametrize("raw", ["m3/kg", "CH4", "CH,", "CO2", "C-12", "1.23", "H2O"])
def test_flat_digits_and_missing_bases_are_not_displaced(raw):
    scan = draw((10, 80, raw, 40))
    assert not sheet_scripts.read(scan, [([0, 0.25, 1, 0.9], raw)])


def test_disagreement_marks_the_related_unit_for_review():
    words = [([0.45, 0.10, 0.55, 0.16], "m2/kg"), ([0.46, 0.21, 0.54, 0.28], "1.2"), ([0.46, 0.31, 0.54, 0.38], "2.4")]
    script = dict(source=0, kind="power", suggestion="m3/kg", status="conflict")
    result = dict(region=[0, 0, 1, 1], detail=dict(boxes=words, script_review=[script]))
    item = sheet_links.links(result, "detail")["values"][0]
    assert item["unit_conflict"] and item["script_review"] == [0]
    assert item["units"] == [dict(source=0, text="m2/kg")]
