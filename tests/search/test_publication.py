# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3

import pytest

from assistant_x.search import context, publication
from assistant_x.search.retrieval import Library
from assistant_x.server import mcp_server

TITLE = "Process Plant Design"
FRONT = TITLE + "\nChicago Atlas Press 1992\n"
BACK = "Process Plant Design, Atlas Press, 1992, 422 pp."


@pytest.mark.parametrize(
    "front,back",
    [
        (FRONT, ""),
        (FRONT, "Historical data for 1992"),
        (FRONT, BACK + " Revised 1995"),
        (FRONT + "1999", BACK),
        (FRONT.replace(TITLE, "Other title"), BACK),
        (FRONT.replace("1992", "1992-93"), BACK),
    ],
)
def test_ambiguous_dates_are_not_imprints(front, back):
    assert publication.compare(TITLE, 1997, front, back) is None


def test_matching_or_missing_catalog_year():
    for year in (1992, "1992", None):
        assert publication.compare(TITLE, year, FRONT, BACK) is None
    publication.annotate(None, [dict(doc_type="standard", year=1999)])


def test_book_conflict_keeps_catalog_year_and_primary_text(lib, tmp_path, monkeypatch):
    db = tmp_path / "copy.sqlite"
    code = "N-00001"
    with sqlite3.connect(db) as con:
        lib.con.backup(con)
        con.execute("UPDATE docs SET title=?,year=1997,doc_type='book' WHERE code=?", (TITLE, code))
        con.executemany("UPDATE pages SET text=? WHERE code=? AND page=?", [(FRONT, code, 1), (BACK, code, 2)])
    con.close()
    copy = Library(dict(lib.cfg, db=str(db), db_auto=False))
    monkeypatch.setattr(mcp_server, "_lib", copy)
    monkeypatch.setattr(mcp_server, "_owner", object())
    result = context.build("120 300", codes=[code], light=True)
    page = context.for_agent(result)["pages"][0]
    assert page["publication"]["imprint_year_candidate"] == 1992
    assert page["publication"]["pdf_pages"] == [1, 2]
    assert page["year"] == page["publication"]["catalog_year"] == 1997
    assert "year_conflict" in page["risks"]
    assert sum("Year conflict" in n for n in result["notes"]) == 1
    for text in (
        mcp_server.document_info(code),
        mcp_server.list_documents(doc_types=["book"]),
        mcp_server.read_pages(code, 1, 2),
        mcp_server.search_library("120 300", codes=[code]),
    ):
        assert "Year conflict" in text and "1997" in text and "1992" in text
    assert copy.page_text(code, 1) == FRONT
    assert copy.doc(code)["year"] == 1997
    copy.con.close()
