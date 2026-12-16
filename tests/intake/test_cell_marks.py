# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from copy import deepcopy

import numpy as np
import pytest

from assistant_x.intake.tools import cell_marks, cell_ocr, region_ocr
from assistant_x.server import page_layout

AREA = [0.1, 0.3, 0.8, 0.7]


def field(mark=",", scale=1):
    p = np.full((48, 96), 255, dtype=np.uint8)
    for x in (25, 53):
        p[8:34, x : x + 13] = 0
    if mark:
        p[29 : 39 if mark == "," else 34, 43:48] = 0
    return p.repeat(scale, axis=0).repeat(scale, axis=1)


def cell(text, state="candidate"):
    return dict(text=text, state=state, region=AREA)


def scan(monkeypatch, left, right, repeat, *, state="candidate", headers=0, second=None):
    def data(c):
        return dict(status="ocr_candidates", ocr={"grid": [[c]], "seconds": 0})

    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    monkeypatch.setattr(cell_ocr, "batch", lambda *_: ("checked", [repeat]))
    return region_ocr.compare(
        data(cell(left, state)),
        data(cell(right)),
        headers,
        pixels=field(scale=2),
        comparison_pixels=field() if second is None else second,
        region=AREA,
    )


def test_repeated_missing_comma_suppresses_the_integer_without_inventing_text(monkeypatch):
    out = scan(monkeypatch, "37", "37", "37")
    result = out["ocr"]["grid"][0][0]
    assert out["status"] == "review_required" and result["state"] == "conflict"
    assert result["text"] is None and result["readings"] == ["37", "37"]
    mark = result["separator_check"]
    assert mark["mark"] == "," and mark["after_digits"] == 1 and "candidate" not in mark
    assert mark["region"] == pytest.approx([0.413542, 0.541667, 0.45, 0.625], abs=1e-6)


def test_retry_can_supply_a_reading_but_never_set_the_value(monkeypatch):
    result = scan(monkeypatch, "37 |", "37 |", "3,7")["ocr"]["grid"][0][0]
    assert result["separator_check"]["candidate"] == "3,7"
    assert result["separator_check"]["status"] == "review_required"
    assert result["text"] is None and result["retry"]["text"] == "3,7"


def test_use_two_raw_images_not_a_repaired_tile_or_a_vote(monkeypatch):
    for kw in (dict(state="open_border"), dict(headers=1), dict(second=field(".")), dict(second=field(None))):
        out = scan(monkeypatch, "37", "3,7", "3,7", **kw)
        assert "separator_check" not in out["ocr"]["grid"][0][0]


@pytest.mark.parametrize("bad", ["-3,7", "+3,7", "3,7%", "3,700", "3,8", "3/7", "3 7", "<37", "0.37", "3e7"])
def test_signs_units_and_differing_digits_prevent_suggestions(bad):
    assert cell_marks.separator(dict(readings=["37", bad]), field(), field(scale=2)) is None


def test_edge_rules_and_coordinates_are_checked_on_original_pixels():
    p = field(".")
    p[1:5, :] = 0
    saved = p.copy()
    data = dict(text=None, readings=["37", "37"], sheet=dict(cpu=dict(text="3.7")))
    result, _ = cell_marks.separator(data, p, field(".", 2))
    assert result["candidate"] == "3.7" and result["mark"] == "."
    assert np.array_equal(saved, p)
    for defect in ("touch", "double", "noise", "raised", "shift"):
        q = saved.copy()
        if defect == "touch":
            q[4:8, 25] = 0
        if defect == "double":
            q[30:34, 73:76] = 0
        if defect == "noise":
            q[30:33, 43:48] = 255
        if defect == "raised":
            q[29:34, 43:48] = 255
            q[12:17, 43:48] = 0
        if defect == "shift":
            q = np.roll(q, 12, axis=1)
        assert cell_marks.separator(data, q, field(".", 2)) is None


def test_service_uses_the_other_grid_and_does_not_cross_uncertain_headers(monkeypatch):
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    monkeypatch.setattr(cell_ocr, "batch", lambda *_: ("checked", ["37"]))
    samples = field(scale=2), field()

    def run(title):
        headers = iter(["MPa", title])

        def read(*args):
            grid = [[cell(next(headers))], [cell("37")]]
            return dict(status="ocr_candidates", ocr=dict(seconds=0, grid=deepcopy(grid)))

        monkeypatch.setattr(region_ocr, "read", read)
        load = lambda: ((samples[0], 360), (samples[1], 300), 0)
        from assistant_x.intake.tools import cell_gpu, sheet_ocr

        out = page_layout._read_region("A-10000", 1, AREA, load, 1, None, sheet_ocr.Cache(cell_gpu.Session()))
        return out["ocr"]["grid"][1][0]

    assert run("MPa")["separator_check"]["mark"] == ","
    guarded = run("mPa")
    assert guarded["header_check"] == "required" and "separator_check" not in guarded


def glyphs(text, scale=1):
    """A fixed-width sample with a closed loop, an open crossbar or a curved terminal."""
    p = np.full((40, 16 * len(text) + 16), 255, dtype=np.uint8)
    for i, ch in enumerate(text):
        x = 8 + 16 * i
        digit = p[6:34, x : x + 14]
        digit[:, -3:] = 0
        if ch == "4":
            digit[:18, :3] = 0
            digit[15:18, :] = 0
        elif ch == "0":
            digit[:, :3] = digit[:4, :] = digit[-4:, :] = 0
        elif ch == "9":
            digit[:14, :3] = digit[:4, :] = digit[11:15, :] = digit[-4:, 2:] = 0
    return p.repeat(scale, axis=0).repeat(scale, axis=1)


@pytest.mark.parametrize(
    "number,wrong,shape,position",
    [("918", "418", "upper_opening_and_return", 1), ("1740", "1744", "tall_opening", 4)],
)
def test_shape_only_supports_an_observed_alternative(number, wrong, shape, position):
    source = dict(state="conflict", readings=[wrong, number], text=None)
    before = deepcopy(source)
    hint, box = cell_marks.edge_digit(source, glyphs(number), glyphs(number, 2))
    assert source == before
    assert hint == dict(candidate=number, position=position, status="review_required", shape=shape)
    assert 0 < box[0] < box[2] < 1 and 0 < box[1] < box[3] < 1
    assert cell_marks.edge_digit(source, glyphs(wrong), glyphs(wrong, 2)) is None
    assert cell_marks.edge_digit(source, glyphs(number), glyphs(wrong, 2)) is None
    assert cell_marks.edge_digit(dict(source, state="candidate"), glyphs(number), glyphs(number, 2)) is None


@pytest.mark.parametrize("value", ["419", "498", "18", "9180", "418.0", "-418", "418%", "518", ">418"])
def test_bad_digit_pairs_are_not_resolved(value):
    data = dict(state="conflict", readings=["918", value])
    assert cell_marks.edge_digit(data, glyphs("918"), glyphs("918", 2)) is None


def test_partial_readings_are_retained_and_cannot_replace_a_missing_alternative(monkeypatch):
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    monkeypatch.setattr(cell_ocr, "batch", lambda *_: ("checked", ["418"]))

    def grid(s):
        return dict(status="ocr_candidates", ocr=dict(seconds=0, grid=[[cell(s)]]))

    result = region_ocr.compare(
        grid("8"),
        grid("?18"),
        0,
        pixels=glyphs("918", 2),
        region=AREA,
        comparison_pixels=glyphs("918"),
        sheet_reader=lambda _: {(0, 0): {"cpu": dict(text="918")}},
    )
    data = result["ocr"]["grid"][0][0]
    assert data["readings"] == ["8", "?18"] and data["text"] is None
    assert data["digit_check"]["partial_readings"] and data["digit_check"]["candidate"] == "918"
    assert data["state"] == "conflict" and result["status"] == "review_required"
    assert data["retry"]["text"] == "418" and data["sheet"]["cpu"]["text"] == "918"
    assert cell_marks.edge_digit(dict(data, sheet={}), glyphs("918"), glyphs("918", 2)) is None
    for extra in ["-18", "3", "++8", "7.8", "318", "8,1"]:
        assert cell_marks.edge_digit(dict(data, readings=[extra]), glyphs("918"), glyphs("918", 2)) is None
