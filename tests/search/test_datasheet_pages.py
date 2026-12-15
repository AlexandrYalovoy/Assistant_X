# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import review_rank

SITE = "What are the flow pressure limits for transfer pump WX-7 at Bayview site?"
DATED = "Which flow pressure limits apply to the transfer pump product NOVA from 2018?"
TABLE = "\n|Flow|7|\n|Pressure|8|\n|Limits|9|"


@pytest.fixture
def sheets():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE pages(code TEXT, page INTEGER, text TEXT);
        CREATE TABLE chunks(id INTEGER, code TEXT, page INTEGER, kind TEXT);
        INSERT INTO chunks VALUES (1,'A',1,'text'), (2,'A',3,'text'), (3,'A',3,'card');
    """)
    try:
        yield con
    finally:
        con.close()


def select(con, query=SITE, *, dated=False, cover=None, tag=None, extra=None, **kwargs):
    cover = cover or ("NOVA pump 2018" if dated else "Bayview transfer pump WX-7")
    tag = tag or ("NOVA" if dated else "WX-7")
    row = dict(
        code="A",
        doc_type="datasheet",
        kind="text",
        page=1,
        text=cover,
        year=2018,
        title="Transfer pump product NOVA" if dated else "Transfer pump WX-7/WX-8",
    )
    row.update(kwargs)
    con.execute("DELETE FROM pages WHERE page IN (1,3)")
    con.executemany("INSERT INTO pages VALUES ('A',?,?)", [(1, cover), (3, tag + TABLE)])
    rows = {1: row, **(extra or {})}
    return review_rank.requested_pages(SimpleNamespace(con=con), query, rows, [1], adjacent=dated)


def test_site_sheet_requires_a_complete_tag_and_site(sheets):
    for tag in ("WX-7", "WX\u20117", "WX \u2013 7", "WX\u22127"):
        assert select(sheets, SITE.replace("WX-7", tag)) == ("datasheet_table", [2, 1])
    for tag in ("WX-70", "WX-7.2", "WX-7A", "WX-7 and WX-8", "WX", ""):
        assert not select(sheets, SITE.replace("WX-7", tag))[1]
    assert not select(sheets, SITE.replace("Bayview", "Riverside"))[1]
    assert not select(sheets, SITE.replace("Bayview", ""))[1]
    assert not select(sheets, tag="WX-70")[1]
    assert not select(sheets, title="Transfer pump WX-7A")[1]
    assert not select(sheets, cover="transfer pump WX-7")[1]
    assert not select(sheets, doc_type="book")[1]
    assert not select(sheets, kind="card")[1]


def test_dated_product_must_match_title_opening_and_table(sheets):
    assert select(sheets, DATED, dated=True) == ("datasheet_table", [2, 1])
    for change in [
        dict(year=2019),
        dict(cover="NOVA 2017"),
        dict(cover="NOVA 2018 2019"),
        dict(cover="OTHER 2018"),
        dict(tag="NOVAX"),
        dict(title="Transfer pump product OTHER"),
        dict(title="Transfer pump NOVA"),
    ]:
        assert not select(sheets, DATED, dated=True, **change)[1]
    for query in [
        DATED.replace("NOVA", ""),
        DATED.replace("2018", "2017"),
        DATED + " and 2019",
        DATED + " Page 2",
        DATED + " PDF 5",
        DATED + " \u0441\u0442\u0440\u0430\u043d\u0438\u0446\u0435 4",
        DATED + " Figure 7",
        DATED + " adjacent pages",
    ]:
        assert not select(sheets, query, dated=True)[1]
    assert not select(sheets, DATED, dated=True, text="NOVA 2018", cover="NOVA 2018 2020")[1]


def test_decline_ambiguous_missing_or_oversized_sources(sheets):
    other = dict(code="B", page=1, text="WX-7 Bayview", title="Transfer pump WX-7", kind="text", doc_type="datasheet")
    assert not select(sheets, extra={4: other})[1]
    assert not select(sheets, SITE.replace("flow", ""))[1]
    sheets.execute("INSERT INTO pages VALUES ('A',2,?)", ("WX-7" + TABLE,))
    assert not select(sheets)[1]
    sheets.execute("DELETE FROM pages")
    sheets.executemany("INSERT INTO pages VALUES ('A',?,'')", [(n,) for n in range(4, 15)])
    assert not select(sheets)[1]
    sheets.execute("DELETE FROM pages")
    sheets.execute("DELETE FROM chunks WHERE id=2")
    assert not select(sheets)[1]


def test_reuse_reviewed_hit_and_do_not_expand_to_a_filtered_document(sheets):
    hit = dict(code="A", page=3, kind="text", ocr_review={"status": "unverified"})
    assert select(sheets, extra={2: dict(hit, ocr_review=None), -4: hit}) == ("datasheet_table", [-4, 1])
    assert not review_rank.requested_pages(SimpleNamespace(con=sheets), SITE, {2: hit}, [2])[1]
    assert not review_rank.requested_pages(SimpleNamespace(con=sheets), SITE, {}, [])[1]
