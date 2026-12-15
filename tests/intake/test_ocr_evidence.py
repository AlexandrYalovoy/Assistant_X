# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from assistant_x.intake.tools import ocr_evidence as ev


def test_technical_spelling_is_conservative():
    assert ev.compare("4,0 mg/dm\u00b3", "4.0 mg/dm3") == "format"
    assert ev.compare("0,005", "0.005") == "conflict"
    assert ev.compare("1,000", "1.000") == "conflict"
    assert ev.compare("m\u00b2", "m2") == "conflict"
    assert ev.compare("-3.2", "3.2") == "conflict"
    assert ev.compare("3.,2", "3,2") == "conflict"
    assert ev.compare("2,7", "27") == ev.compare("27", "2,7") == "scale"
    assert ev.compare("51", "51") == "same"
    assert ev.compare("51", "") == "unread"
    assert ev.normalized("A3,2 / 3,2 mm") == "A3,2 / 3.2 mm"


def test_compound_units_only_equate_explicit_square_and_cube_spellings():
    for text in (
        "kg/m3",
        "m2/g",
        "Nm3/h",
        "mg/dm3",
        "m3/(m2\u00b7h)",
        "W/(m2 * K)",
        "\u00b5g/m3",
        "\u043c2/\u0433",
        "\u043a\u0433/(\u043c3\u00b7\u0447)",
        "\u043c3/\u0441\u0443\u0442",
    ):
        raised = text.replace("2", "\u00b2").replace("3", "\u00b3")
        assert ev.compare("5 " + raised, "5 " + text) == "format"
    for a, b in (
        ("m\u00b3/h", "m2/h"),
        ("Mg/m\u00b3", "mg/m3"),
        ("kG/m\u00b3", "kG/m3"),
        ("X/m\u00b3", "X/m3"),
        ("m\u00b3/s1", "m3/s1"),
        ("m\u00b3/(m\u00b2*h)", "m3/(m2/h)"),
        ("10\u207b\u00b3 kg/m\u00b3", "103 kg/m3"),
        ("kg/m\u00b3", "kg/m"),
    ):
        assert ev.compare(a, b) == "conflict"


def test_counter_reports_duplicate_scale_loss_without_rewriting_readings():
    delta = ev.difference("2,3 2,3 23 4.0 X", "2.3 23 23 4,0 x")
    assert delta == dict(lost={"2.3": 1}, added={"23": 1}, scale=[["2.3", "23"]])
    assert ev.difference("200", "1200")["lost"] == {"200": 1}
    assert ev.difference("ABC", "")["lost"] == {"abc": 1}
    assert ev.difference("12.04.2026", "12.04.2026")["lost"] == {}


def test_check_budget_and_priority_use_no_reference_answers():
    lines = [dict(text="uncertain", confidence=0.6) for _ in range(20)]
    lines += [dict(text=t, confidence=0.99) for t in ("25", "3.,5", "80001", "OF_TECHNOLOGY")]
    selected = ev.prioritize(lines, ev.difference("2,5 8000 technology", "25 3.,5 80001 OF_TECHNOLOGY"))
    assert len(selected) == ev.MAX_CHECKS
    assert [item["line"] for item in selected[:4]] == [21, 20, 22, 23]
    assert selected[2]["hints"] == ["8000"]
    assert ev.prioritize([dict(text="Stable text", confidence=0.999)], ev.difference("", "")) == []


def test_long_lost_number_takes_precedence_over_short_noisy_tokens():
    lines = [dict(text="9", confidence=0.78)] * 20 + [dict(text="80002", confidence=0.88)]
    out = ev.prioritize(lines, ev.difference("9 8000", "80002"))
    assert out[0]["line"] == 20 and "8000" in out[0]["hints"]
