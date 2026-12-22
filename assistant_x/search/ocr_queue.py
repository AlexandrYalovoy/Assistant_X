# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only OCR triage for one active generation. Never schedule OCR or surface document text."""

from collections import Counter
from contextlib import closing
from pathlib import Path
import sqlite3

from assistant_x.core import common, formats


def _reasons(text, score, flags):
    length = len(text.strip())
    reasons = []
    if length < common.QUALITY["empty_chars"]:
        reasons.append("short" if length else "blank")
    if score is not None and score < common.QUALITY["ocr_note"]:
        reasons.append("low_score")
    tags = set((flags or "").split(","))
    reasons.extend(tag for tag in formats.PAGE_FLAGS if tag in tags)
    return reasons


def review(cfg, details=False):
    """Count each page once. A document without indexed pages needs a PDF check, never a fabricated page number."""
    db = Path(cfg["db"])
    if not db.is_file():
        raise SystemExit("No active database for OCR review.")
    totals, rows, reasons, documents = Counter(), Counter(), Counter(), set()
    details_out = []
    with closing(sqlite3.connect(db.absolute().as_uri() + "?mode=ro", uri=True, timeout=common.BUSY_S)) as con:
        con.execute("BEGIN")
        common.require_built(con, cfg["db"])
        updated = common.meta(con, "updated")
        stale = bool(common.index_stale(cfg, con))
        expected = dict(con.execute("SELECT code, pages FROM docs ORDER BY code"))
        for code, count in expected.items():
            if not count:
                documents.add(code)
                reasons["no_pages"] += 1
                if details:
                    details_out.append(dict(code=code, page=None, reasons=["no_pages"]))
        for code, number, text, sha, score, flags in con.execute(
            "SELECT code, page, text, sha, ocr_score, flags FROM pages ORDER BY code, page"
        ):
            rows[code] += 1
            tags = _reasons(text, score, flags)
            if not tags:
                continue
            reasons.update(tags)
            # Structure flags alone call for sampling, not an OCR failure.
            group = "sample" if set(tags) <= {"complex_table", "formula"} else "review"
            totals[group] += 1
            documents.add(code)
            if details:
                details_out.append(dict(code=code, page=number, sha=sha, reasons=tags, group=group))
        if any(rows[code] != count for code, count in expected.items()) or rows.keys() - expected.keys():
            raise SystemExit("Page counts disagree. Run assistant-x check --deep before OCR review.")
    result = dict(
        updated=updated,
        stale=stale,
        pending=bool(common.next_db(cfg["index_dir"])),
        documents=len(expected),
        pages=sum(rows.values()),
        affected_documents=len(documents),
        without_pages=reasons["no_pages"],
        review_pages=totals["review"],
        sample_pages=totals["sample"],
        reasons=dict(reasons),
        short_below_chars=common.QUALITY["empty_chars"],
        score_below=common.QUALITY["ocr_note"],
    )
    if details:
        result["items"] = details_out
    return result
