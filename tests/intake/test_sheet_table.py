# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Whole-sheet table evidence remains tied to the originating scale and printed borders."""

from types import SimpleNamespace

import numpy as np
import pytest

from assistant_x.intake.tools import region_ocr, sheet_table, sheet_spans


def grid():
    pix = np.full((1000, 600), 255, dtype=np.uint8)
    for y in (50, 75, 100, 125):
        pix[y : y + 2, 50:552] = 0
    for x in (50, 210, 380, 550):
        pix[50:127, x : x + 2] = 0
    pix[50:75, 380:382] = 255
    return SimpleNamespace(pixels=pix, region=(0, 0, 1, 1), dpi=220)


def test_short_table_preserves_merged_header_and_refuses_open_edge():
    scan = grid()
    result = dict(sheet=dict(boxes=[]), detail=dict(boxes=[([0.60, 0.08, 0.67, 0.09], "across")]))
    cells = sheet_table.locate(scan, result)
    assert len(cells) == 8 and [1, 2, 1, 3] in [c["bounds"] for c in cells]
    assert not any(c.get("detail") for c in cells)
    scan.pixels[82:92, 550:552] = 255
    assert [2, 3, 2, 3] not in [c["bounds"] for c in sheet_table.locate(scan, result)]
    scan.pixels[:] = 255
    assert not sheet_table.locate(scan, result)


def data():
    boxes = []
    cells = []

    def add(bounds, *readings):
        ids = []
        for x, y, text in readings:
            ids.append(len(boxes))
            boxes.append(([x, y, x + 0.05, y + 0.02], text))
        cells.append(dict(bounds=bounds, band=0, detail=ids, region=[0, 0.3, 1, 0.4]))

    add([1, 1, 2, 1], (0.1, 0.3, "Item"))
    add([1, 2, 1, 3], (0.4, 0.3, "Maximum power, VA"))
    add([2, 2, 2, 2], (0.4, 0.35, "(50-100) Hz"))
    add([2, 3, 2, 3], (0.7, 0.35, "(200-1000) Hz"))
    add([3, 1, 3, 1], (0.1, 0.44, "A1"), (0.1, 0.5, "B2"))
    add([3, 2, 3, 2], (0.4, 0.44, "15"), (0.4, 0.5, "12"))
    add([3, 3, 3, 3], (0.7, 0.44, "11"), (0.7, 0.5, "8"))
    item = dict(source=7, kind="number", units=[dict(source=2, text="Hz")], check_power=False, unit_conflict=False)
    return dict(detail=dict(boxes=boxes), spans=cells, links=dict(detail=dict(values=[item]))), item


def test_bind_uses_parent_unit_and_preserves_a_child_condition():
    result, item = data()
    sheet_table.bind(result, "detail")
    assert item["conditions"] == [2] and item["column_levels"] == [[1], [2]]
    assert item["units"] == [dict(source=1, text="VA")]
    assert item["row_keys"] == [5]
    assert "selected" not in item


def test_parent_cannot_jump_a_missing_boundary_or_a_different_band():
    result, item = data()
    result["spans"][1]["band"] = 1
    sheet_table.bind(result, "detail")
    assert item["column_levels"] == [[2]] and item["units"] == []
    assert result["spans"][1] not in sheet_spans.paths(result, "detail")(7)[2]


def test_an_identifier_is_not_a_source_of_amperes():
    result, item = data()
    result["detail"]["boxes"][1] = ([0.4, 0.3, 0.5, 0.32], "Length, m")
    result["detail"]["boxes"][2] = ([0.4, 0.35, 0.5, 0.37], "Design")
    result["detail"]["boxes"][5] = ([0.1, 0.5, 0.3, 0.52], "ABC(A)-2")
    sheet_table.bind(result, "detail")
    assert item["units"] == [dict(source=1, text="m")]
    assert "conditions" not in item


@pytest.mark.parametrize(
    "text",
    [
        "A/\u0447\u00b7\u043a\u0433",
        "\u0410\u00b7\u0447/\u043a\u0433",
        "\u0438\u043c\u043f/\u043a\u0412\u0442\u00b7\u0447",
        "\u0412\u0410",
    ],
)
def test_compound_units_preserve_the_source(text):
    assert sheet_table._measurements(text) == [text]


def test_two_scales_share_neither_tokens_nor_a_neighboring_subrow():
    result, item = data()
    result["detail"]["boxes"][5] = result["detail"]["boxes"][4]
    sheet_table.bind(result, "detail")
    assert not item.get("row_keys")


def test_check_reads_one_crop_without_replacing_either_scale(monkeypatch):
    scan = grid()
    scan.pixels[82:95, 80:87] = 0
    scan.pixels[82:95, 96:105] = 0
    r = dict(detail=dict(boxes=[]), sheet=dict(boxes=[]))
    r["spans"] = sheet_table.locate(scan, r)
    monkeypatch.setattr(region_ocr, "tesseract", lambda *a: ([(0, 0, 1, 1, "12")], "eng"))
    check = sheet_table.checks(scan, r, None)
    assert len(check) == 1 and check[0]["text"] == "12"
    assert not r["detail"]["boxes"] and not r["sheet"]["boxes"]


def test_units_that_are_unresolved_never_become_a_fragment():
    for text in ("\u0410/\u0447-\u043a\u0433", "\u043a\u0433/\u0410\u00b7\u0433\u043e\u0434"):
        assert not sheet_table._measurements(text)
    result, item = data()
    result["detail"]["boxes"][1] = (
        [0.4, 0.3, 0.5, 0.32],
        "rate, \u0438\u043c\u043f/\u043a\u0412\u0442\u0447, \u0438\u043c\u043f/\u043a\u0432\u0430\u0440\u0447",
    )
    sheet_table.bind(result, "detail")
    assert item["unit_conflict"] and not item["units"] and len(item["unit_candidates"]) == 2


def test_reading_a_long_dash_retains_the_original_uncertainty():
    from assistant_x.intake.tools import sheet_links

    boxes = [
        ([0.1, 0.1, 0.2, 0.14], "Voltage, V"),
        ([0.4, 0.1, 0.5, 0.14], "\u20142.1"),
        ([0.1, 0.2, 0.2, 0.24], "Voltage, V"),
        ([0.4, 0.2, 0.5, 0.24], "\u20143.1"),
    ]
    result = sheet_links.links(dict(region=[0, 0, 1, 1], detail=dict(boxes=boxes)), "detail")
    assert [a["source"] for a in result["values"] if a.get("sign_ambiguous")] == [1, 3]
