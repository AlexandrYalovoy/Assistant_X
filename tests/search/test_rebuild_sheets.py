# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from contextlib import closing
import hashlib
import json
from pathlib import Path

import pytest

from assistant_x.core import common
from assistant_x.core.formats import place_path
from assistant_x.intake.tools import region_ocr
from assistant_x.search import rebuild_plan, rebuild_sheets
from tests.search.conftest import make_library
from tests.search.fake_embedder import embed
from tests.search.test_rebuild import run
from tests.search.test_rebuild_plan import invoke


def test_sheet_readers_only_open_a_session_for_comparison(monkeypatch):
    from assistant_x.intake.tools import cell_gpu, sheet_review
    from assistant_x.server.page_layout import sheet_readers

    sessions = []

    class Session:
        def __init__(self):
            sessions.append(self)
            self.closed = False

        def close(self):
            self.closed = True

    monkeypatch.setattr(cell_gpu, "Session", Session)
    monkeypatch.setattr(sheet_review, "review", lambda page, digest, session=None: (page, digest, session))
    with sheet_readers(compare=False) as readers:
        assert list(readers) == ["cpu"] and readers["cpu"](1, "a") == (1, "a", None)
    assert not sessions
    with pytest.raises(OSError, match="page changed"), sheet_readers(compare=True) as readers:
        assert list(readers) == ["cpu", "gpu"]
        for page in (1, 2):
            assert readers["cpu"](page, "b") == (page, "b", None)
            assert readers["gpu"](page, "b") == (page, "b", sessions[0])
        assert not sessions[0].closed
        raise OSError("page changed")
    assert len(sessions) == 1 and sessions[0].closed


@pytest.fixture
def trial(tmp_path, monkeypatch):
    config = make_library(str(tmp_path / "copy"))
    run(config)
    embed(config)
    cfg = common.load_config(config)
    with closing(common.connect(cfg["db"], readonly=True)) as con:
        rel = con.execute("SELECT file FROM docs WHERE code='N-00001'").fetchone()[0]
    path = Path(place_path(cfg["library_root"], rel))
    job = dict(code="N-00001", page=1, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), region=[0.1, 0.1, 0.8, 0.7])
    plan = rebuild_plan.plan(cfg)["plan_id"]
    manifest = tmp_path / "selection.json"
    manifest.write_text(json.dumps(dict(plan_id=plan, engine="cpu", sheets=[job])), encoding="utf8")
    monkeypatch.setattr(region_ocr, "tesseract", lambda *args: ([(0.2, 0.3, 0.4, 0.5, "OCR-UNVERIFIED")], "eng"))
    return config, cfg, path, manifest, plan


@pytest.mark.parametrize("case", ["ok", "source", "payload", "missing"])
def test_only_complete_bound_evidence_can_switch(trial, monkeypatch, case):
    config, cfg, path, manifest, plan = trial
    invoke(config, monkeypatch, "--full", "--expect-plan", plan, "--review-sheets", str(manifest))
    pending = common.next_db(cfg["index_dir"])
    assert pending and common.current_db(cfg["index_dir"]) == cfg["db"]
    assert rebuild_sheets.lookup(cfg, "N-00001", 1) is None
    if case == "source":
        path.write_bytes(path.read_bytes() + b"changed")
    if case in ("payload", "missing"):
        with closing(common.connect(pending)) as con:
            con.execute("DELETE FROM sheet_evidence" if case == "missing" else "UPDATE sheet_evidence SET payload='{}'")
            con.commit()
    if case != "ok":
        with pytest.raises(SystemExit, match="Sheet review"):
            embed(config)
        assert common.current_db(cfg["index_dir"]) == cfg["db"]
        return
    embed(config)
    active = common.load_config(config)
    assert active["db"] == pending
    result = rebuild_sheets.lookup(active, "N-00001", 1)["readings"]["cpu"]
    assert result["detail"]["boxes"][0][1] == "OCR-UNVERIFIED" and result["status"] == "review_required"
    with closing(common.connect(pending, readonly=True)) as con:
        assert not con.execute("SELECT 1 FROM pages WHERE text LIKE '%OCR-UNVERIFIED%'").fetchone()
    path.write_bytes(path.read_bytes() + b"drift")
    with pytest.raises(ValueError):
        rebuild_sheets.lookup(active, "N-00001", 1)


@pytest.mark.parametrize("case", ["stale", "failed", "wrong_page", "wrong_pdf", "no_guard", "no_gpu"])
def test_failed_selection_preserves_active_pointer(trial, monkeypatch, case):
    config, cfg, path, manifest, plan = trial
    data = json.loads(manifest.read_bytes())
    if case == "stale":
        data["plan_id"] = "old"
    if case == "failed":

        def fail(*args):
            raise OSError("offline")

        monkeypatch.setattr(region_ocr, "tesseract", fail)
    if case == "wrong_page":
        data["sheets"][0]["page"] = 300
    if case == "wrong_pdf":
        data["sheets"][0]["sha256"] = "b" * 64
    if case == "no_gpu":
        data["engine"] = "compare"
        monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    manifest.write_text(json.dumps(data), encoding="utf8")
    options = [] if case == "no_guard" else ["--full", "--expect-plan", plan]
    with pytest.raises(SystemExit):
        invoke(config, monkeypatch, *options, "--review-sheets", str(manifest))
    assert not common.next_db(cfg["index_dir"]) and common.current_db(cfg["index_dir"]) == cfg["db"]


@pytest.mark.parametrize(
    "bad",
    [dict(page=True), dict(page=2**64), dict(turn=45), dict(path="other.pdf"), dict(region=[0, 0, 1, 2]), dict(code="../a")],
)
def test_manifest_cannot_choose_files_or_invalid_regions(tmp_path, bad):
    job = dict(code="N-00001", page=1, sha256="f" * 64)
    job.update(bad)
    path = tmp_path / "requests.json"
    path.write_text(json.dumps(dict(engine="cpu", plan_id="id", sheets=[job])), encoding="utf8")
    with pytest.raises(ValueError):
        rebuild_sheets.load(path, "id")


@pytest.mark.parametrize("kind", ["table", "formula"])
def test_inspection_is_bound_and_remains_outside_search(trial, monkeypatch, kind):
    config, cfg, _, manifest, plan = trial
    data = json.loads(manifest.read_bytes())
    request = data["sheets"][0]
    request["inspect"] = kind
    if kind == "table":
        del request["region"]
    manifest.write_text(json.dumps(data), encoding="utf8")
    invoke(config, monkeypatch, "--full", "--expect-plan", plan, "--review-sheets", str(manifest))
    assert common.current_db(cfg["index_dir"]) == cfg["db"]
    embed(config)
    cfg = common.load_config(config)
    report = rebuild_sheets.lookup(cfg, "N-00001", 1)
    assert report["request"] == request and list(report["readings"]) == ["cpu"]
    row = report["readings"]["cpu"]
    assert row["inspection"]["kind"] == kind and row["inspection"]["status"] == "review_required"
    if kind == "table":
        assert row["region"] == [0, 0, 1, 1] and "checks" in row["inspection"]
    else:
        assert "marks" in row["inspection"]["formula"]
    with closing(common.connect(cfg["db"], readonly=True)) as con:
        assert con.execute("select count(*) from pages where text like '%OCR-UNVERIFIED%'").fetchone()[0] == 0


@pytest.mark.parametrize(
    "change", [dict(inspect="formula"), dict(inspect="table", turn=90), dict(inspect="auto"), dict(inspect=None)]
)
def test_invalid_inspection_is_not_silently_downgraded(tmp_path, change):
    job = dict(code="N-00001", page=1, sha256="a" * 64, **change)
    manifest = tmp_path / "selection.json"
    manifest.write_text(json.dumps(dict(plan_id="id", engine="cpu", sheets=[job])), encoding="utf8")
    with pytest.raises(ValueError):
        rebuild_sheets.load(manifest, "id")


def test_different_field_pixels_prevent_publication(trial, monkeypatch):
    from assistant_x.intake.tools import sheet_review

    config, cfg, _, manifest, plan = trial
    data = json.loads(manifest.read_bytes())
    data["engine"] = "compare"
    data["sheets"][0]["inspect"] = "table"
    manifest.write_text(json.dumps(data), encoding="utf8")

    def fake(*args, session=None, **kwargs):
        view = dict(image_sha256="same", cpu=dict(status="checked"), gpu_check=dict(status="checked"))
        check = dict(cell=0, original_sha256="same", image_sha256="gpu" if session else "cpu")
        return dict(
            sheet=view,
            detail=view,
            spans=[dict(region=[0, 0, 1, 1])],
            status="review_required",
            inspection=dict(kind="table", checks=[check]),
        )

    monkeypatch.setattr(sheet_review, "review", fake)
    monkeypatch.setenv("AX_OCR_ENGINE", "compare")
    with pytest.raises(SystemExit, match="Sheet review"):
        invoke(config, monkeypatch, "--full", "--expect-plan", plan, "--review-sheets", str(manifest))
    assert common.current_db(cfg["index_dir"]) == cfg["db"] and not common.next_db(cfg["index_dir"])
