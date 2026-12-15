# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import review_rank

QUERY = 'Transfer pump assembly "Aster" TP-08 power flow inlet outlet'
COVER = "Aster transfer pump assembly TP"
TABLE = """|Model|Power|Flow|
|---|---|---|
|TP-|kW|L|
|1|2|3|
|4|5|6|
|08|7|8|

|Model|Inlet|Outlet|
|---|---|---|
|TP-|mm|mm|
|1|20|10|
|4|32|20|
"""
TAIL = """|08|40|20|
|---|---|---|"""


@pytest.fixture
def library():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE docs(code TEXT,title TEXT,doc_type TEXT);
        CREATE TABLE pages(code TEXT,page INTEGER,text TEXT);
        CREATE TABLE chunks(id INTEGER,code TEXT,page INTEGER,kind TEXT);
        INSERT INTO chunks VALUES (1,'A',1,'text'),(2,'A',4,'text'),(3,'A',5,'text'),(4,'B',1,'text');
    """)
    for code in "AB":
        con.execute("INSERT INTO docs VALUES (?,?,'manual')", (code, COVER))
        con.executemany("INSERT INTO pages VALUES (?,?,?)", [(code, 1, COVER), (code, 4, TABLE), (code, 5, TAIL)])
    try:
        yield SimpleNamespace(con=con)
    finally:
        con.close()


def pick(lib, query=QUERY, ids=(1,), **kwargs):
    return review_rank.requested_pages(lib, query, {}, ids, **kwargs)


def test_model_prefix_and_split_number_must_share_the_same_rows(library):
    for q in (QUERY, QUERY.lower()):
        assert pick(library, q) == ("model_continuation", [2, 3])
    assert not pick(library, ids=[1, 4])[1]
    assert not pick(library, ids=[4])[1]
    assert not pick(library, adjacent=True)[1]
    library.con.execute("UPDATE pages SET text='Drawing' WHERE code='B' AND page=1")
    assert pick(library, ids=[1, 4]) == ("model_continuation", [2, 3])
    library.con.execute("UPDATE chunks SET kind='card' WHERE id=3")
    assert not pick(library)[1]


@pytest.mark.parametrize(
    "q",
    [
        QUERY.replace("08", "8"),
        QUERY.replace("08", "4"),
        QUERY.replace("Aster", "Vesta"),
        QUERY.replace("inlet", "drive"),
        QUERY + " 2017",
        QUERY + " TP-07",
        QUERY + " PDF 3",
        QUERY + " S-623",
        QUERY.replace("TP-08", "TP-08A"),
        QUERY.replace('"Aster"', "Aster"),
    ],
)
def test_other_model_or_scope_does_not_inherit_the_table(library, q):
    assert not pick(library, q)[1]


@pytest.mark.parametrize(
    ("page", "body"),
    [
        (1, COVER.replace("TP", "XP")),
        (4, TABLE.replace("TP-", "XP-", 1)),
        (4, TABLE.replace("|4|32", "|5|32")),
        (4, TABLE.replace("|1|2|3|", "|1|2|3|\n|1|2|3|")),
        (4, TABLE + TABLE),
        (5, "|08|40|"),
        (5, TAIL + "\n|08|30|20|"),
        (5, "|08|40|20|\n|---|---|"),
        (5, "Summary\n" + TAIL),
        (5, ""),
    ],
)
def test_no_inference_from_broken_or_ambiguous_continuation(library, page, body):
    library.con.execute("UPDATE pages SET text=? WHERE code='A' AND page=?", (body, page))
    assert not pick(library)[1]
