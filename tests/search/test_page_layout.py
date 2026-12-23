# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Pairs that keep labels and values fixed and change only the engineering evidence."""

import hashlib
import math
import os

import pymupdf as fitz
import pytest

from assistant_x.intake.tools.assemble_md import page_flags
from assistant_x.server import mcp_server as server, toolsets


@pytest.fixture
def drawing(tmp_path, lib, monkeypatch):
    monkeypatch.setenv("AX_HEAVY_LOCK_FILE", str(tmp_path / "heavy.lock"))
    path = tmp_path / "source.pdf"
    with fitz.open() as doc:
        for reverse in (False, True):
            p = doc.new_page(width=400, height=500)
            for x in (20, 130, 250, 380):
                p.draw_line((x, 60 if x == 250 else 30), (x, 150))
            for y in (30, 60, 90, 120, 150):
                p.draw_line((20, y), (380, y))
            for x, y, t in (
                (30, 49, "Station"),
                (160, 49, "Pressure"),
                (30, 80, "Tag"),
                (145, 80, "Inlet, MPa"),
                (265, 80, "Outlet, mPa" if reverse else "Outlet, MPa"),
                (30, 111, "V-101A"),
                (150, 111, "5"),
                (265, 111, "5"),
                (30, 141, "V-101B"),
                (150, 141, "0"),
                (20, 167, "Note 1. Inlet only."),
            ):
                p.insert_text((x, y), t)
            p.insert_text((20, 222), "Y =", fontsize=16)
            p.insert_text((80, 207), "0.3164", fontsize=15)
            p.draw_line((70, 217), (150, 217))
            p.insert_text((90, 239), "X", fontsize=16)
            p.insert_text((103, 245 if reverse else 231), "2", fontsize=9)
            p.insert_text((310, 220), "(A.3)")
            for x, tag in ((60, "V-101A"), (340, "V-101B")):
                p.draw_circle((x, 335), 32)
                p.insert_text((x - 18, 338), tag)
            p.draw_line((92, 335), (308, 335))
            x, dx = (102, 15) if reverse else (298, -15)
            p.draw_polyline([(x + dx, 327), (x, 335), (x + dx, 343)])
            p.draw_line((100, 430), (320, 430))
            p.draw_line((200, 395), (200, 465))
            if reverse:
                p.draw_circle((200, 430), 3, fill=(0, 0, 0))
        p = doc.new_page(width=400, height=500)
        p.draw_rect((20, 25, 120, 75), color=None, fill=(1, 0, 0))
        p.set_rotation(90)
        scan = doc[0].get_pixmap()
        p = doc.new_page(width=400, height=500)
        p.insert_image(p.rect, pixmap=scan)
        doc.save(path)
    monkeypatch.setattr(server, "_lib", lib)
    monkeypatch.setattr(server, "_owner", object())
    monkeypatch.setattr(server, "ACTIVE_TOOLSET", "one_evidence")
    monkeypatch.setattr(lib, "original", lambda code: (str(path), None))
    yield "N-00001"
    server.release_pdfs()


def inspect(code, page=1, **kw):
    result = server.library("inspect_page", dict(code=code, page=page, **kw))
    assert isinstance(result, dict), result
    return result


def test_group_headers_and_distinct_empty_zero(drawing):
    assert "inspect_page" in toolsets.RESTRICTED["one_evidence"]
    assert "inspect_page" not in toolsets.REFERENCE
    for i, unit in enumerate(("MPa", "mPa"), 1):
        result = inspect(drawing, i, header_rows=2)
        assert result["status"] == "candidates"
        table = result["tables"][0]
        assert table["headers"][2] == ["Pressure", "Outlet, " + unit]
        assert table["headers"][1] == ["Pressure", "Inlet, MPa"]
        assert table["rows"][0]["cells"][2]["text"] == "5"
        assert table["rows"][1]["cells"][1]["state"] == "zero"
        assert table["rows"][1]["cells"][2]["state"] == "blank"
        assert "Inlet only" in table["nearby_text"]


def test_geometry_of_fraction_and_drawing(drawing):
    for i, direction in enumerate(("right", "left"), 1):
        result = inspect(drawing, i)
        fraction = result["fractions"][0]
        assert fraction["numerator"] == "0.3164"
        assert fraction["denominator"] == "X" and fraction["number"] == "(A.3)"
        assert fraction["script"] == ("superscript" if i == 1 else "subscript")
        assert fraction["index"] == "2"
        if i == 1:
            assert fraction["structure"] == ["divide", "0.3164", ["power", "X", "2"]]
        else:
            assert fraction["structure"] is None
        assert result["arrows"][0]["direction"] == direction
        assert result["crossings"][0]["dot_detected"] == (i == 2)
        assert result["connectivity"] == "unverified"
        clipped = inspect(drawing, i, region=[0, 0.54, 1, 0.76])
        assert len(clipped["arrows"]) == 1 and not clipped["tables"] and not clipped["fractions"]
        assert not clipped["crossings"]
    assert inspect(drawing, 4)["status"] == "image_required"


@pytest.mark.parametrize("bad", [[0, 1, 1, 0], [-0.1, 0, 1, 1], [0, 0, 1, math.nan], [0, 0, 1], [], [0, 0, True, 1], "bad"])
def test_bad_regions_are_never_replaced_with_the_entire_page(drawing, bad):
    assert "region" in server.page_image(drawing, 1, region=bad).lower()
    assert inspect(drawing, region=bad)["status"] == "invalid_region"


def test_displayed_coordinates_on_rotated_page(drawing):
    area = [0.85, 0.05, 0.95, 0.30]
    note, img = server.page_image(drawing, 3, region=area, zoom=4)
    assert "region" in note.lower() and "90" in note
    pix = fitz.Pixmap(img.data)
    assert 198 <= pix.width <= 202 and 398 <= pix.height <= 402
    r, g, b = pix.pixel(pix.width // 2, pix.height // 2)
    assert r > 220 and g < 30 and b < 30
    assert "has 4 PDF pages" in str(inspect(drawing, 7))
    assert "region" not in server.page_image(drawing, 1)[0].lower()


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_rotated_drawing_keeps_table_row_order_in_a_displayed_crop(rotation):
    from assistant_x.server import page_layout

    with fitz.open() as doc:
        p = doc.new_page(width=3370, height=2384)
        for x in (3100, 3170, 3240, 3310):
            p.draw_line((x, 2200), (x, 2260))
        for y in (2200, 2220, 2240, 2260):
            p.draw_line((3100, y), (3310, y))
        rows = [("ID", "Inlet, MPa", "Outlet, mPa"), ("P1", "0,125", "-12,5"), ("P2", "1,250", "+12,5")]
        for y, row in enumerate(rows):
            for x, text in enumerate(row):
                p.insert_text((3104 + x * 70, 2212 + y * 20), text, fontsize=4)
        p.set_rotation(rotation)

        def display(rect):
            return [round(v / d, 6) for v, d in zip(rect * p.rotation_matrix, (p.rect.width, p.rect.height) * 2)]

        area = display(fitz.Rect(3080, 2190, 3320, 2280))
        cell = display(fitz.Rect(3240, 2240, 3310, 2260))
        result = page_layout.inspect(p, area, 1)
        assert p.rotation == rotation
        assert result["status"] == "candidates"
        table = result["tables"][0]
        assert table["headers"][2] == ["Outlet, mPa"]
        assert [[c["text"] for c in row["cells"]] for row in table["rows"]] == [list(row) for row in rows[1:]]
        assert table["rows"][1]["cells"][2]["region"] == pytest.approx(cell, abs=0.000002)


def test_pdf_snapshot_links_the_crop_to_the_same_revision(drawing, tmp_path):
    f = tmp_path / "source.pdf"
    data = f.read_bytes()
    stat = f.stat()
    out = inspect(drawing, 1, header_rows=2)
    assert out["source_check"] == "not_checked" and out["identity"] == "snapshot"
    assert out["frame_points"] == [0, 0, 400, 500] and out["rotation"] == 0
    assert out["pdf_sha256"] == hashlib.sha256(data).hexdigest()
    args = dict(code=drawing, page=1, expected_sha256=out["pdf_sha256"], region=out["tables"][0]["region"])
    note, _ = server.library("page_image", args)
    assert out["pdf_sha256"] in note
    old = b"V-101A".hex().encode()
    new = b"V-101Z".hex().encode()
    offset = data.lower().index(old)
    f.write_bytes(data[:offset] + new + data[offset + len(old) :])
    os.utime(f, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    assert stat.st_size == f.stat().st_size and stat.st_mtime_ns == f.stat().st_mtime_ns
    assert "identity changed" in server.library("page_image", args)
    latest = inspect(drawing, 1, header_rows=2)
    assert latest["pdf_sha256"] != out["pdf_sha256"]
    assert latest["tables"]
    assert latest["tables"][0]["rows"][0]["cells"][0]["text"] == "V-101Z"


def test_oversize_pdf_reports_missing_binding_and_never_satisfies_digest(drawing, monkeypatch):
    from assistant_x.server import page_layout

    monkeypatch.setattr(page_layout, "SNAPSHOT_LIMIT", 32)
    out = inspect(drawing, 3)
    assert out["identity"] == "size_limit" and out["pdf_sha256"] is None
    assert out["frame_points"] == [0, 0, 500, 400] and out["rotation"] == 90
    assert "Invalid expected" in server.page_image(drawing, 3, expected_sha256="abcd")
    assert "unavailable" in server.page_image(drawing, 3, expected_sha256="f" * 64)


def test_damaged_original_is_not_evidence(drawing, tmp_path):
    (tmp_path / "source.pdf").write_bytes(b"not a PDF")
    assert inspect(drawing, 1)["status"] == "source_unavailable"


def test_region_limit(drawing, monkeypatch):
    monkeypatch.setattr(server, "MAX_PIXELS", 180000)
    monkeypatch.setattr(server, "MAX_IMAGE_BYTES", 40000)
    note, img = server.page_image(drawing, 4, zoom=50, region=[0, 0.02, 1, 0.94])
    pix = fitz.Pixmap(img.data)
    assert len(img.data) <= 40000 and pix.width * pix.height <= 180000
    assert "region" in note.lower()


@pytest.mark.parametrize(
    "body", ["Y = X / Z", "Q = b\u00b7c", "Y = 0.31 / X\u00b2", "X =<br>2<br>Y", "X = 10\u207b\u2074", "Z    (A.3)"]
)
def test_formula_warning(body):
    assert "formula" in page_flags(body)


def test_no_equation_for_year_prose_or_config():
    for body in ("Edition (2026)", "Data from Table 1", "state=normal", "identifier = 42"):
        assert "formula" not in page_flags(body)
    assert "complex_table" in page_flags("| Tag | Velocity | |\n|---|---|---|\n| | In | Out |\n| F1 | 12 | 12 |")
    assert "uncertain_unit" in page_flags("Salt, mg/dm*")


def test_scan_requires_region_and_honors_machine_lock(drawing):
    from assistant_x.core import lock
    from contextlib import contextmanager

    @contextmanager
    def held(task, **kw):
        raise lock.Busy("occupied")
        yield

    assert inspect(drawing, 4, read_scan=True)["status"] == "region_required"
    with pytest.MonkeyPatch.context() as mp:
        from assistant_x.server import page_layout

        mp.setattr(lock, "heavy_task", held)
        mp.setattr(page_layout, "raster", lambda *_: pytest.fail("busy reader must not allocate images"))
        assert inspect(drawing, 4, read_scan=True, region=[0.02, 0.03, 0.99, 0.32])["status"] == "busy"


def test_real_contention_prevents_scan_even_with_an_inherited_token(drawing, tmp_path, monkeypatch):
    from assistant_x.core import lock
    from assistant_x.server import page_layout

    monkeypatch.setattr(page_layout, "raster", lambda *_: pytest.fail("competing task"))
    assert str(lock.lock_path()) == str(tmp_path / "heavy.lock")
    with lock.heavy_task("test owner"):
        assert inspect(drawing, 4, read_scan=True, region=[0, 0.04, 1, 0.32])["status"] == "busy"
    assert lock.holder() is None


def test_explicit_sheet_check_binds_review_strips_and_rejects_a_new_revision(drawing, monkeypatch):
    from assistant_x.intake.tools import region_ocr
    from assistant_x.server import page_layout

    calls = []
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")

    def fake(png, dpi, psm):
        assert not server._pdf_lock.locked()
        calls.append(psm)
        if psm == 3:
            return [(0.41, 0.2, 0.45, 0.22, "0.5")], "eng"
        if fitz.Pixmap(png).width < 500:
            return [], "eng"
        return [(0.41, 0.59, 0.45, 0.64, "05")], "eng"

    monkeypatch.setattr(region_ocr, "tesseract", fake)
    args = dict(region=[0, 0.04, 1, 0.32], read_scan=True, header_rows=2)
    initial = inspect(drawing, 4, **args)
    digest = initial["pdf_sha256"]
    assert 3 not in calls and "sheet_check" not in initial["ocr"]
    result = inspect(drawing, 4, check_sheet=True, expected_sha256=digest, **args)
    assert calls.count(3) == 1 and result["status"] == "review_required"
    meta = result["ocr"]
    assert meta["sheet_check"]["pdf_sha256"] == digest and meta["sheet_check"]["pdf_page"] == 4
    cell = meta["grid"][2][1]
    assert cell["sheet"]["cpu"]["text"] == "0.5" and cell["text"] is None
    review = meta["review_regions"]
    first = review["rows"][0]
    assert first["row"] == 3 and 2 in first["columns"]
    for strip in (review["header"], first["region"]):
        assert page_layout.region_ok(strip) and strip[0] == 0 and strip[2] == 1
    assert first["region"][1] < cell["region"][1] < cell["region"][3] < first["region"][3]
    assert review["header"][3] < first["region"][3]
    calls.clear()
    assert inspect(drawing, 4, check_sheet=True, expected_sha256="b" * 64, **args)["status"] == "source_mismatch"
    assert inspect(drawing, 4, expected_sha256="bad", **args)["status"] == "invalid_expected_sha256"
    for options in ({}, {"region": args["region"]}):
        invalid = inspect(drawing, 4, check_sheet=True, **options)
        assert invalid["status"] == "invalid_sheet_check"
        assert all(k in invalid["hint"] for k in ("region", "read_scan=true", "check_sheet=true"))
    assert "region" in inspect(drawing, 4, read_scan=True, check_sheet=True)["hint"]
    assert not calls
    monkeypatch.setattr(page_layout, "SNAPSHOT_LIMIT", 1)
    assert inspect(drawing, 4, check_sheet=True, expected_sha256=digest, **args)["status"] == "source_mismatch"
    fallback = inspect(drawing, 4, check_sheet=True, **args)
    assert fallback["ocr"]["sheet_check"]["status"] == "unbound" and 3 not in calls


def test_disputed_row_without_a_header_does_not_invent_a_header_region():
    from assistant_x.server import page_layout

    row = [dict(state="conflict", region=[0.3, 0.01, 0.5, 0.99])]
    result = page_layout._review_regions([row], 0)
    assert result == {"header": None, "rows": [{"row": 1, "columns": [1], "region": [0, 0, 1, 1]}]}


def test_scan_grid_preserves_uncertainty_and_position(drawing, monkeypatch):
    from assistant_x.intake.tools import region_ocr

    def fake(png, dpi, psm):
        assert psm == 6 and dpi >= 250
        assert not server._pdf_lock.locked()
        if fitz.Pixmap(png).width < 500:
            # The isolated batch has its own coordinates. Never return full-grid boxes for that image.
            return [], "eng"
        return [
            (0.1, 0.20, 0.13, 0.24, "Tag"),
            (0.41, 0.22, 0.46, 0.26, "Value"),
            (0.1, 0.59, 0.19, 0.64, "P1"),
            (0.41, 0.59, 0.45, 0.64, "0"),
            (0.78, 0.59, 0.84, 0.64, "5"),
        ], "eng"

    monkeypatch.setattr(region_ocr, "tesseract", fake)
    region = [0, 0.04, 1, 0.32]
    out = inspect(drawing, 4, read_scan=True, region=region, header_rows=2)
    assert out["status"] == "ocr_candidates"
    assert out["identity"] == "snapshot" and out["pdf_sha256"] == inspect(drawing, 4)["pdf_sha256"]
    assert out["ocr"]["engine"] == "tesseract" and out["ocr"]["language"] == "eng"
    grid = out["ocr"]["grid"]
    assert len(grid) == 4 and len(grid[0]) == 3
    assert grid[0][1]["state"] == "open_border"
    assert grid[2][1]["header_check"] == "required"
    assert grid[2][0]["text"] == "P1" and grid[2][1]["text"] == "0"
    assert grid[3][2]["state"] == "unread"
    assert grid[2][1]["region"][1] == pytest.approx(0.18, abs=0.003)
    assert out["structure_check"] == "not_checked"
    assert out["ocr"]["words"][0]["region"][1] == pytest.approx(0.096)


def test_scan_failure_is_reported_without_replacing_text(drawing, monkeypatch):
    from assistant_x.intake.tools import region_ocr

    def fail(*args):
        raise RuntimeError("unavailable")

    monkeypatch.setattr(region_ocr, "tesseract", fail)
    out = inspect(drawing, 4, read_scan=True, region=[0.04, 0.4, 0.7, 0.75])
    assert out["status"] == "ocr_unavailable" and "ocr" not in out


def test_region_encoding_and_subprocess_use_separate_locks(monkeypatch):
    import numpy as np
    from assistant_x.intake.tools import region_ocr
    from types import SimpleNamespace

    tobytes = fitz.Pixmap.tobytes

    def encode(*args):
        assert server._pdf_lock.locked()
        return tobytes(*args)

    def run(*args, **kw):
        assert not server._pdf_lock.locked()
        row = b"5\t1\t1\t1\t1\t1\t20\t5\t40\t10\t90\t+12,5\n"
        return SimpleNamespace(returncode=0, stdout=b"header\n" + row)

    monkeypatch.setattr(fitz.Pixmap, "tobytes", encode)
    monkeypatch.setattr(region_ocr.proc, "run", run)
    monkeypatch.setattr(region_ocr.config, "load", lambda: dict(tesseract="fixture"))
    monkeypatch.setattr(region_ocr.config, "tool_env", lambda cfg: {})
    monkeypatch.setattr(region_ocr.config, "can_ocr", lambda cfg: True)
    monkeypatch.setattr(region_ocr.lang, "tesseract", lambda: "eng")
    out = region_ocr.read(np.full((50, 100), 255, dtype=np.uint8), 300, [0, 0, 1, 1], server._pdf_lock)
    assert out["ocr"]["words"] == [dict(text="+12,5", region=[0.2, 0.1, 0.6, 0.3])]


def test_ocr_lock_token_is_not_exported_to_other_server_jobs(tmp_path, monkeypatch):
    import os
    from assistant_x.core import lock

    monkeypatch.delenv(lock.ENV, raising=False)
    with lock.heavy_task("region", path=tmp_path / "heavy.lock", inherit=False):
        assert lock.ENV not in os.environ


def test_scale_conflict_withholds_decimal_and_marks_dependent_column(drawing, monkeypatch):
    from assistant_x.intake.tools import region_ocr

    def fake(png, dpi, psm):
        return [
            (0.40, 0.19, 0.45, 0.22, "mg/dm?"),
            (0.41, 0.59, 0.45, 0.64, "+125" if dpi == 360 else "+12,5"),
            (0.41, 0.79, 0.45, 0.84, "7"),
        ], "eng"

    monkeypatch.setattr(region_ocr, "tesseract", fake)
    result = inspect(drawing, 4, read_scan=True, region=[0, 0.04, 1, 0.32], header_rows=2)
    ocr = result["ocr"]
    assert result["status"] == "review_required"
    assert ocr["comparison_dpi"] == 300
    value = ocr["grid"][2][1]
    assert value["text"] is None and set(value["readings"]) == {"+125", "+12,5"}
    assert value["state"] == "conflict"
    assert ocr["grid"][3][1]["header_check"] == "required"


def test_incomplete_batch_is_not_cached(tmp_path, monkeypatch):
    from assistant_x.intake.tools import ocr_page
    from types import SimpleNamespace
    from pathlib import Path

    def fake(args, **kw):
        Path(args[1] + ".txt").write_text("A\fB\f", encoding="utf-8")
        Path(args[1] + ".tsv").write_text("header\n1\t1\t0\t0\t0\t0\t0\t0\t10\t10\t-1\t\n", encoding="utf-8")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(ocr_page, "_run", fake)
    monkeypatch.setattr(ocr_page, "tesseract_exe", lambda: "tesseract")
    monkeypatch.setattr(ocr_page, "PRE", {})
    path = str(tmp_path / "scan.png")
    with fitz.open() as doc:
        doc.new_page(width=20, height=30).get_pixmap().save(path)
    assert ocr_page.prerecognise([(0, path), (1, path)], 300, "eng") == 0
    assert not ocr_page.PRE


@pytest.mark.parametrize("cause", ["grid_mismatch", "ocr_timeout", "ocr_unavailable"])
def test_missing_or_shifted_grid_does_not_publish_a_value(cause):
    from assistant_x.intake.tools import region_ocr

    def reading(x):
        cell = dict(state="candidate", region=[x, 0, 0.5, 0.5], text="+125")
        return dict(status="ocr_candidates", ocr=dict(grid=[[cell]], words=["+125"], seconds=0.1))

    alternate = reading(0.1) if cause == "grid_mismatch" else dict(status=cause)
    result = region_ocr.compare(reading(0), alternate, 0)
    assert result["status"] == "review_required"
    assert result["ocr"]["comparison"] == cause
    assert "words" not in result["ocr"]
    cell = result["ocr"]["grid"][0][0]
    assert cell["text"] is None and cell["readings"] == ["+125"]
    assert cell["state"] == "unverified"


def test_read_scan_releases_local_lock_after_permission_error(monkeypatch):
    from assistant_x.core import lock
    from assistant_x.server import page_layout

    def denied(*args, **kwargs):
        raise PermissionError

    monkeypatch.setattr(lock, "heavy_task", denied)
    for _ in range(2):
        result = page_layout.read_scan("test", 1, [0, 0, 1, 1], lambda: pytest.fail("unexpected render"), 0)
        assert result == {"status": "ocr_unavailable"}


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_large_table_returns_usable_regions_without_cell_text(rotation):
    from assistant_x.server import page_layout

    with fitz.open() as doc:
        page = doc.new_page(width=450, height=980)
        for x in range(20, 421, 100):
            page.draw_line((x, 20), (x, 935))
        for i in range(62):
            y = 20 + i * 15
            page.draw_line((20, y), (420, y))
            if i < 61:
                page.insert_text((25, y + 11), f"Item-{i}", fontsize=9)
        page.set_rotation(rotation)
        result = page_layout.inspect(page)
        assert result["status"] == "limit" and "tables" not in result
        parts = result["row_regions"]
        assert len(parts) == 3 and "Item-" not in str(parts)
        seen = []
        for part in parts:
            assert part["first_row"] == len(seen) + 1
            retry = page_layout.inspect(page, part["region"], header_rows=0)
            assert retry["status"] == "candidates"
            rows = retry["tables"][0]["rows"]
            assert len(rows) <= 24
            seen.extend(r["cells"][0]["text"] for r in rows)
            assert part["last_row"] == len(seen)
        assert seen == [f"Item-{i}" for i in range(61)]


def test_region_hints_decline_oversized_or_crossing_rows():
    from types import SimpleNamespace
    from assistant_x.server import page_layout

    rect = fitz.Rect(0, 0, 60, 610)
    rows = [SimpleNamespace(bbox=(0, i * 10, 60, (i + 1) * 10)) for i in range(61)]
    table = SimpleNamespace(rows=rows, row_count=len(rows), col_count=4, bbox=rect)
    assert len(page_layout._row_regions(table, rect, list)) == 3
    rows[19].bbox = (0, 190, 60, 210)
    assert not page_layout._row_regions(table, rect, list)
    table.row_count = 200
    assert not page_layout._row_regions(table, rect, list)
    table.row_count = 60
    assert not page_layout._row_regions(table, rect, list)


def test_unmarked_regions_use_locked_original_and_keep_highlights_isolated(drawing, monkeypatch):
    from assistant_x.server import highlight

    calls = []
    original = highlight.marked_page

    def record(*args):
        calls.append(args[1])
        return original(*args)

    monkeypatch.setattr(highlight, "marked_page", record)
    crop = dict(region=[0.0, 0.0, 1.0, 0.35], zoom=3)
    before = server.page_image(drawing, 2, **crop)[1].data
    assert server.page_image(drawing, 2, quote="Pressure", highlight=False, **crop)[1].data == before
    assert not calls
    assert server.page_image(drawing, 2, quote="Pressure", highlight=True, **crop)[1].data != before
    assert server.page_image(drawing, 2, **crop)[1].data == before
    assert calls == [2]


def test_tag_reread_keeps_both_digits_and_box(monkeypatch):
    import numpy as np
    from assistant_x.intake.tools import region_ocr

    calls = []

    def run(png, dpi, psm, *, numeric=False):
        calls.append(psm)
        return [(0.2, 0.2, 0.8, 0.8, "PT711" if numeric else "PT71")], "eng"

    monkeypatch.setattr(region_ocr, "tesseract", run)
    out = region_ocr.read(np.full((60, 160), 255, np.uint8), 360, [0, 0, 1, 1])
    assert calls == [11, 7]
    assert out["status"] == "review_required"
    word = out["ocr"]["words"][0]
    assert word["text"] == "PT71"
    assert out["ocr"]["instrument_checks"] == [dict(word, alternate="PT711", agrees=False)]
    assert not region_ocr.TAG.fullmatch("12.21")
    assert region_ocr.TAG.fullmatch("PDT2-1")


def test_repeat_checks_source_and_session_before_reuse(drawing, monkeypatch):
    from types import SimpleNamespace
    from assistant_x.intake.tools import region_ocr
    from assistant_x.server import scan_cache

    count = []

    def scan(*args):
        count.append(1)
        return dict(status="review_required", ocr=dict(seconds=2, words=["alt"], grid=[]))

    monkeypatch.setattr(region_ocr, "read", scan)
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    ctx = SimpleNamespace(request_context=SimpleNamespace(session=SimpleNamespace()))
    args = dict(code=drawing, page=4, region=[0.2, 0.2, 0.5, 0.5], read_scan=True)

    def ask(**kw):
        return server.library("inspect_page", dict(args, **kw), ctx=ctx)

    first = ask()
    first["ocr"]["words"].clear()
    second = ask(expected_sha256=first["pdf_sha256"])
    assert second["ocr_reused"] and second["status"] == "review_required" and len(count) == 1
    assert second["ocr"]["words"] == ["alt"] and second["ocr"]["seconds"] == 0
    assert ask(expected_sha256="0" * 64)["status"] == "source_mismatch"
    ctx.request_context.session = SimpleNamespace()
    assert not ask().get("ocr_reused")
    args.update(header_rows=2)
    assert not ask().get("ocr_reused")
    args.update(region=[0.1, 0.2, 0.5, 0.5])
    assert not ask().get("ocr_reused")
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    assert not ask().get("ocr_reused")
    monkeypatch.setattr(scan_cache, "TTL", -1)
    args.update(check_sheet=True)
    assert not ask().get("ocr_reused") and not ask().get("ocr_reused")
    assert len(count) == 7
    monkeypatch.setattr(server.lib(), "original", lambda code: (None, "missing"))
    assert ask()["status"] == "missing_original"


def test_partial_ocr_or_unbound_snapshot_is_not_cached():
    from types import SimpleNamespace
    from assistant_x.server import scan_cache

    session = SimpleNamespace()
    repeat = scan_cache.Repeat(SimpleNamespace(request_context=SimpleNamespace(session=session)))
    assert repeat.lookup(None, "s", "x", 1, [0, 0, 1, 1], 0, True) is None
    repeat.remember(dict(status="ocr_candidates", ocr=dict(words=["A"])))
    repeat.key = ("key",)
    repeat.remember(dict(status="review_required", ocr=dict(sheet_check=dict(gpu_check=dict(status="unavailable")))))
    assert not hasattr(session, "_ax_scan")


def test_repeat_keeps_fixed_grid_retry_caps_only():
    from assistant_x.server.scan_cache import _checked

    assert _checked({"grid": [[{"retry": {"status": "limit"}}, {"retry": {"status": "candidate"}}]]})
    assert not _checked({"sheet_check": {"status": "limit"}})
    assert not _checked({"grid": [[{"retry": {"status": "timeout"}}]]})


def test_new_mcp_request_proxies_reuse_only_the_same_connection(monkeypatch):
    from types import SimpleNamespace
    from assistant_x.server.scan_cache import Repeat
    from assistant_x.intake import config

    monkeypatch.setattr(config, "load", lambda: {})

    def proxy(connection):
        session = SimpleNamespace(_connection=connection)
        return Repeat(SimpleNamespace(request_context=SimpleNamespace(session=session)))

    key = ("a" * 64, "source", "D", 1, [0, 0, 1, 1], 1, True)
    connection = SimpleNamespace()
    first = proxy(connection)
    assert first.lookup(*key) is None
    first.remember(dict(status="review_required", ocr=dict(words=["A"])))
    assert proxy(connection).lookup(*key)["ocr_reused"]
    assert proxy(SimpleNamespace()).lookup(*key) is None
    assert proxy(connection).lookup("b" * 64, *key[1:]) is None


def test_damaged_tag_retry_preserves_original_and_does_not_infer_cable_dot(monkeypatch):
    import numpy as np
    from assistant_x.intake.tools import region_ocr

    area = [0, 0, 1, 1]
    readings = iter([["PT", "211"], ["4", "2K8"], ["P1220"], ["cy8"]])

    def read(*args, **kwargs):
        assert kwargs["numeric"]
        return [(0, 0, 1, 1, w) for w in next(readings)], "eng"

    monkeypatch.setattr(region_ocr, "tesseract", read)
    pixels = np.full((90, 200), 255, np.uint8)
    entries = [
        dict(text=t, region=[0.1, 0.1, 0.9, 0.9])
        for t in ["12.3", "\u0420\u0422!", "4.2\u041a8", "\u0420\u0422220", "cY8", "PT333"]
    ]
    checks = region_ocr._tags(pixels, 360, area, entries, None)
    assert [item["text"] for item in checks] == ["\u0420\u0422!", "4.2\u041a8", "\u0420\u0422220", "cY8"]
    assert checks[0]["alternate"] == "PT211" and checks[0]["retry_text"] == "PT 211"
    assert checks[1]["alternate"] is None and checks[1]["retry_text"] == "4 2K8"
    assert checks[2]["alternate"] is None and checks[2]["visual_key"] == "PT220"
    assert checks[3]["visual_key"] == "CY8"
    assert not any(item["agrees"] for item in checks)


def test_narrow_grid_tag_check_does_not_restore_a_disputed_cell(monkeypatch):
    import numpy as np
    from assistant_x.intake.tools import region_ocr

    def read(*args, **kwargs):
        return [(0.1, 0.1, 0.9, 0.9, "PT211")], "eng"

    def grid(text):
        box = [0.1, 0.1, 0.9, 0.9]
        cells = [[dict(text=text, region=box, state="candidate")]]
        return dict(status="ocr_candidates", ocr=dict(words=[dict(text=text, region=box)], grid=cells, seconds=0, dpi=300))

    monkeypatch.setattr(region_ocr, "tesseract", read)
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    out = region_ocr.compare(
        grid("\u0420\u0422!"), grid("\u0420\u0422?"), 0, pixels=np.full((60, 160), 255, np.uint8), region=[0, 0, 1, 1]
    )
    assert out["status"] == "review_required"
    assert out["ocr"]["instrument_checks"][0]["alternate"] == "PT211"
    assert out["ocr"]["grid"][0][0]["text"] is None
    assert out["ocr"]["grid"][0][0]["readings"] == ["\u0420\u0422!", "\u0420\u0422?"]
