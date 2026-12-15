# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
from pathlib import Path

from assistant_x.search import context, ocr_index


def test_selective_context_requires_agreement_or_two_linked_pages():
    query = "flange gasket pressure"
    first = dict(kind="text", code="E-00001", page=8, text=query)
    second = dict(first, page=9)
    rows = {1: first, 2: second, 3: first.copy()}

    def skip(channels, anchors=(), named=(), q=query):
        return ocr_index.skip_reason(q, [1, 2, 3], rows, channels, list(anchors), named)

    assert skip([[1], [3]]) == "page_agreement"
    assert skip([[1], [2]]) is None
    assert skip([[1], [3]], q="gasket 14") is None
    assert skip([[1], [3]], named=["N-00002"]) is None
    assert skip([[1], [3]], named=[first["code"], "N-00002"]) is None
    assert skip([[1], [3]], [2]) is None
    assert skip([[1], [2]], [1, 2]) == "linked_pages"
    assert skip([[1], []], [1, 2]) is None
    assert skip([[1]], [1, 2]) is None
    second["page"] = 10
    assert skip([[1], [2]], [1, 2]) is None
    second.update(page=9, code="E-00002")
    assert skip([[1], [2]], [1, 2]) is None
    second.update(code=first["code"], page_flags="doubled")
    assert skip([[1], [2]], [1, 2]) is None
    first["page_flags"] = "garbled"
    assert skip([[1], [3]]) is None
    first.update(page_flags="", kind="card")
    assert skip([[1], [3]]) is None


def test_selective_context_is_opt_in_and_does_not_override_explicit_reranking(lib, monkeypatch):
    from assistant_x.server import mcp_server as server

    monkeypatch.setattr(server, "_lib", lib)
    monkeypatch.setattr(lib, "want_rerank", lambda *_: True)
    monkeypatch.setattr(lib, "has_vectors", lambda: True)
    monkeypatch.setattr(lib, "dense_search", lambda *args, **kw: [])
    calls = []

    def rank(query, order, rows, fused, stats):
        calls.append(query)
        return order

    monkeypatch.setattr(lib, "rerank", rank)
    monkeypatch.setattr(ocr_index, "skip_reason", lambda *_: "linked_pages")
    monkeypatch.setattr(ocr_index, "augment", lambda *args: args[-2].update(ocr_review=2))
    monkeypatch.setenv("AX_OCR_SEARCH", "review.sqlite")
    monkeypatch.delenv("AX_OCR_RERANK", raising=False)
    assert context.build("pump")["search"]["rerank"]
    assert calls
    calls.clear()
    monkeypatch.setenv("AX_OCR_RERANK", "selective")
    stats = context.build("pump")["search"]
    assert not calls and not stats["rerank"] and stats["rerank_skipped"] == "linked_pages"
    for k, pages, _ in (context.MODES["fast"], context.MODES["deep"]):
        assert context.build("pump", k=k, pages=pages)["search"]["rerank"]
    assert len(calls) == 2
    lib.search("pump", selective=True, rerank=True)
    assert len(calls) == 3
    assert not context.build("pump", light=True)["search"]["rerank"]
    monkeypatch.setattr(ocr_index, "augment", lambda *args: args[-2].update(ocr_review="unavailable"))
    assert context.build("pump")["search"]["rerank"]
    monkeypatch.delenv("AX_OCR_SEARCH")
    assert context.build("pump")["search"]["rerank"]
    assert len(calls) == 5


def test_light_context_checks_primary_pages_without_loading_models(lib, monkeypatch):
    from assistant_x.search import review_rank
    from assistant_x.server import mcp_server as server

    monkeypatch.setattr(server, "_lib", lib)
    monkeypatch.setenv("AX_OCR_SEARCH", "review.sqlite")
    monkeypatch.setenv("AX_OCR_RERANK", "selective")
    monkeypatch.setattr(lib, "has_vectors", lambda: False)
    monkeypatch.setattr(lib, "want_rerank", lambda *_: True)
    calls = []
    monkeypatch.setattr(lib, "rerank", lambda *args: calls.append("model"))
    monkeypatch.setattr(ocr_index, "augment", lambda *args: args[-2].update(ocr_review=0))

    def select(*args, **kwargs):
        calls.append("pages")
        return None, []

    monkeypatch.setattr(review_rank, "requested_pages", select)
    assert not context.build("pump", light=True)["search"]["rerank"]
    assert calls == ["pages"]
    for k, pages, _ in (context.MODES["fast"], context.MODES["deep"]):
        context.build("pump", light=True, k=k, pages=pages)
    monkeypatch.setattr(ocr_index, "augment", lambda *args: args[-2].update(ocr_review="unavailable"))
    context.build("pump", light=True)
    assert calls == ["pages"]


def test_project_evidence_notes_are_specific_to_the_page_selection(lib, monkeypatch):
    from assistant_x.server import mcp_server as server

    monkeypatch.setattr(server, "_lib", lib)
    for cue, words in [(None, []), ("serial_table", ["serial number"]), ("schedule_sizes", ["repeated sizes"])]:

        def find(query, k, stats, *args, **kwargs):
            stats["primary_cue"] = cue
            return []

        monkeypatch.setattr(server, "find_fragments", find)
        text = " ".join(context.build("pump")["notes"])
        assert [phrase for phrase in ("serial number", "repeated sizes") if phrase in text] == words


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
    stats = dict(ocr_review=0, primary_cue="named_genre")
    assert server.find_fragments("inspect the pump", 5, stats)[:3] == [one, two, norm]
    for cue in ("catalog_sizes", "catalog_table"):
        query = "Valve catalog DN 15-40"
        assert server.find_fragments(query, 5, dict(ocr_review=5))[0] == norm
        stats = dict(ocr_review=5, source_anchors=[cue])
        assert server.find_fragments(query, 5, stats)[:3] == [one, two, norm]
