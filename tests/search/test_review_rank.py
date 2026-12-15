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
