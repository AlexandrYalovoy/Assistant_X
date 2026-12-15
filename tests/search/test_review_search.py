# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
from pathlib import Path

from assistant_x.search import context, ocr_index


def test_review_is_explicit_and_preserves_primary_evidence(lib, monkeypatch, tmp_path):
    from assistant_x.server import mcp_server as server

    monkeypatch.delenv("AX_OCR_SEARCH", raising=False)
    monkeypatch.setattr(server, "_lib", lib)
    code = "N-00001"
    raw = lib.page_text(code, 1)
    item = dict(
        source=dict(code=code, page=1, pdf="a" * 64),
        status="checked",
        indexed=raw,
        gpu=dict(lines=[dict(text="Axenorik Rotorblend inspection")]),
        checks=[dict(cpu="Girdleflange", box=[2, 4, 98, 12])],
    )
    out = tmp_path / "private.sqlite"
    assert ocr_index.build(lib.cfg["db"], out, [item]) == 1
    assert not lib.search("Axenorik", dense=False, rerank=False)
    monkeypatch.setenv("AX_OCR_SEARCH", str(out))
    stats = {}
    matches = lib.search("Axenorik", stats=stats, dense=False, rerank=False)
    assert stats["ocr_review"] == 1 and len(matches) == 1
    assert matches[0]["code"] == code and matches[0]["page"] == 1
    assert "Axenorik" not in matches[0]["text"] and matches[0]["ocr_review"]["status"] == "unverified"
    assert not lib.search("Axenorik", codes=["E-00001"])
    assert not lib.search("Axenorik", sections=["E"])
    assert lib.page_text(code, 1) == raw
    assert not lib.verify_quote(code, 1, "Axenorik Rotorblend inspection")["exact"]
    result = context.build("Girdleflange", pages=3, max_chars=1800, light=True)
    page = result["pages"][0]
    assert page["ocr_review"]["crops"][0]["text"] == "Girdleflange"
    assert "ocr_unverified" in page["risks"]
    assert "Girdleflange" not in page["text"] and not page["suspect_text"]
    assert all("ocr_review" not in p for p in result["pages"][1:])
    assert result["page_chars"] <= 1800
    assert result["page_chars"] == sum(len(p["text"]) for p in result["pages"]) + len(page["ocr_review"]["gpu"]) + len(
        "Girdleflange"
    )


def test_damaged_review_does_not_break_primary_hits(lib, monkeypatch, tmp_path):
    monkeypatch.delenv("AX_OCR_SEARCH", raising=False)
    expected = lib.search("pump", dense=False)
    path = tmp_path / "bad.sqlite"
    path.write_bytes(b"not a database")
    monkeypatch.setenv("AX_OCR_SEARCH", str(path))
    stats = {}
    assert lib.search("pump", stats=stats, dense=False) == expected
    assert stats["ocr_review"] == "unavailable"


def test_crops_respect_the_context_budget():
    evidence = dict(gpu="a" * 100, crops=[dict(text="b" * 20)], truncated=False)
    for size in (0, 50, 110, 120, 125):
        data, used = ocr_index.bounded(evidence, size)
        assert used <= size and data["truncated"] == (size < 120)
        assert used == len(data["gpu"]) + sum(len(c["text"]) for c in data["crops"])


def test_reference_queries_preserve_ranked_pages_only_with_review(monkeypatch):
    from assistant_x.search import jurisdiction
    from assistant_x.server import mcp_server as server

    card = dict(code="E-00042", page=3, kind="card_q")
    one = dict(code="E-00042", page=7, kind="text")
    two = dict(code="E-00042", page=8, kind="text")
    norm = dict(code="N-00012", page=15, kind="text")

    class Search:
        cfg = {}

        def search(self, query, **kwargs):
            return [card, one, one.copy(), two, norm]

    monkeypatch.setattr(server, "lib", Search)
    monkeypatch.setattr(server, "key_hits", lambda q: [norm, two])
    monkeypatch.setattr(jurisdiction, "load", lambda _: None)
    references = json.loads(Path(__file__).with_name("review_references.json").read_text(encoding="utf-8"))
    for query in references:
        stats = dict(ocr_review=3)
        got = server.find_fragments(query, 5, stats)
        assert got[:3] == [one, two, norm] and got.count(two) == 1 and got.count(one) == 1
        assert stats["reserved_source_pages"] == 2
        for disabled in (None, {}, dict(ocr_review=0), dict(ocr_review="unavailable")):
            assert server.find_fragments(query, 5, disabled)[0] == norm
    for generic in ("Design a pump", "stable 5 bar", "The cost is 3.2"):
        assert server.find_fragments(generic, 5, dict(ocr_review=5))[0] == norm
    for cue in ("catalog_sizes", "catalog_table"):
        query = "Valve catalog DN 15-40"
        assert server.find_fragments(query, 5, dict(ocr_review=5))[0] == norm
        stats = dict(ocr_review=5, source_anchors=[cue])
        assert server.find_fragments(query, 5, stats)[:3] == [one, two, norm]
