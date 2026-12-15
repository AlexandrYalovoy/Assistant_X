# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Verify short sources inside the original filtered lexical results."""

import re

from assistant_x.core import common
from assistant_x.search import datasheet_pages

REVISION = re.compile(r"\brev[. \t-]*(\d{1,5})\b", re.I)
PAIR = re.compile(r"\bDN\s*(\d{1,4})\s+PN\s*(\d{1,4}(?:[.,]\d+)?)\b", re.I)
BREAK = re.compile(r"<br\s*/?>", re.I)


def _titles(lib, word_ids):
    ids = list(word_ids[:200])
    return lib.con.execute(
        "SELECT DISTINCT d.code,d.title FROM chunks c JOIN docs d ON c.code=d.code "
        f"WHERE c.id IN ({','.join('?' for _ in ids)}) AND c.kind='text' AND d.title IS NOT NULL",
        ids,
    )


def _pages(lib, code):
    pages = dict(lib.con.execute("SELECT page,substr(text,1,12001) FROM pages WHERE code=? ORDER BY page LIMIT 13", (code,)))
    if len(pages) > 12 or any(not text or len(text) > 12000 for text in pages.values()):
        return {}
    return pages


def _select(lib, rows, code, pages, cue):
    ids = datasheet_pages.page_ids(lib, rows, code, pages)
    return (cue, ids) if ids else (None, [])


def _terms(text):
    return {w for w in common.tokens(text, drop_stop=True) if w.isalpha() and len(w) >= 3}


def _positions(lines, words, wanted, *, must_reach_end=False):
    """Stop at the first new block. A merged position cell must still be a consecutive run."""
    numbers = []
    found = set()
    for line in lines:
        if not line.strip() or re.fullmatch(r"[|: \t-]+", line):
            continue
        cells = line.strip().replace("_", "").split("|")
        if len(cells) < 5 or cells[0] or cells[-1] or not cells[1].strip():
            if must_reach_end:
                return [], set()
            break
        ids = [v.strip() for v in BREAK.split(cells[1]) if v.strip()]
        if not ids or any(not re.fullmatch(r"\d{1,4}", v) for v in ids):
            return [], set()
        numbers.extend(int(v) for v in ids)
        for part in BREAK.split(cells[2]):
            for m in PAIR.finditer(part):
                pair = m.groups()
                names = _terms(part[: m.start()])
                if pair in wanted and any(w[:5] == n[:5] for w in words for n in names if len(n) >= 4):
                    found.add(pair)
    return numbers, found


def schedule(lib, query, rows, word_ids):
    """A revision, named section, requested items and consecutive positions outrank a generic catalog."""
    wanted = set(PAIR.findall(query))
    revision = REVISION.findall(query)
    if not word_ids or len(wanted) < 2 or len(revision) != 1 or len(re.findall(r"\bDN\s*\d+", query, re.I)) != len(wanted):
        return None, []
    words = _terms(query)
    identifiers = set(common.exact_tokens(" ".join(w for w in query.split() if w.isupper() and w.isalpha() and len(w) >= 3)))
    candidates = [
        (c, t)
        for c, t in _titles(lib, word_ids)
        if REVISION.findall(t) == revision and len(words & _terms(t)) >= 4 and identifiers.issubset(common.exact_tokens(t))
    ]
    if len(candidates) != 1:
        return None, []
    code, title = candidates[0]
    pages = _pages(lib, code)
    sections = []
    for p, text in pages.items():
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if not line.startswith("||"):
                continue
            heading = _terms(BREAK.split(line.replace("_", " "))[0])
            if len(heading) >= 4 and heading <= words:
                sections.append((p, lines[i + 1 :], heading))
    if len(sections) != 1:
        return None, []
    p, block, heading = sections[0]
    other = pages.get(p + 1)
    if not other:
        return None, []
    items = words - heading - _terms(title)
    first, a = _positions(block, items, wanted, must_reach_end=True)
    second, b = _positions(other.splitlines(), items, wanted)
    positions = first + second
    if not first or not second or not a or not b or a & b or a | b != wanted:
        return None, []
    if positions != list(range(1, len(positions) + 1)):
        return None, []
    return _select(lib, rows, code, (p, p + 1), "schedule_continuation")
