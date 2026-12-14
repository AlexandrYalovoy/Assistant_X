# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
from contextlib import closing
from pathlib import Path

import pytest

from assistant_x.core import common
from assistant_x.search import build_index, key_norms, retrieval
from assistant_x.server import mcp_server as server, quotes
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


@pytest.mark.parametrize(
    ("body", "extract"),
    [
        ("-5 MPa", "5 MPa"),
        ("5 mPa", "5 MPa"),
        ("5 MPa/s", "5 MPa"),
        ("5.0 MPa", "50 MPa"),
        ("1 500 MPa", "500 MPa"),
        ("1\u00a0500 MPa", "500 MPa"),
        ("1\u202f500 MPa", "500 MPa"),
        ("unsafe for this operation", "safe for this operation"),
        ("10 to 15 bar", "10 to 1"),
        ("A | 3 kPa\nB | 8 kPa", "A | 8 kPa"),
        ("A | 4 kPa\nB | 8 kPa", "4 kPa B"),
        ("5 MPa / s", "5 MPa"),
        ("Pressure 5 MPa", "5 Mpa"),
        ("5 m²", "5 m"),
    ],
)
def test_strict_extract(lib, monkeypatch, body, extract):
    monkeypatch.setattr(lib, "page_text", lambda c, p: body if p == 1 else None)
    assert not lib.verify_quote("N-00001", 1, extract)["exact"]
    assert not quotes.on_page(body, extract)


def test_positive_and_quoted_claims(lib, monkeypatch):
    monkeypatch.setattr(server, "_lib", lib)
    monkeypatch.setattr(server, "_owner", object())
    monkeypatch.setattr(lib, "page_text", lambda c, p: "Pressure 1\u202f500 MPa. Pump is not running." if p == 1 else None)
    assert lib.verify_quote("N-00001", 1, "1 500 MPa")["exact"]
    assert not server.verify_answer('"Pump is running" [N-00001, PDF 1]')["ok"]
    assert not server.verify_answer("«Pump is … running» [N-00001, PDF 1]")["ok"]
    assert "formula" in retrieval.page_note(100, "formula")
    assert "unit" in retrieval.page_note(100, "", "content 50 mg/dm?").lower()


def test_norm_cache_tracks_text(base, monkeypatch):
    config, cfg = base
    run(config)
    topic = dict(id="p", name="Pressure", ask=[["pressure"]], verify=[["pressure"]], queries=["pressure"])
    monkeypatch.setattr(key_norms, "topics_of", lambda cfg: [topic])
    monkeypatch.setattr(key_norms, "evidence", lambda topic, text: text)
    monkeypatch.setattr(key_norms, "MAX_LEVEL", 1000)

    def data():
        return key_norms.read(key_norms.path_of(cfg))

    path = Path(cfg["texts_dir"]) / "N-00001.md"
    for value in ("5", "-5"):
        path.write_text(f"=== page 1 ===\n\nPressure {value} MPa.\n", encoding="utf-8")
        run(config)
        entries = [e for t in data()["topics"] for e in t["entries"] if e["code"] == "N-00001"]
        assert [e["quote"] for e in entries] == [f"Pressure {value} MPa."]
