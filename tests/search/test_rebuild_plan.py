# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A preview never populates or switches the active database, even with broken inputs."""

import json, sys
from pathlib import Path

import pytest

from assistant_x.core import common
from assistant_x.search import build_index, rebuild_plan
from tests.search.conftest import make_library
from tests.search.test_rebuild import run


@pytest.fixture
def config(tmp_path):
    return make_library(str(tmp_path / "preview"))


def preview(config, monkeypatch, capsys, status=0):
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["build", "--config", config, "--plan"])
    with pytest.raises(SystemExit) as exc:
        build_index.main()
    assert exc.value.code == status
    out = capsys.readouterr().out
    assert config not in out and "N-00001" not in out
    return json.loads(out)


def test_empty_target_and_unchanged_database(config, monkeypatch, capsys):
    cfg = common.load_config(config)
    before = preview(config, monkeypatch, capsys)
    assert before["active"]["documents"] == 0 and not Path(cfg["db"]).exists()
    assert before["changes"]["added"] == 7 and before["ocr"] is False
    assert before["inputs"]["cards"] == 6 and before["inputs"]["parts"] == 1
    assert before["inputs"]["pages"] == 11
    assert sum(before["issue_counts"].values()) == before["warnings"]
    run(config)
    catalog = Path(cfg["catalog"])
    start = catalog.stat().st_mtime_ns
    after = preview(config, monkeypatch, capsys)
    assert after["switch"] == "on_build" and not any(after["changes"].values())
    assert after["plan_id"] != before["plan_id"]
    assert after["plan_id"] == preview(config, monkeypatch, capsys)["plan_id"]
    assert common.current_db(cfg["index_dir"]) == cfg["db"]
    assert catalog.stat().st_mtime_ns == start


def test_preview_skips_machine_migration_and_respects_busy_lock(config, monkeypatch, capsys):
    from assistant_x.cli import main as cli
    from assistant_x.core import lock

    monkeypatch.setattr(cli, "take_over", lambda: pytest.fail("moved machine data"))
    monkeypatch.delitem(sys.modules, build_index.__name__)
    args = ["build", "--config", config, "--plan"]
    monkeypatch.setattr(sys, "argv", args)
    assert cli.main(args) == 0
    assert json.loads(capsys.readouterr().out)["inputs"]["pages"] == 11
    with lock.heavy_task("other job", inherit=False):
        assert cli.main(args) == 3
    assert not Path(common.load_config(config)["db"]).exists()


def test_changed_text_and_lost_document(config):
    run(config)
    cfg = common.load_config(config)
    first = rebuild_plan.plan(cfg)
    path = Path(cfg["texts_dir"], "N-00001.md")
    path.write_text(path.read_text(encoding="utf8") + "edit\n", encoding="utf8")
    changed = rebuild_plan.plan(cfg)
    assert changed["changes"]["changed"] == 1 and first["plan_id"] != changed["plan_id"]
    Path(cfg["cards_dir"], "E-00001.json").unlink()
    missing = rebuild_plan.plan(cfg)
    assert missing["changes"]["removed"] == 2 and "coverage_loss" in missing["blockers"]
    assert "plan_id" not in missing


def test_pending_even_with_a_dangling_pointer(config, monkeypatch):
    run(config)
    cfg = common.load_config(config)
    common.set_pointer(cfg["index_dir"], common.DB_NEXT, "library-interrupted.sqlite")
    monkeypatch.setattr(rebuild_plan.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 0}))
    report = rebuild_plan.plan(cfg)
    assert set(report["blockers"]) == {"pending_build", "low_space"}
    assert "plan_id" not in report


def test_missing_vectors_and_index_errors_block_a_plan(config, monkeypatch, capsys):
    run(config)
    cfg = common.load_config(config)
    with common.connect(cfg["db"]) as con:
        con.execute("INSERT OR REPLACE INTO meta VALUES('dim','4')")
    con.close()
    assert preview(config, monkeypatch, capsys, 1)["blockers"] == ["missing_vectors"]
    Path(cfg["vectors"]).write_bytes(bytes(8))
    assert preview(config, monkeypatch, capsys)["switch"] == "after_embed"
    Path(cfg["texts_dir"], "N-00002.md").unlink()
    report = preview(config, monkeypatch, capsys, 1)
    assert report["blockers"] == ["index_errors"] and report["errors"] and "plan_id" not in report


@pytest.mark.parametrize("option", ["--no-check", "--repair", "--full"])
def test_preview_rejects_mutating_flags(config, monkeypatch, option):
    monkeypatch.setattr(sys, "argv", ["build", "--config", config, "--plan", option])
    with pytest.raises(SystemExit) as exc:
        build_index.main()
    assert exc.value.code == 2 and not Path(common.load_config(config)["db"]).exists()
