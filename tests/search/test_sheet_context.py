# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import sys

import pytest

from assistant_x.search import sheet_context


@pytest.fixture
def record():
    coords = [0, 0, 1, 1]
    words = ["Pressure", "kPa", "Outlet", "Inlet", "-15", "15", "Other"]
    cells = [
        dict(row=i, column=j, detail=[index], sign_review=[])
        for index, (i, j) in enumerate([(3, 1), (3, 2), (1, 4), (1, 3), (3, 4), (3, 3), (4, 4)])
    ]
    cells[4].update(sheet=[0], sign_review=[0], scale_conflict=True)
    detail = dict(
        boxes=[[coords, w] for w in words],
        sign_review=[dict(text="-15", suggestion="+/-15")],
        grid=[[dict(state="open_border", text=""), dict(state="grouped_candidate", text="1 201")]],
    )
    cpu = dict(cell_map=dict(cells=cells), sheet=dict(boxes=[[coords, "+15"]]), detail=detail)
    gpu = dict(detail=dict(grid=[]))
    return dict(request=dict(code="N-00001", page=2), readings=dict(cpu=cpu, gpu=gpu))


def test_cell_preserves_signs_scales_and_axes(record):
    data = sheet_context.select(record, 3, 4)
    assert data["status"] == "review_required" and set(data["readings"]) == {"cpu"}
    item = data["readings"]["cpu"]
    assert [x["detail"][0][1] for x in item["left"]["cells"]] == ["Pressure", "kPa", "15"]
    assert [x["detail"][0][1] for x in item["above"]["cells"]] == ["Outlet"]
    target = item["target"]
    assert target["scale_conflict"] and target["detail"][0][1] == "-15" and target["sheet"][0][1] == "+15"
    assert target["sign_review"][0]["suggestion"] == "+/-15"
    assert sheet_context.select(record, 3, 4) == data


def test_missing_cells_are_not_filled_from_another_grid(record):
    assert sheet_context.select(record, 1, 2)["status"] == "unmapped"
    assert sheet_context.select(record, 1, 1, "detail")["status"] == "unmapped"
    assert sheet_context.select(record, 1, 2, "detail")["readings"]["cpu"]["target"]["text"] == "1 201"
    for row, col, grid in [(0, 1, "detail"), (1, False, "context"), (1, 1, "wrong")]:
        with pytest.raises(ValueError):
            sheet_context.select(record, row, col, grid)


def test_wide_table_keeps_first_and_nearest_cells(record):
    cells = record["readings"]["cpu"]["cell_map"]["cells"]
    cells.extend(dict(row=7, column=j, sign_review=[]) for j in range(9, 0, -1))
    left = sheet_context.select(record, 7, 9)["readings"]["cpu"]["left"]
    assert [c["column"] for c in left["cells"]] == [1, 2, 3, 8] and left["omitted"] == 4


def test_command_checks_source_before_display(record, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", "view --config path --code N-00001 --page 2 --row 3 --column 4".split())
    monkeypatch.setattr(sheet_context.common, "load_config", lambda p: p)
    monkeypatch.setattr(sheet_context.rebuild_sheets, "lookup", lambda *a: record if a == ("path", "N-00001", 2) else None)
    sheet_context.main()
    assert json.loads(capsys.readouterr().out) == sheet_context.select(record, 3, 4)

    def changed(*args):
        raise ValueError("Source changed")

    monkeypatch.setattr(sheet_context.rebuild_sheets, "lookup", changed)
    with pytest.raises(SystemExit):
        sheet_context.main()
    assert not capsys.readouterr().out


def test_point_expands_local_paths_without_mutating_the_grid(record):
    reading = record["readings"]["cpu"]
    link = dict(source=4, row_keys=[5], header_path=[dict(bounds=[1, 3, 1, 4], words=[2])])
    reading["links"] = dict(detail=dict(values=[link]))
    item = sheet_context.at_point(record, 0.5, 0.5)["readings"]["cpu"]["detail"]
    assert item["header_path"][0]["words"][0][1] == "Outlet"
    assert item["row_keys"][0][1] == "15"
    assert link["header_path"][0]["words"] == [2]


def test_interpretations_at_point_keep_scale_and_ambiguous_sign_separate(record):
    cpu = record["readings"]["cpu"]
    link = dict(source=4, left=[0, 1], above=[2], peers=[5], sign_review=0)
    cpu["links"] = dict(detail=dict(values=[link]), sheet=dict(titles=[[0]]))
    out = sheet_context.at_point(record, 0.5, 0.5)
    assert out["status"] == "review_required" and set(out["readings"]) == {"cpu"}
    item = out["readings"]["cpu"]["detail"]
    assert item["target"][1] == "-15" and item["left"][1][1] == "kPa"
    assert item["above"][0][1] == "Outlet" and item["sign_review"]["suggestion"] == "+/-15"
    assert out["readings"]["cpu"]["sheet"]["kind"] == "title"
    cpu["links"]["detail"]["values"].append(dict(link))
    assert sheet_context.at_point(record, 0.5, 0.5)["readings"]["cpu"]["detail"] == dict(status="ambiguous", count=2)


def test_point_does_not_snap_to_another_value(record):
    assert sheet_context.at_point(record, 0, 0)["status"] == "unmapped"
    for x in (-0.01, 1.1, True, float("nan")):
        with pytest.raises(ValueError):
            sheet_context.at_point(record, x, 0)


def test_exclusive_modes(record, monkeypatch, capsys):
    args = "view --config path --code N-00001 --page 2 --at 0.4 0.2".split()
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(sheet_context.common, "load_config", lambda p: p)
    monkeypatch.setattr(sheet_context.rebuild_sheets, "lookup", lambda *a: record)
    sheet_context.main()
    assert json.loads(capsys.readouterr().out) == sheet_context.at_point(record, 0.4, 0.2)
    args.extend(["--row", "1"])
    with pytest.raises(SystemExit):
        sheet_context.main()


def test_point_unit_options_keep_provenance_without_extracting_a_suffix(record):
    reading = record["readings"]["cpu"]
    running = "\u043f\u043e\u0433.\u043c"
    link = dict(
        source=4,
        left=[0, 1],
        above=[2],
        witnesses=[dict(source=1, text=running)],
        unit_options=[dict(source=1, text="\u043c"), dict(source=2, text="USD"), dict(source=0, text="mm")],
    )
    reading["links"] = dict(detail=dict(values=[link]))
    result = sheet_context.at_point(record, 0.5, 0.5)["readings"]["cpu"]["detail"]
    assert [(x["text"], x["axis"], x["word"][1]) for x in result["unit_options"]] == [
        ("USD", "header", "Outlet"),
        ("mm", "row", "Pressure"),
    ]
    assert result["witnesses"][0]["text"] == running
    assert len(link["unit_options"]) == 3


def test_point_surfaces_different_readings_without_choosing(record):
    cpu = record["readings"]["cpu"]
    cpu["links"] = dict(detail=dict(values=[dict(source=4)]))
    gpu = record["readings"]["gpu"]
    gpu.update(links=dict(sheet=dict(values=[dict(source=0)])), sheet=cpu["sheet"])
    result = sheet_context.at_point(record, 0.5, 0.5)
    assert result["status"] == "review_required"
    assert result["different_readings"] == ["+15", "-15"]
    gpu["sheet"] = dict(boxes=[cpu["detail"]["boxes"][4]])
    assert "different_readings" not in sheet_context.at_point(record, 0.5, 0.5)
