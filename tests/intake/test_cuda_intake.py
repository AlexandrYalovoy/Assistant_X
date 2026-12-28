# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""The normal intake hook can use CUDA, without importing models here."""

import json

import pymupdf as fitz
import pytest

from assistant_x.intake.tools import assemble_md, convert_md, cuda_route, ocr_page, reocr_empty


@pytest.mark.parametrize("mode", ["cpu", "cuda", "compare"])
def test_first_reading_enters_the_standard_layout_and_trace(tmp_path, monkeypatch, mode):
    monkeypatch.setenv("AX_OCR_ENGINE", mode)
    monkeypatch.setattr(ocr_page, "orientation", lambda *_: (0, 0))
    monkeypatch.setattr(ocr_page, "weak", lambda *_: False)
    monkeypatch.setattr(ocr_page, "STATS", {})
    monkeypatch.setattr(ocr_page, "PRE", {})
    monkeypatch.setattr(ocr_page, "PLAIN", {})
    monkeypatch.setattr(ocr_page, "DOCS", {})
    monkeypatch.setattr(ocr_page, "SCAN_PAGES", None)

    def fake(text):
        return dict(
            text=text, plain=text, size=(200, 100), words=[(0, 0, 100, 10, text, 0)], m=dict(words=16, score=95, tokens=16)
        )

    def cpu(*a, **kw):
        assert mode != "cuda"
        return fake("CPU")

    def gpu(pixels, standard):
        assert mode != "cpu" and pixels.shape == (100, 200)
        if mode == "compare":
            return standard(), dict(selected="tesseract", conflict=True)
        return fake("GPU"), dict(selected="cuda", device="cuda:0")

    monkeypatch.setattr(ocr_page, "recognise", cpu)
    monkeypatch.setattr(cuda_route, "select", gpu)
    seen = []
    monkeypatch.setattr(ocr_page, "insert_words", lambda p, w, *a: seen.append(w[0][4]))
    with fitz.open() as doc:
        page = doc.new_page(width=200, height=100)
        raster = page.get_pixmap(colorspace=fitz.csGRAY)
        monkeypatch.setattr(ocr_page, "page_image", lambda *_: (raster, [], False, False, None, []))
        ocr_page.exec_ocr(page, dpi=72, language="eng")
    assert seen == (["GPU"] if mode == "cuda" else ["CPU"])
    stats = ocr_page.STATS[0]
    if mode == "cpu":
        assert "accelerator" not in stats
    else:
        assert stats["accelerator"]["selected"] == ("cuda" if mode == "cuda" else "tesseract")


def test_review_transcript_bypasses_rotation_retries_and_keeps_flag(monkeypatch):
    monkeypatch.setattr(cuda_route, "mode", lambda: "cuda-review")
    for key in ("STATS", "OVERRIDE", "PRE", "DOCS"):
        monkeypatch.setattr(ocr_page, key, {})
    monkeypatch.setattr(ocr_page, "SCAN_PAGES", None)
    trace = dict(rotation=270, selected="cuda", review=True)
    monkeypatch.setattr(cuda_route, "select", lambda *_: (dict(m=dict(score=75), plain="15 mm"), trace))
    monkeypatch.setattr(ocr_page, "orientation", lambda *_: pytest.fail("unexpected orientation retry"))
    with fitz.open() as doc:
        page = doc.new_page(width=200, height=100)
        raster = page.get_pixmap(colorspace=fitz.csGRAY)
        monkeypatch.setattr(ocr_page, "page_image", lambda *_: (raster, [], False, False, None, []))
        ocr_page.exec_ocr(page, dpi=72, language="eng")
    assert ocr_page.OVERRIDE[0] == "15 mm"
    assert ocr_page.STATS[0]["rotate"] == 270 and ocr_page.STATS[0]["accelerator"]["review"]


def test_forced_review_ignores_rejected_layer_and_layout_spans(monkeypatch):
    monkeypatch.setattr(cuda_route, "mode", lambda: "cuda-review")
    for key in ("STATS", "OVERRIDE", "PRE", "DOCS"):
        monkeypatch.setattr(ocr_page, key, {})
    monkeypatch.setattr(ocr_page, "SCAN_PAGES", None)
    trace = dict(rotation=90, selected="cuda", review=True)
    monkeypatch.setattr(cuda_route, "select", lambda *_: (dict(m=dict(score=75), plain="50,80 60,32"), trace))
    monkeypatch.setattr(ocr_page, "recognise", lambda *_: pytest.fail("rejected layer must not trigger CPU reading"))
    with fitz.open() as doc:
        page = doc.new_page(width=200, height=100)
        raster = page.get_pixmap(colorspace=fitz.csGRAY)
        monkeypatch.setattr(
            ocr_page, "page_image", lambda *_: (raster, [dict(text="old")], False, False, None, ["old"] * 100)
        )
        ocr_page.exec_ocr(page, dpi=72, language="eng", force_review=True)
    assert ocr_page.OVERRIDE[0] == "50,80 60,32"
    assert ocr_page.STATS[0]["accelerator"]["selected"] == "cuda"


@pytest.mark.parametrize("photo", [False, True])
def test_weak_page_checks_gpu_orientation_on_cpu(monkeypatch, photo):
    monkeypatch.setattr(cuda_route, "mode", lambda: "cuda")
    for key in ("STATS", "OVERRIDE", "PRE", "DOCS"):
        monkeypatch.setattr(ocr_page, key, {})
    monkeypatch.setattr(ocr_page, "SCAN_PAGES", None)
    monkeypatch.setattr(ocr_page, "orientation", lambda *_: (0, 0.3))
    monkeypatch.setattr(ocr_page, "weak", lambda m: m["score"] < 50)
    monkeypatch.setattr(ocr_page, "shaded_photo", lambda g: photo)

    def trials(pix, png, dpi, language, tmp, tried, rotate, guess):
        # A proposed GPU angle must not suppress the CPU trials or become an OSD fact.
        assert rotate == 0 and guess == 0
        tried["photo psm 11 rotate 90"] = dict(m=dict(score=75), plain="upright CPU")
        return "photo psm 11 rotate 90", 90

    monkeypatch.setattr(ocr_page, "photo_trials", trials)
    trace = dict(rotation=90, selected="tesseract", checked=True)
    monkeypatch.setattr(cuda_route, "select", lambda *_: (dict(m=dict(score=20)), trace))
    monkeypatch.setattr(ocr_page, "recognise", lambda *_: dict(m=dict(score=75), plain="upright CPU"))
    with fitz.open() as doc:
        page = doc.new_page(width=200, height=100)
        raster = page.get_pixmap(colorspace=fitz.csGRAY)
        monkeypatch.setattr(ocr_page, "page_image", lambda *_: (raster, [], False, False, None, []))
        ocr_page.exec_ocr(page, dpi=72, language="eng")
    assert ocr_page.OVERRIDE[0] == "upright CPU"
    assert ocr_page.STATS[0]["rotate"] == 90
    assert ocr_page.STATS[0]["osd"] == [0, 0.3]


@pytest.mark.parametrize("review", [True, False])
def test_conflict_reaches_page_information(tmp_path, monkeypatch, review):
    from assistant_x.search.retrieval import page_note

    code = "T0001"
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / "T0001.txt").write_text("=== page 1 ===\n\n", encoding="utf-8")
    chunk = tmp_path / "cache" / code / "00001.json"
    convert_md.write_json({1: "Pressure 5 MPa"}, str(chunk))
    trace = dict(requested="compare", selected="tesseract", conflict=True)
    if review:
        trace = dict(requested="cuda-review", selected="cuda", review=True)
    convert_md.write_json({1: dict(accelerator=trace)}, convert_md.ocr_out(str(chunk)))
    monkeypatch.setattr(assemble_md.ocr_score, "score_text", lambda *_: {"pages": []})
    assemble_md.main([str(tmp_path / "old"), str(tmp_path / "cache"), str(tmp_path / "md"), code])
    meta = json.loads((tmp_path / "md" / "T0001.pages.json").read_text(encoding="utf-8"))
    page = meta["pages"]["1"]
    if review:
        assert page["ocr_engine"] == "cuda" and "ocr_unverified" in page["flags"]
        assert "Unverified GPU" in page_note(100, ",".join(page["flags"]))
        assert "ocr_disagreement" not in page["flags"]
    else:
        assert page["ocr_engine"] == "tesseract" and "ocr_disagreement" in page["flags"]
        assert "disagree" in page_note(100, ",".join(page["flags"]))


def test_review_fallback_preserves_transcript_and_rejected_layer(tmp_path, monkeypatch):
    code = "T0001"
    original = "Русский текст исходной страницы содержит достаточно букв для проверки"
    transcript = "50,80 60,32 76,20 88,90"
    assert not assemble_md.conversion_accepted(transcript, original)
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / f"{code}.txt").write_text(f"=== page 1 ===\n\n{original}\n", encoding="utf-8")
    chunk = tmp_path / "cache" / code / "00001.json"
    convert_md.write_json({1: transcript}, str(chunk))
    trace = dict(requested="cuda-review", selected="cuda", review=True)
    convert_md.write_json({1: dict(accelerator=trace)}, convert_md.ocr_out(str(chunk)))
    monkeypatch.setattr(assemble_md.ocr_score, "score_text", lambda *_: {"pages": []})
    assemble_md.main([str(tmp_path / "old"), str(tmp_path / "cache"), str(tmp_path / "md"), code])
    text = (tmp_path / "md" / f"{code}.md").read_text(encoding="utf-8")
    assert transcript in text and original in text
    meta = json.loads((tmp_path / "md" / f"{code}.pages.json").read_text(encoding="utf-8"))["pages"]["1"]
    assert meta["source"] == "ocr" and meta["ocr_engine"] == "cuda"
    assert "ocr_unverified" in meta["flags"]


@pytest.mark.parametrize("mode", ["cuda", "cuda-review"])
def test_gpu_mode_skips_cpu_preread_and_closes_worker(tmp_path, monkeypatch, mode):
    monkeypatch.setenv("AX_OCR_ENGINE", mode)
    monkeypatch.setattr(convert_md, "preread", lambda *_: pytest.fail("eager CPU preread"))
    monkeypatch.setattr(ocr_page, "tesseract_exe", lambda: "tesseract")
    import pymupdf4llm

    monkeypatch.setattr(pymupdf4llm, "to_markdown", lambda *args, **kw: [])
    done = []
    monkeypatch.setattr(cuda_route, "close", lambda: done.append(True))
    with fitz.open() as pdf:
        pdf.new_page()
        pdf.save(tmp_path / "source.pdf")
    jobs = {"T0001": {"parts": [[str(tmp_path / "source.pdf"), 1]], "ocr_pages": [1]}}
    convert_md.write_json(jobs, str(tmp_path / "jobs.json"))
    convert_md.main([str(tmp_path / "jobs.json"), str(tmp_path / "cache"), "0"])
    assert done


def test_cuda_review_rereads_only_conversion_fallbacks(tmp_path, monkeypatch):
    layer = tmp_path / "layer.txt"
    original = "Русский текст исходной страницы содержит достаточно букв для проверки"
    converted = "English layout text has enough letters but loses the source alphabet"
    assert not assemble_md.conversion_accepted(converted, original)
    assert assemble_md.conversion_accepted(original, original)
    layer.write_text(f"=== page 1 ===\n\n{original}\n", encoding="utf-8")
    with fitz.open() as pdf:
        pdf.new_page()
        pdf.save(tmp_path / "source.pdf")
    jobs = {"T0001": {"parts": [[str(tmp_path / "source.pdf"), 1]], "ocr_pages": [], "text_layer": str(layer)}}
    (tmp_path / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    convert_md.write_json({1: converted}, str(tmp_path / "cache" / "T0001" / "00000.json"))
    monkeypatch.setattr(reocr_empty, "close_all", lambda: None)
    released = []
    monkeypatch.setattr(reocr_empty.cuda_route, "close", lambda: released.append(True))
    calls = []

    def fake_run(path, shift, pages, out):
        calls.append(pages)
        return len(pages)

    monkeypatch.setattr(reocr_empty, "run", fake_run)
    monkeypatch.setenv("AX_OCR_ENGINE", "cuda-review")
    reocr_empty.main([str(tmp_path / "jobs.json"), str(tmp_path / "cache"), "0"])
    assert calls == [[0]]  # zero-based inside the PDF part
    monkeypatch.setenv("AX_OCR_ENGINE", "cpu")
    reocr_empty.main([str(tmp_path / "jobs.json"), str(tmp_path / "cache"), "0"])
    assert calls == [[0]]
    assert released == [True, True]
