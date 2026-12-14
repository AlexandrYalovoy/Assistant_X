# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tesseract label retries must not displace a good page or prefer added noise."""

from assistant_x.intake.tools import ocr_page


def metrics(n, low, score):
    return dict(tokens=n, low=low, score=score)


def test_trigger_sparse_text_only_after_empty_or_fragmented_reading():
    assert ocr_page.needs_sparse(metrics(0, None, 0))
    assert ocr_page.needs_sparse(metrics(4, 0.5, 4))
    assert ocr_page.needs_sparse(metrics(122, 0.5, 6))
    assert ocr_page.needs_sparse(metrics(512, 0.68, 33))
    assert not ocr_page.needs_sparse(metrics(513, 0.68, 33))
    assert not ocr_page.needs_sparse(metrics(2294, 0.68, 33))
    assert not ocr_page.needs_sparse(metrics(5, 0.2, 74))
    assert not ocr_page.needs_sparse(metrics(300, 0.2, 37))
    assert not ocr_page.needs_sparse(metrics(30, 0.5, 60))


def test_chart_labels_require_reliable_tokens_or_large_quality_gain():
    choose = ocr_page.prefer_sparse
    assert choose(metrics(122, 0.50, 5.5), metrics(109, 0.54, 31.8))
    assert choose(metrics(79, 0.835, 31.6), metrics(80, 0.762, 30.6))
    assert not choose(metrics(122, 0.50, 5.5), metrics(4, 0.0, 90))
    assert not choose(metrics(79, 0.835, 31.6), metrics(100, 0.85, 25))
    assert not choose(metrics(0, None, 0), metrics(0, None, 0))
    assert not choose(metrics(0, None, 0), metrics(10, 0.95, 33))
    assert choose(metrics(0, None, 0), metrics(10, 0.3, 60))
