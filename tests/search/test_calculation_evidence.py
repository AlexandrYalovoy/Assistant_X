# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Validate arithmetic separately from a formula's provenance and the engineering decision."""

import json

import pytest

from assistant_x.server import mcp_server as server


@pytest.fixture
def check(lib, monkeypatch):
    monkeypatch.setattr(server, "_lib", lib)
    monkeypatch.setattr(server, "_owner", object())
    monkeypatch.setattr(
        lib,
        "page_text",
        lambda c, p: "Q = a + (b + c) / 2\na = 10 kg\nb = 2 kg\nc = 4 kg" if (c, p) == ("N-00001", 1) else None,
    )

    def run(expression="a + (b + c) / 2", result="13", unit="kg", answer=None, **kw):
        data = dict(
            symbol="Q",
            expression=expression,
            inputs={"a": "10 kg", "b": "2 kg", "c": "4 kg"},
            result=result,
            unit=unit,
            code="N-00001",
            page=1,
        )
        data.update(kw)
        return server.verify_answer(answer or f"Q = {result} {unit} [N-00001, PDF 1]", calculation=json.dumps(data))

    return run


def test_calculation_requires_formula_inputs_and_final_line(check):
    out = check()
    assert out["calculation"]["status"] == "arithmetic_match"
    assert out["source_check"] == "not_checked" and out["claim_status"] == "needs_review"
    assert not out["ok"]
    assert check(result="12")["calculation"]["status"] == "arithmetic_mismatch"
    assert check("b*c")["calculation"]["status"] == "formula_unconfirmed"
    assert check(inputs={"a": "10 kg", "b": "4 kg", "c": "2 kg"})["calculation"]["status"] == "input_unconfirmed"
    assert check(page=2)["calculation"]["status"] == "missing_source"
    assert check(answer="Q = -13 kg [N-00001, PDF 1]")["calculation"]["status"] == "answer_mismatch"
    assert check(unit="g")["calculation"]["status"] == "unit_mismatch"


@pytest.mark.parametrize(
    "expression, value",
    [
        ("a / 0", "10"),
        ("a*b", "20"),
        ("a+b", "12"),
        ("a+a**4", "10"),
        ("a+b()", "10"),
        ("a+b" + "+b" * 300, "10"),
        ("a+x", "10"),
        ("1e5000", "10"),
        ("a / (b-b)", "0"),
    ],
)
def test_unsupported_calculation_never_passes(check, expression, value):
    question = f"Q = {expression}\na = 10 kg\nb = 2 s"
    r = check(expression, value, code=None, page=None, question=question, inputs={"a": "10 kg", "b": "2 s"})
    assert not r["ok"] and r["calculation"]["status"] != "arithmetic_match"


def test_explicit_question_and_decimal_precision(check):
    r = check(
        "a / b", "0.3", "kg", question="Q = a / b\na = 0.9 kg\nb = 3", code=None, page=None, inputs={"a": "0.9 kg", "b": "3"}
    )
    assert r["calculation"]["status"] == "arithmetic_match"
    assert r["calculation"]["basis"] == "supplied_question"
    assert not r["ok"]


def test_wrong_bare_equation_is_flagged(check):
    r = server.verify_answer("10 + (2 + 4)/2 = 12 [N-00001, PDF 1]")
    assert r["equations"][0]["status"] == "arithmetic_mismatch"
    assert r["equations"][0]["exact"] == "13"
    assert not r["ok"]


@pytest.mark.parametrize(
    "expr,answer,expected",
    [
        ("0,3164 / X²", "0,0791", "arithmetic_match"),
        ("0,3164 / X\u2082", "0,0791", "unsupported"),
        ("10\u207b\u2074 \u00b7 X", "0.0002", "arithmetic_match"),
        ("10\u2074 \u00b7 X", "0.0002", "arithmetic_mismatch"),
        ("X^99", "2", "unsupported"),
        ("(X^9)^9", "2", "unsupported"),
        ("X/(2\u00b74)", "0.25", "arithmetic_match"),
        ("(X/2)\u00b74", "0.25", "arithmetic_mismatch"),
    ],
)
def test_exact_power_and_fraction_structure(check, expr, answer, expected):
    result = check(
        expr, answer, "", code=None, page=None, question=f"Q = {expr}\nX = 2", inputs={"X": "2"}, answer=f"Q = {answer}"
    )
    assert result["calculation"]["status"] == expected
    assert not result["ok"]
