# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The second reading of the intake (process.Batch.second_reading, keep_better): a PDF whose text came from its text
layer and scores low by its words is read again from its page images; the better text stays."""

from types import SimpleNamespace

from assistant_x.core.formats import write_pages_info
from assistant_x.intake import process
from assistant_x.intake.tools import ocr_score
from tests.corpus import documents

GARBLED = " ".join(["xqzv blorft ktrm wuvx plimq"] * 12)


class FakeState:
    def __init__(self, rows):
        self.rows = rows

    def get(self, tid):
        return dict(self.rows[tid])

    def update(self, tid, **kw):
        self.rows[tid].update(kw)


def batch(tmp_path, row, md, source="markdown"):
    (tmp_path / "md").mkdir()
    (tmp_path / "md" / "T0001.md").write_text(md, encoding="utf-8")
    write_pages_info(
        tmp_path / "md" / "T0001.pages.json", {1: {"source": source, "ocr_score": 50.0, "label": None, "flags": []}}
    )
    b = SimpleNamespace(work=tmp_path, state=FakeState({"T0001": row}), base={"ocr": True}, drafted=[])
    b.restore_layer = lambda *a: process.Batch.restore_layer(b, *a)
    b.draft = b.drafted.append
    return b


def test_a_poor_layer_is_read_again_and_the_better_text_stays(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr_score, "load_vocab", lambda path=None: (frozenset(), frozenset()))
    poor = f"=== page 1 ===\n\n{GARBLED}\n"
    row = {"rel": "stroyinf/GOST 7360-82.pdf", "pages": 3}
    b = batch(tmp_path, row, poor)
    res = {"pages": 3, "ocr_pages": 1, "ocr_score": 54.0}
    assert process.Batch.second_reading(b, "T0001", row, res)
    st = b.state.get("T0001")
    assert (
        st["imgocr"] and st["layer_res"]["ocr_score"] == 54.0 and (tmp_path / "mdtmp" / "T0001" / "T0001.layer.md").exists()
    )
    assert not process.Batch.second_reading(b, "T0001", st, res)  # once only
    # the page images read better: their text stays
    clean = "=== page 1 ===\n\n" + " ".join(documents.sentences(760, 3)) + "\n"
    (tmp_path / "md" / "T0001.md").write_text(clean, encoding="utf-8")
    process.Batch.keep_better(b, "T0001", b.state.get("T0001"))
    st = b.state.get("T0001")
    assert (tmp_path / "md" / "T0001.md").read_text(encoding="utf-8") == clean and st["imgocr"] and not st["layer_text"]
    assert st["why"].startswith("a poor text layer: the page images read instead")


def test_the_layer_comes_back_when_the_page_images_read_worse(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr_score, "load_vocab", lambda path=None: (frozenset(), frozenset()))
    layer = "=== page 1 ===\n\n" + " ".join(documents.sentences(761, 3)) + " " + GARBLED + "\n"
    row = {"rel": "a.pdf", "pages": 2}
    b = batch(tmp_path, row, layer)
    assert process.Batch.second_reading(b, "T0001", row, {"pages": 2, "ocr_pages": 0, "ocr_score": 60.0})
    (tmp_path / "md" / "T0001.md").write_text(f"=== page 1 ===\n\n{GARBLED} {GARBLED}\n", encoding="utf-8")
    process.Batch.keep_better(b, "T0001", b.state.get("T0001"))
    st = b.state.get("T0001")
    assert (tmp_path / "md" / "T0001.md").read_text(encoding="utf-8") == layer
    assert st["imgocr"] is False and st["ocr_score"] == 60.0 and st["why"].startswith("the text layer kept")


def test_no_second_reading_for_a_good_text_a_scan_or_another_format(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr_score, "load_vocab", lambda path=None: (frozenset(), frozenset()))
    clean = "=== page 1 ===\n\n" + " ".join(documents.sentences(762, 3)) + "\n"
    b = batch(tmp_path, {"rel": "a.pdf"}, clean)
    assert not process.Batch.second_reading(b, "T0001", {"rel": "a.pdf"}, {"pages": 2, "ocr_pages": 1})  # scores well
    b.state.rows["T0001"]["rel"] = "a.pdf"
    (tmp_path / "md" / "T0001.md").write_text(f"=== page 1 ===\n\n{GARBLED}\n", encoding="utf-8")
    write_pages_info(
        tmp_path / "md" / "T0001.pages.json", {1: {"source": "ocr", "ocr_score": 50.0, "label": None, "flags": []}}
    )
    assert not process.Batch.second_reading(b, "T0001", {"rel": "a.pdf"}, {"pages": 2})  # a pure scan: no layer
    write_pages_info(
        tmp_path / "md" / "T0001.pages.json", {1: {"source": "markdown", "ocr_score": 50.0, "label": None, "flags": []}}
    )
    assert not process.Batch.second_reading(b, "T0001", {"rel": "a.docx"}, {"pages": 2, "ocr_pages": 0})  # no PDF
    b.base["ocr"] = False
    assert not process.Batch.second_reading(b, "T0001", {"rel": "a.pdf"}, {"pages": 2, "ocr_pages": 0})  # no Tesseract


def test_a_failed_second_reading_keeps_the_first_text(tmp_path, monkeypatch):
    """Trial batch b060: a sheet of 2 x 3 m read again from its page images at 29 dpi failed ("bad image data") and the
    file became an error although its first reading had a text. The text of the first reading stays: the file is done."""
    monkeypatch.setattr(ocr_score, "load_vocab", lambda path=None: (frozenset(), frozenset()))
    layer = "=== page 1 ===\n\n" + " ".join(documents.sentences(763, 3)) + " " + GARBLED + "\n"
    row = {"rel": "scheme.pdf", "pages": 3}
    b = batch(tmp_path, row, layer)
    assert process.Batch.second_reading(b, "T0001", row, {"pages": 3, "ocr_pages": 0, "ocr_score": 61.0})
    (tmp_path / "md" / "T0001.md").unlink()  # the failed reading left nothing
    assert process.Batch.handle(b, "convert", "T0001", {"status": "error", "why": "bad image data"}) is None
    st = b.state.get("T0001")
    assert st["status"] == "done" and st["imgocr"] is False and "bad image data" in st["why"]
    assert (tmp_path / "md" / "T0001.md").read_text(encoding="utf-8") == layer and b.drafted == ["T0001"]


def test_mixed_pdf_retries_only_the_weak_page(tmp_path, monkeypatch):
    import pymupdf
    from assistant_x.core.formats import read_pages_info
    from assistant_x.intake import work
    from assistant_x.intake.tools import ocr_page

    monkeypatch.setattr(ocr_score, "load_vocab", lambda path=None: (frozenset(), frozenset()))
    clean = " ".join(sentence.rsplit(" ", 1)[0] for sentence in documents.sentences(762, 90))
    md = f"=== page 1 ===\n\n{clean}\n\n=== page 2 ===\n\n{GARBLED} 42 kPa\n"
    side = tmp_path / "md" / "T1.pages.json"
    side.parent.mkdir()
    write_pages_info(side, {i: {"source": "layer", "flags": [], "label": str(i)} for i in (1, 2)})
    pdf = tmp_path / "mixed.pdf"
    with pymupdf.open() as doc:
        for _ in (1, 2):
            doc.new_page().insert_text((30, 40), "Synthetic pressure document")
        doc.save(pdf)
    job = {"work": str(tmp_path), "tid": "T1", "pdf": str(pdf)}
    scores = ocr_score.score_text(md)
    assert scores["score"] >= ocr_score.QUALITY["ocr_second"] > scores["pages"][1]["score"]

    def read_page(png, dpi, language, tmp, tag):
        assert tag == "page2" and pymupdf.Pixmap(png).width > 100
        return {"plain": clean + " " + quantity, "m": {"conf": 98.0, "low": 0}}

    monkeypatch.setattr(ocr_page, "recognise", read_page)
    quantity = "84 MPa"
    kept, _, attempts = work.retry_weak_pages(job, md, scores["pages"])
    assert kept == md and attempts == {2: "kept layer"}
    quantity = "42 kPa"
    fixed, accepted, attempts = work.retry_weak_pages(job, md, scores["pages"])
    assert fixed.split("=== page 2 ===")[0] == md.split("=== page 2 ===")[0]
    assert "42 kPa" in fixed and GARBLED not in fixed and set(accepted) == {2}
    assert attempts == {2: "used OCR"} and read_pages_info(side)[2]["label"] == "2"


def test_selective_retry_with_installed_tesseract(tmp_path, monkeypatch):
    import pymupdf
    import pytest
    from assistant_x.intake import config, work
    from assistant_x.intake.tools import ocr_page

    exe = config.find_tesseract()
    data = config.find_tessdata(None, exe)
    if not exe or not data:
        pytest.skip("Tesseract and its English language data are required")
    monkeypatch.setattr(ocr_page, "_tess", exe)
    monkeypatch.setenv("TESSDATA_PREFIX", data)
    monkeypatch.setattr(work.lang, "tesseract", lambda: "eng")
    monkeypatch.setattr(ocr_score, "load_vocab", lambda path=None: (frozenset(), frozenset()))
    good = " ".join(sentence.rsplit(" ", 1)[0] for sentence in documents.sentences(762, 90))
    md = f"=== page 1 ===\n\n{good}\n\n=== page 2 ===\n\n{GARBLED}\n"
    pdf = tmp_path / "mixed.pdf"
    with pymupdf.open() as doc:
        doc.new_page()
        page = doc.new_page()
        for i in range(10):
            page.insert_text((40, 60 + 22 * i), "The pressure and temperature of the gas are measured at the inlet.")
        doc.save(pdf)
    side = tmp_path / "md/T1.pages.json"
    side.parent.mkdir()
    write_pages_info(side, {i: {"source": "layer", "flags": [], "label": str(i)} for i in (1, 2)})
    fixed, accepted, attempts = work.retry_weak_pages(
        {"work": str(tmp_path), "tid": "T1", "pdf": str(pdf)}, md, ocr_score.score_text(md)["pages"]
    )
    assert attempts == {2: "used OCR"} and accepted[2]["conf"] > 80
    assert good in fixed and "pressure and temperature" in fixed
