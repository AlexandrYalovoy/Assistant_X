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
MANUAL = "Aster transfer pump assembly operating manual"
COVER = "ISO 9001:2015\r\n" + MANUAL + "\r\n 2024 \r\n"


@pytest.mark.parametrize("kind", ["manual", "datasheet"])
def test_cover_conflict_keeps_standard_reference_distinct(kind, lib, tmp_path, monkeypatch):
    db = tmp_path / "manual.sqlite"
    code = "N-00001"
    with sqlite3.connect(db) as con:
        lib.con.backup(con)
        con.execute("UPDATE docs SET title=?,year=2015,doc_type=? WHERE code=?", (MANUAL, kind, code))
        con.execute("UPDATE pages SET text=? WHERE code=? AND page=1", (COVER, code))
    con.close()
    copy = Library(dict(lib.cfg, db=str(db), db_auto=False))
    monkeypatch.setattr(mcp_server, "_lib", copy)
    monkeypatch.setattr(mcp_server, "_owner", object())
    result = context.build("120 300", codes=[code], light=True)
    page = context.for_agent(result)["pages"][0]
    info = page["publication"]
    assert info["catalog_year"] == page["year"] == 2015 and info["imprint_year_candidate"] == 2024
    assert info["pdf_pages"] == [1] and info["standard_year_match"] is True
    assert "year_conflict" in page["risks"] and sum("ISO reference" in n for n in result["notes"]) == 1
    assert "Year conflict" in mcp_server.read_pages(code, 1, 2)
    assert copy.page_text(code, 1) == COVER and copy.doc(code)["year"] == 2015
    copy.con.close()


@pytest.mark.parametrize(
    "body",
    [
        MANUAL + "\nISO 9001:2024",
        MANUAL + "\n2015",
        MANUAL + "\nrev 2024",
        MANUAL + "\n2024\n2022",
        MANUAL + "\n2024\n2024",
        "Aster pump\n2024",
        "2024\n" + MANUAL,
        MANUAL + "\n|2024|",
        MANUAL + "\n2024-02-03",
    ],
)
def test_no_equipment_conflict_from_standards_dates_or_unrelated_titles(body):
    assert publication.equipment_cover(MANUAL, 2015, body) is None


def test_cover_does_not_require_a_standard_or_assume_its_year():
    info = publication.equipment_cover(MANUAL, 2016, MANUAL + "\n2024")
    assert info["standard_year_match"] is False and "ISO" not in info["note"]
    assert publication.equipment_cover(MANUAL, None, COVER) is None


VOLUME_TITLE = TITLE + " Volume 3 (1992)"
VOLUME_FRONT = TITLE + "\nVolume 3\nChicago Greenwood\nRegional office 1992"
VOLUME_BACK = "\u00a9 Original press, 1976\n\u00a9 Greenwood, changes and additions, 1992\nISBN 1234"


def test_volume_imprint_keeps_the_set_year_and_earlier_copyright_separate():
    result = publication.compare(VOLUME_TITLE, 1990, VOLUME_FRONT, VOLUME_BACK)
    assert result["volume"] == 3 and "volume 3" in result["note"]
    assert result["catalog_year"] == 1990 and result["imprint_year_candidate"] == 1992
    assert "volume" not in publication.compare(TITLE, 1990, FRONT, BACK)
    assert publication.compare(VOLUME_TITLE, 1990, VOLUME_FRONT, "Greenwood regional, 1992")["volume"] == 3


@pytest.mark.parametrize(
    "title,front,reverse",
    [
        (TITLE, VOLUME_FRONT, VOLUME_BACK),
        (VOLUME_TITLE.replace("1992", "1990"), VOLUME_FRONT, VOLUME_BACK),
        (VOLUME_TITLE, VOLUME_FRONT.replace("3", "2"), VOLUME_BACK),
        (VOLUME_TITLE, "Volume 2\n" + VOLUME_FRONT, VOLUME_BACK),
        (VOLUME_TITLE, VOLUME_FRONT, VOLUME_BACK.replace("1976", "2001")),
        (VOLUME_TITLE, VOLUME_FRONT, VOLUME_BACK.replace("Greenwood", "Other press")),
        (VOLUME_TITLE, VOLUME_FRONT, VOLUME_BACK.replace("\u00a9", "")),
        (VOLUME_TITLE, VOLUME_FRONT, VOLUME_BACK.replace("1992", "1992-93")),
        (VOLUME_TITLE, VOLUME_FRONT, VOLUME_BACK + "\nRevised 1996"),
    ],
)
def test_conflicting_reverse_dates_require_independent_volume_evidence(title, front, reverse):
    assert publication.compare(title, 1990, front, reverse) is None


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
