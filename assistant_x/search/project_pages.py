# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Pair identity and measurements within the already filtered OCR candidates."""

import re

from assistant_x.core import common, lang
from assistant_x.search import datasheet_pages
from assistant_x.search.retrieval import QUOTED_RX

SERIAL = re.compile(rf"\b(?:{lang.alt('serial_words')})\s*[#\u2116:]?\s*(\d{{1,18}})(?!\w|[./-]\w)", re.I)
POSITION = re.compile(rf"\b(?:{lang.alt('position_words')})\s*[#\u2116:]?\s*(\d+(?:\.\d+)*)(?!\w|[./-]\w)", re.I)
DIMENSION = re.compile(
    rf"(?<![\d.,])(\d{{1,5}}(?:[.,]\d{{1,4}})?)\s*(?:{lang.alt('dimension_signs', escape=True)})"
    r"\s*(\d{1,5}(?:[.,]\d{1,4})?)(?!\d|[.,]\d)",
    re.I,
)


def dimensions(text):
    return {(a.replace(",", "."), b.replace(",", ".")) for a, b in DIMENSION.findall(text)}


def _schedule(pages, sizes):
    found = {}
    for page, (cid, text) in pages.items():
        rows = [s for s in text.splitlines() if s.lstrip().startswith("|") and s.count("|") >= 3]
        if matches := dimensions("\n".join(rows)) & sizes:
            found[page] = cid, matches
    # Retain even a repeated size on another sheet. The reader still has to verify the units and totals.
    if 1 <= len(found) <= 2 and set().union(*(m for _, m in found.values())) == sizes:
        return "schedule_sizes", [found[p][0] for p in sorted(found)]
    return None, []


def _passport(pages, serials, words, *, require_cover=False):
    identity, tables = [], {}
    for page, (cid, text) in pages.items():
        labels = set(SERIAL.findall(text))
        if labels and labels != serials:
            return None, []
        if labels and (page == 1 or not require_cover) and len(words.intersection(common.tokens(text))) >= 2:
            identity.append((page, cid))
        lines = [s for s in text.splitlines() if s.lstrip().startswith("|") and s.count("|") >= 3]
        if len(lines) >= 3:
            score = len(words.intersection(common.tokens("\n".join(lines))))
            if score >= 3:
                tables[cid] = score
    best = max(tables.values(), default=0)
    leaders = [cid for cid, score in tables.items() if score == best]
    if len(leaders) != 1 or not identity:
        return None, []
    # Prefer the identification sheet nearest the table, with the table itself first.
    table = leaders[0]
    number = next(p for p, (cid, _) in pages.items() if cid == table)
    source = min(identity, key=lambda item: (abs(item[0] - number), item[0]))[1]
    return "serial_table", list(dict.fromkeys([table, source]))


def select(lib, query, rows):
    """Do not widen scope or infer a match from a bare number, common table word or partial tag."""
    serials = set(SERIAL.findall(query))
    sizes = dimensions(query)
    if len(serials) > 1 or not serials and len(sizes) < 2:
        return None, []
    tags = {
        w for w in common.exact_tokens(query) if "-" in w and any(c.isalpha() for c in w) and any(c.isdigit() for c in w)
    }
    if not serials and not any(w.count("-") >= 2 for w in tags):
        return None, []
    words = {w for w in common.tokens(query, drop_stop=True) if len(w) >= 3 and w.isalpha() and w not in common.STOP}
    sites = datasheet_pages.site_terms(query)
    if not tags and (not sites or len(next(iter(serials))) < 5):
        return None, []
    positions = set(POSITION.findall(query))
    names = [common.exact_tokens(match[1]) for match in QUOTED_RX.finditer(query)]
    candidates = {}
    for cid, row in rows.items():
        if row.get("kind") != "text" or not row.get("page"):
            continue
        title = row["title"] or ""
        tokens = common.exact_tokens(title)
        if not tags.issubset(tokens) or not positions.issubset(POSITION.findall(title)):
            continue
        if any(" " + " ".join(name) + " " not in " " + " ".join(tokens) + " " for name in names):
            continue
        if serials:
            labeled = set(SERIAL.findall(title))
            if (tags or labeled) and labeled != serials:
                continue
            if not tags:
                # A bare serial in a title needs corroboration on the original identification page.
                terms = set(common.tokens(title))
                if not serials.issubset(tokens) or not sites <= terms or len(words & terms) < 4:
                    continue
        page = row["page"]
        hits = candidates.setdefault(row["code"], {})
        if row.get("ocr_review"):
            hits.setdefault(page, cid)
    if len(candidates) != 1:
        return None, []
    ((code, hits),) = candidates.items()
    if not hits or len(hits) > 12:
        return None, []
    pages = {p: (cid, (lib.page_text(code, p) or "")[:12000]) for p, cid in hits.items()}
    if serials:
        return _passport(pages, serials, words, require_cover=not tags)
    return _schedule(pages, sizes)
