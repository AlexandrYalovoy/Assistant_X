# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import review_rank

QUERY = "Summit Valley equipment schedule Rev2 primary water drain station. Count valves DN80 PN16 and DN50 PN16"
TITLE = "Summit Valley equipment schedule Rev2"
START = """||_Primary water drain station_<br>_TX_||
|_1_<br>_2_|_Valve DN80 PN16_<br>_Clamp DN50 PN16_|_1_<br>_2_|
|_3_|_Check item_|_2_|"""
END = """|_4_<br>_5_|_Valve DN50 PN16_<br>_Motor_|_3_<br>_1_|each|
|---|---|---|---|
||Other water drain station|||
|1|Valve DN80 PN16|27|each|"""


@pytest.fixture
def sheets():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE docs(code TEXT, title TEXT,doc_type TEXT);
        CREATE TABLE pages(code TEXT, page INTEGER, text TEXT);
        CREATE TABLE chunks(id INTEGER,code TEXT,page INTEGER,kind TEXT);
        INSERT INTO chunks VALUES (1,'A',1,'text'),(2,'A',2,'text'),(3,'B',1,'text'),(4,'B',2,'text');
    """)
    for code in ("A", "B"):
        con.execute("INSERT INTO docs VALUES (?,?,'other')", (code, TITLE))
        con.executemany("INSERT INTO pages VALUES (?,?,?)", [(code, 1, START), (code, 2, END)])
    try:
        yield SimpleNamespace(con=con)
    finally:
        con.close()


def pick(lib, query=QUERY, ids=(1,), **kwargs):
    return review_rank.requested_pages(lib, query, {}, ids, catalog=True, **kwargs)


def test_named_block_across_sheets_can_outrank_a_generic_catalog(sheets):
    assert pick(sheets) == ("schedule_continuation", [1, 2])
    assert pick(sheets, ids=[3]) == ("schedule_continuation", [3, 4])
    for q in (
        QUERY + " PDF 1",
        QUERY + " DN40",
        QUERY.replace("Rev2", "Rev1"),
        QUERY.replace("PN16", "PN40"),
        QUERY.replace("primary", "secondary"),
        QUERY.replace("valves", "sockets"),
        QUERY + " Rev1",
    ):
        assert not pick(sheets, q)[1]
    assert not pick(sheets, ids=[1, 3])[1]
    assert not pick(sheets, adjacent=True)[1]
    assert not pick(sheets, ids=[])[1]


@pytest.mark.parametrize(
    ("page", "text"),
    [
        (1, START + "\n||Other block||"),
        (1, START.replace("_3_", "_4_")),
        (2, END.replace("_4_", "_6_")),
        (2, END.replace("Valve DN50", "Pipe DN50")),
        (2, "||Other block||\n" + END),
        (2, ""),
        (2, END + "\n" + START),
    ],
)
def test_schedule_rejects_gaps_changed_sections_and_wrong_items(sheets, page, text):
    sheets.con.execute("UPDATE pages SET text=? WHERE code='A' AND page=?", (text, page))
    assert not pick(sheets)[1]
