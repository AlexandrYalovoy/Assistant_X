# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import numpy as np
import pytest

from assistant_x.intake.tools import sheet_links, sheet_witness


def point(x, y, text):
    return ([x - 0.05, y - 0.015, x + 0.05, y + 0.015], text)


def run(*words):
    return sheet_links.links(dict(region=[0, 0, 1, 1], detail=dict(boxes=words)), "detail")["values"]


@pytest.mark.parametrize("suffix,joined", [("Pump,", True), ("Pump", False), ("100,", False)])
def test_wrapping_requires_a_continuation_and_no_previous_reading(suffix, joined):
    links = run(
        point(0.15, 0.1, suffix),
        point(0.15, 0.14, "kW"),
        point(0.4, 0.14, "30"),
        point(0.6, 0.14, "40"),
        point(0.8, 0.14, "50"),
        point(0.6, 0.23, "20"),
    )
    value = next(v for v in links if v["source"] == 3)
    assert (0 in value["left"]) == joined


@pytest.mark.parametrize("interruption", [False, True])
def test_percent_group_cannot_span_a_section_change(interruption):
    links = run(
        point(0.2, 0.05, "Composition, %:"),
        point(0.2, 0.10, "First"),
        point(0.7, 0.1, "1"),
        point(0.2, 0.15, "Second"),
        point(0.7, 0.15, "stop" if interruption else "3"),
        point(0.2, 0.2, "Third"),
        point(0.7, 0.2, "5"),
        point(0.7, 0.25, "7"),
    )
    value = next(v for v in links if v["source"] == 6)
    assert bool(value.get("group")) != interruption


def test_year_key_requires_the_header_and_stays_out_of_the_label():
    for header in ("Year", "Count"):
        links = run(
            point(0.15, 0.08, header),
            point(0.15, 0.15, "1995"),
            point(0.4, 0.15, "Test"),
            point(0.7, 0.15, "25"),
            point(0.15, 0.22, "1996"),
            point(0.4, 0.22, "Item"),
            point(0.7, 0.22, "21"),
        )
        value = next(v for v in links if v["source"] == 6)
        assert value.get("row_keys", []) == ([4] if header == "Year" else [])
        assert value["left"] == [5]


def test_notation_is_not_an_unsigned_reading():
    (link,) = run(point(0.2, 0.2, "Capacity"), point(0.6, 0.2, "Q-500 m3/h"))
    assert link["sign_ambiguous"] and link["kind"] == "notation"
    assert "value" not in link


def test_untrusted_text_cannot_change_power_or_supply_a_new_value(monkeypatch):
    words = [point(0.15, 0.2, "m2/kg"), point(0.35, 0.2, "M3/\u0447"), point(0.7, 0.2, "18")]
    lines = [([0.15, 0.2], "m3/kg", False), ([0.7, 0.2], "13", False), ([0.35, 0.2], "m2/h", False)]
    monkeypatch.setattr(sheet_witness, "_native", lambda *_: lines)
    link = dict(left=[0], above=[1])
    r = dict(detail=dict(boxes=words), links=dict(detail=dict(values=[link])), region=[0, 0, 1, 1])
    sheet_witness.attach(None, None, r)
    assert link["witnesses"] == [dict(source=1, basis="mixed_script", text="\u043c3/\u0447")]
    assert words[0][1] == "m2/kg" and words[2][1] == "18"


def test_vertical_text_is_bound_to_a_single_column(monkeypatch):
    words = [point(0.15, 0.7, "15"), point(0.45, 0.7, "12")]
    lines = [([0.42, 0.12], "Watts", True), ([0.72, 0.12], "Other", True)]
    monkeypatch.setattr(sheet_witness, "_native", lambda *_: lines)
    link = dict(left=[], above=[], bounds=[2, 2, 2, 2])
    spans = [dict(bounds=[1, 2, 1, 2], region=[0.3, 0, 0.6, 0.4]), dict(bounds=[2, 1, 2, 1], detail=[0])]
    r = dict(detail=dict(boxes=words), links=dict(detail=dict(values=[link])), region=[0, 0, 1, 1], spans=spans)
    sheet_witness.attach(None, None, r)
    assert link["witnesses"] == [dict(bounds=[1, 2, 1, 2], basis="pdf_vertical", text="Watts")]
    assert link["row_keys"] == [0]


def test_degree_requires_a_closed_ring():
    arr = np.full((64, 60), 255, dtype=np.uint8)
    arr[5:17, 7:19] = 0
    arr[7:15, 9:17] = 255
    scan = SimpleNamespace(pixels=arr, region=[0, 0, 1, 1])
    assert sheet_witness._degree(scan, scan.region)
    arr[6:12, 7:12] = 255
    assert not sheet_witness._degree(scan, scan.region)


def test_clipped_unit_can_support_a_repeated_total_but_cannot_add_an_outside_value():
    boxes = [
        point(0.7, 0.21, "(kg)"),
        point(0.7, 0.16, "1330000000"),
        point(0.7, 0.37, "1330000000"),
        point(0.2, 0.58, "Total"),
        point(0.7, 0.58, "1330000000"),
    ]
    r = dict(region=[0, 0.2, 1, 1], sheet=dict(boxes=boxes))
    links = sheet_links.links(r, "sheet")["values"]
    last = next(v for v in links if v["source"] == 4)
    assert last["units"] == [dict(source=0, text="kg")]
    assert all(v["source"] != 1 for v in links)


@pytest.mark.parametrize("prefix,expected", [("at", []), ("Rated,", ["V"]), ("for", ["V"])])
def test_condition_variable_is_not_a_voltage_unit(prefix, expected):
    # The separate voltage token in a different row is still relevant.
    end = 0.33 if prefix != "for" else 0.43
    tokens = [sheet_links._Token(i, b, t) for i, (b, t) in enumerate([point(0.2, 0.33, prefix), point(0.4, end, "V")])]
    assert [w["text"] for w in sheet_links._unit_sources(tokens)] == expected


def test_damaged_exponent_is_not_returned_as_a_linear_unit():
    for suffix in ("\u201c", "\u2019", "?"):
        assert sheet_links._units("kg/m" + suffix + ",") == []
    assert sheet_links._units("kg/m,") == ["kg/m"]


def test_options_remain_separate_from_literals():
    link = dict(units=[], witnesses=[dict(bounds=[1, 2, 1, 2], basis="pdf_vertical", text="Power, k W")], script_review=[3])
    digits = {3: dict(kind="power", suggestion="m3/kg", status="conflict")}
    assert [w["text"] for w in sheet_witness._options(link, digits)] == ["kW", "m3/kg"]
    assert not link["units"]
