# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from contextlib import closing
import json, sys
from pathlib import Path

import pytest

from assistant_x.core import common
from assistant_x.search import check_index, ocr_queue
from tests.search.conftest import make_library
from tests.search.test_rebuild import run


def test_queue_distinguishes_empty_missing_and_structural_samples(tmp_path, capsys, monkeypatch):
    config = make_library(str(tmp_path / "queue"))
    run(config)
    capsys.readouterr()
    cfg = common.load_config(config)
    with closing(common.connect(cfg["db"])) as con:
        con.execute("UPDATE pages SET text=?, flags='', ocr_score=NULL", ("private word " * 20,))
        con.execute("UPDATE pages SET text=' ', flags='garbled,formula', ocr_score=0 WHERE code='N-00001' AND page=1")
        con.execute("UPDATE pages SET text='short', flags='complex_table,unknown' WHERE code='N-00001' AND page=2")
        con.execute("UPDATE pages SET flags='complex_table,formula' WHERE code='N-00001' AND page=3")
        con.execute("DELETE FROM pages WHERE code='E-00001-02'")
        con.execute("UPDATE docs SET pages=0 WHERE code='E-00001-02'")
        con.commit()
    monkeypatch.setattr(sys, "argv", ["check", "--config", config, "--ocr-queue"])
    check_index.main()
    raw = capsys.readouterr().out
    report = json.loads(raw)
    assert "private" not in raw and "N-00001" not in raw and "items" not in report
    assert report["documents"] == 7 and report["pages"] == 10 and report["affected_documents"] == 2
    assert (report["without_pages"], report["review_pages"], report["sample_pages"]) == (1, 2, 1)
    assert report["reasons"] == dict(no_pages=1, blank=1, short=1, garbled=1, formula=2, low_score=1, complex_table=2)
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--all"])
    check_index.main()
    raw = capsys.readouterr().out
    details = json.loads(raw)
    assert "private" not in raw and "unknown" not in raw
    items = details.pop("items")
    assert details == report and len(items) == 4
    assert items[0] == dict(code="E-00001-02", page=None, reasons=["no_pages"])
    assert items[-1]["group"] == "sample" and items[1]["group"] == "review"
    assert [r["page"] for r in items[1:]] == [1, 2, 3]


def test_queue_requires_an_intact_active_database(tmp_path):
    config = make_library(str(tmp_path / "queue"))
    cfg = common.load_config(config)
    with pytest.raises(SystemExit, match="No active"):
        ocr_queue.review(cfg)
    assert not Path(cfg["db"]).exists()
    run(config)
    with closing(common.connect(cfg["db"])) as con:
        con.execute("DELETE FROM pages WHERE code='N-00001'")
        con.commit()
    with pytest.raises(SystemExit, match="counts disagree"):
        ocr_queue.review(cfg)


def test_queue_boundaries():
    assert not ocr_queue._reasons("a" * common.QUALITY["empty_chars"], common.QUALITY["ocr_note"], None)
    assert ocr_queue._reasons("\t\n", None, "uncertain_unit") == ["blank", "uncertain_unit"]
