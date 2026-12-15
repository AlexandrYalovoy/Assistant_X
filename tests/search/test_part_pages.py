# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import context, part_pages, review_rank
from assistant_x.server import mcp_server

BASE = "NorthFlow floating dock project 71 84"
QUERY = "Which page of NorthFlow floating dock project shows portable electric pump hose capacity?"
BODY = "Portable electric pump with hose and rated capacity"


@pytest.fixture
def family():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE docs(code TEXT, title TEXT, parent TEXT, doc_type TEXT);
        CREATE TABLE pages(code TEXT, page INTEGER, text TEXT);
        CREATE TABLE chunks(id INTEGER, code TEXT, page INTEGER, kind TEXT);
    """)
    for i, size in enumerate((71, 84, 98), 2):
        code = f"A-{i:02}"
        con.execute("INSERT INTO docs VALUES (?,?,'A','other')", (code, f"{BASE} (part {i:02}: variant {size})"))
        con.executemany("INSERT INTO pages VALUES (?,?,?)", [(code, 1, "Introduction"), (code, 2, BODY)])
        con.executemany("INSERT INTO chunks VALUES (?,?,?,'text')", [(10 * i + p, code, p) for p in (1, 2)])
    try:
        yield SimpleNamespace(con=con)
    finally:
        con.close()


def test_part_identity_uses_the_suffix_not_the_shared_title(family):
    select = review_rank.requested_pages
    ids = [22, 32]
    assert select(family, QUERY, {}, ids) == ("part_choices", [22, 32])
    assert select(family, QUERY + " 84", {}, ids) == ("part_detail", [32])
    assert not select(family, QUERY + " 84", {}, [22])[1]
    assert not select(family, QUERY + " 81", {}, ids)[1]
    assert not select(family, QUERY.replace("NorthFlow", "WestFlow"), {}, ids)[1]
    assert not select(family, QUERY, {}, [*ids, 42])[1]
    assert not select(family, QUERY + " PDF 2", {}, ids)[1]
    assert not select(family, QUERY + " Rev1", {}, ids)[1]
    family.con.execute("UPDATE docs SET parent='B' WHERE code='A-03'")
    assert not select(family, QUERY, {}, ids)[1]


def test_limits_need_two_distinct_labels_and_scoped_hits(family):
    calls = []

    def search(query, n, codes):
        calls.append((query, n, codes))
        return [22, 32, 42]

    family.word_search = search
    q = "Where in the NorthFlow floating dock project are maximum pump pressure and liquid temperature?"
    family.con.execute("UPDATE pages SET text='Max. pump pressure and max. liquid temperature' WHERE page=2")
    family.con.execute("UPDATE pages SET text='Min. pump pressure and min. liquid temperature' WHERE code='A-02'")
    assert part_pages.select(family, q, {}, [21, 31]) == ("part_detail", [32])
    assert calls[0][1:] == (48, ["A-02", "A-03"])
    assert "NorthFlow" not in calls[0][0]
    assert not part_pages.select(family, q + " minimum", {}, [21, 31])[1]
    family.con.execute("UPDATE pages SET text='Max. pump pressure and max. pump liquid temperature' WHERE code='A-03'")
    assert not part_pages.select(family, q, {}, [21, 31])[1]


@pytest.mark.parametrize("cue,term", [("part_choices", "Multiple attachments"), ("part_detail", "Catalog limits")])
def test_context_explains_attachments(lib, monkeypatch, cue, term):
    monkeypatch.setattr(mcp_server, "_lib", lib)

    def search(query, k, stats, light, **kwargs):
        stats["primary_cue"] = cue
        return []

    monkeypatch.setattr(mcp_server, "find_fragments", search)
    assert any(term in note for note in context.build(QUERY)["notes"])
