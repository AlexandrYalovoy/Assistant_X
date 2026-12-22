# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from types import SimpleNamespace

import numpy as np
import pytest

from assistant_x.intake.tools import sheet_links, sheet_spans


def grid():
    pixels = np.full((300, 400), 255, dtype=np.uint8)
    pixels[[10, 70, 140, 210, 290], :] = 0
    pixels[:, [10, 100, 200, 300, 390]] = 0
    pixels[11:70, 300] = 255
    pixels[210, 11:100] = 255
    return SimpleNamespace(pixels=pixels, region=[0, 0, 1, 1])


def sample(scan, extra=()):
    def token(x, y, text):
        return ([(x - 12) / 400, (y - 7) / 300, (x + 12) / 400, (y + 7) / 300], text)

    words = [
        token(300, 40, "Flow, m3/h"),
        token(250, 100, "Low"),
        token(350, 100, "High"),
        token(50, 175, "Intake"),
        token(150, 165, "Pump"),
        token(150, 185, "station"),
        token(250, 175, "18"),
        token(350, 175, "33"),
        token(250, 245, "23"),
        token(350, 245, "45"),
        *extra,
    ]
    r = dict(region=[0, 0, 1, 1], detail=dict(boxes=words), sheet=dict(boxes=[]))
    r["spans"] = sheet_spans.locate(scan, r)
    return r


def test_header_path_vertical_group_and_multiline_sibling():
    r = sample(grid())
    result = {v["source"]: v for v in sheet_links.links(r, "detail")["values"]}
    assert result[7]["bounds"] == [3, 4, 3, 4]
    assert result[7]["above"] == [0, 2]
    assert result[7]["left"] == [3, 4, 5]
    assert result[9]["left"] == [3]
    assert result[8]["above"] == [0, 1]
    assert result[8]["units"] == [dict(source=0, text="m3/h")]
    assert result[9]["row_path"] == [dict(bounds=[3, 1, 4, 1], words=[3])]
    assert sheet_links.links(r, "sheet")["values"] == []


@pytest.mark.parametrize("damage", ["partial", "open", "crossing", "L"])
def test_ambiguous_merge_has_no_parent(damage):
    scan = grid()
    extra = []
    if damage == "partial":
        scan.pixels[11:55, 300] = 0
    if damage == "open":
        scan.pixels[10, 200:300] = 255
    if damage == "crossing":
        extra = [([0.47, 0.08, 0.53, 0.16], "split")]
    if damage == "L":
        scan.pixels[70, 201:300] = 255
    r = sample(scan, extra)
    assert not any(0 in c.get("detail", []) for c in r["spans"])


def test_row_key_is_separate_from_name_and_sibling_measurements():
    r = sample(grid())
    r["detail"]["boxes"][3] = ([0.10, 0.51, 0.14, 0.55], "15")
    r["spans"][next(i for i, c in enumerate(r["spans"]) if c.get("detail") == [3])]["bounds"] = [3, 1, 3, 1]
    value = next(v for v in sheet_links.links(r, "detail")["values"] if v["source"] == 7)
    assert value["row_keys"] == [3] and value["left"] == [4, 5]


def test_measurement_assignment_has_a_local_unit_below_a_different_heading():
    r = sample(grid())
    words = r["detail"]["boxes"]
    for i, text in [(0, "Capacity"), (2, "Volume, m3"), (3, "Flow, m3/h"), (4, "Q")]:
        words[i] = (words[i][0], text)
    words[5] = (words[5][0], "Q=")
    value = next(v for v in sheet_links.links(r, "detail")["values"] if v["source"] == 7)
    assert value["units"] == [dict(source=3, text="m3/h")]


def test_unit_column_keeps_product_pressure_out_of_count():
    r = sample(grid())
    words = r["detail"]["boxes"]
    for i, text in [(0, "Items"), (2, "Count"), (4, "Valve"), (5, "12 MPa"), (6, "Piece")]:
        words[i] = (words[i][0], text)
    value = next(v for v in sheet_links.links(r, "detail")["values"] if v["source"] == 7)
    assert value["units"] == [dict(source=6, text="Piece")]
