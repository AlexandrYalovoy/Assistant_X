# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import numpy as np
import pytest

from assistant_x.intake.tools import sheet_grid


def grid():
    pixels = np.full((200, 300), 255, dtype=np.uint8)
    pixels[[10, 60, 110, 160], :] = 0
    pixels[:, [10, 100, 200, 290]] = 0
    return SimpleNamespace(pixels=pixels, region=[0, 0, 1, 1])


def resolve(scan, detail, sheet=(), **extra):
    evidence = dict(region=[0.1, 0.1, 0.9, 0.8], detail=dict(boxes=detail, **extra), sheet=dict(boxes=sheet))
    return sheet_grid.locate(scan, evidence)["cells"]


def test_outer_boundaries_can_be_outside_selection():
    assert sheet_grid.context([0.04, 0.1, 0.94, 0.8]) == pytest.approx([0, 0.06, 1, 0.84])
    scan = grid()
    boxes = [
        ([0.13, 0.1, 0.21, 0.25], "flow"),
        ([0.37, 0.12, 0.44, 0.23], "min"),
        ([0.37, 0.34, 0.44, 0.45], "35"),
        ([0.52, 0.34, 0.59, 0.45], "kg"),
    ]
    cells = resolve(scan, boxes)
    assert [(c["row"], c["column"], c["detail"]) for c in cells] == [(1, 1, [0]), (1, 2, [1]), (2, 2, [2, 3])]


@pytest.mark.parametrize("case", ["open", "internal", "overlap", "empty", "noise"])
def test_missing_borders_and_ambiguous_tokens_never_bind(case):
    scan = grid()
    boxes = [([0.37, 0.34, 0.44, 0.45], "35")]
    if case == "open":
        scan.pixels[65:105, 100] = 255
    if case == "internal":
        scan.pixels[60:111, 155] = 0
    if case == "overlap":
        boxes.append(([0.30, 0.35, 0.38, 0.46], "-"))
    if case == "empty":
        boxes.append(([0.5, 0.34, 0.6, 0.45], ""))
    if case == "noise":
        scan.pixels[:] = 255
    assert not resolve(scan, boxes)


def test_scale_conflict_and_sign_hint_keep_source_indices():
    area = [0.37, 0.34, 0.44, 0.45]
    signs = [dict(region=area, suggestion="\u00b110")]
    (cell,) = resolve(grid(), [(area, "+10")], [(area, "10")], sign_review=signs)
    assert cell["scale_conflict"] and cell["sign_review"] == [0]
    assert cell["detail"] == cell["sheet"] == [0]


def test_thousands_require_a_clean_gap_even_on_expanded_raster():
    scan = grid()
    words = [([0.37, 0.35, 0.42, 0.48], "12"), ([0.445, 0.35, 0.60, 0.48], "345,90")]
    assert resolve(scan, words)[0]["grouped"] == {"detail": "12 345,90"}
    scan.pixels[83, 130] = 0
    assert "grouped" not in resolve(scan, words)[0]


def test_dense_rows_and_shaded_header_do_not_use_digit_stems_as_columns():
    scan = grid()
    scan.pixels[44:61, :] = 0
    scan.pixels[65:85, 140] = scan.pixels[115:135, 140] = 0
    (cell,) = resolve(scan, [([0.37, 0.34, 0.49, 0.45], "17")])
    assert cell["row"] == cell["column"] == 2
    assert cell["region"][2] > 0.65
