# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
from pathlib import Path

import pymupdf as fitz
import pytest

from assistant_x.intake.tools import ocr_review as review


@pytest.fixture
def sample(tmp_path, monkeypatch):
    root = tmp_path / "project"
    w = review.Workspace(root)
    w.library.mkdir(parents=True)
    w.texts.mkdir(parents=True)
    with fitz.open() as pdf:
        for _ in range(2):
            pdf.new_page(width=50, height=50)
        pdf.save(w.library / "a.pdf")
    (w.index / "manifest.tsv").write_text("header\nlibrary\\a.pdf\t1\t1\t1\tE-12345\n", encoding="utf-8")
    (w.texts / "E-12345.md").write_text("=== page 1 ===\n200\n=== page 2 ===\n-X", encoding="utf-8")
    monkeypatch.setenv("AX_HEAVY_LOCK_FILE", str(tmp_path / "lock"))
    monkeypatch.delenv("AX_HEAVY_LOCK", raising=False)
    return root, ["E-12345"], tmp_path / "private", tmp_path / "model"


def response(pixels, folder):
    return dict(model=review.cuda_ocr.MODEL_ID, device="cuda:0", sha256=review.digest(pixels.tobytes()), lines=[])


def test_restart_and_cache_corruption_preserve_sources(sample, monkeypatch):
    root, _, out, _ = sample
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    counts = []

    def interrupt(pixels, folder):
        counts.append(True)
        if len(counts) == 2:
            raise KeyboardInterrupt
        return response(pixels, folder)

    monkeypatch.setattr(review.cuda_route, "request", interrupt)
    with pytest.raises(KeyboardInterrupt):
        review.review(*sample)
    assert len(list(out.glob("*.json"))) == 1 and not (out / "review.json").exists()
    monkeypatch.setattr(review.cuda_route, "request", response)
    doc = review.review(*sample, resume=True)["documents"][0]
    assert doc["reused"] == 1
    page = out / doc["files"][0]
    assert "200" in json.loads(page.read_bytes())["page"]["indexed"]
    assert review.review(*sample, resume=True)["documents"][0]["reused"] == 2
    page.write_bytes(b"broken")
    assert review.review(*sample, resume=True)["documents"][0]["reused"] == 1
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    md = root / "index" / "texts" / "E-12345.md"
    md.write_bytes(md.read_bytes() + b"2")
    assert review.review(*sample, resume=True)["documents"][0]["reused"] == 0


def test_bad_sources_and_output_are_rejected(sample, monkeypatch):
    root, codes, out, models = sample
    with pytest.raises(ValueError):
        review.review(root, codes, root / "reports", models)
    with pytest.raises(ValueError):
        review.source(review.Workspace(root), "../E-12345")
    out.mkdir()
    with pytest.raises(FileExistsError):
        review.review(*sample)
    with pytest.raises(FileNotFoundError):
        review.review(*sample, resume=True)
    with pytest.raises(ValueError):
        review.review(root, codes, out, Path("relative"))
    (root / "index" / "texts" / "E-12345.md").write_text("=== page 2 ===\nX", encoding="utf-8")
    with pytest.raises(ValueError, match="order"):
        review.review(root, codes, out / "new", models)


def test_empty_pages_only_allowed_for_review():
    data = dict(model=review.cuda_ocr.MODEL_ID, device="cuda:0", lines=[])
    assert review.cuda_route.reading(data, (50, 50), allow_empty=True) == (None, 0)
    with pytest.raises(ValueError):
        review.cuda_route.reading(data, (50, 50))
    with pytest.raises(ValueError):
        review.cuda_route.reading(dict(data, device="cpu"), (50, 50), allow_empty=True)


def test_unverified_gpu_never_published(sample, monkeypatch):
    monkeypatch.setattr(review.cuda_route, "request", lambda *args: dict(response(*args), sha256="other"))
    with pytest.raises(ValueError, match="pixels"):
        review.review(*sample)
    assert not list(sample[2].glob("*.json"))
