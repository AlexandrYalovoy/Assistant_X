# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bounded one-command context: full best pages without duplicating their text in the search matches."""

import json, os

from assistant_x.search import context
from assistant_x.server import mcp_server


def test_balanced_context_is_bounded_and_has_full_pages(lib, monkeypatch, capsys):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    out = context.build("обводнённости", k=4, pages=2, max_chars=4000)
    assert out["status"] == "ok" and 1 <= len(out["pages"]) <= 2
    assert out["evidence_status"] == "pages_available"
    assert len(out["matches"]) <= 4
    assert all("=== page " in p["text"] and p["citation"] for p in out["pages"])
    chosen = {(p["code"], p["pdf_page"]) for p in out["pages"]}
    for hit in out["matches"]:
        if (hit["code"], hit["pdf_page"]) in chosen:
            assert hit["text"] == ""
        else:
            assert len(hit["text"]) <= 700
    encoded = json.dumps(out, ensure_ascii=False)
    assert len(encoded) < 12000
    context.main(["обводнённости", "--k", "2", "--pages", "1", "--max-chars", "3000"])
    cli = json.loads(capsys.readouterr().out)
    assert len(cli["pages"]) == 1 and cli["limits"]["k"] == 2


def test_cost_modes_have_deliberate_limits():
    assert context.MODES["fast"] == (3, 1, 12000)
    assert context.MODES["balanced"] == (4, 2, 24000)
    assert context.MODES["deep"] == (8, 5, 40000)
    assert context.MODES["fast"][2] < context.MODES["balanced"][2] < context.MODES["deep"][2]


def test_cli_show_request_returns_a_marked_page_image(lib, monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    query = "Show N-00001, cl. 2, PDF 2"
    result = context.build(query)
    out = context.attach_requested_images(result, query, str(tmp_path / "images"))
    assert out["images"] and "image_errors" not in out
    image = out["images"][0]
    assert image["code"] == "N-00001" and image["pdf_page"] == 2
    assert image["path"].startswith(str(tmp_path)) and image["markdown"].endswith(")")
    from pathlib import Path

    assert Path(image["path"]).read_bytes().startswith(b"\x89PNG")
    assert "The image of N-00001, PDF 2" in image["note"]
    assert "images" not in context.attach_requested_images(result, "Read PDF 2", str(tmp_path / "other"))


def test_missing_page_text_keeps_hits_without_fabricating_a_page(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    monkeypatch.setattr(lib, "page_text", lambda *_: "")
    out = context.build("pipeline")
    assert out["status"] == "ok" and out["evidence_status"] == "no_pages"
    assert out["matches"] and out["pages"] == []
    assert any(hit["text"] for hit in out["matches"])
    assert any("no supporting page text" in note for note in out["notes"])


def test_deep_reads_pages_beside_the_best_fragments(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    out = context.build("обводнённости", k=4, pages=3, max_chars=6000)
    assert len(out["pages"]) == 3 and any(p["expanded"] for p in out["pages"])
    assert any(not p["expanded"] for p in out["pages"])
    assert all("=== page " in p["text"] for p in out["pages"])


def test_deep_primary_sources_precede_other_candidates(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    rows = [
        dict(kind="text", code="K-00001", page=10, title="Generic key norm", key=True, text="retention time"),
        dict(kind="text", code="R-00001", page=20, title="Direct method", text="retention time in a three-phase separator"),
        dict(
            kind="text",
            code="R-00002",
            page=30,
            title="Second direct method",
            text="retention time in a three-phase separator",
        ),
    ]
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: rows)
    monkeypatch.setattr(lib, "page_text", lambda code, page: f"{code} page {page} with relevant evidence")
    out = context.build("retention time in a three-phase separator", k=5, pages=5, max_chars=6000)
    direct = [p for p in out["pages"] if not p["expanded"]]
    expanded = [p for p in out["pages"] if p["expanded"]]
    assert len(out["pages"]) == len(direct) + len(expanded)
    assert [p["code"] for p in out["pages"][:2]] == ["K-00001", "R-00001"]
    assert expanded and min(out["pages"].index(p) for p in expanded) >= 2
    assert len(direct) + len(expanded) <= 5


def test_explicit_title_page_priority_survives_strong_method_boost(lib, monkeypatch):
    rows = [
        dict(kind="card", code="K-00001", page=0, title="Project Drawing 01", text="Project Drawing 01", sure=0.0),
        dict(kind="text", code="K-00001", page=1, title="Project Drawing 01", text="Title block: 10 sheets", sure=0.1),
        dict(kind="text", code="K-00001", page=10, title="Project Drawing 01", text="Calculation", sure=0.99),
        dict(kind="text", code="K-00001", page=11, title="Project Drawing 01", text="Calculation appendix", sure=0.8),
    ]
    stats = {"designation": ["K-00001"], "title_pages": [["K-00001", 1]]}
    assert context.visible_hits(rows, 8, stats=stats)[:3] == rows[:3]

    def find(query, k, current_stats, *args, **kwargs):
        current_stats.update(stats)
        return rows

    monkeypatch.setattr(mcp_server, "find_fragments", find)
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    monkeypatch.setattr(lib, "page_text", lambda code, page: f"{code} page {page} with title-block evidence")
    out = context.build(
        "In Project Drawing 01: how many sheets are listed in the title block?", k=8, pages=5, max_chars=6000
    )
    assert [(hit["code"], hit["pdf_page"]) for hit in out["matches"][:2]] == [("K-00001", 0), ("K-00001", 1)]
    assert [page["pdf_page"] for page in out["pages"][:2]] == [1, 2]


def test_deep_does_not_expand_pages_when_the_question_terms_are_missing(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    out = context.build("Какой серийный номер у установленного на объекте компрессора?", k=4, pages=3)
    assert out["pages"] and not any(page["expanded"] for page in out["pages"])


def test_internal_key_norms_cannot_exceed_the_public_match_budget(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    extra = lib.search("обводнённости", k=4)

    def find(*args, bounded=False, **kwargs):
        assert bounded
        return extra

    def note(stats, light, query, results):
        assert results == extra[:2]
        return ""

    monkeypatch.setattr(mcp_server, "find_fragments", find)
    monkeypatch.setattr(mcp_server, "search_note", note)
    out = context.build("обводнённости", k=2, pages=1, max_chars=3000)
    assert len(out["matches"]) == 2 and len(out["pages"]) == 1


def test_key_norms_cannot_starve_ranked_search(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    rows = [dict(kind="text", code=f"K-{i:05d}", page=1, title=f"Key {i}", key=True) for i in range(4)]
    rows += [dict(kind="text", code=f"R-{i:05d}", page=2, title=f"Ranked {i}") for i in range(4)]
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: rows)
    monkeypatch.setattr(lib, "page_text", lambda code, page: f"{code} page {page}")
    out = context.build("retention time", k=4, pages=2, max_chars=4000)
    assert len(out["matches"]) == 4 and len(out["pages"]) == 2
    assert [row["code"] for row in out["matches"]] == ["K-00000", "R-00000", "K-00001", "R-00001"]
    assert [row["code"] for row in out["pages"]] == ["K-00000", "R-00000"]


def test_two_strong_direct_methods_get_both_full_page_slots(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    rows = [
        dict(kind="text", code="R-00001", page=51, title="First direct method", sure=0.99),
        dict(kind="text", code="K-00001", page=34, title="Generic key norm", key=True),
        dict(kind="text", code="K-00002", page=6, title="Second key norm", key=True),
        dict(kind="text", code="R-00002", page=108, title="Second direct method", sure=0.98),
    ]
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: rows)
    monkeypatch.setattr(lib, "page_text", lambda code, page: f"{code} page {page}")
    out = context.build("retention time by density and water cut", k=4, pages=2, max_chars=4000)
    assert [row["code"] for row in out["pages"]] == ["R-00001", "R-00002"]
    assert [row["code"] for row in out["matches"]][:2] == ["R-00001", "R-00002"]


def test_empty_best_page_falls_back_to_another_ranked_hit(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    sample = lib.search("pipeline", k=4)[0]
    monkeypatch.setattr(
        mcp_server, "find_fragments", lambda *a, **kw: [dict(sample, code="N-00001", page=p, kind="text") for p in (1, 2)]
    )
    read = lib.page_text
    monkeypatch.setattr(lib, "page_text", lambda c, p: "" if p == 1 else read(c, p))
    out = context.build("pipeline", k=2, pages=1)
    assert out["evidence_status"] == "pages_available" and [p["pdf_page"] for p in out["pages"]] == [2]


def test_focused_agent_keeps_both_pages_and_conflicts_but_skips_unrelated_previews():
    pages = [dict(code="E-01234-02", pdf_page=i, text=f"measurement {i}") for i in (1, 2)]
    hit = dict(code="N-00200", pdf_page=3, text="background " * 50, title="General standard", page_note="Check the edition")
    result = dict(
        pages=pages,
        search=dict(primary_cue="short_project"),
        matches=[
            hit,
            dict(hit, code="E-01234"),
            dict(hit, publication={"status": "conflict"}),
            dict(hit, suspect_text=True),
        ],
    )
    answer = context.for_agent(result)
    assert answer["pages"] == pages
    other = answer["matches"]
    assert "text" not in other[0] and other[0]["preview_omitted"] and other[0]["page_note"] == hit["page_note"]
    assert all(m["text"] == hit["text"] for m in other[1:])
    assert hit["text"] and "preview_omitted" not in hit
    for key in ("truncated", "publication", "ocr_review", "suspect_text"):
        changed = dict(result, pages=[dict(pages[0], **{key: True})])
        assert context.for_agent(changed)["matches"][0]["text"] == hit["text"]
    assert context.for_agent(dict(result, search={}))["matches"][0]["text"] == hit["text"]


def test_parent_date_cannot_confirm_attachment_and_only_warns_once():
    parent = dict(code="E-10000", pdf_page=1, title="Offer 02.03.2025", text="Offer of 2.3.2025")
    part = dict(parent, code="E-10000-02", text="Scope of delivery", pdf_page=2)
    cover = dict(part, text="Attachment issued 12.03.2025", pdf_page=1)
    other = dict(part, code="E-10000-03", text="Signed 2.3.2025")
    result = dict(query="Scope of offer 2.03.2025?", pages=[part, cover, parent, other], matches=[])
    pages = context.for_agent(result)["pages"]
    assert "page_image" in pages[0]["date_check"] and "PDF 1" in pages[0]["date_check"]
    assert not any("date_check" in p for p in pages[1:] + result["pages"])
    for query in ("Scope?", "Offer 12.03.2025?"):
        assert not any("date_check" in p for p in context.for_agent(dict(result, query=query))["pages"])
    cover["text"] = "Issued 2.3.2025"
    assert not any("date_check" in p for p in context.for_agent(result)["pages"])


def test_tax_totals_need_both_labels_on_same_sheet_and_an_explicit_request():
    net = "|Total excl. VAT|1,000.00|"
    gross = "|Total including VAT|1,201.00|"
    first = dict(code="E-00101", pdf_page=1, text=net)
    second = dict(first, pdf_page=2, text=gross)
    result = dict(query="Amount including VAT?", pages=[first, second], matches=[])
    assert not any("totals_check" in p for p in context.for_agent(result)["pages"])
    first["text"] += "\n" + gross
    out = context.for_agent(result)["pages"]
    assert "printed total" in out[0]["totals_check"] and "totals_check" not in out[1]
    assert out[0]["text"] == first["text"] and "totals_check" not in first
    assert "totals_check" not in context.for_agent(dict(result, query="Lead time?"))["pages"][0]


def test_split_tax_labels_in_ocr_table():
    from assistant_x.search.project_lookup import paired_tax_totals

    vat = "\u041d\u0414\u0421"
    total = "\u0418\u0422\u041e\u0413\u041e"
    net = f"|**{total}**|\u0431\u0435\u0437\u0443\u0447\u0435\u0442\u0430|{vat} 20%|100|"
    gross = f"|**{total}**|\u0441 \u0443\u0447\u0451\u0442\u043e\u043c|{vat} 20%|120|"
    assert paired_tax_totals(vat, net + "\n" + gross)
    assert not paired_tax_totals(vat, net + "\n" + net)


def test_sheet_focus_does_not_suppress_named_sources_or_alternative_readings():
    page = dict(code="P-10000", pdf_page=12, text="PT200 row")
    hit = dict(code="P-20000", pdf_page=4, text="baseline")
    result = dict(pages=[page], matches=[hit, dict(hit, named=True), dict(hit, supplement="extra")])
    for cue in ("drawing_sheet", "alarm_sheet", "folio_sheet", "volume_passage", "table_sheet"):
        out = context.for_agent(dict(result, search=dict(primary_cue=cue)))
        assert out["pages"] == [page]
        assert out["matches"][0].get("preview_omitted")
        assert all(m["text"] == "baseline" for m in out["matches"][1:])
        review = dict(page, ocr_review={"gpu": "alternative"})
        out = context.for_agent(dict(result, pages=[review], search=dict(primary_cue=cue)))
        assert out["matches"][0]["text"] == "baseline"
    assert hit["text"] == "baseline"


def test_conflicting_caption_is_not_returned_as_evidence(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    monkeypatch.setenv("AX_OCR_RERANK", "selective")
    monkeypatch.setenv("AX_OCR_SEARCH", "test")

    def fragments(query, k, stats, *args, **kwargs):
        stats["ocr_review"] = 0
        return [dict(kind="text", code="A", page=1, text="wrong table")]

    monkeypatch.setattr(mcp_server, "find_fragments", fragments)
    monkeypatch.setattr(lib, "page_text", lambda *_: "Table 2.3\n|wrong|table|data|one|two|three|")
    out = context.build("Show Table 2.30")
    assert out["evidence_status"] == "no_pages"
    assert not out["pages"] and not out["matches"]
    assert any("different table" in note for note in out["notes"])


def test_conflicting_caption_is_excluded_in_every_normal_mode(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    monkeypatch.delenv("AX_OCR_RERANK", raising=False)
    monkeypatch.delenv("AX_OCR_SEARCH", raising=False)

    def fragments(query, k, stats, *args, **kwargs):
        return [dict(kind="text", code="A", page=1, text="wrong table")]

    monkeypatch.setattr(mcp_server, "find_fragments", fragments)
    monkeypatch.setattr(lib, "page_text", lambda *_: "Table 2.3\n|wrong|table|data|one|two|three|")
    for k, pages in ((3, 1), (4, 2), (8, 5)):
        out = context.build("Show Table 2.30", k=k, pages=pages)
        assert out["evidence_status"] == "no_pages"
        assert not out["pages"] and not out["matches"]
        assert any("different table" in note for note in out["notes"])
        quoted = context.build("Show Table 2.30 for the row «TABLE 2.3 — SOURCE DATA»", k=k, pages=pages)
        assert not quoted["pages"] and not quoted["matches"]


def test_unconfirmed_requested_table_is_explicitly_leads_only(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    monkeypatch.setattr(
        mcp_server,
        "find_fragments",
        lambda *args, **kwargs: [dict(kind="text", code="A", page=1, text="possible row")],
    )
    monkeypatch.setattr(lib, "page_text", lambda *_: "A row without a requested caption\n|a|b|c|d|e|f|")
    out = context.build("Show Table 51")
    assert out["evidence_status"] == "leads_only"
    assert out["requested_object_status"] == "not_confirmed"
    assert out["next_action"] == "verify_original_or_report_missing"
    assert out["stop_reason"] == "requested_caption_not_confirmed"
    assert len(out["pages"]) == 1


def test_named_source_cover_is_not_a_missing_table_substitute(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())

    def fragments(query, k, stats, *args, **kwargs):
        stats["designation"] = ["E-00003"]
        return [dict(kind="text", code="E-00003", page=1, title="67798-17", text="cover")]

    monkeypatch.setattr(mcp_server, "find_fragments", fragments)
    monkeypatch.setattr(lib, "page_text", lambda *_: "67798-17\nNo requested table")
    out = context.build("67798-17, Table 51: what is written?")
    assert out["evidence_status"] == "no_pages"
    assert out["requested_object_status"] == "no_pages"
    assert out["next_action"] == "verify_original_or_report_missing"
    assert not out["pages"] and not out["matches"]


def test_graphic_part_conflict_is_rejected_in_every_normal_mode(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    query = "PR-253 River Field AB.10.21 Graphic part 2 cable rows 5K3 5K4"
    wrong = dict(kind="text", code="A", page=1, title="PR-253 River Field AB.10.21 Graphic part 1", text="wrong variant")
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: [wrong])
    monkeypatch.setattr(lib, "page_text", lambda *_: "5K3 and 5K4 cable rows")
    for k, pages in ((3, 1), (4, 2), (8, 5)):
        out = context.build(query, k=k, pages=pages)
        assert out["evidence_status"] == "no_pages"
        assert out["requested_object_status"] == "no_pages"
        assert out["stop_reason"] == "requested_drawing_not_confirmed"
        assert not out["pages"] and not out["matches"]
        assert any("different graphic-part" in note for note in out["notes"])

    correct = dict(wrong, title="PR-253 River Field AB.10.21 Graphic part 2")
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: [correct])
    out = context.build(query)
    assert out["evidence_status"] == "pages_available"
    assert out["requested_object_status"] == "confirmed"
    assert out["pages"][0]["requested_drawing_status"] == "present"


def test_unconfirmed_graphic_part_marks_other_pages_as_leads_only(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    query = "PR-253 River Field AB.10.21 Graphic part 2 cable rows 5K3 5K4"
    rows = [
        dict(kind="text", code="A", page=1, title="PR-253 River Field AB.10.21 Graphic part 1", text="wrong variant"),
        dict(kind="text", code="B", page=2, title="Unrelated cable handbook", text="possible row"),
    ]
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: rows)
    monkeypatch.setattr(lib, "page_text", lambda *_: "5K3 and 5K4 cable rows")
    out = context.build(query)
    assert [page["code"] for page in out["pages"]] == ["B"]
    assert [hit["code"] for hit in out["matches"]] == ["B"]
    assert out["evidence_status"] == "leads_only"
    assert out["requested_object_status"] == "not_confirmed"
    assert out["stop_reason"] == "requested_drawing_not_confirmed"
    assert out["pages"][0]["requested_drawing_status"] == "other"


def test_unverified_gpu_page_is_explicitly_leads_only(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    row = dict(kind="text", code="A", page=1, title="Reviewed page", text="possible value", flags="ocr_unverified")
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: [row])
    monkeypatch.setattr(lib, "page_text", lambda *_: "possible value 50.80")
    for k, pages in ((3, 1), (4, 2), (8, 5)):
        out = context.build("Find the possible value", k=k, pages=pages)
        assert out["evidence_status"] == ("leads_only" if pages <= 2 else "pages_available_with_leads")
        assert out["unverified_pages"] == [["A", 1]]
        assert out["next_action"] == "verify_original_or_report_missing"
        assert out["stop_reason"] == "ocr_unverified"
        assert out["pages"][0]["text"]


def test_unverified_gpu_page_marks_mixed_results_without_hiding_verified_pages(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    rows = [
        dict(kind="text", code="A", page=1, title="Verified page", text="first value"),
        dict(kind="text", code="B", page=2, title="Review page", text="second value", flags="ocr_unverified"),
    ]
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: rows)
    monkeypatch.setattr(lib, "page_text", lambda code, _: f"{code} page with value")
    out = context.build("Find both values")
    assert out["evidence_status"] == "pages_available_with_leads"
    assert out["unverified_pages"] == [["B", 2]]
    assert len(out["pages"]) == 2


def test_complete_merge_preserves_unverified_gpu_contract():
    base = {
        "query": "retention time",
        "evidence_status": "pages_available",
        "pages": [dict(code="R-00001", pdf_page=1, text="direct method", risks=[])],
        "matches": [],
        "notes": [],
    }
    supplement = {
        "pages": [dict(code="R-00002", pdf_page=44, text="GPU transcript", risks=["ocr_unverified"])],
        "matches": [],
        "notes": [],
    }
    out = context.merge_complete(base, [supplement], "balanced")
    assert out["evidence_status"] == "pages_available_with_leads"
    assert out["unverified_pages"] == [["R-00002", 44]]
    assert out["next_action"] == "verify_original_or_report_missing"


def test_exact_named_title_blocks_confirmation_from_another_document(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    title = "Detailed metering unit technical description report"
    rows = [
        dict(kind="text", code="A", page=1, title=title, text="requested source"),
        dict(kind="text", code="B", page=2, title="Unrelated engineering handbook", text="other source"),
    ]
    monkeypatch.setattr(mcp_server, "find_fragments", lambda *args, **kwargs: rows)
    monkeypatch.setattr(
        lib,
        "page_text",
        lambda code, _: "No caption here\n|a|b|c|d|e|f|" if code == "A" else "Table 51\n|a|b|c|d|e|f|",
    )
    out = context.build(f"Show Table 51 in {title}")
    assert out["source_scope"] == "named_title" and out["source_scope_conflicts"] == 1
    assert out["evidence_status"] == "no_pages"
    assert out["requested_object_status"] == "no_pages"
    assert not out["pages"] and not out["matches"]


def test_short_title_requires_exact_quoting():
    from assistant_x.search.context import source_title_in_query

    assert source_title_in_query("В документе «Адсорбционные процессы», Table 1.51", "Адсорбционные процессы")
    assert source_title_in_query("В документе Адсорбционные процессы, Table 1.51", "Адсорбционные процессы")
    assert not source_title_in_query("Адсорбционные процессы, Table 1.51", "Адсорбционные процессы")
    assert not source_title_in_query("В документе «Адсорбционные процессы»", "Другой документ")


def test_context_can_verify_a_finished_answer(monkeypatch, capsys):
    from assistant_x.server import mcp_server

    monkeypatch.setattr(mcp_server, "verify_answer", lambda answer: {"ok": False, "draft": answer})
    assert context.main(["draft with an unsupported date", "--check-answer"]) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": False, "draft": "draft with an unsupported date"}


def test_validity_notice_is_limited_to_the_page_header():
    from assistant_x.search.evidence import validity_notice

    notice = "\u041d\u0435 \u043f\u0440\u0438\u043c\u0435\u043d\u044f\u0435\u0442\u0441\u044f \u0441 01.05.1995"
    got = validity_notice("=== page 44 ===\nStandard\n" + notice)
    assert got["status"] == "not_in_force" and got["notice"] == notice
    assert validity_notice("x" * 900 + notice) == {}


def test_parameter_selection_coverage_lists_missing_facets_without_overclaiming():
    query = "\u043a\u0430\u043a \u0432\u044b\u0431\u0440\u0430\u0442\u044c \u0432\u0440\u0435\u043c\u044f \u0441\u0435\u043f\u0430\u0440\u0430\u0446\u0438\u0438 \u043d\u0435\u0444\u0442\u0438 \u0438 \u0442\u0435\u043c\u043f\u0435\u0440\u0430\u0442\u0443\u0440\u0443 \u0442\u0440\u0435\u0445\u0444\u0430\u0437\u043d\u043e\u0433\u043e \u0441\u0435\u043f\u0430\u0440\u0430\u0442\u043e\u0440\u0430"
    pages = [
        dict(
            text="\u0441\u0442\u0443\u043f\u0435\u043d\u044c, \u043f\u043b\u043e\u0442\u043d\u043e\u0441\u0442\u044c \u0438 \u0432\u044f\u0437\u043a\u043e\u0441\u0442\u044c",
            edition="1.0",
        )
    ]
    out = context.coverage_contract(query, pages)
    assert out["coverage_status"] == "incomplete"
    assert {"water_cut", "temperature", "applicability"}.issubset(out["missing_facets"])
    assert "match-only" in out["citation_rule"]
    pages.append(
        dict(
            text="\u043e\u0431\u0432\u043e\u0434\u043d\u0435\u043d\u043d\u043e\u0441\u0442\u044c, \u0442\u0435\u043c\u043f\u0435\u0440\u0430\u0442\u0443\u0440\u0430, \u043f\u0440\u0438 \u043e\u0442\u0441\u0443\u0442\u0441\u0442\u0432\u0438\u0438 \u0438\u0441\u0441\u043b\u0435\u0434\u043e\u0432\u0430\u043d\u0438\u0439",
            source_status={"status": "not_in_force"},
        )
    )
    out = context.coverage_contract(query, pages)
    assert out["coverage_status"] == "terms_present" and not out["missing_facets"]
    targeted = "\u0432\u0440\u0435\u043c\u044f \u0432 \u0441\u0435\u043f\u0430\u0440\u0430\u0442\u043e\u0440\u0435: \u043f\u043b\u043e\u0442\u043d\u043e\u0441\u0442\u044c, \u0432\u044f\u0437\u043a\u043e\u0441\u0442\u044c, \u043e\u0431\u0432\u043e\u0434\u043d\u0435\u043d\u043d\u043e\u0441\u0442\u044c \u0438 \u0442\u0435\u043c\u043f\u0435\u0440\u0430\u0442\u0443\u0440\u0430"
    assert context.coverage_contract(targeted, pages)["coverage_status"] == "terms_present"


def test_complete_mode_bundles_complementary_sources(lib, monkeypatch):
    from assistant_x.search import key_norms as K

    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    topic = dict(
        id="test-separator-residence",
        ask=[["retention"], ["separator"]],
        entries=[dict(code="N-00001", pdf_page=1, level=5, quote="retention time")],
        coverage_queries=["historical method", "temperature method"],
    )
    K.write(K.path_of(lib.cfg), {"topics": [topic]})
    rows = {
        "retention time in a separator": dict(
            kind="text", code="R-00001", page=1, title="Method", doc_type="guideline", sure=0.99
        ),
        "historical method": dict(
            kind="text", code="R-00002", page=2, title="Historical RD", doc_type="guideline", sure=0.98
        ),
        "temperature method": dict(
            kind="text", code="R-00003", page=3, title="Temperature method", doc_type="handbook", sure=0.97
        ),
    }
    monkeypatch.setattr(mcp_server, "find_fragments", lambda query, *args, **kwargs: [rows[query]])
    monkeypatch.setattr(
        lib, "page_text", lambda code, page: f"{code} page {page} with retention time, density, viscosity and temperature"
    )
    try:
        out = context.build_complete("retention time in a separator", mode="balanced")
        assert out["evidence_plan"]["search_count"] == 3
        assert [p["code"] for p in out["pages"]] == ["R-00001", "R-00002", "R-00003"]
        assert out["pages"][0]["evidence_role"] == "methodology"
        assert out["pages"][2]["evidence_role"] == "reference"
        fast = context.build_complete("retention time in a separator", mode="fast")
        assert fast["evidence_plan"]["search_count"] == 1 and len(fast["pages"]) == 1
    finally:
        os.remove(K.path_of(lib.cfg))


def test_merge_complete_enforces_page_budget_and_clears_stale_weak_note(monkeypatch):
    monkeypatch.setitem(context.COMPLETE_MODES, "balanced", {"matches": 10, "pages": 6, "max_chars": 150, "supplements": 2})
    base = {
        "query": "retention time in a separator",
        "pages": [
            dict(code="R-00001", pdf_page=1, text="x" * 100, doc_type="guideline"),
            dict(code="R-00002", pdf_page=2, text="y" * 100, doc_type="handbook"),
        ],
        "matches": [],
        "notes": ["Weak match: do not search on"],
    }
    supplement = {
        "pages": [dict(code="R-00003", pdf_page=3, text="z" * 100, doc_type="handbook")],
        "matches": [],
        "notes": [],
    }
    out = context.merge_complete(base, [supplement], "balanced")
    assert len(out["pages"]) == 1 and out["page_chars"] == 100
    assert not any(note.startswith("Weak match") for note in out["notes"])


def test_merge_complete_marks_unconfirmed_pages_without_hiding_other_evidence():
    base = {
        "query": "retention time in a separator",
        "pages": [dict(code="R-00001", pdf_page=1, text="direct method")],
        "matches": [],
        "notes": [],
    }
    supplement = {
        "pages": [dict(code="R-00002", pdf_page=44, text="historical table", requested_caption_status="unconfirmed")],
        "matches": [],
        "notes": [
            "Requested table caption not confirmed. Treat these pages as leads only. Check the original before citing a row."
        ],
    }
    out = context.merge_complete(base, [supplement], "balanced")
    assert out["evidence_status"] == "pages_available_with_leads"
    assert out["unconfirmed_pages"] == [["R-00002", 44]]
    assert out["next_action"] == "verify_original_or_report_missing"
    assert out["pages"] and not any(note.startswith("Requested table caption") for note in out["notes"])


def test_pipeline_coverage_requires_velocity_and_multiphase_limits():
    query = "\u0434\u0438\u0430\u043c\u0435\u0442\u0440 \u0433\u0430\u0437\u043e\u043f\u0440\u043e\u0432\u043e\u0434\u0430"
    pages = [
        dict(
            text="\u0434\u0430\u0432\u043b\u0435\u043d\u0438\u0435, \u043c\u0438\u043d\u0438\u043c\u0430\u043b\u044c\u043d\u044b\u0439 \u0438 \u043c\u0430\u043a\u0441\u0438\u043c\u0430\u043b\u044c\u043d\u044b\u0439 \u0440\u0430\u0441\u0445\u043e\u0434, \u044d\u0440\u043e\u0437\u0438\u044f, \u043f\u0440\u0438\u043c\u0435\u043d\u0435\u043d\u0438\u0435",
            edition="2024",
        )
    ]
    out = context.coverage_contract(query, pages)
    assert out["kind"] == "pipeline_design" and "velocity_limit" in out["missing_facets"]
    pages[0]["text"] += ", \u0441\u043a\u043e\u0440\u043e\u0441\u0442\u044c 5-20 \u043c/\u0441"
    out = context.coverage_contract(query, pages)
    assert out["coverage_status"] == "terms_present" and not out["missing_facets"]


def test_semantic_warmup_is_not_presented_as_finished_evidence(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())

    def fragments(query, k, stats, *args, **kwargs):
        stats["dense_pending"] = True
        return [dict(kind="text", code="A", page=1, text="preliminary")]

    monkeypatch.setattr(mcp_server, "find_fragments", fragments)
    out = context.build("pipeline")
    assert out["status"] == "degraded" and out["evidence_status"] == "semantic_pending"
    assert out["next_action"] == "retry_after_warmup" and out["retry_after_seconds"] == 10
    assert out["retry_same_input"] is True


def test_explicit_comparison_does_not_exclude_other_sources():
    title = "Detailed metering unit technical description report"
    pages = [
        dict(code="A", title=title),
        dict(code="B", title="Unrelated engineering handbook"),
    ]
    assert context.mark_named_title_scope(f"Compare {title} with another report", pages, []) == set()
    assert all("source_check" not in page for page in pages)


def test_different_table_caption_does_not_hide_a_supported_continuation():
    from assistant_x.search.sheet_locator import caption_status

    def status(body, ref):
        return caption_status(body, ref, "", [], "A")

    text = "Table 3.1\n|sizes|length|weight|type|class|strength|"
    assert status(text, "3.10") == "conflict"
    assert status(text, "3.1") == "present"
    assert status("End of Table 3.10\n" + text, "3.10") == "unconfirmed"
    assert status(text + "\nTable 3.10", "3.10") == "present"
    assert status("Table B1\n|a|b|c|d|e|f|", "b1") == "present"
    assert status("No caption\n|a|b|c|d|e|f|", "3.10") == "unconfirmed"


def test_strong_caption_conflict_does_not_need_table_rules():
    from assistant_x.search.sheet_locator import caption_status

    assert caption_status("TABLE 1 TO SECTION 68.130 — LIST OF SUBSTANCES", "51", "", [], "A") == "conflict"
    assert caption_status("End of Table 51\nNo further caption", "51", "", [], "A") == "unconfirmed"


def test_contents_page_cannot_answer_an_unconfirmed_table_request(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())
    monkeypatch.setattr(
        mcp_server, "find_fragments", lambda *args, **kwargs: [dict(kind="text", code="A", page=3, text="contents")]
    )
    monkeypatch.setattr(lib, "page_text", lambda *_: "TABLE CONTENTS\nTABLE\n1\nStandard Finishes")
    out = context.build("Show Table 51")
    assert not out["pages"] and not out["matches"]
    monkeypatch.setattr(lib, "page_text", lambda *_: "TABLE CONTENTS\nTable 1\nStandard Finishes")
    out = context.build("Show Table 1")
    assert len(out["pages"]) == 1
    monkeypatch.setattr(lib, "page_text", lambda *_: "Tables\nTable B1 Examples\n24")
    out = context.build("ANSI Z535.2-2011: what printed page is Table B1 on?")
    assert not out["pages"] and not out["matches"]


def test_same_number_cannot_validate_another_source_or_connection():
    from assistant_x.search.sheet_locator import caption_status

    text = "Table 9 - dimensions of connection XL\n|sizes|length|weight|type|class|strength|"
    assert caption_status(text, "9", "connection XL", ["A"], "A") == "present"
    assert caption_status(text, "9", "connection XL", ["B"], "A") == "conflict"
    assert caption_status(text, "9", "connection XP", ["A"], "A") == "conflict"
    assert caption_status(text, "9", "connection XL and connection XP", ["A"], "A") == "present"
