# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Codex keeps the tools of an MCP server behind its search of tools: a small model looked for the library among the
resources of the server and never reached library_guide (the live test of 0.5.1). The instructions of the server and
the skill say where to look."""

from assistant_x.server import texts
from assistant_x.setup import skill


def test_the_instructions_and_the_skill_say_how_to_find_hidden_tools():
    for text in (texts.INSTRUCTIONS, skill.render("general", "agent"), skill.render("general", "claude")):
        assert "search of tools" in text and "assistant-x library library_guide" in text and "no resources" in text


def test_client_route_reaches_every_generated_skill_and_handshake():
    from assistant_x.clients import gemini

    for text in (texts.INSTRUCTIONS, skill.render("general", "agent"), skill.render("general", "claude"), gemini.guide()):
        assert texts.EVIDENCE_ROUTE in text
        assert "role-tekhnolog-ai" not in text
    assert "AX stop" in texts.EVIDENCE_ROUTE and "read-only" in texts.EVIDENCE_ROUTE


def test_client_guide_through_router_keeps_the_calling_role(monkeypatch):
    from assistant_x.server import mcp_server

    for toolset in ("one_reader", "one_intake", "one"):
        monkeypatch.setattr(mcp_server, "ACTIVE_TOOLSET", toolset)
        guide = mcp_server.library("library_guide", {"detail": "evidence"})
        assert texts.EVIDENCE_GUIDE in guide
        assert "user's exact question" in guide and "Omit secrets and unrelated details" in guide
        assert "Rephrase only on follow-up" in guide and "Verify the named document first" in guide
        assert "missing fact, conflict or requested comparison" in guide
        assert "read_pages(code, start_page, end_page)" in guide
        assert "retry inspect_page on a small region with read_scan=true and check_sheet=true" in guide
        assert "intake_run" not in guide


def test_context_writes_utf8_even_when_redirected_to_a_legacy_stream(monkeypatch):
    import io
    import json
    import sys

    from assistant_x.search import context

    query = "\u0433\u0430\u0437"
    monkeypatch.setattr(context, "build", lambda *_: {"query": query, "status": "empty", "pages": []})
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="ascii", errors="replace"))
    assert context.main([query]) == 0
    assert json.loads(raw.getvalue().decode("utf-8"))["query"] == query


def test_stop_is_checked_before_session_activation():
    for client in ("agent", "claude"):
        rendered = skill.render("general", client)
        assert rendered.index("First check for `AX stop`") < rendered.index("The key starts a full library session")
