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


@pytest.mark.parametrize("slope", [-0.04, 0.04])
def test_shallow_tilt_preserves_a_merged_header_and_uses_original_coordinates(slope):
    scan = grid()
    y, x = np.indices(scan.pixels.shape)
    a = np.rint(x - (y - 500) * slope).astype(int)
    b = np.rint(y + (x - 300) * slope).astype(int)
    scan.pixels = scan.pixels[b.clip(0, 999), a.clip(0, 599)]
    result = dict(sheet=dict(boxes=[]), detail=dict(boxes=[([0.13, 0.083 + 0.21 * slope, 0.16, 0.092 + 0.21 * slope], "3")]))
    cells = sheet_table.locate(scan, result)
    assert any(c.get("slope") and c["bounds"] == [1, 2, 1, 3] for c in cells)
    assert [c["bounds"] for c in cells if c.get("detail")] == [[2, 1, 2, 1]]
    scan.pixels[:, 170:] = 255
    assert not sheet_table.locate(scan, result)


def test_horizontal_padding_is_not_part_of_a_thick_stroke():
    scan = grid()
    scan.pixels[75:82, 50:552] = 0
    cells = sheet_table.locate(scan, dict(sheet={}, detail={}))
    cell = next(c for c in cells if c["bounds"] == [2, 1, 2, 1])
    assert cell["region"][1:4:2] == [0.082, 0.1]


def test_wrapped_conditions_need_one_item_per_numeric_baseline():
    boxes = [
        ([0.1, 0.1, 0.3, 0.13], "Installation:"),
        ([0.1, 0.15, 0.3, 0.18], "- Metal"),
        ([0.1, 0.19, 0.3, 0.22], "with cover"),
        ([0.1, 0.23, 0.3, 0.26], "- Wood"),
        ([0.4, 0.15, 0.5, 0.18], "2"),
        ([0.4, 0.23, 0.5, 0.26], "3"),
    ]
    label = sheet_table._row_label
    assert label(range(4), [4, 5], boxes, 4) == [0, 1, 2]
    assert label(range(4), [4, 5], boxes, 5) == [0, 3]
    assert label(range(4), [4], boxes, 4) == []
    boxes[5] = ([0.4, 0.19, 0.5, 0.22], "3")
    assert label(range(4), [4, 5], boxes, 4) == []


def test_split_row_caption_and_condition_units_are_independent():
    result, item = data()
    result["spans"][3]["detail"] = [4, 5]
    boxes = result["detail"]["boxes"]
    boxes[4] = ([0.1, 0.45, 0.2, 0.47], "Current,")
    boxes[5] = ([0.21, 0.45, 0.25, 0.47], "A")
    sheet_table.bind(result, "detail")
    assert item["row_keys"] == [4, 5]
    assert item["units"] == [dict(source=1, text="VA")]
    assert item["condition_units"] == [dict(source=2, text="Hz")]


def test_numeric_axis_needs_a_matching_column_and_two_explicit_units():
    boxes = [
        ([0.1, 0.13, 0.61, 0.16], "Load, kg at length L mm"),
        ([0.11, 0.18, 0.19, 0.2], "100"),
        ([0.31, 0.18, 0.39, 0.2], "200"),
        ([0.51, 0.18, 0.59, 0.2], "300"),
    ]
    cells = [dict(region=[x, 0.17, x + 0.19, 0.21], bounds=[1, i, 1, i]) for i, x in enumerate((0.1, 0.3, 0.5), 1)]
    target = dict(region=[0.3, 0.32, 0.49, 0.35], bounds=[3, 2, 3, 2])
    axis = sheet_table._condition_axis(cells, target, boxes)
    assert axis["conditions"] == [2] and axis["units"] == [dict(source=0, text="kg")]
    assert axis["condition_units"] == [dict(source=0, text="mm")]
    assert not sheet_table._condition_axis(cells, target, boxes[:-1])
    boxes[0] = (boxes[0][0], "Load, kg or length L mm")
    assert not sheet_table._condition_axis(cells, target, boxes)


def test_stacked_setpoints_require_matching_labels_and_spacing():
    boxes = [
        ([0.1, 0.10, 0.4, 0.12], "Output, kW"),
        ([0.1, 0.14, 0.4, 0.16], "p 1.0 MPa"),
        ([0.1, 0.18, 0.4, 0.20], "p 2.0 MPa"),
        ([0.1, 0.22, 0.4, 0.24], "p 3.0 MPa"),
        ([0.55, 0.13, 0.61, 0.15], "11"),
        ([0.55, 0.17, 0.61, 0.19], "22"),
        ([0.55, 0.21, 0.61, 0.23], "33"),
    ]
    match = sheet_table._series
    result = match(range(4), range(4, 7), boxes, 5)
    assert result["row_keys"] == [0, 2] and result["conditions"] == [2]
    assert result["units"] == [dict(source=0, text="kW")]
    assert result["condition_units"] == [dict(source=2, text="MPa")]
    assert not match(range(4), [4, 6], boxes, 6)
    boxes[3] = (boxes[3][0], "q 3.0 MPa")
    assert not match(range(4), range(4, 7), boxes, 6)
    boxes[3] = ([0.1, 0.28, 0.4, 0.30], "p 3.0 MPa")
    assert not match(range(4), range(4, 7), boxes, 6)


@pytest.mark.parametrize("name,unit,above", [("A", "A", True), ("Zone, V-23", "V", False), ("Q, m/h", "m/h", False)])
def test_class_tag_and_ambiguous_power_remain_reviewable(name, unit, above):
    boxes = [([0.1, 0.1, 0.25, 0.13], name), ([0.4, 0.15, 0.45, 0.18], "12")]
    item = dict(source=1, above=[0] if above else [], left=[] if above else [0], units=[dict(source=0, text=unit)])
    sheet_table._screen_context(item, boxes, {})
    assert not item["units"] and item["unscoped_units"] == [dict(source=0, text=unit)]


def test_unruled_spread_does_not_take_a_unit_from_the_other_page():
    boxes = [([0.05, 0.1, 0.2, 0.13], "Length, mm"), ([0.56, 0.1, 0.72, 0.13], "Speed, m/h"), ([0.9, 0.1, 0.96, 0.13], "47")]
    item = dict(source=2, left=[0, 1], units=[dict(source=0, text="mm"), dict(source=1, text="m/h")])
    sheet_table._screen_context(item, boxes, {})
    assert item["left"] == [1] and item["units"] == [dict(source=1, text="m/h")]


def test_parameter_scale_is_independent_of_pressure_and_nominal_size():
    boxes = []
    cells = []

    def add(row, col, name, stop=None):
        x, y = col / 6, row / 5
        boxes.append(([x, y, x + 0.1, y + 0.04], name))
        cells.append(dict(bounds=[row, col, row, stop or col], detail=[len(boxes) - 1], region=boxes[-1][0], band=0))

    add(1, 2, "Operating pressure, 5 MPa", 4)
    add(2, 1, "Size DN, mm")
    for j in range(2, 5):
        add(2, j, str(20 * j))
    add(3, 1, "Outside diameter, mm")
    add(3, 3, "75")
    item = dict(
        source=6,
        kind="number",
        units=[dict(source=0, text="MPa"), dict(source=5, text="mm")],
        unit_conflict=True,
        check_power=False,
    )
    result = dict(detail=dict(boxes=boxes), spans=cells, links=dict(detail=dict(values=[item])))
    sheet_table.bind(result, "detail")
    assert item["conditions"] == [0, 1, 3]
    assert item["condition_units"] == [dict(source=0, text="MPa")]
    assert item["units"] == [dict(source=5, text="mm")] and not item["unit_conflict"]
    boxes[2] = (boxes[2][0], "60")
    assert not sheet_table._subheading(cells, cells[0], cells[-1], "detail", boxes)


def test_damaged_frequency_suffix_cannot_assign_the_row_unit_to_power():
    result, item = data()
    result["spans"][3]["detail"] = [4]
    boxes = result["detail"]["boxes"]
    boxes[4] = ([0.1, 0.45, 0.2, 0.47], "Current, A")
    boxes[2] = ([0.4, 0.35, 0.5, 0.37], "(50-100) H")
    sheet_table.bind(result, "detail")
    assert item["units"] == [dict(source=1, text="VA")]
    assert "condition_units" not in item
