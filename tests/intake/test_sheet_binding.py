# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from assistant_x.intake.tools import sheet_links


def at(x, y, text):
    return ([x - 0.025, y - 0.014, x + 0.025, y + 0.014], text)


def cell(r, c, *ids):
    return dict(bounds=[r, c, r, c], detail=list(ids), region=[0, (r - 1) * 0.1, 1, r * 0.1])


def read(words, spans=()):
    r = dict(region=[0, 0, 1, 1], detail=dict(boxes=words), spans=spans)
    return {v["source"]: v for v in sheet_links.links(r, "detail")["values"]}


def test_partial_description_in_a_value_cell_is_not_a_column_heading():
    words = [
        at(0.4, 0.05, "Container"),
        at(0.61, 0.05, "40F"),
        at(0.7, 0.05, "Dry"),
        at(0.4, 0.15, "Motor kW"),
        at(0.7, 0.15, "55"),
        at(0.7, 0.25, "15"),
    ]
    cells = [cell(1, 1, 0), cell(1, 2, 1, 2), cell(2, 1, 3), cell(2, 2, 4), cell(3, 2, 5)]
    v = read(words, cells)[4]
    assert not v["above"] and v["left"] == [3]
    assert v["units"] == [dict(source=3, text="kW")]


@pytest.mark.parametrize(
    "middle,caption,expected", [("600", "rating", True), ("200", "rating", False), ("600", "items", False)]
)
def test_class_child_needs_increasing_neighbors_and_group(middle, caption, expected):
    words = [
        at(0.5, 0.10, "class"),
        at(0.61, 0.1, caption),
        at(0.4, 0.14, "300"),
        at(0.5, 0.14, middle),
        at(0.6, 0.14, "900"),
        at(0.5, 0.2, "34"),
        at(0.5, 0.28, "61"),
    ]
    link = read(words)[6]
    assert (3 in link["above"]) == expected
    assert (3 in link["peers"]) != expected


def test_count_abbreviation_is_not_a_substring():
    unit = "\u0435\u0434"
    assert sheet_links._units(unit + ".") == [unit]
    assert not sheet_links._units("x" + unit)


def test_quantity_past_numbered_section_uses_adjacent_unit():
    words = [
        at(0.7, 0.05, "QTY"),
        at(0.48, 0.15, "1 Reservoir Pressure Maintenance (RPM) System"),
        at(0.7, 0.25, "3"),
        at(0.7, 0.35, "12"),
        at(0.78, 0.35, "meter"),
    ]
    section = cell(2, 1, 1)
    section["bounds"][3] = 4
    cells = [cell(1, 3, 0), section, cell(3, 3, 2), cell(4, 3, 3), cell(4, 4, 4)]
    v = read(words, cells)[3]
    assert v["above"] == [0] and v["units"] == [dict(source=4, text="meter")]
    assert sheet_links._units("Speed (RPM)") == ["RPM"]
    words[1] = at(0.48, 0.15, "Pressure 1.6 MPa")
    assert read(words, cells)[3]["above"] == [0]


def test_merged_column_does_not_turn_body_counts_into_headings():
    words = [at(0.6, 0.05, "QTY."), at(0.6, 0.15, "A/R"), at(0.6, 0.25, "2"), at(0.6, 0.35, "7"), at(0.68, 0.35, "EA")]
    cells = [cell(i + 1, 2, i) for i in range(4)]
    for c in cells:
        c["bounds"][3] = 3
    v = read(words, cells)[3]
    assert v["above"] == [0] and v["units"] == [dict(source=4, text="EA")]


def test_separate_amount_fragments_are_not_individual_prices():
    words = [
        at(0.2, 0.15, "Valve"),
        at(0.4, 0.15, "Piece"),
        at(0.6, 0.15, "123"),
        at(0.7, 0.15, "709.82"),
        at(0.7, 0.25, "225"),
    ]
    assert 3 not in read(words, [cell(2, 4, 2, 3)])
    assert 3 in read(words, [cell(2, 3, 2), cell(2, 4, 3)])


def test_cost_and_unit_count_remain_separate():
    words = [
        at(0.7, 0.05, "Price \u0440\u0443\u0431."),
        at(0.2, 0.15, "Valve"),
        at(0.4, 0.15, "Piece"),
        at(0.7, 0.15, "154"),
        at(0.7, 0.25, "230"),
    ]
    assert read(words)[3]["units"] == [dict(source=0, text="\u0440\u0443\u0431")]
    words[2] = at(0.4, 0.15, "K-T")
    words[0] = at(0.7, 0.05, "Count")
    words[1] = at(0.2, 0.15, "Valve 10 MPa")
    assert read(words, [cell(2, 1, 1), cell(2, 2, 2), cell(2, 3, 3)])[3]["units"] == [dict(source=2, text="K-T")]


@pytest.mark.parametrize("tail", ["000", "000.00"])
def test_unruled_total_fragment_is_not_a_reading_but_separate_cells_are(tail):
    words = [at(0.1, 0.1, "Total"), at(0.5, 0.1, "3500"), at(0.56, 0.1, "500"), at(0.62, 0.1, tail), at(0.56, 0.2, "210")]
    assert 2 not in read(words)
    assert 2 in read(words, [cell(1, 2, 1), cell(1, 3, 2), cell(1, 4, 3)])
    words[0] = at(0.1, 0.1, "Flow")
    assert 2 in read(words)


def test_tax_inclusive_total_does_not_inherit_a_net_column():
    rub = "\u0440\u0443\u0431"
    words = [
        at(0.7, 0.05, "Price per 1 \u0448\u0442., " + rub),
        at(0.7, 0.15, "900"),
        at(0.25, 0.25, "Total with 20%, " + rub),
        at(0.7, 0.25, "1 080"),
    ]
    v = read(words, [cell(1, 2, 0), cell(2, 2, 1), cell(3, 1, 2), cell(3, 2, 3)])
    assert v[1]["units"] == [dict(source=0, text=rub)]
    assert v[3]["units"] == [dict(source=2, text=rub)]
    assert not v[3]["above"] and not v[3]["header_path"]


def test_count_never_inherits_a_product_volume():
    words = [
        at(0.7, 0.05, "\u041a\u043e\u043b-\u0432\u043e"),
        at(0.2, 0.15, "Tank 50 m3"),
        at(0.7, 0.15, "12"),
        at(0.7, 0.25, "1"),
    ]
    assert not read(words)[2]["units"]
    assert sheet_links._units("\u0428\u0422.") == ["\u0428\u0422"]
    assert sheet_links._units("90%") == ["%"]


def test_gross_row_keeps_separate_currency_without_net_header():
    vat = "\u041d\u0414\u0421"
    words = [
        at(0.7, 0.05, "\u0431\u0435\u0437 " + vat),
        at(0.7, 0.1, "\u0440\u0443\u0431."),
        at(0.7, 0.15, "300"),
        at(0.2, 0.2, "\u0441 " + vat),
        at(0.7, 0.2, "360"),
    ]
    assert read(words)[4]["above"] == [1]


def test_flow_unit_on_right_requires_flow_label_and_proximity():
    words = [
        at(0.2, 0.15, "Flow"),
        at(0.5, 0.15, "57.76"),
        at(0.533, 0.15, "|"),
        at(0.56, 0.15, "kg/h"),
        at(0.5, 0.25, "31.4"),
    ]
    assert read(words)[1]["units"] == [dict(source=3, text="kg/h")]
    words[3] = at(0.75, 0.15, "kg/h")
    assert not read(words)[1]["units"]


def test_numbered_option_above_a_split_rate_is_the_heading():
    words = [
        at(0.6, 0.05, "Option"),
        at(0.68, 0.05, "2"),
        at(0.6, 0.15, "8"),
        at(0.68, 0.15, "000 m3/h"),
        at(0.25, 0.25, "Water"),
        at(0.65, 0.25, "90%"),
    ]
    v = read(words, [cell(1, 2, 0, 1), cell(2, 2, 2, 3), cell(3, 1, 4), cell(3, 2, 5)])[5]
    assert v["above"] == [0, 1] and v["units"] == [dict(source=5, text="%")]
