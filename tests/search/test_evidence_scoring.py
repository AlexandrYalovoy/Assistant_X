# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""The audit scorer cannot award the wrong physical quantity or a neighboring page."""

from types import SimpleNamespace
import pytest

from tests.golden import context_cost, engineering
from assistant_x.server import mcp_server as server


def test_plain_cubic_decimetres_preserve_the_unit_but_change_the_quote():
    from assistant_x.search.evidence import exact_parts

    for unit in ("mg/dm", "\u043c\u0433/\u0434\u043c"):
        reference = "5,25 " + unit + "\u00b3"
        plain = "5,25 " + unit + "3"
        item = dict(expect=[["N-00001", [1]]], values=[reference])
        assert engineering.score(item, plain)["values"] == 1
        assert not exact_parts(plain, [reference])
        item["table_evidence"] = {reference: ["Salt", "A"]}
        table = "| ID | Salt |\n| A | " + plain + " |"
        assert (
            context_cost.score(item, dict(matches=[], pages=[dict(code="N-00001", pdf_page=1, text=table)]))["values"] == 1
        )
        for bad in ("?", "*", "", "2", "30", "3/s"):
            assert engineering.score(item, "5,25 " + unit + bad)["values"] == 0
    assert engineering.score(dict(expect=[], values=["X\u00b3"]), "X3")["values"] == 0


@pytest.mark.parametrize("wrong", ["-5 MPa", "5 mPa", "0.5 MPa", "1 005 MPa", "5 MPa/s", "5 MPa²", "- 5 MPa"])
def test_physical_units_and_sign_in_score(wrong):
    item = dict(expect=[["N-00001", [1]]], values=["5 MPa"])

    def grade(text):
        return context_cost.score(item, dict(matches=[], pages=[dict(code="N-00001", pdf_page=1, text=text)]))["values"]

    assert grade(wrong) == 0
    assert grade("Pressure 5 MPa.") == 1


def test_complete_quote_required(lib, monkeypatch):
    monkeypatch.setattr(server, "_lib", lib)
    monkeypatch.setattr(server, "_owner", object())
    page = "Pressure 5 MPa. Status complete."
    monkeypatch.setattr(lib, "page_text", lambda code, p: page if p == 1 else "Other section.")
    for quote, num, expected in [
        ("Pressure 5 MPa", 1, 1),
        ("Pressure 5 MPa", 2, 0),
        ("Pressure 6 MPa", 1, 0),
        ("Pressure … complete", 1, 0),
    ]:
        assert engineering.verified(server, f"«{quote}» — [N-00001, PDF {num}]") == (expected, 1)
    failed = SimpleNamespace(verify_quote=lambda *args: "Library command failed", lib=lambda: None)
    assert engineering.verified(failed, "«Pressure 5 MPa» — [N-00001, PDF 1]") == (0, 1)


def test_reranking_failure_keeps_original_ranking(lib, monkeypatch):
    query = lib.page_text("N-00001", 1)[:100]
    expected = lib.search(query, dense=False, rerank=False)
    assert expected

    def broken(*args):
        raise RuntimeError("provider stopped")

    monkeypatch.setattr(lib, "rerank", broken)
    stats = {}
    assert lib.search(query, dense=False, rerank=True, stats=stats) == expected
    assert not stats["rerank"] and stats["rerank_error"] == "RuntimeError"
    assert "rerank" in server.search_note(stats, False, query, expected).lower()
