# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""New journal entries and shareable reports must not replay library data."""

import json

from assistant_x.core import debuglog
from assistant_x.search import query_log
from assistant_x.setup import debug_report

PRIVATE = "SENSITIVE_SENTINEL_DO_NOT_COPY"


def test_default_journals(tmp_path, monkeypatch):
    monkeypatch.delenv("AX_LOG_QUERIES", raising=False)
    monkeypatch.setattr(debuglog, "log_dir", lambda: str(tmp_path))
    monkeypatch.setattr(debuglog, "CALLS", None)
    monkeypatch.setattr(debuglog, "ERRORS", None)

    @debuglog.logged
    def search_library(**kwargs):
        raise ValueError(PRIVATE)

    args = dict(query=PRIVATE, token=PRIVATE, answer=PRIVATE, mode="deep", nested={"json": json.dumps({"args": PRIVATE})})
    search_library(**args)
    debuglog.log_call("answer_context", 1, True, args, f"found 1: {PRIVATE}")
    debuglog.log_change("intake_apply", args, "plan")
    debuglog.log_text("worker", f"Traceback {PRIVATE}", args)
    for f in tmp_path.glob("*.log"):
        assert PRIVATE not in f.read_text(encoding="utf-8")
    calls = query_log.parse([debuglog.calls_path()])
    assert calls[-1]["found"] == 1 and calls[-1]["args"]["mode"] == "deep"
    monkeypatch.setenv("AX_LOG_QUERIES", "1")
    debuglog.log_call("search_library", 1, True, args)
    record = query_log.parse([debuglog.calls_path()])[-1]
    assert record["args"]["query"] == PRIVATE and "token" not in record["args"]


def test_shareable_summary_ignores_old_logs(tmp_path, monkeypatch):
    monkeypatch.setattr(debuglog, "log_dir", lambda: str(tmp_path))
    monkeypatch.setattr(debuglog, "CALLS", None)
    monkeypatch.setattr(debuglog, "ERRORS", None)
    (tmp_path / "calls.log.1").write_text(
        "2026-11-01 12:00:00\tsearch_library\t42 ms\tok\t" + json.dumps({"query": PRIVATE}) + "\t" + PRIVATE + "\n",
        encoding="utf-8",
    )
    (tmp_path / "failures.log").write_text("=== " + PRIVATE, encoding="utf-8")
    report = debug_report.shareable(dict(rerank=True, rerank_model=str(tmp_path / PRIVATE), db=str(tmp_path / PRIVATE)))
    assert "search_library" in report and "No path rerank_model" in report
    assert PRIVATE not in report and str(tmp_path) not in report


def test_router_logs_one_action_and_all_search_routes(lib, quiet_journal, monkeypatch):
    from assistant_x.server import mcp_server as server

    monkeypatch.setattr(server, "_lib", lib)
    monkeypatch.setattr(server, "_owner", object())
    monkeypatch.delenv("AX_LOG_QUERIES", raising=False)
    path = debuglog.calls_path()
    for action in ("search_library", "search_library_data", "answer_context"):
        args = dict(query=PRIVATE)
        before = len(query_log.parse([path]))
        server.library(action, json.dumps(args))
        calls = query_log.parse([path])[before:]
        assert len(calls) == 1 and calls[0]["tool"] == action
        assert calls[0]["found"] is not None
    assert PRIVATE not in (quiet_journal / "calls.log").read_text(encoding="utf-8")
