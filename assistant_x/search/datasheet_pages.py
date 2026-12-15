# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Find a short equipment sheet and its table within an already filtered search."""

import re

from assistant_x.core import common
from assistant_x.search import publication

MAX_PAGES = 12
DASH = re.compile(r"(?<=[^\W\d_])[ \t]*[-\u2010-\u2014\u2212][ \t]*(?=\d)")
TAG = re.compile(r"[^\W\d_]{2,}-\d+(?:[.-]\d+)*")
WORD = re.compile(r"\b[^\W\d_]{4,}\b")
MID_PHRASE = re.compile(r"(?<=\w)[ \t]+([^\W\d_]{4,})\b")


def _tags(text):
    return {w for w in common.exact_tokens(DASH.sub("-", text)) if TAG.fullmatch(w)}


def site_terms(query):
    """Capitalized words within a phrase can qualify the site of an equipment record."""
    return set(common.tokens(" ".join(w for w in MID_PHRASE.findall(query) if w.istitle())))


def _identity(query, rows, words):
    """Require one eligible source, independently supported by the opening text and the title."""
    tags = _tags(query)
    years = set(publication.YEAR.findall(query))
    if len(tags) + len(years) != 1:
        return None
    names = set(common.exact_tokens(" ".join(w for w in WORD.findall(query) if w.isupper())))
    sites = site_terms(query)
    if tags and not sites or years and not names:
        return None
    found = set()
    for row in rows.values():
        if row.get("doc_type") != "datasheet" or row.get("kind") != "text" or row.get("page") not in (1, 2):
            continue
        title, text = row.get("title") or "", row.get("text") or ""
        if tags:
            if not tags <= _tags(title.replace("/", " ")) or not tags <= _tags(text):
                continue
            if len(words.intersection(common.tokens(title))) < 2 or not sites.issubset(common.tokens(text)):
                continue
            marker = next(iter(tags))
        else:
            if str(row.get("year")) not in years or row["page"] != 1 or set(publication.YEAR.findall(text)) != years:
                continue
            matched = names.intersection(common.exact_tokens(title))
            if len(matched) != 1 or len(words.intersection(common.tokens(title))) < 4:
                continue
            marker = next(iter(matched))
            if marker not in common.exact_tokens(text):
                continue
        found.add((row["code"], row["page"], title, marker))
    return next(iter(found)) if len(found) == 1 else None


def select(lib, query, rows):
    """Keep both pages only if a unique table repeats the marker and adds at least three requested terms."""
    if not DASH.search(query) and not publication.YEAR.search(query):
        return None, []
    words = {w for w in common.tokens(query, drop_stop=True) if len(w) >= 3 and w.isalpha() and w not in common.STOP}
    identity = _identity(query, rows, words)
    if not identity:
        return None, []
    code, cover, title, marker = identity
    pages = dict(
        lib.con.execute(
            "SELECT page,substr(text,1,12000) FROM pages WHERE code=? ORDER BY page LIMIT ?", (code, MAX_PAGES + 1)
        )
    )
    if len(pages) > MAX_PAGES or not pages.get(cover):
        return None, []
    if marker not in common.exact_tokens(DASH.sub("-", pages[cover])):
        return None, []
    if years := set(publication.YEAR.findall(query)):
        if set(publication.YEAR.findall(pages[cover])) != years:
            return None, []
    wanted = words.difference(common.tokens(title), common.tokens(pages[cover]))
    tables = []
    for page, text in pages.items():
        if page <= cover or not text or marker not in common.exact_tokens(DASH.sub("-", text)):
            continue
        if sum(line.lstrip().startswith("|") and line.count("|") >= 3 for line in text.splitlines()) < 3:
            continue
        if len(wanted.intersection(common.tokens(text))) >= 3:
            tables.append(page)
    if len(tables) != 1:
        return None, []
    ids = page_ids(lib, rows, code, (tables[0], cover))
    return ("datasheet_table", ids) if ids else (None, [])


def page_ids(lib, rows, code, pages):
    ids = []
    for page in pages:
        # Reuse a reviewed fragment so that the second reading and its warnings remain visible.
        hits = [i for i, r in rows.items() if r["code"] == code and r.get("page") == page and r.get("kind") == "text"]
        if hits:
            ids.append(max(hits, key=lambda i: bool(rows[i].get("ocr_review"))))
        else:
            ids.append(
                lib.con.execute(
                    "SELECT min(id) FROM chunks WHERE code=? AND page=? AND kind='text'", (code, page)
                ).fetchone()[0]
            )
    return ids if all(ids) else []
