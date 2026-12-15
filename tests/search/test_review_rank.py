# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search import ocr_index, review_rank


@pytest.fixture
def primary():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE pages(code TEXT, page INTEGER, text TEXT);
        CREATE TABLE chunks(id INTEGER, code TEXT, page INTEGER, kind TEXT);
        INSERT INTO pages VALUES ('A',1,'Fluid Dynamics Handbook 2018'),('A',3,'Figure 7. Bypass'),
        ('A',4,'pressure gradient flow (5.2) (5.3)'),('A',5,'pressure gradient'),
        ('B',2,'pressure gradient flow (5.2) (5.3)');
        INSERT INTO chunks VALUES (10,'A',1,'text'),(11,'A',3,'text'),(12,'A',4,'text'),
        (13,'A',5,'text'),(14,'B',2,'text'),(15,'A',4,'card');
    """)

    def page(code, number):
        return db.execute("SELECT text FROM pages WHERE code=? AND page=?", (code, number)).fetchone()[0]

    maps = SimpleNamespace(targets=lambda *args: [("Figure 7", 3)])
    try:
        yield SimpleNamespace(con=db, maps=maps, page_text=page)
    finally:
        db.close()


def test_named_figure_and_publication_keep_caption_and_title_page_together(primary):
    query = 'In "Fluid Dynamics Handbook" find Figure 7 and the publication year'
    rows = {10: dict(code="A", title="Fluid Dynamics Handbook")}
    assert review_rank.requested_pages(primary, query, rows, [10]) == ("caption_and_year", [11, 10])
    for phrase in ("year released", "\u0433\u043e\u0434\u0443 \u0432\u044b\u0448\u043b\u043e"):
        changed = query.replace("publication year", phrase)
        assert review_rank.requested_pages(primary, changed, rows, [10]) == ("caption_and_year", [11, 10])
    assert not review_rank.requested_pages(primary, query.replace("7", "8"), rows, [10])[1]
    assert not review_rank.requested_pages(primary, query, dict(rows, b=dict(rows[10], code="B")), [10])[1]
    primary.con.execute("UPDATE pages SET text=text || ' 2001' WHERE page=1")
    assert not review_rank.requested_pages(primary, query, rows, [10])[1]


def test_textbook_needs_the_requested_equation_in_the_matching_body(primary):
    query = "Fluid Dynamics Gas Textbook pressure gradient flow (5.2)"
    rows = {10: dict(code="A", title="Fluid Dynamics Gas Textbook")}
    assert review_rank.requested_pages(primary, query, rows, [12]) == ("named_genre", [12])
    assert not review_rank.requested_pages(primary, query.replace("5.2", "7.9"), rows, [12])[1]
    assert not review_rank.requested_pages(primary, query.replace("Gas", ""), rows, [12])[1]


def test_equipment_table_pairs_exact_serial_with_identification_in_the_same_attachment(primary):
    query = 'At site "North" MX-52 serial No. 003 cooling pump flow pressure volume'
    title = "North MX-52 pump serial 003"
    primary.con.execute("UPDATE pages SET text='Cooling pump serial number 003' WHERE page=1")
    table = "|pump|flow|15|\n|pressure|8|bar|\n|volume|20|L|"
    primary.con.execute("UPDATE pages SET text=? WHERE page=4", (table,))
    first = dict(code="A", page=1, kind="text", title=title, ocr_review=True)
    rows = {10: first, -4: dict(first, page=4)}

    def pick(text=query, hits=rows):
        return review_rank.requested_pages(primary, text, hits, [10])

    assert pick() == ("serial_table", [-4, 10])
    for a, b in [("003", "03"), ("003", "0034"), ("003", "003-5"), ("North", "West"), ("MX-52", "MX-5")]:
        assert not pick(query.replace(a, b))[1]
    assert not pick(query + " and serial 004")[1]
    assert not pick(hits={**rows, 14: dict(first, code="B")})[1]
    assert not pick(hits={**rows, 10: dict(first, ocr_review=False)})[1]
    primary.con.execute("UPDATE pages SET text=? WHERE page=5", (table,))
    assert not pick(hits={**rows, 13: dict(first, page=5)})[1]
    primary.con.execute("UPDATE pages SET text='Cooling pump serial 004' WHERE page=1")
    assert not pick()[1]


def test_unlabeled_title_serial_needs_the_named_site_and_a_labeled_cover(primary):
    question = "For the Bayview storage vessel passport serial 00123 find cycle limits and service life"
    title = "Bayview storage vessel passport 00123"
    front = dict(code="A", kind="text", title=title, ocr_review=True, page=1)
    rows = {10: front, 11: dict(front, page=3), 12: dict(front, page=4)}
    cover = "Storage vessel passport serial 00123"
    primary.con.execute("UPDATE pages SET text=? WHERE page IN (1,3)", (cover,))
    table = "|cycle limits|100|\n|service life|20|\n|volume|5|"
    primary.con.execute("UPDATE pages SET text=? WHERE page=4", (table,))

    def pick(text=question, hits=rows):
        return review_rank.requested_pages(primary, text, hits, [10])

    assert pick() == ("serial_table", [12, 10])
    for word in ("0123", "001234", "00123-2"):
        assert not pick(question.replace("00123", word))[1]
    for a, b in [("Bayview", "Westlake"), ("Bayview", ""), ("serial", ""), ("storage", ""), ("passport", "WX-7")]:
        assert not pick(question.replace(a, b))[1]
    assert not pick(hits={**rows, 14: dict(front, code="B")})[1]
    assert not pick(hits={**rows, 10: dict(front, ocr_review=False)})[1]
    for other in (title + " serial 00789", title + "4", title.replace("Bayview", "Westlake")):
        assert not pick(hits={i: dict(hit, title=other) for i, hit in rows.items()})[1]
    for text in ("Storage vessel passport 00123", "Storage vessel serial 45678"):
        primary.con.execute("UPDATE pages SET text=? WHERE page=1", (text,))
        assert not pick()[1]


def test_schedule_keeps_repeated_dimensions_and_declines_partial_or_conflicting_matches(primary):
    query = "AB-330-XY cooling unit item 12.2 pipe 22x3 and 57\u00d72.5"
    row = dict(code="A", page=3, kind="text", title="AB-330-XY unit pos. 12.2", ocr_review=True)
    rows = {-1: row, -2: dict(row, page=4)}
    primary.con.execute("UPDATE pages SET text='|tube 22x3|ft|10|' WHERE page=3")
    primary.con.execute("UPDATE pages SET text='|tube 22x3|ft|4|\n|tube 57 X 2,5|ft|5|' WHERE page=4")

    def pick(text=query, hits=rows):
        return review_rank.requested_pages(primary, text, hits, [11])

    assert pick() == ("schedule_sizes", [-1, -2])
    for a, b in [("AB-330", "AB-331"), ("12.2", "12.3"), ("22x3", "22x30"), ("22x3", "2x3"), ("22x3", "")]:
        assert not pick(query.replace(a, b))[1]
    assert not pick(hits={**rows, 14: dict(row, code="B")})[1]
    primary.con.execute("UPDATE pages SET text='|tube 57x2.5|ft|8|' WHERE page=5")
    assert not pick(hits={**rows, 13: dict(row, page=5)})[1]
    primary.con.execute("UPDATE pages SET text='plain text 57 x 2.5' WHERE page=4")
    assert not pick()[1]


def test_primary_cues_use_only_eligible_text_and_decline_ambiguous_matches(primary):
    query = 'In "Fluid Dynamics" compare (5.2) and (5.3) pressure gradient flow'
    genre = "Fluid dynamics lecture handbook pressure gradient flow"
    rows = {10: dict(code="A", title="Fluid dynamics lecture handbook")}
    assert review_rank.requested_pages(primary, query, rows, [12, 14]) == ("named_equations", [12])
    assert review_rank.requested_pages(primary, genre, rows, [12, 14]) == ("named_genre", [12])
    for question in (query, genre):
        assert not review_rank.requested_pages(primary, question, rows, [14, 15])[1]
        assert not review_rank.requested_pages(primary, question, {}, [12])[1]
        assert not review_rank.requested_pages(primary, question, dict(rows, b=dict(rows[10], code="B")), [12, 14])[1]
    assert not review_rank.requested_pages(primary, query.replace("5.2", "5.7"), rows, [12])[1]
    assert not review_rank.requested_pages(primary, genre.replace("Fluid", ""), rows, [12])[1]
    assert not review_rank.requested_pages(primary, genre.replace("pressure", ""), rows, [12])[1]


def test_reviewed_table_requires_title_tag_and_unique_body_in_reviewed_pages(primary):
    query = "Pump protocol for unit ZR-28 pressure readings during nominal flow tests"
    title = "Pump unit protocol ZR-28"
    table = "|pressure|readings|flow|\n|---|---|---|\n|nominal|12|15|"
    primary.con.execute("UPDATE pages SET text=? WHERE page=4", (table,))
    hit = dict(code="A", title=title, page=4, kind="text", ocr_review={"text": "other"})
    rows = {-1: hit, 12: hit, 11: dict(hit, page=3)}
    assert review_rank.requested_pages(primary, query, rows, [11]) == ("tagged_table", [-1])
    for changed in ("ZR-29", "", "ZR-28 AB-5"):
        assert not review_rank.requested_pages(primary, query.replace("ZR-28", changed), rows, [11])[1]
    for change in (dict(ocr_review=None), dict(kind="card"), dict(title="Pump ZR-28")):
        assert not review_rank.requested_pages(primary, query, {12: dict(hit, **change)}, [11])[1]
    assert not review_rank.requested_pages(primary, query.replace("pressure", ""), rows, [11])[1]
    primary.con.execute("UPDATE pages SET text=? WHERE page=3", (table,))
    assert not review_rank.requested_pages(primary, query, rows, [11])[1]
    primary.con.execute("UPDATE pages SET text='pressure readings nominal flow' WHERE page=4")
    assert review_rank.requested_pages(primary, query, rows, [11]) == ("tagged_table", [11])


def test_source_selection_does_not_score_a_stem_that_is_a_stop_word(primary, monkeypatch):
    query = "Fluid dynamics lecture handbook pressure gradient flows"
    rows = {10: dict(code="A", title="Fluid dynamics lecture handbook")}
    primary.con.execute("UPDATE pages SET text='pressure gradient filter' WHERE page=5")
    stem = review_rank.common.tokens("flow")[0]
    assert review_rank.requested_pages(primary, query, rows, [12, 13])[1] == [12]
    monkeypatch.setattr(review_rank.common, "STOP", {stem})
    assert stem in review_rank.common.tokens(query, drop_stop=True)
    assert not review_rank.requested_pages(primary, query, rows, [12, 13])[1]


def reading(page, text, gpu="", **fields):
    row = dict(
        code="X", page=page, text=text, title="Plant handbook", label=None, year=None, doc_type="book", designation=""
    )
    return dict(row, **fields), gpu


@pytest.mark.parametrize(
    "query,wrong,correct,reason",
    [
        ("See Table 2.3", "See Table 2.3 for details", "## Table 2.3\nRates", "caption"),
        ("Figure 4", "Figure 40\nSketch", "line<br>Fig. 4. Schematic", "caption"),
        ("Equation 2.2", "Figure 2.2", "A = B\n(2.2)", "equation"),
        ("Page 31 separator inlet", "31 separators", "Separator inlet\n31\n", "printed_page"),
        ("Flange sizes DN 300 PN 2,5", "Flange sizes PN 2.55\n300 | 45", "Flange sizes PN2.5\n|300|44|", "catalog_table"),
    ],
)
def test_source_cues_beat_incidental_mentions(query, wrong, correct, reason):
    pool = [reading(1, wrong), reading(2, "body", correct) if reason != "printed_page" else reading(2, correct)]
    assert review_rank.choose(query, pool) == {("X", 2): reason}
    assert not review_rank.choose(query, pool[:1])


def test_title_and_caption_must_belong_to_one_source():
    pool = [
        reading(1, "Figure 7", title="Other handbook"),
        reading(2, "See Figure 7"),
        reading(3, "Figure 7"),
    ]
    assert review_rank.choose('Figure 7 in "Plant handbook"', pool) == {("X", 3): "caption"}
    assert not review_rank.choose('Figure 7 in "Plant handbook"', pool[:1])
    assert review_rank.choose('"Plant handbook" valve sizing', [reading(4, "Valve sizing")]) == {("X", 4): "title"}


def test_named_book_prefers_several_repeated_terms_over_one_frequent_word():
    query = '"Plant handbook" rotor valve pressure'
    general = reading(1, "Rotor valve pressure " + "rotor " * 30, "Valve pressure")
    detail = reading(2, "Rotor valve pressure. Valve rotor.")
    assert review_rank.choose(query, [general, detail]) == {("X", 2): "title"}
    assert review_rank.title_support({"guide", "shaft"}, {"guide"}, "Guide shafts") == (2, 0)
    assert review_rank.title_support({"guide", "shaft"}, {"guide"}, "Guide shaft2") == (1, 0)
    assert not review_rank.choose(query, [reading(3, "Rotor rotor rotor")])


def test_adjacent_requires_complementary_evidence_in_same_document():
    query = "Example valve housing and adjacent material grade"
    left = reading(3, "Figure 3\nExample valve housing")
    right = reading(4, "Housing material grade")
    assert review_rank.choose(query, [left, right]) == {("X", 3): "adjacent", ("X", 4): "adjacent"}
    for other in (dict(code="Y"), dict(page=5), dict(text="Example valve housing")):
        assert not review_rank.choose(query, [left, (dict(right[0], **other), "")])


def test_year_alone_or_dimension_without_designation_cannot_promote_page():
    pool = [reading(1, "Flow rate 40/80", designation="Grid 42", year=2018), reading(2, "Flow chart", year=2018)]
    assert not review_rank.choose("2018 flow rate chart 40/80", pool)
    assert review_rank.choose("Grid 42 dimensions 40/80", pool) == {("X", 1): "dimension_pair"}
    assert not review_rank.choose("Grid 42 on 40/80/90", pool)


def test_structural_weight_keeps_existing_text_and_filters(lib, tmp_path):
    code = "N-00001"
    raw = lib.page_text(code, 1)
    item = dict(
        source=dict(code=code, page=1, pdf="a" * 64),
        status="checked",
        indexed=raw,
        gpu=dict(lines=[dict(text="Table 48 pressure range")]),
        checks=[],
    )
    path = tmp_path / "review.sqlite"
    ocr_index.build(lib.cfg["db"], path, [item])
    order, rows, scores, stats = [1], {1: dict(code=code, page=1, kind="text", text=raw)}, {1: 0.01}, {}
    ocr_index.augment(lib, path, "Table 48 pressure", {}, order, rows, scores, stats, 60)
    assert stats["source_anchors"] == ["caption"] and scores[1] > 0.05
    assert order == [1] and rows[1]["text"] == raw and rows[1]["ocr_review"]["status"] == "unverified"
    assert not ocr_index.candidates(lib, path, "Table 48 pressure", dict(sections=["E"]))


def test_printed_folio_requires_both_readings_and_uses_title_to_break_ties():
    query = "Page 46 of the piping handbook on material selection"
    wrong = reading(1, "Material selection\n46", title="Power systems")
    correct = reading(7, "Material selection 46\n", "47\n46\n", title="Piping handbook")
    assert review_rank.choose(query, [wrong, correct]) == {("X", 7): "printed_page"}
    for faulty in ("46", "46\n48", "46\n46", "46\n47.5"):
        assert not review_rank.choose(query, [(correct[0], faulty)])
    assert not review_rank.choose(query, [reading(7, "Material selection 46 bars", "46\n47")])
    assert not review_rank.choose(query, [reading(7, "Material selection 46", "46\n47", doc_type="drawing")])


def test_double_footnote_is_not_emphasis_or_a_single_star():
    query = "Double asterisk footnote on valve length"
    wrong = [reading(1, "**Valve length**\n* valve length\n*** valve length"), reading(2, "Valve length\n** weight")]
    assert not review_rank.choose(query, wrong)
    pool = wrong + [reading(3, "** Valve length measured from flange")]
    assert review_rank.choose(query, pool) == {("X", 3): "double_footnote"}
    hits = [dict(code="X", page=3)]
    assert not ocr_index.reserve_pages(query, hits, {})
    assert ocr_index.reserve_pages(query, hits, dict(source_anchors=["double_footnote"])) == hits


def test_table_continuation_needs_distinct_requested_values_and_a_matching_header():
    query = "Compare 4 200 and 15 800 in Table 8.1"
    head = "|Rate|Flow|Mass|\n|---|---|---|\n"
    start = reading(5, "Table 8.1\n" + head + "|1|4 200|2|")
    second = head + "|2|15800|7|"
    result = review_rank.choose(query, [start, reading(6, second)])
    assert result == {("X", 5): "caption", ("X", 6): "table_continuation"}
    for other in (
        reading(6, second, code="Y"),
        reading(7, second),
        reading(6, "Table 8.2\n" + second),
        reading(6, second.replace("15800", "15800.7")),
        reading(6, second.replace("15800", "4200")),
        reading(6, second.replace("Rate|Flow", "Count|Level")),
        reading(6, "Mass at 15 800"),
    ):
        assert review_rank.choose(query, [start, other]) == {("X", 5): "caption"}


def test_nominal_size_list_matches_both_limits_in_order():
    query = "Valve diagram for DN 10-50"
    for sizes in ("10, 20, 40", "10, 50, 40, 50", "10, 30, 50, 65", "10.20, 50", "10, 20, 50 bar"):
        assert not review_rank.choose(query, [reading(1, "Valve diagram DN " + sizes)])
    pool = [reading(2, "Valve diagram DN 10, 20. 30, 50")]
    assert review_rank.choose(query, pool) == {("X", 2): "catalog_sizes"}


def test_two_parenthesized_labels_need_connected_pages_and_shared_words():
    query = "Compare phase balance in (3.1) and (3.9)"
    left = reading(2, "Phase balance (3.1)")
    right = "Phase balance (3.9)"
    assert review_rank.choose(query, [left, reading(3, right)]) == {("X", 2): "equation_pair", ("X", 3): "equation_pair"}
    explicit = query.replace("in", "equations")
    assert review_rank.choose(explicit, [left, reading(3, right)]) == {("X", 2): "equation_pair", ("X", 3): "equation_pair"}
    for wrong in (
        reading(4, right),
        reading(3, right, code="Y"),
        reading(3, "Pressure (3.9)"),
        reading(3, "Phase balance (3.8)"),
    ):
        assert not review_rank.choose(query, [left, wrong])


def test_neighbor_must_add_terms_and_refer_to_the_same_figure():
    query = "Figure 10.1 oil heater outlet flow description"
    caption = reading(6, "Figure 10.1 Oil heater outlet")
    text = "Oil heater outlet flow, see Figure 10.1"
    assert review_rank.choose(query, [caption, reading(5, text)]) == {("X", 6): "caption", ("X", 5): "figure_text"}
    for wrong in (
        reading(4, text),
        reading(5, text, code="Y"),
        reading(5, text.replace("10.1", "10.2")),
        reading(5, text.replace(" flow", "")),
    ):
        assert review_rank.choose(query, [caption, wrong]) == {("X", 6): "caption"}


def test_only_leading_distinct_text_pages_can_survive_reranking():
    rows = {i: dict(code="X", page=p, kind="text", anchor="caption" if p != 1 else None) for i, p in enumerate([1, 1, 2, 3])}
    rows[4] = dict(code="X", kind="card", page=0)
    assert ocr_index.leading_sources([4, 0, 1, 2, 3], rows) == [2]
    assert ocr_index.leading_sources([3, 2, 1, 0], rows) == [3, 2]


@pytest.mark.parametrize("merged", [True, False])
def test_rerank_preserves_leading_reference_within_limits(lib, monkeypatch, tmp_path, merged):
    code = "N-00001"
    item = dict(
        source=dict(code=code, page=1, pdf="a" * 64),
        status="checked",
        indexed=lib.page_text(code, 1),
        gpu=dict(lines=[dict(text="Table 48 pressure range")]),
        checks=[],
    )
    path = tmp_path / "review.sqlite"
    ocr_index.build(lib.cfg["db"], path, [item])
    monkeypatch.setenv("AX_OCR_SEARCH", str(path))
    chunks = [
        r[0]
        for r in lib.con.execute(
            "SELECT min(id) FROM chunks WHERE code=? AND kind='text' GROUP BY page ORDER BY page", (code,)
        )
    ]
    assert len(chunks) >= 3
    monkeypatch.setattr(lib, "word_search", lambda query, **flt: chunks if merged else chunks[1:])

    def demote(query, order, rows, fused, stats):
        assert len(order) >= 3
        return sorted(order, key=lambda i: rows[i]["page"] == 1)

    monkeypatch.setattr(lib, "rerank", demote)
    stats = {}
    result = lib.search("Table 48 pressure", dense=False, rerank=True, max_per_doc=1, stats=stats)
    assert stats["retained_sources"] == 1
    assert [(hit["code"], hit["page"]) for hit in result] == [(code, 1)]
    assert result[0]["ocr_review"]["status"] == "unverified"
    monkeypatch.delenv("AX_OCR_SEARCH")
    assert lib.search("Table 48 pressure", dense=False, rerank=True)[0]["page"] != 1
