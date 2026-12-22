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
