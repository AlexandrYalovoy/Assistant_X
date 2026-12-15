# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from assistant_x.search import ocr_index, review_rank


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
