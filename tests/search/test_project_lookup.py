# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import project_lookup as lookup


@pytest.fixture
def project():
    db = sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE docs(code,title,pages,year);
    CREATE TABLE chunks(id INTEGER PRIMARY KEY,code,page,kind,text);
    """)
    rows = {}

    def put(code, title, *texts, year=2025):
        db.execute("insert into docs values (?,?,?,?)", [code, title, len(texts), year])
        rows[code] = {"code": code, "title": title}
        for p, t in enumerate(texts, 1):
            db.execute("insert into chunks(code,page,kind,text) values(?,?,'text',?)", [code, p, t])

    def where(year=None):
        return (" AND d.year=?", [year]) if year else ("", [])

    def page(code, p):
        return db.execute("select text from chunks where code=? and page=?", [code, p]).fetchone()[0]

    lib = SimpleNamespace(con=db, _filter_sql=where, page_text=page)

    def find(q, named=(), **filters):
        return lookup.select(lib, q, rows, filters, named)

    try:
        yield put, find
    finally:
        db.close()


def test_explicit_part_can_resolve_a_named_parent_but_respects_filters(project):
    put, find = project
    title = "Atlas pump series AP-1200"
    put("X-00004", title, "pump", year=2024)
    put("X-00004-02", title + " (part 02: Appendix 5. Data)", "Pump head 90")
    q = "Atlas pump AP-1200 head, appendix 5"
    assert find(q, ["X-00004"]) == [2]
    assert not find(q, year=2024)
    assert not find(q, ["X-00004-03"])
    assert not find(q.replace("5", "3"))
    assert not find(q + " and appendix 4")


def test_date_and_reused_number_do_not_identify_a_variant_alone(project):
    put, find = project
    title = "North equipment quotation 1197-04.28"
    put("X-00001", title + " 3000 m3/h", "Water pump quantity")
    put("X-00002", title + " 4000 m3/h", "Water pump quantity")
    q = title + " water pump quantity"
    assert not find(q)
    assert find(q + " 4000 m3/h") == [2]
    assert not find(q + " 4000 m3/day")
    assert not find(q + " 4000 m3/h on 12.01.2024")


def test_count_question_prefers_the_bill_and_keeps_both_variants(project):
    put, find = project
    title = "Boreal plant 2.08.2024"
    put("X-00008", title, "Boreal", "Pump | set | 2 |", "Pump | set | 3 |")
    put("X-00008-03", title + " (part 03: drawing)", "Pump")
    assert find("Boreal plant 02.08.2024 pump quantity") == [2, 3]
    assert not find("Boreal plant 02.08.2024 pump quantity and 1.09.2024")


def test_table_needs_unique_evidence_for_shared_drawing_identifier(project):
    put, find = project
    title = "Power cabinet XL-99-2045-03-001-SHEET-500"
    put("P-00001", title, "Cabinet diagram")
    put("P-00002", title, "Trip current setting")
    q = title + " trip current"
    assert find(q, list(("P-00001", "P-00002"))) == [2]
    put("P-00003", title, "Trip current")
    assert not find(q)


def test_only_a_full_long_title_can_precede_generic_norms():
    title = "Special seal ring dimensions for ASME testing"
    assert lookup.title_in_query("Drawing " + title + ", please", title)
    assert not lookup.title_in_query("Drawing for ASME testing", title)
    assert not lookup.title_in_query("Drawing for ASME testing", "ASME testing")
