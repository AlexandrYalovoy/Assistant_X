# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import pytest

from assistant_x.intake.tools import sheet_links


def word(x, y, text):
    return ([x - 0.03, y - 0.01, x + 0.03, y + 0.01], text)


def table(*tokens, signs=()):
    return dict(region=[0, 0, 1, 1], detail=dict(boxes=tokens, sign_review=signs))


def test_literal_pressure_units_and_independent_header():
    r = table(
        word(0.6, 0.1, "Outlet"),
        word(0.25, 0.2, "Pressure"),
        word(0.4, 0.2, "MPa"),
        word(0.6, 0.2, "-0.15"),
        word(0.6, 0.3, "-0.12"),
        word(0.8, 0.2, "20"),
    )
    value = sheet_links.links(r, "detail")["values"][0]
    assert value["source"] == 3 and value["peers"] == [4]
    assert value["above"] == [0] and value["left"] == [1, 2]
    assert value["units"] == [dict(source=2, text="MPa")]


def test_power_conflict_and_missing_rules_are_review_only():
    r = table(word(0.7, 0.1, "m\u00b2/kg"), word(0.3, 0.2, "Volume, m3/kg"), word(0.7, 0.2, "0.12"), word(0.7, 0.3, "0.13"))
    result = sheet_links.links(r, "detail")
    v = result["values"][0]
    assert result["status"] == "review_required" and "cell_map" not in r
    assert v["unit_conflict"] and v["check_power"]
    assert [a["text"] for a in v["units"]] == ["m3/kg", "m\u00b2/kg"]


def test_numbers_are_not_labels_and_a_zero_lookalike_is_not_a_heading():
    r = table(
        word(0.7, 0.1, "Depth"),
        word(0.7, 0.14, "(m)"),
        word(0.7, 0.2, "O"),
        word(0.4, 0.26, "--0.08"),
        word(0.7, 0.26, "100"),
        word(0.7, 0.33, "125"),
    )
    v = sheet_links.links(r, "detail")["values"][0]
    assert v["above"] == [0, 1] and not v["left"]


@pytest.mark.parametrize("neighbor", [word(0.6, 0.2, "64"), word(0.5, 0.8, "76"), word(0.5, 0.2, "description")])
def test_no_alignment_or_isolated_number(neighbor):
    assert not sheet_links.links(table(word(0.5, 0.1, "12"), neighbor), "detail")["values"]


def test_cannot_turn_a_detached_minus_into_a_positive_value():
    t = table(word(0.338, 0.1, "-"), word(0.4, 0.1, "37"), word(0.4, 0.2, "45"))
    assert all(v["source"] != 1 for v in sheet_links.links(t, "detail")["values"])


@pytest.mark.parametrize("native,agree", [("\u00b112", True), ("+12", False), ("untrusted", False)])
def test_pdf_text_can_corroborate_but_cannot_replace_an_ocr_word(native, agree):
    box = word(0.5, 0.2, "+12")
    signs = [dict(region=box[0], text="+12", suggestion="\u00b112")]
    r = table(box, word(0.5, 0.3, "+14"), signs=signs)
    page = SimpleNamespace(
        rotation=0, rect=SimpleNamespace(width=100, height=100), get_text=lambda *a, **k: [(47, 19, 53, 21, native)]
    )
    sheet_links.corroborate(page, r)
    link = sheet_links.links(r, "detail")["values"][0]
    assert link["sign_review"] == 0 and signs[0]["pdf_word_agrees"] is agree
    assert r["detail"]["boxes"][0][1] == "+12" and signs[0]["suggestion"] == "\u00b112"


def test_title_above_grid_is_not_a_value():
    r = table(word(0.5, 0.16, "Manufacturing specification"), word(0.2, 0.23, "Diameter"))
    r["cell_map"] = dict(cells=[dict(region=[0, 0.2, 1, 0.4])])
    data = sheet_links.links(r, "detail")
    assert data["titles"] == [[0]] and not data["values"]


def test_dense_inputs_report_a_limit(monkeypatch):
    monkeypatch.setattr(sheet_links, "MAX_WORDS", 1)
    r = table(word(0.4, 0.1, "12"), word(0.4, 0.2, "13"))
    assert sheet_links.links(r, "detail")["status"] == "limit"


def test_mixed_column_needs_units_and_an_explicit_descriptor():
    r = table(word(0.15, 0.1, "Density"), word(0.3, 0.1, "kg/m3"), word(0.78, 0.1, "1250"))
    (v,) = sheet_links.links(r, "detail")["values"]
    assert v["left"] == [0, 1] and v["basis"] == "label_unit" and v["check_power"]
    assert not sheet_links.links(table(word(0.3, 0.1, "kg/m3"), word(0.78, 0.1, "1250")), "detail")["values"]


def test_wrapped_descriptor_does_not_take_unit_from_next_measurement():
    row = [word(0.15, 0.1, "Daily"), word(0.78, 0.1, "42"), word(0.15, 0.125, "production, m3/day")]
    (v,) = sheet_links.links(table(*row), "detail")["values"]
    assert v["continuation"] == [2] and v["units"] == [dict(source=2, text="m3/day")]
    many = sheet_links.links(table(*row, word(0.78, 0.125, "14")), "detail")["values"]
    assert not many[0]["continuation"] and not many[0]["units"]


def test_tags_share_a_label_without_using_each_other_as_labels():
    rows = [
        word(0.15, 0.1, "Gauge"),
        word(0.48, 0.11, "PT-103"),
        word(0.7, 0.11, "PT-104"),
        word(0.48, 0.18, "TT-107"),
        word(0.7, 0.18, "TT-108"),
    ]
    a, b, *_ = sheet_links.links(table(*rows), "detail")["values"]
    assert a["kind"] == b["kind"] == "tag" and a["left"] == b["left"] == [0]


def test_named_tolerance_keeps_both_signs_and_heading():
    data = table(word(0.5, 0.1, "Diameter mm"), word(0.5, 0.2, "d=100\u00b12.5"))
    (v,) = sheet_links.links(data, "detail")["values"]
    assert v["kind"] == "tolerance" and v["above"] == [0] and v["units"] == [dict(source=0, text="mm")]
    assert not sheet_links._units("m`/t")


def test_neighboring_table_measurement_breaks_label_chain():
    r = table(
        word(0.10, 0.1, "Torque"), word(0.23, 0.1, "30 N-m"), word(0.4, 0.1, "Critical speed"), word(0.7, 0.1, "200 RPM")
    )
    (v,) = sheet_links.links(r, "detail")["values"]
    assert v["left"] == [2] and v["units"] == [dict(source=3, text="RPM")]


def test_dual_system_values_keep_the_bracketed_unit_attached():
    r = table(word(0.1, 0.1, "Weight"), word(0.3, 0.1, "22 lb [10 kg]"), word(0.52, 0.1, "44 lb [20 kg]"))
    _, v = sheet_links.links(r, "detail")["values"]
    assert v["source"] == 2 and v["left"] == [0] and v["secondary"] == dict(value="20", unit="kg")
    assert not sheet_links.links(table(word(0.1, 0.1, "Weight"), word(0.4, 0.1, "44 lb [20 unknown]")), "detail")["values"]


def test_numeric_ranges_do_not_become_headings():
    r = table(word(0.6, 0.1, "0 to 100"), word(0.6, 0.2, "15"), word(0.6, 0.3, "20"))
    assert not sheet_links.links(r, "detail")["values"][0]["above"]


@pytest.mark.parametrize("value", ["type A", "model V", "variant \u0412", "class \u0410"])
def test_variant_letters_are_not_electrical_units(value):
    assert not sheet_links._units(value)
    assert sheet_links._units("Voltage, V") == ["V"]


def test_column_can_pass_broken_groups_without_accepting_them():
    r = table(word(0.6, 0.1, "120"), word(0.6, 0.15, "1000 220.00"), word(0.6, 0.20, "1 200 340.00"))
    values = sheet_links.links(r, "detail")["values"]
    assert [v["source"] for v in values] == [0, 2]


def test_centered_unit_on_next_line():
    r = table(([0.02, 0.08, 0.23, 0.1], "Production"), word(0.6, 0.09, "500"), word(0.125, 0.12, "rate, m3/day"))
    (v,) = sheet_links.links(r, "detail")["values"]
    assert v["continuation"] == [2] and v["units"][0]["text"] == "m3/day"


def test_slanted_descriptor_cannot_cross_the_previous_measurement():
    edge = word(0.5, 0.1, "Flow rate, m3/day")
    r = table(word(0.1, 0.09, "1"), edge, word(0.8, 0.109, "200"), word(0.8, 0.15, "300"))
    assert sheet_links.links(r, "detail")["values"][0]["left"] == [1]
    r["detail"]["boxes"] += (word(0.8, 0.1, "130"),)
    assert not any(v["source"] == 2 and v["left"] for v in sheet_links.links(r, "detail")["values"])


@pytest.mark.parametrize("gap,expected", [(0.07, [0, 1]), (0.16, [])])
def test_panel_rating_stays_with_its_name_and_does_not_supply_the_unit(gap, expected):
    r = table(
        word(0.1, 0.2, "MCC"),
        word(0.1 + gap, 0.2, "6kV"),
        word(0.7, 0.1, "kW"),
        word(0.7, 0.2, "408.10"),
        word(0.7, 0.3, "125.00"),
    )
    v = sheet_links.links(r, "detail")["values"][0]
    assert v["left"] == expected
    assert v["units"] == [dict(source=2, text="kW")]
