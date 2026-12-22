# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recover a passage in one named volume from the existing, filtered word search."""

import re

from assistant_x.search.project_lookup import DATE, PART, _support, _words
from assistant_x.search.source_identity import QUOTED, swapped_name

MARKUP = re.compile(r"<!--.*?-->|</?[a-zA-Z][^<>]*>", re.S)
BOUND = re.compile(r"(?:[<>]=?|[\u2264\u2265])\s*[+\-\u2212]?\s*\d")


def _target(query, words, rows, named, lexical):
    if named:
        return named[0] if len(named) == 1 else None
    titles = {r["code"]: (r.get("title") or "")[:600] for r in rows.values()}
    quoted = [s.casefold() for s in QUOTED.findall(query) if len(s) >= 6]
    if len(quoted) > 1:
        return None
    if quoted:
        matches = {code for code, title in titles.items() if quoted[0] in title.casefold()}
        if not matches:
            matches = {code for code, title in titles.items() if swapped_name(query, title)}
            if len(matches) > 1:
                # A company may have a manual, a catalog and letters. Require a decisive independent title.
                hints = {w for w in words - _words(quoted[0]) if w.isalpha()}
                ranked = sorted((len(_support(hints, titles[k])), k) for k in matches)
                if ranked[-1][0] >= max(3, ranked[-2][0] + 2):
                    return ranked[-1][1]
        if len(matches) == 1:
            return matches.pop()
        if len(matches) > 1:
            return None
    lead = rows.get(lexical[0]) if lexical else None
    if not lead:
        return None
    code = lead["code"]
    support = _support(words, titles[code])
    if len(support) < 5 or sum(w.isalpha() for w in support) < 3:
        return None
    if any(len(_support(words, title)) >= len(support) for key, title in titles.items() if key != code):
        return None
    return code


def find(lib, query, rows, filters, named, lexical, *, stats=None):
    """Do not expand scope or scan a whole volume. Refuse competing editions and dates."""
    if not rows or not lexical or len(query) > 600 or PART.search(query) or DATE.search(query):
        return []
    words = _words(query)
    code = _target(query, words, rows, named, lexical)
    if not code:
        return []
    clause, args = lib._filter_sql(**filters)
    doc = lib.con.execute(
        f"SELECT d.title,d.year FROM docs d WHERE d.code=? AND d.pages>6 {clause}", [code, *args]
    ).fetchone()
    if not doc:
        return []
    title, year = doc
    title = title or ""
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", query))
    if years and not years <= {str(year), *re.findall(r"\b(?:19|20)\d{2}\b", title)}:
        return []
    topical = words - _support(words, title) - years
    if len(topical) < 3:
        return []
    # Keep word order for ties. Fetch the page texts together without refreshing the index per page.
    ids = lexical[:200]
    pages = dict(
        lib.con.execute(
            f"SELECT id,page FROM chunks WHERE code=? AND kind='text' AND id IN ({','.join('?' * len(ids))})",
            [code, *ids],
        )
    )
    candidates = {}
    for cid in ids:
        if page := pages.get(cid):
            candidates.setdefault(page, cid)
    if not candidates:
        return []

    def evaluate(group):
        marks = ",".join("?" * len(group))
        texts = lib.con.execute(
            f"SELECT page,substr(text,1,12000) FROM pages WHERE code=? AND page IN ({marks})", [code, *group]
        )
        for page, text in texts:
            scores[page] = len(_support(topical, text or ""))
            if BOUND.search(MARKUP.sub(" ", text or "")):
                bounds.add(page)

    scores, bounds = {}, set()
    sequence = list(candidates)
    evaluate(sequence[:16])
    best = max(scores.values(), default=0)
    if best < 3:
        return []
    # Only expand a strongly supported numeric example, never an ordinary topic match.
    if best >= 5 and len(sequence) > 16 and any(scores[p] == best for p in bounds):
        evaluate(sequence[16:48])
        best = max(scores.values())
    leaders = [p for p in candidates if scores.get(p) == best]
    limits = [p for p in leaders if p in bounds]
    if best >= 5 and 2 <= len(limits) <= 4:
        if stats is not None:
            stats["limit_pages"] = {"code": code, "pages": sorted(limits)}
        return [candidates[p] for p in sorted(limits)]
    return [candidates[leaders[0]]]
