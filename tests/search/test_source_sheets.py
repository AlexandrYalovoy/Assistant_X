# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import document_details, review_rank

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


def test_model_rows_require_all_requested_codes_and_prefer_exact_suffixes(sheets, monkeypatch):
    q = "Compare weights of TSX-100/20-A3 and TSY-100/20-A3"
    text = "TSX-100/20-A3 and TSY-100/20-A3"
    monkeypatch.setattr(document_details.lang, "table", lambda key: {"3": "z"})
    sheets.con.execute("UPDATE docs SET title='TSX TSY'")
    sheets.con.execute("UPDATE pages SET text=? WHERE page=1", (text.replace("3", "Z"),))
    select = document_details.select
    assert select(sheets, q, {}, [1]) == ("model_rows_uncertain", [1])
    assert not select(sheets, q, {}, [1, 3])[1]
    sheets.con.execute("UPDATE pages SET text=? WHERE page=2", (text,))
    assert select(sheets, q, {}, [1]) == ("model_rows", [2])
    assert not select(sheets, q.replace("100/", "101/"), {}, [1])[1]
    sheets.con.execute("UPDATE pages SET text=?", (text,))
    assert not select(sheets, q, {}, [1])[1]


def test_slide_identity_requires_unique_lexical_page_and_cover_for_short_titles(sheets):
    rows = {1: dict(doc_type="presentation", title="Coastal turbines presentation", code="A")}
    q = "Coastal turbines presentation by Wilson. Compare thermal losses and inlet temperature"
    sheets.con.execute("UPDATE pages SET text='Wilson' WHERE page=1")
    sheets.con.execute("UPDATE pages SET text='Thermal losses and inlet temperature' WHERE page=2")
    assert document_details.select(sheets, q, rows, [1, 2]) == ("slide_detail", [2])
    assert not document_details.select(sheets, q, rows, [1])[1]
    assert not document_details.select(sheets, q.replace("Wilson", "Harris"), rows, [2])[1]
    assert not document_details.select(sheets, q, dict(rows, other=dict(rows[1], code="B")), [1, 2, 3])[1]


def test_product_row_requires_specific_number_and_filtered_title(sheets):
    q = "For Alfa-Star water filtration module give length diameter and pressure at 8500"
    sheets.con.execute("UPDATE docs SET title='Alfa-Star water filtration module'")
    sheets.con.execute("UPDATE pages SET text='8500 length diameter pressure' WHERE page=2")
    assert document_details.select(sheets, q, {}, [1]) == ("product_row", [2])
    assert not document_details.select(sheets, q, {}, [1, 3])[1]
    assert not document_details.select(sheets, q.replace("8500", "850"), {}, [1])[1]
    assert not document_details.select(sheets, q + " REV2", {}, [1])[1]


def test_requested_year_conflict_requires_catalog_and_front_to_agree(sheets):
    row = dict(code="A", doc_type="datasheet", year=2002, title="ALPHA current meter description")
    q = "ALPHA current meter description 2004. What are frequency accuracy and lifetime?"
    sheets.con.execute("UPDATE pages SET text='ALPHA authorized 2002' WHERE page=1")
    sheets.con.execute("UPDATE pages SET text='ALPHA frequency accuracy lifetime' WHERE page=2")
    assert document_details.select(sheets, q, {1: row}, [1]) == ("source_year_mismatch", [1, 2])
    for changed in (dict(row, year=2004), dict(row, year=2001), dict(row, doc_type="book")):
        assert not document_details.select(sheets, q, {1: changed}, [1])[1]
    sheets.con.execute("UPDATE pages SET text='ALPHA 2002 2004' WHERE page=1")
    assert not document_details.select(sheets, q, {1: row}, [1])[1]


def test_bilingual_detail_uses_unique_eligible_title_and_a_local_passage(sheets, monkeypatch):
    terms = {"device": ["equipo"], "flow": ["flujo"], "pressure": ["presion"]}
    monkeypatch.setattr(document_details.lang, "lists", lambda key: terms)
    title = "Evaluating cold water pipeline installations"
    q = f"Seg\u00fan {title} flujo presion equipo"
    sheets.con.execute("UPDATE docs SET title=?", (title,))
    sheets.con.execute("UPDATE pages SET text=? WHERE page=1", ("device flow " + "gap " * 40 + "pressure",))
    sheets.con.execute("UPDATE pages SET text='device flow and pressure' WHERE page=2")
    select = document_details.translated
    assert select(sheets, q, {}, [1]) == ("translated_detail", [2])
    assert not select(sheets, q, {}, [1, 3])[1]
    for other in (q.replace("cold", "hot"), q + " 2021", q + " REV5", q + " No. 42"):
        assert not select(sheets, other, {}, [1])[1]
    sheets.con.execute("UPDATE pages SET text='flow and pressure per device' WHERE page=1")
    assert not select(sheets, q, {}, [1])[1]


def test_numbered_short_title_requires_number_on_front(sheets, monkeypatch):
    monkeypatch.setattr(document_details.lang, "lists", lambda key: {"power": ["potencia"], "pressure": ["presion"]})
    sheets.con.execute("UPDATE docs SET title='Water pump technology'")
    sheets.con.execute("UPDATE pages SET text='No. 42 Water pump technology' WHERE page=1")
    sheets.con.execute("UPDATE pages SET text='Power and pressure' WHERE page=2")
    q = "Seg\u00fan No. 42 Water pump technology potencia presion"
    assert document_details.translated(sheets, q, {}, [1]) == ("translated_detail", [2])
    for v in ("No. 4", "No. 421", ""):
        assert not document_details.translated(sheets, q.replace("No. 42", v), {}, [1])[1]


def test_split_numbered_row_requires_same_column_and_continuation(sheets):
    q = "ABC pipe energy loss section 2.5.1 hourly flow energy loss factors"
    sheets.con.execute("UPDATE docs SET title='ABC pipe energy loss'")
    start = "|**2.5.1**|old method|hourly flow energy loss,|\n\n1"
    end = "|||hourly flow energy loss divided by time|"
    sheets.con.execute("UPDATE pages SET text=? WHERE page=1", (start,))
    sheets.con.execute("UPDATE pages SET text=? WHERE page=2", (end,))
    assert document_details.select(sheets, q, {}, [1]) == ("split_table_row", [1, 2])
    assert not document_details.select(sheets, q.replace("2.5.1", "2.5.10"), {}, [1])[1]
    for other in (end[1:], end.upper(), "|||other data|"):
        sheets.con.execute("UPDATE pages SET text=? WHERE page=2", (other,))
        assert not document_details.select(sheets, q, {}, [1])[1]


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


def test_ordered_passage_outside_title_within_two_page_limit(sheets):
    title = "Cooling water pump data summary"
    phrase = "an independent motor drives each impeller"
    q = f'In "{title}" locate this passage: {phrase}'
    replace_source(sheets, "A", title, "Scanned title", phrase)
    assert choose(sheets, q) == ("title_passage", [2])
    assert not choose(sheets, q, ids=[3])[1]
    assert not choose(sheets, q + " PDF 1")[1]
    assert not choose(sheets, q.replace("pump", "filter"))[1]
    replace_source(sheets, "A", title, "Scanned title", "each impeller drives an independent motor")
    assert not choose(sheets, q)[1]
    replace_source(sheets, "A", title, phrase.replace("motor ", "motor\n"), phrase)
    assert choose(sheets, q) == ("title_passage", [1, 2])
    replace_source(sheets, "A", title, "an independent motor drives each", "independent motor drives each impeller")
    assert not choose(sheets, q)[1]
    replace_source(sheets, "A", title, "Scanned title", title)
    assert not choose(sheets, q)[1]
    replace_source(sheets, "A", title, phrase, phrase)
    sheets.con.execute("INSERT INTO pages VALUES ('A',3,?)", (phrase,))
    assert not choose(sheets, q)[1]


def test_location_requires_the_exact_number_and_a_unique_detail(sheets):
    title = "Valley polymer pipe letter No. 405-A dated 2019"
    body = "Inner surface roughness and thermal expansion"
    replace_source(sheets, "A", title, "Pipe catalog", body)
    replace_source(sheets, "B", title.replace("405-A", "406-A"), "Catalog", body)
    q = "Which page in Valley polymer pipe letter No. 405-A dated 2019 gives inner surface roughness?"
    assert choose(sheets, q) == ("source_detail", [2])
    assert choose(sheets, q.replace("405-A", "406-A")) == ("source_detail", [4])
    assert not choose(sheets, q, ids=[3])[1]
    for changed in (
        q.replace("405-A", "405"),
        q.replace("2019", "2020"),
        q.replace("No. 405-A", ""),
        q.replace("inner surface roughness", "surface roughness"),
        q + " PDF 1",
        q + " No. 406-A",
        q + " Rev2",
    ):
        assert not choose(sheets, changed)[1]
    replace_source(sheets, "A", title, body, body)
    assert not choose(sheets, q)[1]


def test_location_model_and_reviewed_row(sheets):
    title = "Riverside meter ZX417"
    replace_source(sheets, "A", title, "Minimum density", "Minimum density moisture limits")
    q = "Where does Riverside ZX417 specify minimum density and moisture limits?"
    assert choose(sheets, q) == ("source_detail", [2])
    assert not choose(sheets, q.replace("ZX417", "ZX41"))[1]
    assert not choose(sheets, q.replace("Riverside", "Hilltop"))[1]
    rows = {71: dict(code="A", page=2, kind="text", ocr_review=True)}
    assert review_rank.requested_pages(sheets, q, rows, [1]) == ("source_detail", [71])


def test_location_needs_an_explicit_parent_and_declines_tied_parts(sheets):
    sheets.con.execute("ALTER TABLE docs ADD COLUMN parent TEXT")
    title = "Technical station report ABC HPS 12.03.91"
    q = "Which sheet of station report ABC HPS 12.03.91 shows liquid phase density limits?"
    body = "Liquid phase density limits"
    replace_source(sheets, "A", title, "Catalog", body)
    replace_source(sheets, "B", title + " brochure", "Data", "Liquid phase")
    assert not choose(sheets, q)[1]
    sheets.con.execute("UPDATE docs SET parent='A' WHERE code='B'")
    assert choose(sheets, q) == ("source_detail", [2])
    assert not choose(sheets, q.replace("HPS", "NPS"))[1]
    replace_source(sheets, "B", title + " brochure", body, "Liquid phase")
    assert not choose(sheets, q)[1]


def test_numbered_long_source_limits_second_search_to_the_eligible_code(sheets):
    q = "Where does Valley energy order No. 522 specify thermal transfer coefficient units?"
    replace_source(sheets, "A", "Valley energy order No. 522", "Cover", "Thermal transfer coefficient units")
    sheets.con.executemany("INSERT INTO pages VALUES ('A',?,'Other')", [(p,) for p in range(3, 14)])
    calls = []

    def more(query, n, codes):
        calls.append((query, n, codes))
        return [2, 4]

    sheets.word_search = more
    assert choose(sheets, q, ids=[1]) == ("source_detail", [2])
    assert len(calls) == 1
    detail, limit, codes = calls[0]
    assert "thermal transfer coefficient units" in detail
    assert "Valley" not in detail and "522" not in detail
    assert (limit, codes) == (48, ["A"])
    sheets.word_search = lambda *args, **kwargs: [4]
    assert not choose(sheets, q, ids=[1])[1]


def test_location_requires_all_words_of_an_unmarked_long_title(sheets):
    title = "Deep reservoir water expansion seminar"
    q = f"Which page of the {title} describes thermal pressure limits?"
    replace_source(sheets, "A", title, "Summary", "Thermal pressure limits")
    assert choose(sheets, q) == ("source_detail", [2])
    assert not choose(sheets, q.replace("reservoir", "seawater"))[1]
    replace_source(sheets, "A", title + " 2015", "Summary", "Thermal pressure limits")
    assert not choose(sheets, q)[1]


def test_location_breaks_ties_by_order_and_preserves_the_original_text(sheets):
    title = "Valley HPT filter"
    q = f"Where in the {title} is the minimum pressure transfer coefficient?"
    first = "Coefficient transfer pressure minimum"
    body = "Minimum pr ~~e~~ ssure transf ~~e~~ r co ~~e~~ fficient"
    replace_source(sheets, "A", title, first, body)
    assert choose(sheets, q) == ("source_detail", [2])
    assert sheets.con.execute("SELECT text FROM pages WHERE code='A' AND page=2").fetchone()[0] == body
    replace_source(sheets, "A", title, "Summary", "Minimum pr ~~e~~ ssure transfer")
    assert not choose(sheets, q)[1]


def test_repeated_table_requires_two_identical_rows_in_the_same_source(sheets):
    title = "Delta TPC reference"
    q = f"Where in the {title} are minimum density limits and maximum sulfur content?"
    body = "|1|Minimum density limits|10|\n|2|Maximum sulfur content|-0.30|"
    copy = body.replace("density limits", "density<br>limits")
    replace_source(sheets, "A", title, body, copy)
    assert choose(sheets, q) == ("repeated_rows", [1, 2])
    for other in (copy.replace("-0.30", "0.30"), copy.replace("|10|", "|100|"), copy.replace("\n", "\n|Other|\n")):
        replace_source(sheets, "A", title, body, other)
        assert not choose(sheets, q)[1]
    replace_source(sheets, "A", title, body, copy)
    sheets.con.execute("INSERT INTO pages VALUES ('A',3,?)", (body,))
    assert not choose(sheets, q)[1]


def test_numbered_document_can_name_the_acronym_only_on_the_target_page(sheets):
    title = "Valley process equipment proposal No. 77-A"
    q = "Where in Valley process equipment proposal No. 77-A is the RXT liquid density measurement range?"
    body = "RXT liquid density measurement range"
    replace_source(sheets, "A", title, "Other model", body)
    assert choose(sheets, q) == ("source_detail", [2])
    assert not choose(sheets, q.replace("77-A", "77-B"))[1]
    for other in ("RXT2", "RXT-3", "RXQ"):
        replace_source(sheets, "A", title, "RXT", body.replace("RXT", other))
        assert not choose(sheets, q)[1]


def test_named_kind_distinguishes_equal_model_titles_but_never_replaces_the_model(sheets):
    sheets.con.execute("ALTER TABLE docs ADD COLUMN parent TEXT")
    body = "maximum mass rated current frequency and service life"
    replace_source(sheets, "A", "Meter AB6811 type description", "Other", body)
    replace_source(sheets, "B", "Reactive energy meter AB6811 passport", body, "Other")
    q = "In the type description of reactive energy meter AB6811 give maximum mass rated current frequency and service life"
    assert choose(sheets, q) == ("source_detail", [2])
    assert choose(sheets, q.replace("type description", "passport")) == ("source_detail", [3])
    assert not choose(sheets, q, (3,))[1]
    assert not choose(sheets, q.replace("AB6811", "AB68110"))[1]
    assert not choose(sheets, q.replace("type description", "passport and type description"))[1]
    replace_source(sheets, "B", "Meter AB6811 type description", body, "Other")
    assert not choose(sheets, q)[1]
    sheets.con.execute("UPDATE docs SET parent='A' WHERE code='B'")
    assert not choose(sheets, q)[1]
    replace_source(sheets, "B", "Meter AB6811 type description", "Certificate", "Other")
    assert choose(sheets, q) == ("source_detail", [2])


def test_model_description_needs_clear_title_and_an_unfinished_passage(sheets):
    name = "Valley meter AB-2ZX.05"
    q = f"In the {name} product type description, give tariff periods daily interval duration and holiday schedule."
    front = "Tariff periods and daily interval duration for"
    body = "2 holiday schedule details"
    replace_source(sheets, "A", name + " product type description", front, body)
    replace_source(sheets, "B", name + " handbook", front, body)
    assert choose(sheets, q) == ("source_detail_pair", [1, 2])
    replace_source(sheets, "A", name + " product type description", front + ".", body)
    assert choose(sheets, q) == ("source_detail", [1])
    assert not choose(sheets, q.replace(".05", ".06"))[1]
    sheets.con.execute("ALTER TABLE docs ADD COLUMN parent TEXT")
    replace_source(sheets, "B", name + " product type description", front, body)
    assert not choose(sheets, q)[1]


def test_model_without_page_prompt_can_select_a_linked_form(sheets):
    sheets.con.execute("ALTER TABLE docs ADD COLUMN parent TEXT")
    sheets.con.execute("UPDATE docs SET parent='A' WHERE code='B'")
    name = "Meter XY802"
    replace_source(sheets, "A", name, "Introduction", "Other equipment")
    replace_source(sheets, "B", name + " form", "Index", "Measured voltage accuracy and service life")
    q = f"What measured voltage accuracy and service life does the {name} form specify?"
    assert choose(sheets, q) == ("source_detail", [4])
    assert not choose(sheets, q.replace("XY802", "XY803"))[1]


def test_named_card_keeps_priority_and_rejects_another_document(lib, monkeypatch):
    from assistant_x.search import ocr_index

    lib.refresh()
    named = lib.con.execute("SELECT code FROM chunks WHERE kind='card' LIMIT 1").fetchone()[0]
    same = lib.con.execute("SELECT id FROM chunks WHERE code=? AND kind='text' LIMIT 1", (named,)).fetchone()[0]
    other = lib.con.execute("SELECT id FROM chunks WHERE code!=? AND kind='text' LIMIT 1", (named,)).fetchone()[0]
    monkeypatch.setattr(lib, "designations_in", lambda *_: [named])
    monkeypatch.setattr(lib, "word_search", lambda *_args, **_kwargs: [other, same])
    monkeypatch.setenv("AX_OCR_SEARCH", "review.sqlite")
    monkeypatch.setattr(ocr_index, "augment", lambda *args: args[-2].update(ocr_review=0))
    for target, cue, expected in [
        (same, "title_passage", True),
        (other, "title_passage", False),
        (same, "quoted_source", False),
    ]:
        monkeypatch.setattr(review_rank, "requested_pages", lambda *_args, **_kwargs: (cue, [target]))
        stats = {}
        results = lib.search(
            'In "test name" find the exact source passage', stats=stats, dense=False, rerank=False, selective=True
        )
        assert results[0]["kind"] == "card" and results[0]["code"] == named
        assert ("primary_cue" in stats) == expected
        if expected:
            assert results[1]["code"] == named
