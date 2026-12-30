# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from assistant_x.search.retrieval import formal_record_cue


QUERY = "In the incident report: what is the incident date for Well 1H-9?"
VALID = {
    "text": (
        "Table 1. Tabulation of calculated and measured mud volumes. "
        "Gas Well Blowout at Pryor Trust Well 1H-9 | Incident Date: January 22, 2018."
    )
}


@pytest.mark.parametrize(
    "query,row,expected",
    [
        (QUERY, VALID, True),
        (QUERY, {"text": "Narrative about Well 1H-9 | Incident Date: January 22, 2018."}, False),
        (
            QUERY,
            {"text": "Well 1H-9 | Incident Date: January 22, 2018. The results appear in Table 1."},
            False,
        ),
        (QUERY, {"text": "Table 1. Mud volumes without the date field."}, False),
        (QUERY, {"text": "Table 1. Another well | Incident Date: January 22, 2018."}, False),
        (QUERY, {"text": ""}, False),
        ("What is shown in the drawing?", VALID, False),
        (QUERY, {"text": "Table 1. Well 1H-90 | Incident Date: January 22, 2018."}, False),
    ],
)
def test_formal_record_requires_every_independent_condition(query, row, expected):
    assert formal_record_cue(query, row, [("1H-9",)]) is expected


def test_formal_record_requires_every_exact_identifier():
    exact = [("1h-9",), ("pryor",)]
    assert formal_record_cue(QUERY, VALID, exact) is True
    incomplete = {"text": "Table 1. Well 1H-9 | Incident Date: January 22, 2018."}
    assert formal_record_cue(QUERY, incomplete, exact) is False
    assert formal_record_cue("What is the incident date for Well 1H-90?", VALID, [("1H-90",)]) is False


def test_formal_record_survives_agreed_page_merge(lib, monkeypatch):
    from assistant_x.search import jurisdiction
    from assistant_x.server import mcp_server

    monkeypatch.setattr(jurisdiction, "load", lambda cfg: None)
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    monkeypatch.setattr(mcp_server, "key_hits", lambda query: [])
    rows = [
        dict(kind="text", code="P-00579", page=29, title="Formal record", text="Table 1"),
        dict(kind="text", code="P-00579", page=6, title="Narrative", text="Incident"),
    ]

    def search(query, stats, **kwargs):
        stats.update(agreed_page=["P-00579", 6], formal_record=1)
        return rows

    monkeypatch.setattr(lib, "search", search)
    result = mcp_server.find_fragments("What is the incident date for Well 1H-9?", 2, {})
    assert [row["page"] for row in result] == [29, 6]

    def without_formal_record(query, stats, **kwargs):
        stats.update(agreed_page=["P-00579", 6])
        return rows

    monkeypatch.setattr(lib, "search", without_formal_record)
    result = mcp_server.find_fragments("What is the incident date for Well 1H-9?", 2, {})
    assert [row["page"] for row in result] == [6, 29]


def test_formal_record_target_survives_agent_context():
    from assistant_x.search.context import for_agent, formal_record_contract

    page = dict(code="P-00579", pdf_page=29, citation="[P-00579, PDF 29]", text="Incident Date", title="Report")
    result = {
        "search": {"formal_record_target": ["P-00579", 29]},
        "pages": [page],
        "matches": [],
    }
    out = formal_record_contract(result)
    target = out["evidence_target"]
    assert target["citation"] == "[P-00579, PDF 29]"
    assert target["original_required"] and target["citation_required"]
    assert "Do not substitute" in target["instruction"]
    assert for_agent(out)["evidence_target"] == target
    assert "evidence_target" not in formal_record_contract({"pages": [], "matches": []})
