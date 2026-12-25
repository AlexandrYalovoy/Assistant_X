# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""What a client can discover before its first search, and what a workbook proves."""

import json
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from assistant_x.intake.tools.sheets import NS, PKG, REL
from assistant_x.server import mcp_server as server, texts, toolsets
from assistant_x.setup import skill


def test_first_turn_route():
    for app in ("agent", "claude"):
        text = skill.render("oil-gas-ru", app)
        head = text.split("---")[1]
        assert "role-tekhnolog-ai" in head and "without a key" in head
        assert "role-tekhnolog-ai" not in skill.render("general", app)
        assert "AX stop" in text and len(text) < 5000
    assert "read_scan=true and check_sheet=true" in skill.guide("oil-gas-ru")
    assert "read_scan=true and check_sheet=true" in texts.EVIDENCE_GUIDE
    crop = "page_image(code, page, region=[left,top,right,bottom], zoom=4)"
    assert crop in texts.EVIDENCE_GUIDE and crop in skill.guide("oil-gas-ru")
    for term in ("before public", "self-contained", "other chats", "first question"):
        assert term in texts.EVIDENCE_ROUTE
    for term in ("read_cells", "edition", "private", "page_image", "conditions"):
        assert term in texts.EVIDENCE_GUIDE
    assert "read_cells" in toolsets.RESTRICTED["one_evidence"]
    assert "only verified section and table numbers" in texts.EVIDENCE_GUIDE
    assert "bound and sign even in parentheses" in texts.EVIDENCE_GUIDE
    assert "Reuse completed checks" in texts.EVIDENCE_GUIDE
    assert "read_cells" not in toolsets.REFERENCE


def test_secondary_previews_keep_source_warnings_and_full_read_mode():
    text = "Long text about a compressor. " * 100
    hit = dict(kind="card", text=text)
    assert len(server._preview("compressor", hit, True, 1)) <= 301
    assert server._preview("compressor", hit, False, 1) == text
    assert server._preview("compressor", dict(hit, publication={"year": 2005}), True, 1) == text
    assert server._preview("compressor", dict(hit, ocr_review={"gpu": "test"}), True, 1) == text
    assert hit["text"] == text


def test_evidence_catalog_pages_keep_the_same_filters(monkeypatch):
    rows = [dict(code=f"L-{i:05d}", title="Book", section="L", year=2001, topics="") for i in range(29)]

    def listing(text, **filters):
        assert text == "Book" and filters["sections"] == ["L"]
        return rows

    monkeypatch.setattr(server, "lib", lambda: SimpleNamespace(list_docs=listing, cfg={}))
    monkeypatch.setattr(server, "empty_library", lambda: None)
    monkeypatch.setattr(server.publication, "annotate", lambda *args: None)
    monkeypatch.setattr(server, "ACTIVE_TOOLSET", "one_evidence")
    args = {"text": "Book", "sections": ["L"]}
    first = server.list_documents(**args)
    second = server.list_documents(**args, offset=24)
    assert "offset=24" in first and rows[24]["code"] not in first
    assert rows[24]["code"] in second and rows[0]["code"] not in second
    assert "nonnegative" in server.list_documents(**args, offset=-1)
    monkeypatch.setattr(server, "ACTIVE_TOOLSET", "one")
    assert server.list_documents(**args).splitlines() == first.splitlines()[:-1] + second.splitlines()


def book(path, *, mode="Internal", prefix="", target="worksheets/sheet1.xml", properties=""):
    with ZipFile(path, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{NS[1:-1]}" xmlns:r="{REL[1:-1]}">{properties}<sheets>'
            '<sheet name="Plant" r:id="r1"/><sheet name="Secret" state="veryHidden" r:id="r2"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{PKG[1:-1]}">'
            f'<Relationship Id="r1" TargetMode="{mode}" Target="{target}"/></Relationships>',
        )
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{NS[1:-1]}"><si><t>Unit</t></si></sst>')
        z.writestr(
            "xl/worksheets/sheet1.xml",
            prefix + f'<worksheet xmlns="{NS[1:-1]}">'
            '<cols><col min="65" max="65" hidden="1"/></cols><sheetData><row r="1">'
            '<c r="BI1" t="s"><v>0</v></c><c r="BJ1"><v>0</v></c><c r="BK1"><f>2-2</f><v>0</v></c>'
            '<c r="BL1"><f>3+4</f></c><c r="BM1"><v>999</v></c><c r="BN1"/>'
            '</row><row r="2" hidden="1"><c r="BI2"><v>999</v></c></row>'
            '<row r="3"><c r="BI3" t="inlineStr"><is><t>Header</t></is></c></row>'
            '<row r="8"><c r="U8" t="inlineStr"><is><t>kg/h</t></is></c></row>'
            '<row r="15"><c r="U15"/><c r="V15"><v>0</v></c></row>'
            '<row r="16"><c r="T16"><v>0</v></c><c r="U16"><v>0</v></c></row></sheetData>'
            '<mergeCells><mergeCell ref="BI3:BK3"/></mergeCells></worksheet>',
        )
        z.writestr("xl/vbaProject.bin", b"ignored")


@pytest.fixture
def folder(tmp_path, monkeypatch):
    p = tmp_path / "library" / "docs"
    p.mkdir(parents=True)
    book(p / "N-00001_annex.xlsm")
    book(p / "N-000010_other.xlsx")
    doc = dict(file=r"library\docs\N-00001.pdf", card=json.dumps({"doc": {"edition": "Rev B"}}))
    lib = SimpleNamespace(cfg={"library_root": str(tmp_path)}, doc=lambda c: doc if c == "N-00001" else None)
    monkeypatch.setattr(server, "lib", lambda: lib)
    monkeypatch.setattr(server, "empty_library", lambda: None)
    monkeypatch.setattr(server, "ACTIVE_TOOLSET", "one_evidence")
    return p, doc


def call(**kw):
    return json.loads(server.library("read_cells", dict(code="N-00001", **kw)))


def test_direct_cells(folder):
    listing = call()
    assert listing["sheets"] == ["Plant"] and listing["workbook"] == "N-00001_annex.xlsm"
    assert listing["date_system"] == "1900"
    result = call(sheet="Plant", cell_range="bi1:bo3")
    assert result["edition"] == "Rev B" and len(result["sha256"]) == 64
    cells = {r["address"]: r for r in result["cells"]}
    assert len(cells) == 21 and "999" not in str(cells)
    assert cells["BI1"]["value"] == "Unit"
    assert cells["BJ1"]["value"] == "0" and cells["BJ1"]["status"] == "literal"
    assert cells["BK1"]["value"] == "0" and cells["BK1"]["status"] == "cached"
    assert cells["BL1"]["formula"] == "3+4" and cells["BL1"]["status"] == "no_cache"
    assert cells["BM1"]["status"] == cells["BI2"]["status"] == "hidden"
    assert cells["BN1"]["status"] == "blank" and cells["BO1"]["status"] == "absent"
    assert cells["BJ3"]["anchor"] == "BI3"


@pytest.mark.parametrize(
    ("properties", "expected"),
    [
        ("<workbookPr/>", "1900"),
        ('<workbookPr date1904="false"/>', "1900"),
        ('<workbookPr date1904="0"/>', "1900"),
        ('<workbookPr date1904="true"/>', "1904"),
        ('<workbookPr date1904="1"/>', "1904"),
        ('<workbookPr date1904="maybe"/>', "unknown"),
        ('<workbookPr/><workbookPr date1904="1"/>', "unknown"),
    ],
)
def test_excel_date_system_preserves_raw_values(folder, properties, expected):
    path, _ = folder
    book(path / "N-00001_annex.xlsm", properties=properties)
    result = call(sheet="Plant", cell_range="BJ1:BK1")
    assert call()["date_system"] == result["date_system"] == expected
    assert [c["value"] for c in result["cells"]] == ["0", "0"]
    assert result["cells"][1]["formula"] == "2-2"


@pytest.mark.parametrize("bad", ["A0", "A1:XFD1048576", "XFE1", "A1:Z9", "A2:A1", "../x", "A1;C3"])
def test_reject_range(folder, bad):
    assert "error" in call(sheet="Plant", cell_range=bad)


def test_scoped_files(folder):
    path, doc = folder
    assert "error" in call(sheet="Secret", cell_range="A1")
    assert "error" in call(workbook="../N-00001_annex.xlsm")
    book(path / "N-00001_second.xlsx")
    assert len(call()["workbooks"]) == 2
    assert "cells" not in call(sheet="Plant", cell_range="BI1")
    assert call(workbook="N-00001_second.xlsx")["sheets"] == ["Plant"]
    doc["file"] = "../elsewhere.xlsm"
    assert "error" in call()
    doc["file"] = "index/N-00001.xlsx"
    book(path.parents[1] / "N-00001.xlsx")
    assert "error" in call()


@pytest.mark.parametrize("opts", [dict(mode="External"), dict(target="../sheet1.xml"), dict(prefix="<!DOCTYPE worksheet>")])
def test_reject_unsafe_parts(folder, opts):
    path, _ = folder
    book(path / "N-00001_annex.xlsm", **opts)
    assert "error" in call(sheet="Plant", cell_range="BI1")


def test_blank_before_change_zero_after_change_and_header_sources(folder):
    result = call(sheet="Plant", cell_range="T15:V16", header_cells="BI3", unit_cell="U8")
    assert [cell["status"] for cell in result["cells"]] == ["absent", "blank", "literal", "literal", "literal", "absent"]
    assert [cell["value"] for cell in result["cells"][2:5]] == ["0"] * 3
    assert result["headers"][0]["address"] == "BI3" and result["headers"][0]["value"] == "Header"
    assert result["unit"]["address"] == "U8" and result["unit"]["value"] == "kg/h"
    assert call(sheet="Plant", cell_range="T15", unit_cell="BM1")["unit"] == dict(address="BM1", status="hidden")
    assert "error" in call(sheet="Plant", cell_range="A1:J10", unit_cell="U8")


def test_headers_as_json_list_match_csv_and_preserve_cell_limits(folder):
    args = dict(sheet="Plant", cell_range="T15", unit_cell="U8")
    result = call(**args, header_cells=[" bi3 ", "bm1", "BI3"])
    assert result == call(**args, header_cells="BI3,BM1")
    assert result["headers"][1] == {"address": "BM1", "status": "hidden"}
    assert "error" in call(sheet="Plant", cell_range="A1:J10", header_cells=["U8"])
    assert len(call(sheet="Plant", cell_range="A1:J10", header_cells=["A1"])["cells"]) == 100


@pytest.mark.parametrize("bad", [["A1,B1"], [1], [None], [" "], [["B2"]], ["A1"] * 9, ["XFE1"], "A1:B1", {}])
def test_header_error_describes_the_expected_argument(folder, bad):
    result = call(sheet="Plant", cell_range="T15", header_cells=bad)
    assert "header_cells" in result["error"]


def test_stateless_evidence_search_recovers_only_the_read_only_guide(monkeypatch):
    monkeypatch.setattr(server, "ACTIVE_TOOLSET", "one_evidence")
    monkeypatch.setattr(server, "COMPACT", False)
    monkeypatch.setattr(server, "_searched", set())
    monkeypatch.setattr(server, "skill_note", lambda *a: "")
    monkeypatch.setattr(server, "client_name", lambda ctx: "test")
    ctx = SimpleNamespace(request_context=SimpleNamespace(session=object()))
    assert server.first_rules(ctx) == texts.EVIDENCE_GUIDE
    assert server.first_rules(ctx) == ""
    assert "Skip unrequested dates" in texts.EVIDENCE_GUIDE
    assert "title block" in texts.EVIDENCE_GUIDE
    assert "leads_only" in texts.EVIDENCE_GUIDE and "named_title_mismatch" in texts.EVIDENCE_GUIDE
    assert "semantic_pending" in texts.EVIDENCE_GUIDE and "retry_after_seconds" in texts.EVIDENCE_GUIDE
    assert "read_scan=true and check_sheet=true" in texts.EVIDENCE_GUIDE


def test_full_answer_context_waits_for_semantic_models(monkeypatch):
    from assistant_x.search import context

    calls = []
    monkeypatch.setattr(server, "empty_library", lambda: "")
    monkeypatch.setattr(server, "full_mode", lambda: True)
    monkeypatch.setattr(server, "wait_models", calls.append)
    monkeypatch.setattr(
        context,
        "build",
        lambda *args, **kwargs: {"status": "ok", "evidence_status": "pages_available", "pages": [], "matches": []},
    )
    out = server.answer_context("pipeline", "balanced")
    assert out["status"] == "ok" and calls == [server.REFERENCE_WAIT]


def test_tail_previews_keep_the_original_evidence_route_for_conflicts():
    hit = dict(text="valve dimensions " * 200, kind="text")
    assert len(server._preview("valve", hit, True, 5)) < len(server._preview("valve", hit, True, 2))
    assert server._preview("valve", dict(hit, publication={"status": "conflict"}), True, 5) == server._preview(
        "valve", hit, False, 5
    )
