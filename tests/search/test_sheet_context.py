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
