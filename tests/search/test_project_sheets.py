# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import review_rank

DRAW = "North ridge water station"
SHEET = "Mobile flow sensor"
ASK = f"What dimensions are marked on the MFS {SHEET} for the {DRAW}?"
SPEC = 'Delta pipeline project schedule "7R 8T outlet"'
SIZE = SPEC + " counts for 114x8 fittings"
TABLE = "|Item|Size|Qty|\n|---|---|---|\n|Bend|114x8|4|"


@pytest.fixture
def store():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE docs(code TEXT, title TEXT, doc_type TEXT);
        CREATE TABLE pages(code TEXT, page INTEGER, text TEXT);
        CREATE TABLE chunks(id INTEGER, code TEXT, page INTEGER, kind TEXT);
        INSERT INTO chunks VALUES (1,'A',1,'text'),(2,'A',2,'text'),(3,'B',1,'text'),(4,'B',2,'text'),(5,'C',1,'text');
    """)
    for code in "AC":
        db.execute("INSERT INTO docs VALUES (?,?, 'drawing')", (code, DRAW + " with " + SHEET))
        db.executemany(
            "INSERT INTO pages VALUES (?,?,?)", [(code, 1, "# " + DRAW), (code, 2, "# " + SHEET + "\nMFS dimensions")]
        )
    db.execute("INSERT INTO docs VALUES ('B',?, 'project')", (SPEC,))
    db.executemany("INSERT INTO pages VALUES ('B',?,?)", [(1, SPEC + "\n" + TABLE), (2, "Picture of 114x8")])
    try:
        yield SimpleNamespace(con=db)
    finally:
        db.close()


def select(store, q, ids=(1, 3), rows=None):
    return review_rank.requested_pages(store, q, rows or {}, ids)


def test_drawing_needs_title_own_heading_and_unique_acronym(store):
    assert select(store, ASK) == ("drawing_heading", [2])
    assert not select(store, ASK, ids=[3])[1]
    assert not select(store, ASK, ids=[1, 3, 5])[1]
    for q in (
        ASK + " PDF 1",
        ASK.replace("MFS", "MFT"),
        ASK.replace("Mobile", "Fixed"),
        ASK.replace("ridge", "river"),
        ASK + " XYZ",
    ):
        assert not select(store, q)[1]
    store.con.execute("INSERT INTO pages VALUES ('A',3,?)", ("# " + SHEET + "\nMFS",))
    assert not select(store, ASK)[1]


def test_project_size_must_be_in_a_table_under_the_quoted_identity(store):
    assert select(store, SIZE) == ("schedule_sizes", [3])
    assert not select(store, SIZE, ids=[1])[1]
    for q in (SIZE.replace("7R", "17R"), SIZE.replace("114x8", "114x80"), SIZE + " 2020", SIZE + " PDF 2"):
        assert not select(store, q)[1]
    store.con.execute("UPDATE pages SET text=? WHERE code='B' AND page=2", (TABLE,))
    assert select(store, SIZE) == ("schedule_sizes", [3, 4])
    store.con.execute("UPDATE pages SET text=? WHERE code='B' AND page=1", ("Another schedule\n" + TABLE,))
    assert not select(store, SIZE)[1]
