# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import long_passage, project_lookup as lookup


@pytest.fixture
def project():
    db = sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE docs(code,title,pages,year);
    CREATE TABLE chunks(id INTEGER PRIMARY KEY,code,page,kind,text);
    CREATE VIEW pages AS SELECT code,page,text FROM chunks;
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

    def find(q, named=(), lexical=(), **filters):
        return lookup.select(lib, q, rows, filters, named, lexical)

    find.passage = lambda q, named=(), stats=None, **flt: long_passage.find(
        lib, q, rows, flt, named, [r[0] for r in db.execute("SELECT id FROM chunks ORDER BY id")], stats=stats
    )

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


def test_check_paired_printed_totals_does_not_replace_the_source():
    net = "||**\u0418\u0422\u041e\u0413\u041e**|\u0431\u0435\u0437\u0443\u0447\u0435\u0442\u0430|\u041d\u0414\u0421 15%, \u0440\u0443\u0431.:|**1 200,00**|"
    gross = net.replace(
        "\u0431\u0435\u0437\u0443\u0447\u0435\u0442\u0430", "\u0441 \u0443\u0447\u0451\u0442\u043e\u043c"
    ).replace("1 200,00", "1 375,00")
    text = net + "\n" + gross
    note = lookup.tax_arithmetic(text)
    assert "1380.00" in note and "-5.00" in note and "1375.00" in note
    assert "+5.00" in lookup.tax_arithmetic(text.replace("1 375", "1 385"))
    assert "matching" in lookup.tax_arithmetic(text.replace("1 375", "1 380"))
    rounded = text.replace("1 200,00", "0,10").replace("1 375,00", "0,12")
    assert "matching" in lookup.tax_arithmetic(rounded)
    for invalid in (
        text.replace("1 375", "1|375"),
        text.replace("15%", "10%", 1),
        text.replace("\u0440\u0443\u0431.", "USD", 1),
        text + "\n" + gross,
        text.replace("\n", "\nNext table\n"),
        text.replace("1 375", "1 37O"),
        gross + "\n" + net,
    ):
        assert lookup.tax_arithmetic(invalid) is None
    from assistant_x.search import context

    page = dict(code="E-00012", pdf_page=3, text=text)
    result = dict(query="Total including VAT?", pages=[page], matches=[])
    out = context.for_agent(result)["pages"][0]
    assert out["totals_check"] == note and out["text"] == text and "totals_check" not in page


def test_catalog_lead_requires_unique_title_and_independent_page_evidence(project):
    put, find = project
    put("P-00001", "Pumping station North K-321", "Motor diagram", "Motor cable voltage rating")
    question = "Pumping station North K-321 motor cable voltage rating?"
    assert find(question, lexical=["P-00001"]) == [2]
    assert not find(question)
    assert not find(question, lexical=["P-00001"], year=2023)
    assert not find(question.replace("K-321", "B-321"), lexical=["P-00001"])
    assert not find(question.replace("voltage rating", ""), lexical=["P-00001"])
    put("P-00002", "Pumping station North K-321 second issue", "Motor cable voltage rating")
    assert not find(question, lexical=["P-00001"])


def test_catalog_lead_does_not_choose_between_equal_pages_or_ignore_a_date(project):
    put, find = project
    title = "North plant gas handling MPS study"
    put("P-00001", title, "Flow valve control device", "Flow valve control device")
    question = "MPS North plant gas handling study flow valve control device?"
    assert not find(question, lexical=["P-00001"])
    assert not find(question + " 10.12.2024", lexical=["P-00001"])


def test_named_document_with_short_title_match_can_resolve_explicit_appendix(project):
    put, find = project
    put("N-00004", "AB-12-99 pressure", "Section")
    put("N-00004-02", "AB-12-99 pressure (part 2: Appendix 8)", "Tank wall temperature")
    q = "AB-12-99 Appendix 8 minimum tank wall temperature"
    assert find(q, ["N-00004"]) == [2]
    assert not find(q.replace("AB-12-99", "XY-12-99"), ["N-00004"])
    assert not find(q.replace("8", "9"), ["N-00004"])


def test_disputed_asset_needs_independent_evidence_and_no_rival(project):
    put, find = project
    title = "Boreal North pumping station MFS report"
    put("P-00001", title, "KLP-3 HAGT-5 continuous operation period inspection")
    q = "MFS North pumping station report Boreal continuous operation period inspection KLP-3 HAGH-5"
    lead = ["P-00001"]
    assert find(q, lexical=lead) == [1]
    assert not find(q, lexical=lead, year=2020)
    for replacement in ("HAGH-6", "HAGH-5B", "HAGH-5.2"):
        assert not find(q.replace("HAGH-5", replacement), lexical=lead)
    assert not find(q.replace("KLP-3", "KLP-4"), lexical=lead)
    assert not find(q.replace("period inspection", ""), lexical=lead)
    assert not find(q + " on 13.02.2024", lexical=lead)
    put("P-00002", "Another KLP-3 HAGH-5", "continuous operation")
    assert not find(q, lexical=lead)


def test_two_similar_assets_do_not_resolve_an_ambiguous_request(project):
    put, find = project
    put("P-00001", "Northern supply station MFS report", "JET-1 PIPE-5 PIPS-5 motor cable voltage rating")
    q = "MFS Northern supply station report JET-1 PIPT-5 motor cable voltage rating"
    assert not find(q, lexical=["P-00001"])


def test_volume_uses_filtered_lexical_pages_and_keeps_the_edition(project):
    put, find = project
    title = "Overland industrial compressor series annual report"
    put("L-00001", title, "Motor oil pressure reading", *(["Valves"] * 9))
    q = 'In "Overland" what is the motor oil pressure reading?'
    assert find.passage(q) == [1]
    assert find.passage(q.replace("Overland", "Ovelrand")) == [1]
    assert not find.passage(q, year=2024)
    assert not find.passage(q + " 2022 edition")
    assert not find.passage(q + " 01.01.2025")
    assert not find.passage('In "Overland" what is the valve color?')
    put("L-00002", title, "Motor oil pressure reading", *(["Valves"] * 8))
    assert not find.passage(q)
    assert not find.passage(q, ["L-00001", "L-00002"])
    assert find.passage(q, ["L-00002"]) == [11]


def test_transposed_company_needs_a_distinct_manual_and_page(project):
    put, find = project
    title = "Overland industrial compressor installation manual"
    put("L-00001", title, "Pump cable color", *(["Valves"] * 8))
    put("L-00002", "Overland compressor catalog", "Pump cable color", *(["Valves"] * 8))
    q = 'In "Ovelrand" industrial compressor installation manual, what is the pump cable color?'
    assert find.passage(q) == [1]
    assert not find.passage('In "Ovelrand" what is the pump cable color?')
    put("L-00003", title + " edition 2", "Pump cable color", *(["Valves"] * 8))
    assert not find.passage(q)


def test_repeated_limits_keep_distinct_pages_without_inventing_one_value(project):
    put, find = project
    label = "Shaft seal leakage operating pressure limit"
    put("L-00001", "Overland pumps", label + "<br>2 <!-- image -->3", label + " < 2", *(["Motor"] * 16), label + " <= 8")
    stats = {}
    assert find.passage('In "Overland" ' + label, stats=stats) == [2, 19]
    assert stats == {"limit_pages": {"code": "L-00001", "pages": [2, 19]}}
    assert not find.passage('In "Overland" shaft seal')
    assert not find.passage('In "Overland" ' + label, year=2024)


def test_volume_lookup_checks_a_bounded_set_and_preserves_word_order(project):
    put, find = project
    put(
        "L-00001", "Overland pumps", "Motor cable pressure", "Motor cable pressure rating", *(["Oil"] * 14), "Oil valve test"
    )
    assert find.passage('In "Overland" motor cable pressure rating') == [2]
    assert find.passage('In "Overland" motor cable pressure') == [1]
    assert not find.passage('In "Overland" oil valve test')
