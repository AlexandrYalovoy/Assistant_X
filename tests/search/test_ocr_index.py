# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3

import pytest

from assistant_x.search import ocr_index as index


def record():
    return dict(
        source=dict(code="E-12345", page=4, pdf="a" * 64),
        status="checked",
        indexed="Original\n",
        gpu=dict(lines=[dict(text="Orifice flange")]),
        checks=[dict(box=[1, 1, 20, 15], cpu="gasket", decimal_check=dict(text="2,7", status="candidate"))],
    )


@pytest.fixture
def base(tmp_path):
    path = tmp_path / "main.sqlite"
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            create table docs(code text,title text);
            insert into docs values ('E-12345','Title');
            create table pages(code text,page integer,text text);
            insert into pages values ('E-12345',4,'Original');
            create table meta(key text,value text);
            insert into meta values ('updated','100');
        """)
    conn.close()
    return path


def test_review_index_matches_only_the_same_snapshot(tmp_path, base):
    out = tmp_path / "review.sqlite"
    before = base.read_bytes()
    assert index.build(base, out, [record()]) == 1
    assert base.read_bytes() == before
    with sqlite3.connect(base) as con:
        for word in ("orifice", "gasket", "2,7"):
            hits = index.lookup(con, base, out, word)
            assert len(hits) == 1 and hits[0]["page"] == 4 and hits[0]["code"] == "E-12345"
        assert not index.lookup(con, base, out, '# "*')
        with pytest.raises(ValueError):
            index.lookup(con, tmp_path / "elsewhere", out, "gasket")
        con.execute("UPDATE meta SET value='200'")
        with pytest.raises(ValueError):
            index.lookup(con, base, out, "gasket")
    with pytest.raises(FileExistsError):
        index.build(base, out, [record()])


def test_review_rejects_stale_partial_and_duplicate_sources(base, tmp_path):
    for n, patch in enumerate([dict(indexed="other"), dict(status="cpu_timeout")]):
        with pytest.raises(ValueError):
            index.build(base, tmp_path / f"bad{n}.sqlite", [dict(record(), **patch)])
    with pytest.raises(sqlite3.IntegrityError):
        index.build(base, tmp_path / "duplicate.sqlite", [record(), record()])
    with sqlite3.connect(tmp_path / "duplicate.sqlite") as con:
        assert not con.execute("SELECT * FROM snapshot").fetchone()
