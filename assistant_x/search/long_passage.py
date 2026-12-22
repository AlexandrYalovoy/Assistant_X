# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recover a passage in one named volume from the existing, filtered word search."""

import re

from assistant_x.search.project_lookup import DATE, PART, _support, _words
from assistant_x.search.source_identity import QUOTED, swapped_name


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


def find(lib, query, rows, filters, named, lexical):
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
    # Reuse the word search order, even for pages outside the small reranker pool.
    ids = lexical[:200]
    pages = dict(
        lib.con.execute(
            f"SELECT id,page FROM chunks WHERE code=? AND kind='text' AND id IN ({','.join('?' * len(ids))})",
            [code, *ids],
        )
    )
    seen = set()
    for cid in ids:
        page = pages.get(cid)
        if not page or page in seen:
            continue
        seen.add(page)
        text = (lib.page_text(code, page) or "")[:12000]
        if len(_support(topical, text)) >= 3:
            return [cid]
        if len(seen) >= 4:
            break
    return []
