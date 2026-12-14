# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later


import json

import pytest

from assistant_x.intake import apply, build, manifest
from tests.intake.test_apply_resume import built_batch


def test_background_recovers_exact_batch(project, monkeypatch):
    from assistant_x.intake import apply_job
    from assistant_x.server import intake_tools

    _, cfg = project
    work = built_batch(cfg)
    out = work / "out"
    (out / apply.JOURNAL).write_text('{"started":"x","moved":[0],"steps":[]}', encoding="utf-8")
    monkeypatch.setattr(intake_tools, "_last_work", lambda: str(work))
    calls = []
    monkeypatch.setattr(intake_tools, "_alive", lambda job: False)
    monkeypatch.setattr(intake_tools, "_intake", lambda *args, **kw: calls.append(args) or (1, "stop"))
    intake_tools.apply()
    assert calls[0][0] == "apply" and "--resume" in calls[0] and str(work) in calls[0]
    monkeypatch.setattr(apply_job.proc, "call", lambda args: calls.append(args) or 1)
    monkeypatch.setattr(apply_job, "write_progress", lambda *args: None)
    assert apply_job.main(["--resume-work", str(work)]) == 1
    assert "--resume" in calls[-1] and str(work) in calls[-1]


@pytest.mark.parametrize("damage", ["missing", "changed", "card", "rebuild", "ambiguous"])
def test_interrupted_batch_has_to_match(project, monkeypatch, damage):
    _, cfg = project
    work = built_batch(cfg)
    out = work / "out"

    def fail(*args):
        raise OSError("catalog interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(apply, "write_views", fail)
        with pytest.raises(OSError):
            apply.apply(cfg, work)
    first = json.loads((out / "moves.json").read_text(encoding="utf-8"))[0]
    dst = apply.resolve(cfg, first["dst"])
    if damage == "rebuild":
        assert build.build(cfg, work) == 1
        assert (out / apply.JOURNAL).exists()
        return
    if damage == "missing":
        dst.unlink()
    elif damage == "card":
        (cfg.index / "cards" / next((out / "cards").glob("*.json")).name).unlink()
    elif damage == "ambiguous":
        src = apply.resolve(cfg, first["src"])
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_bytes(b"new")
    else:
        dst.write_bytes(b"X" * dst.stat().st_size)
    assert apply.apply(cfg, work, resume=True) == 1
    assert not (out / "applied.json").exists()


def test_manifest_uses_explicit_workspace(tmp_path):
    (tmp_path / "assistant_x.toml").write_text('[paths]\nlibrary="sources"\nindex="cards_and_texts"\n', encoding="utf-8")
    for name in ("library", "index", "sources", "cards_and_texts"):
        (tmp_path / name).mkdir()
    (tmp_path / "sources" / "N-12345_book.pdf").write_bytes(b"source")
    manifest.main(["--root", str(tmp_path)])
    file = tmp_path / "cards_and_texts" / "manifest.tsv"
    assert "N-12345_book.pdf" in file.read_text(encoding="utf-8")
    assert not (tmp_path / "index" / "manifest.tsv").exists()


@pytest.mark.parametrize("mode", ["permission", "damaged", "complete"])
def test_move_never_exposes_a_partial_cross_disk_copy(tmp_path, monkeypatch, mode):
    import errno
    from pathlib import Path
    from assistant_x.core import txn

    source, destination = tmp_path / "input.txt", tmp_path / "library" / "file.txt"
    source.write_bytes(b"document")
    replace, copy = txn.os.replace, txn.shutil.copy2

    def other_disk(src, dst):
        if Path(src).name == source.name:
            if mode == "permission":
                raise PermissionError("file in use")
            raise OSError(errno.EXDEV, "different volume")
        return replace(src, dst)

    def copy_to_temp(src, dst, *args, **kwargs):
        assert Path(dst).name != destination.name and not destination.exists()
        if mode == "damaged":
            Path(dst).write_bytes(b"corrupt!")
            return
        return copy(src, dst, *args, **kwargs)

    monkeypatch.setattr(txn.os, "replace", other_disk)
    monkeypatch.setattr(txn.shutil, "copy2", copy_to_temp)
    if mode == "complete":
        txn.move(source, destination)
        assert not source.exists() and destination.read_bytes() == b"document"
    else:
        with pytest.raises(OSError):
            txn.move(source, destination)
        assert source.read_bytes() == b"document"
        assert not list(destination.parent.iterdir())


def test_duplicates_scanned_once_for_the_whole_batch(monkeypatch):
    class Target(str):
        __hash__ = str.__hash__
        comparisons = 0

        def __eq__(self, other):
            Target.comparisons += 1
            return super().__eq__(other)

    monkeypatch.setattr(apply, "resolve", lambda _, p: p)
    monkeypatch.setattr(apply, "exists", lambda p: p.startswith("inbox"))
    moves = [dict(src=f"inbox/{n}", dst=Target(f"library/{n}")) for n in range(128)]
    pdfs = [dict(dst=Target("library/7")), dict(dst=Target("library/7"))]
    assert apply.check(None, moves, pdfs, [], []) == ["two files to one place: library/7"]
    assert Target.comparisons < 4 * len(moves)
