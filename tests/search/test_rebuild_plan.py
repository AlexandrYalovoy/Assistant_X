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


def test_preview_skips_machine_migration_and_respects_busy_lock(config, monkeypatch, capsys, tmp_path):
    from assistant_x.cli import main as cli
    from assistant_x.core import lock

    monkeypatch.setattr(cli, "take_over", lambda: pytest.fail("moved machine data"))
    # Other tests can keep their test embedder lock until process exit.
    monkeypatch.setattr(lock, "lock_path", lambda: tmp_path / "preview.lock")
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


def invoke(config, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["build", "--config", config, *args])
    build_index.main()


def test_plan_expires_before_writes_and_after_population(config, monkeypatch):
    run(config)
    cfg = common.load_config(config)
    catalog = Path(cfg["catalog"]).stat().st_mtime_ns
    source = Path(cfg["texts_dir"], "N-00001.md")
    plan_id = rebuild_plan.plan(cfg)["plan_id"]
    source.write_text(source.read_text(encoding="utf8") + "new text", encoding="utf8")
    with pytest.raises(SystemExit, match="refused"):
        invoke(config, monkeypatch, "--full", "--expect-plan", plan_id)
    assert not list(Path(cfg["index_dir"]).glob("library-*.sqlite"))
    plan_id = rebuild_plan.plan(cfg)["plan_id"]
    populate = build_index._populate

    def late_change(*args):
        result = populate(*args)
        source.write_text(source.read_text(encoding="utf8") + " changed again", encoding="utf8")
        return result

    monkeypatch.setattr(build_index, "_populate", late_change)
    with pytest.raises(SystemExit, match="changed"):
        invoke(config, monkeypatch, "--full", "--expect-plan", plan_id)
    assert common.current_db(cfg["index_dir"]) == cfg["db"] and common.next_db(cfg["index_dir"]) is None
    assert Path(cfg["catalog"]).stat().st_mtime_ns == catalog


def test_guarded_word_only_switch_checks_candidate(config, monkeypatch):
    run(config)
    cfg = common.load_config(config)
    plan_id = rebuild_plan.plan(cfg)["plan_id"]
    with monkeypatch.context() as patch:
        patch.setattr(rebuild_plan.check_index, "storage_issues", lambda cfg, deep: {"bad": "fragment"})
        with pytest.raises(SystemExit, match="differs"):
            invoke(config, patch, "--full", "--expect-plan", plan_id)
    assert common.current_db(cfg["index_dir"]) == cfg["db"]
    invoke(config, monkeypatch, "--full", "--expect-plan", plan_id)
    assert common.current_db(cfg["index_dir"]) != cfg["db"]
    assert not any(rebuild_plan.plan(common.load_config(config))["changes"].values())


@pytest.mark.parametrize("drift", [True, False])
def test_guarded_vector_switch_or_cancel(config, monkeypatch, drift):
    from tests.search.fake_embedder import embed

    run(config)
    embed(config)
    cfg = common.load_config(config)
    folder = cfg["index_dir"]
    plan_id = rebuild_plan.plan(cfg)["plan_id"]
    invoke(config, monkeypatch, "--full", "--expect-plan", plan_id)
    pending = common.next_db(folder)
    assert pending and common.current_db(folder) == cfg["db"]
    assert rebuild_plan.plan(cfg)["pending_plan_id"] == plan_id
    with pytest.raises(SystemExit, match="pending"):
        run(config)
    if drift:
        path = Path(cfg["texts_dir"], "N-00002.md")
        path.write_text(path.read_text(encoding="utf8") + "changed", encoding="utf8")
        with pytest.raises(SystemExit, match="changed"):
            embed(config)
        with pytest.raises(SystemExit, match="No matching"):
            invoke(config, monkeypatch, "--cancel-plan", "wrong")
        assert common.next_db(folder) == pending
        invoke(config, monkeypatch, "--cancel-plan", plan_id)
        assert common.current_db(folder) == cfg["db"] and Path(pending).is_file()
    else:
        embed(config)
        assert common.current_db(folder) == pending
        assert not any(rebuild_plan.plan(common.load_config(config))["changes"].values())
    assert not common.next_db(folder)


@pytest.mark.parametrize(
    "options",
    [
        ["--expect-plan", "id"],
        ["--no-check", "--full", "--expect-plan", "id"],
        ["--cancel-plan", "id", "--full"],
        ["--plan", "--cancel-plan", "id"],
    ],
)
def test_invalid_guard_options(config, monkeypatch, options):
    with pytest.raises(SystemExit) as exc:
        invoke(config, monkeypatch, *options)
    assert exc.value.code == 2
    assert not Path(common.load_config(config)["db"]).exists()


def test_full_guide_keeps_rebuild_out_of_read_only_tools(monkeypatch):
    from assistant_x.server import mcp_server as server
    from assistant_x.setup import skill

    for profile in ("general", "oil-gas-ru"):
        assert "inspection only" in skill.render(profile, app="agent")
        assert 'library_guide(detail="rebuild")' in skill.rules(profile)
        assert "--expect-plan" not in skill.rules(profile) + skill.guide(profile) + skill.reference_guide(profile)
    monkeypatch.setattr(server, "COMPACT", False)
    for scope in ("one", "all", "one_reader", "reader", "one_intake", "one_evidence"):
        monkeypatch.setattr(server, "ACTIVE_TOOLSET", scope)
        rules = server.library_guide(detail="rebuild")
        if scope in ("one", "all"):
            assert "build --plan" in rules and "build --full --expect-plan ID" in rules
            assert "explicit approval" in rules and "nor forced intake reindex runs OCR" in rules
            assert "--expect-plan" not in server.library_guide(detail="rebuild", reference=True)
        else:
            assert "--expect-plan" not in rules
    monkeypatch.setattr(server, "COMPACT", True)
    monkeypatch.setattr(server, "ACTIVE_TOOLSET", "all")
    assert "--expect-plan" not in server.library_guide(detail="rebuild", reference=False)


def test_pending_with_truncated_vectors_does_not_switch(config, monkeypatch):
    from tests.search.fake_embedder import embed
    from assistant_x.search import embed as embedding

    run(config)
    embed(config)
    cfg = common.load_config(config)
    plan_id = rebuild_plan.plan(cfg)["plan_id"]
    invoke(config, monkeypatch, "--full", "--expect-plan", plan_id)
    pending = common.next_db(cfg["index_dir"])

    def truncate(target):
        assert target["db"] == pending
        con = common.connect(pending, readonly=True)
        path = Path(common.vectors_path(target, con))
        con.close()
        path.write_bytes(path.read_bytes()[:-1])

    monkeypatch.setattr(embedding, "update_ann", truncate)
    with pytest.raises(SystemExit, match="Incomplete vector file"):
        embed(config)
    assert common.current_db(cfg["index_dir"]) == cfg["db"] and common.next_db(cfg["index_dir"]) == pending
