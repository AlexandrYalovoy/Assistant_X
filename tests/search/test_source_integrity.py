# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
from contextlib import closing
from pathlib import Path

import pytest

from assistant_x.core import common
from assistant_x.search import build_index
from tests.search.conftest import make_library
from tests.search.test_rebuild import run


@pytest.fixture
def base(tmp_path):
    config = make_library(str(tmp_path / "mini"))
    return config, common.load_config(config)


@pytest.mark.parametrize("stage", ["before", "during", "map"])
def test_atomic_build_and_replay(base, stage, monkeypatch):
    config, cfg = base
    run(config)
    card = Path(cfg["cards_dir"]) / "N-00001.json"
    raw = json.loads(card.read_text(encoding="utf-8"))
    raw["doc"]["title"] = "New title"
    card.write_text(json.dumps(raw), encoding="utf-8")
    body = "".join(f"=== page {i} ===\n\nmarker{i} fresh edition\n\n" for i in (1, 2, 3))
    (Path(cfg["texts_dir"]) / "N-00001.md").write_text(body, encoding="utf-8")
    store = build_index.store_pages

    def interrupt(con, next_id, code, pages, info):
        if code == "N-00001":
            if stage == "during":
                store(con, next_id, code, pages[:1], info)
            raise OSError("interrupted")
        return store(con, next_id, code, pages, info)

    def fail(*args):
        raise OSError("interrupted")

    with monkeypatch.context() as patch:
        if stage == "map":
            patch.setattr(build_index.bookmap, "update", fail)
        else:
            patch.setattr(build_index, "store_pages", interrupt)
        with pytest.raises(OSError, match="interrupted"):
            run(config)
    with closing(common.connect(cfg["db"], readonly=True)) as con:
        if stage == "map":
            assert common.index_stale(cfg, con)
        else:
            assert con.execute("SELECT title FROM docs WHERE code='N-00001'").fetchone()[0] != "New title"
    for _ in range(2):
        run(config)
        with closing(common.connect(cfg["db"], readonly=True)) as con:
            assert not common.index_stale(cfg, con)
            assert [r[0] for r in con.execute("SELECT text FROM pages WHERE code='N-00001' ORDER BY page")] == [
                f"marker{i} fresh edition" for i in (1, 2, 3)
            ]
            assert con.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'marker2'").fetchone()[0]


def test_deep_check_and_targeted_repair(base):
    config, cfg = base
    run(config)
    with closing(common.connect(cfg["db"])) as con:
        con.execute("UPDATE pages SET text='stale' WHERE code='N-00001' AND page=2")
        con.commit()
    from assistant_x.search import check_index

    assert set(check_index.storage_issues(cfg, deep=True)) == {"N-00001"}
    run(config, "--repair")
    assert check_index.storage_issues(cfg, deep=True) == {}
