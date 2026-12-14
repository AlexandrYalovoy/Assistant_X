# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Redo must preserve numeric evidence even if a different page improves."""

import json

import pytest

from assistant_x.intake import ocr_redo


@pytest.mark.parametrize(
    "before, after, risk",
    [
        ("2,7 2,7", "2,7 27", True),
        ("-2.5", "\u221225", True),
        ("2.7", "2,7", False),
        ("2,7 27", "1,8 27", False),
        ("14.09.2018", "14092018", False),
        ("0,2 0,3 0,4 0,5 0,6 0,7", "0.2 0.3 0.4 0.5 0.6 0.7", False),
    ],
)
def test_decimal_loss_rechecks_repeated_values_without_changing_quotes(before, after, risk):
    prefix = "=== page 3 ===\n"
    msg = ocr_redo.evidence_loss(prefix + before, prefix + after)
    if risk:
        assert "page 3" in msg and "decimal separator" in msg
    else:
        assert msg is None


def test_page_number_loss_even_when_the_other_page_improves():
    old = "=== page 1 ===\nGood\n=== page 2 ===\n1 2 3 4 5 6 7"
    assert "page 2" in ocr_redo.evidence_loss(old, old.replace("1 2 3 4 5 6 7", "1 2 3"))
    assert "readable" in ocr_redo.evidence_loss(old, old.replace("Good", "!?"))
    assert "order" in ocr_redo.evidence_loss(old, old.replace("page 2", "page 3"))
    assert ocr_redo.evidence_loss(old, old + " 8 9") is None
    assert ocr_redo.evidence_loss(old, old.replace("1 2 3 ", "")) is None


@pytest.mark.parametrize("flag", ["ocr_unverified", "ocr_disagreement", "formula", "malformed"])
def test_redo_verdict_checks_candidate_metadata_before_publishing(tmp_path, flag):
    original = "=== page 1 ===\nA pump 22.4"
    (tmp_path / "X-00001.md").write_text(original, encoding="utf-8")
    path = tmp_path / "redo.md"
    path.write_text(original + " intact", encoding="utf-8")
    metadata = json.dumps({"pages": {"1": {"flags": [flag]}}}) if flag != "malformed" else "{"
    path.with_suffix(".pages.json").write_text(metadata, encoding="utf-8")
    record = dict(code="X-00001", old=10, new=95, known=5, old_known=4, pages=1, md=str(path), variant="pipeline")
    outcome = ocr_redo.verdict(record, tmp_path, 10)
    assert ("text replaced" in outcome) == (flag == "formula")
    if flag == "formula":
        path.write_text("=== page 1 ===\n", encoding="utf-8")
        assert "text kept" in ocr_redo.verdict(record, tmp_path, 10)
