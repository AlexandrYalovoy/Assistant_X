# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Find short project sources by their own headings and table rows before suggesting an image."""

import re

from assistant_x.core import common
from assistant_x.search import datasheet_pages, model_pages, project_pages, publication


def _has(words, phrase):
    return bool(phrase) and any(words[i : i + len(phrase)] == phrase for i in range(len(words) - len(phrase) + 1))


def _heading(text):
    line = text.lstrip().partition("\n")[0]
    return common.tokens(line, drop_stop=True) if line.startswith("# ") and len(line) < 160 else []


def _drawing(pages, title, terms, label):
    cover = _heading(pages.get(1, ""))
    if len(cover) < 4 or not _has(terms, cover) or not _has(common.tokens(title, drop_stop=True), cover):
        return []
    found = []
    for n, text in pages.items():
        head = _heading(text)
        if len(head) >= 3 and head != cover and _has(terms, head) and label in common.exact_tokens(text):
            found.append(n)
    return found if len(found) == 1 else []


def _schedule(pages, name, sizes):
    if not _has(common.exact_tokens(pages.get(1, "")[:1600]), name):
        return []
    matches = {}
    for n, text in pages.items():
        rows = [s for s in text.splitlines() if s.startswith("|") and s.count("|") >= 3]
        if len(rows) >= 3 and (keys := project_pages.dimensions("\n".join(rows)) & sizes):
            matches[n] = keys
    if not 1 <= len(matches) <= 2 or set().union(*matches.values()) != sizes:
        return []
    return sorted(matches)


def select(lib, query, rows, word_ids, names):
    if len(project_pages.QUOTED_RX.findall(query)) != len(names):
        return None, []
    if project_pages.SERIAL.search(query) or project_pages.POSITION.search(query) or publication.YEAR.search(query):
        return None, []
    if names:
        if len(names) != 1 or len(names[0]) < 3 or not (sizes := project_pages.dimensions(query)):
            return None, []
        name = names[0]
        if sum(any(c.isdigit() for c in w) and any(c.isalpha() for c in w) for w in name) < 2:
            return None, []
        kind = "project"
    else:
        labels = [s for s in re.findall(r"\b[^\W\d_]{3,10}\b", query) if s.isupper()]
        if len(labels) != 1 or any(s.isdigit() for s in query) or not (tokens := common.exact_tokens(labels[0])):
            return None, []
        kind = "drawing"
    terms = common.tokens(query, drop_stop=True)
    words = {w for w in terms if w.isalpha() and len(w) >= 3}
    if len(words) < (4 if names else 7):
        return None, []
    eligible = {}
    for code, title in model_pages.filtered_titles(lib, word_ids, kind):
        if not title or len(words.intersection(common.tokens(title))) < (4 if names else 6):
            continue
        if names and not _has(common.exact_tokens(title), name):
            continue
        eligible[code] = title
    if len(eligible) != 1:
        return None, []
    code, title = next(iter(eligible.items()))
    pages = dict(
        lib.con.execute("SELECT page, substr(text,1,12001) FROM pages WHERE code=? ORDER BY page LIMIT 13", (code,))
    )
    if not pages or len(pages) > 12 or any(not text or len(text) > 12000 for text in pages.values()):
        return None, []
    if names:
        selected = _schedule(pages, name, sizes)
    else:
        selected = _drawing(pages, title, terms, tokens[0])
    if not selected:
        return None, []
    ids = datasheet_pages.page_ids(lib, rows, code, selected)
    return (("schedule_sizes" if names else "drawing_heading"), ids) if ids else (None, [])
