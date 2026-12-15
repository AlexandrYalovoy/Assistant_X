# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Pair equipment family headers with a split row in a filtered manual."""

import re

from assistant_x.core import common
from assistant_x.search import datasheet_pages
from assistant_x.search.retrieval import QUOTED_RX

MODEL = re.compile(r"([^\W\d_]{2,})-(\d{1,5})")
MAX_PAGES = 40


def filtered_titles(lib, word_ids, kind):
    """A source can be below the fusion cutoff. Use only already filtered lexical hits."""
    ids = list(word_ids)[:200]
    return lib.con.execute(
        "SELECT DISTINCT d.code,d.title FROM chunks c JOIN docs d ON c.code=d.code "
        f"WHERE c.id IN ({','.join('?' for _ in ids)}) AND c.kind='text' AND d.doc_type=? LIMIT 201",
        [*ids, kind],
    )


def _manual(lib, query, word_ids, prefix, name):
    candidates = filtered_titles(lib, word_ids, "manual")
    terms = {w for w in common.tokens(query, drop_stop=True) if w.isalpha() and len(w) >= 3}
    required = {prefix, name}
    found = {}
    for code, title in candidates:
        if not required <= set(common.exact_tokens(title or "")):
            continue
        shared = terms.intersection(common.tokens(title))
        if len(shared) >= 4:
            found[code] = shared
    if not 1 <= len(found) <= 4:
        return None
    eligible = {}
    for code, shared in found.items():
        front = lib.con.execute("SELECT substr(text,1,1800) FROM pages WHERE code=? AND page=1", (code,)).fetchone()
        if (
            front
            and front[0]
            and required <= set(common.exact_tokens(front[0]))
            and shared.issubset(common.tokens(front[0]))
        ):
            eligible[code] = shared
    if len(eligible) != 1:
        return None
    code, shared = next(iter(eligible.items()))
    pages = dict(
        lib.con.execute(
            "SELECT page, substr(text,1,12001) FROM pages WHERE code=? ORDER BY page LIMIT ?",
            (code, MAX_PAGES + 1),
        )
    )
    if len(pages) > MAX_PAGES:
        return None
    return code, pages, terms.difference(shared)


def _cells(line):
    return [s.strip() for s in line[1:-1].split("|")] if line.startswith("|") and line.endswith("|") else []


def _keys(lines, width):
    keys = []
    for line in lines:
        cells = _cells(line)
        if cells and all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            if len(cells) != width:
                return []
            continue
        if not cells or not re.fullmatch(r"\d{1,5}", cells[0]):
            break
        if len(cells) != width or not any(cells[1:]):
            return []
        keys.append(cells[0])
    return keys


def _pair(pages, prefix, number, wanted):
    """Two tables must list exactly the same models in order, with the second crossing a page boundary."""
    headers = []
    for page, text in pages.items():
        if not text:
            continue
        if len(text) > 12000:
            return None
        lines = [s.strip() for s in text.splitlines() if s.strip()]
        for i, line in enumerate(lines):
            cells = _cells(line)
            if len(cells) < 3 or not re.fullmatch(r"[^\W\d_]{2,}\s*[-\u2010-\u2014\u2212]", cells[0]):
                continue
            if common.exact_tokens(cells[0][:-1]) == [prefix]:
                headers.append((page, lines, i, len(cells)))
                if len(headers) > 2:
                    return None
    if len(headers) != 2 or headers[0][0] != headers[1][0]:
        return None
    page, lines, start, width = headers[0]
    _, _, split, second_width = headers[1]
    if not pages.get(page + 1):
        return None
    for i in (start, split):
        if len(wanted.intersection(common.tokens(" ".join(lines[max(0, i - 2) : i + 1])))) < 2:
            return None
    reference = _keys(lines[start + 1 : split], width)
    head = _keys(lines[split + 1 :], second_width)
    tail = _keys([line.strip() for line in pages[page + 1].splitlines() if line.strip()], second_width)
    if (
        not head
        or number not in tail
        or reference != head + tail
        or len(reference) != len(set(reference))
        or len(reference) < 3
    ):
        return None
    return page, page + 1


def select(lib, query, rows, word_ids):
    if not word_ids or not datasheet_pages.DASH.search(query):
        return None, []
    names = QUOTED_RX.findall(query)
    tags = datasheet_pages._tags(query)
    if len(names) != 1 or not names[0].isalpha() or len(names[0]) < 4 or len(tags) != 1:
        return None, []
    model = MODEL.fullmatch(next(iter(tags)))
    if not model or re.findall(r"\d+", query) != [model[2]]:
        return None, []
    match = _manual(lib, query, word_ids, model[1], common.exact_tokens(names[0])[0])
    if not match:
        return None, []
    code, pages, wanted = match
    pair = _pair(pages, model[1], model[2], wanted)
    if not pair:
        return None, []
    ids = datasheet_pages.page_ids(lib, rows, code, pair)
    return ("model_continuation", ids) if ids else (None, [])
