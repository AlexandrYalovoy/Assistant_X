# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recover page locations from table boundaries and drawing registers, never missing cell values."""

from itertools import takewhile
import re

from assistant_x.search.project_lookup import _support, _words

TABLE_WORD = re.compile(r"\b(?:tables?|\u0442\u0430\u0431\u043b\u0438\u0446\w*)\b", re.I)
ROW = re.compile(r"^\s*\|\s*(\d{1,5})\s*\|([^|]{1,200})\|")
CAPTION = re.compile(r"^\W*(?:table|\u0442\u0430\u0431\u043b\u0438\u0446\u0430)\s+\d+(?:\.\d+)*\b", re.I)
CAPACITY = re.compile(r"\b(?:for|\u043d\u0430)\s+(\d{1,3})\s+(wells?|\u0441\u043a\u0432\u0430\u0436\u0438\u043d\w*)\b", re.I)
CONNECT = re.compile(
    r"\b(?:wiring|\u043f\u0440\u043e\u0432\u043e\u0434\u043e\u043a|\u0441\u043e\u0435\u0434\u0438\u043d\u0435\u043d\u0438\w*)\b",
    re.I,
)
SIGNALS = re.compile(r"\b(?:signals?|\u0441\u0438\u0433\u043d\u0430\u043b\w*)\b", re.I)
SHEET_ID = re.compile(r"-(?:[A-Za-z\u0410-\u042f\u0430-\u044f]{2,5})(\d{1,3})-\s*(\d{1,4})(?![\w.-])")
TAG_END = re.compile(r"\d+$")


def _rows(text):
    return [(int(m[1]), line.count("|"), m[2]) for line in text.splitlines() if (m := ROW.match(line))]


def continued(pages, terms):
    """Require a numbered run, matching widths, a specific heading and two different requested labels."""
    matches = []
    for p, first in pages.items():
        if p + 1 not in pages:
            continue
        block = first[-4000:]
        captions = [line for line in block.splitlines() if CAPTION.match(line)]
        if not captions:
            continue
        title = captions[-1]
        score = len(_support(terms - _words("table \u0442\u0430\u0431\u043b\u0438\u0446\u0430"), title))
        if score < 2:
            continue
        left = _rows(block.rsplit(title, 1)[1])
        second = pages[p + 1]
        right = _rows(second)
        if len(left) < 2 or len(right) < 2 or any(CAPTION.match(line) for line in second.split("|", 1)[0].splitlines()):
            continue
        end, width, _ = left[-1]
        if width < 4 or [r[:2] for r in left[-2:] + right[:2]] != [(i, width) for i in range(end - 1, end + 3)]:
            continue
        labels = terms - _words(title)
        seen = set()
        matched_rows = set()
        for row, cols, name in _rows("\n".join(takewhile(lambda line: not CAPTION.match(line), second.splitlines()))):
            if cols != width:
                break
            if support := _support(labels, name):
                seen.update(support)
                matched_rows.add(row)
        if len(seen) >= 2 and len(matched_rows) >= 2:
            matches.append((score, p + 1, p))
    matches.sort(reverse=True)
    if matches and (len(matches) == 1 or matches[0][0] > matches[1][0]):
        return matches[0][1:]
    return ()


def capacity(text):
    return {(n, unit[:4].casefold()) for n, unit in CAPACITY.findall(text)}


def matches_unit(query, text, tags):
    prefix, n = next(iter(tags))
    block = re.compile(rf"(?<![\w-]){re.escape(prefix)}-{n}(?![\w-])", re.I)
    return any(
        capacity(text[m.end() : m.end() + 80].split("<br>")[0].split("\n")[0]) == capacity(query)
        for m in block.finditer(text)
    )


def register_lead(query, pages, terms, part, section, tags):
    """Use a unique register row and its printed drawing identifier when the wiring layer is absent."""
    if len(tags) < 2 or not CONNECT.search(query):
        return None
    lines = {}
    for p in range(1, 4):
        for number, _, title in _rows(pages.get(p, "")):
            score = {w for w in _support(terms, title) if w.isalpha() and len(w) >= 4}
            subject = re.split(r"\b(?:diagram|schem\w*|\u0441\u0445\u0435\u043c\w*)\b", title, maxsplit=1, flags=re.I)
            if len(subject) == 2 and _support(terms, subject[0]) and len(score) >= 3 and CONNECT.search(title):
                lines.setdefault(number, []).append(title)
    if len(lines) != 1:
        return None
    number, titles = next(iter(lines.items()))
    if len(titles) != 1:
        return None
    found = []
    for p, text in pages.items():
        if not CONNECT.search(text):
            continue
        ids = {(int(m[1]), int(m[2])) for m in SHEET_ID.finditer(text) if text[: m.start()].casefold().endswith(section)}
        if ids == {(int(part), number)} and len(_support(terms, text)) >= 4:
            found.append(p)
    return found[0] if len(found) == 1 else None


def signal_candidate(query, tags, found, text, terms):
    """A single absent member of a repeated family needs a separate, explicit image check."""
    if len(tags) < 2 or len(tags - found) != 1 or not SIGNALS.search(query):
        return False
    families = {TAG_END.sub("", v) for v in tags}
    if len(families) != 1 or text.count("|") < 8:
        return False
    family = families.pop()
    group = {v for v in found if TAG_END.sub("", v) == family}
    return len(group) >= 3 and len({w for w in _support(terms, text) if w.isalpha() and len(w) >= 4}) >= 3
