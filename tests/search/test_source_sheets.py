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


def replace_source(lib, code, title, front, body):
    lib.con.execute("UPDATE docs SET title=? WHERE code=?", (title, code))
    lib.con.executemany("UPDATE pages SET text=? WHERE code=? AND page=?", [(front, code, 1), (body, code, 2)])


def choose(lib, query, ids=(1, 3)):
    return review_rank.requested_pages(lib, query, {}, ids)


def test_quote_needs_a_unique_exact_title_cover_and_leading_detail(sheets):
    name = "Natural circulation in large cooling systems"
    q = f'In "{name}" what pressure loss temperature coefficient and flow rate apply?'
    body = "Check pressure loss temperature coefficient flow rate"
    replace_source(sheets, "A", name, name + "\nOverview", body)
    assert choose(sheets, q) == ("quoted_source", [2, 1])
    for changed in [
        q.replace("large", "small"),
        q + " PDF 2",
        q + " Rev2",
        q.replace("flow rate", "").replace("pressure loss", ""),
    ]:
        assert not choose(sheets, changed)[1]
    replace_source(sheets, "B", name, name, body)
    assert not choose(sheets, q)[1]
    replace_source(sheets, "A", name, "Unrelated cover", body)
    assert not choose(sheets, q, ids=[1])[1]
    replace_source(sheets, "A", name, name, body)
    sheets.con.execute("INSERT INTO pages VALUES ('A',3,?)", (body,))
    assert not choose(sheets, q, ids=[1])[1]


def test_model_mismatch_returns_cover_first_without_confirming_an_alternative(sheets):
    title = "East Valley offshore specification QX-725 SGD 100A"
    cover = "Summit standard generator specification Model: SGD100A"
    body = "Ambient humidity elevation sea level temperature"
    q = "East Valley offshore QX-725 Summit standard generator specification model SGD110A humidity elevation sea level temperature"
    replace_source(sheets, "A", title, cover, body)
    replace_source(sheets, "B", title.replace("specification", "passport"), "Model: SGD100A", body)
    assert choose(sheets, q) == ("model_mismatch", [1, 2])
    assert choose(sheets, q.replace("110", "100")) == ("model_conditions", [2, 1])
    for changed in (q.replace("725", "726"), q.replace("SGD", "QRT"), q + " PDF 1", q + " SGD120A", q + " Rev1"):
        assert not choose(sheets, changed)[1]
    replace_source(sheets, "B", title.replace("100", "110"), cover.replace("100", "110"), body)
    assert not choose(sheets, q)[1]
    replace_source(sheets, "B", title, cover, body)
    assert not choose(sheets, q)[1]
    replace_source(sheets, "A", title, cover.replace("100", "101"), body)
    assert not choose(sheets, q, ids=[1])[1]


def test_cover_needs_complete_proposal_date_and_one_revision(sheets):
    title = "Tube air cooler assembly specification X50-BLK-001"
    cover = title + "_REV0\nDate 15.02.2020"
    q = title + " Rev1 15.02.2020"
    replace_source(sheets, "A", title, cover, "Text")
    assert choose(sheets, q) == ("revision_mismatch", [1])
    assert choose(sheets, q.replace("Rev1", "Rev0")) == ("revision_cover", [1])
    for changed in (q.replace("001", "01"), q.replace("2020", "2021"), q + " Rev0", q + " X20-XYZ-01", q + " PDF 2"):
        assert not choose(sheets, changed)[1]
    for other in (cover + " Rev2", cover.replace("001", "01"), "Missing"):
        replace_source(sheets, "A", title, other, "Text")
        assert not choose(sheets, q)[1]
