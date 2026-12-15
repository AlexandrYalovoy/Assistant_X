# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Locate explicit source cues within the filtered OCR pool, using the primary page as well."""

import re

from assistant_x.core import common, lang
from assistant_x.search import bookmap, publication
from assistant_x.search.retrieval import QUOTED_RX

PAGE = re.compile(rf"\b(?:{lang.alt('page_words')})\s*(\d{{1,5}})\b", re.I)
ADJACENT = re.compile(rf"\b(?:{lang.alt('adjacent_words')})\b", re.I)
RATIO = re.compile(r"(?<![\w/])\d{1,4}/\d{1,4}(?![\w/])")
DN = re.compile(r"\bDN\s*(\d{1,4})\b", re.I)
PN = re.compile(r"\bPN\s*(\d+(?:[.,]\d+)?)(?![\w/]|[.,]\d)", re.I)


def titles(query):
    return [words for m in QUOTED_RX.finditer(query) if len(words := common.exact_tokens(m[1])) >= 2]


def narrow(query):
    """Supplement broad BM25 hits when terms from other documents drown out an explicit title or folio."""
    phrases = titles(query)
    if phrases:
        return 'exact:"' + " ".join(phrases[0]) + '"', QUOTED_RX.sub(" ", query)
    if page := PAGE.search(query):
        return f'stem:"{page[1]}"', query
    return None


def references(text, captions=False):
    for match in bookmap.REF_RX.finditer(text):
        if match.start() and text[match.start() - 1].isalnum():
            continue
        kind = bookmap.ref_kind(match["k"])
        if kind not in ("t", "r", "f"):
            continue
        if captions:
            before = text[max(0, match.start() - 40) : match.start()].rstrip(" \t*#|")
            if before and not before.endswith(("\n", "<br>", "<br/>")):
                continue
        yield kind, bookmap.norm(match[2])


def catalog_match(body, dn, pn):
    """A pressure heading and a matching size are leads to a table, never proof of a cell."""
    return (
        dn
        and pn
        and any(m[1].replace(",", ".") == pn[1].replace(",", ".") for m in PN.finditer(body))
        and re.search(rf"(?m)^[\s|*]*{dn[1]}(?:\s|\|)", body)
    )


def adjacent_pair(neighbors, explicit):
    pairs = {}
    for (code, number), (left, captions) in neighbors.items():
        right, other = neighbors.get((code, number + 1), (set(), set()))
        if not left - right or not right - left or len(left | right) < 4:
            continue
        if not explicit and (min(len(left), len(right)) < 4 or len(left & right) < 3):
            continue
        pairs[code, number] = (len(left | right), bool(captions or other), min(len(left), len(right)))
    if not pairs:
        return {}
    code, number = max(pairs, key=pairs.get)
    return {(code, number): "adjacent", (code, number + 1): "adjacent"}


def choose(query, pool):
    """Return at most two (code, page) hints. Rank ties in the original FTS order."""
    refs, quoted = set(references(query)), titles(query)
    page, adjacent = PAGE.search(query), ADJACENT.search(query)
    ratios = set(RATIO.findall(query))
    dn, pn = DN.search(query), PN.search(query)
    years = set(publication.YEAR.findall(query))
    exact = " " + " ".join(common.exact_tokens(query)) + " "
    if not (refs or quoted or page or adjacent or ratios or (dn and pn) or years):
        return {}
    formulas = {number for kind, number in refs if kind == "f"}
    words = {w for w in common.tokens(QUOTED_RX.sub(" ", query), drop_stop=True) if len(w) >= 3 and w.isalpha()}
    scores, neighbors = {}, {}
    for row, gpu in pool:
        key = row["code"], row["page"]
        source = row["text"] or ""
        body = source[:24000] + "\n" + gpu[:24000]
        if quoted:
            title = " " + " ".join(common.exact_tokens(row["title"] or "")) + " "
            if not any(" " + " ".join(t) + " " in title for t in quoted):
                continue
        dated_book = row["doc_type"] in publication.BOOKS and str(row["year"]) in years
        captions = set(references(body, captions=True)) if refs or adjacent else set()
        reason = None
        if refs & captions:
            reason = (4, "caption")
        elif any(f"({num})" in body for num in formulas):
            reason = (4, "equation")
        elif page and (str(row["label"]) == page[1] or re.search(rf"(?m)^[ \t]*{page[1]}[ \t]*\r?$", source)):
            reason = (3, "printed_page")
        elif catalog_match(body, dn, pn):
            reason = (3, "catalog_table")
        elif ratios and ratios.intersection(RATIO.findall(source)):
            designation = " ".join(common.exact_tokens(row["designation"] or ""))
            if designation and f" {designation} " in exact:
                reason = (2, "dimension_pair")
        elif quoted:
            reason = (1, "title")
        if not reason and not adjacent and not dated_book:
            continue
        matches = words.intersection(common.tokens(body))
        if adjacent or dated_book:
            neighbors[key] = matches, captions
        if reason and (reason[0] in (2, 4) or len(matches) >= 2):
            scores[key] = (reason[0], len(matches), reason[1])
    if not scores:
        return adjacent_pair(neighbors, adjacent)
    best = max(scores, key=scores.get)
    return {best: scores[best][-1]}
