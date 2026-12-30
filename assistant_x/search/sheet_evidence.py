# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recover page locations from table boundaries and drawing registers, never missing cell values."""

from itertools import takewhile
import re

from assistant_x.core import lang
from assistant_x.core.lang import homoglyphs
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
    broken = (
        len(tags) == 3
        and len(group) == 2
        and len(tags & found) == 2
        and re.search(rf"(?m)^\s*{re.escape(family)}[^\s\d]{{1,3}}[!?]\s*$", homoglyphs(text.casefold()))
    )
    return (len(group) >= 3 or bool(broken)) and len({w for w in _support(terms, text) if w.isalpha() and len(w) >= 4}) >= 3


ORDER = re.compile(r"\b(?:order(?:ing)?|\u0437\u0430\u043a\u0430\u0437\w*)\b", re.I)
ORDER_HEADING = re.compile(
    r"(?im)^[# *\t]*\d+\.?\s+(?:[^\n]{0,110}\b)(?:ordering|order|\u043e\u0444\u043e\u0440\u043c\u043b\u0435\u043d\u0438\w*\s+\u0437\u0430\u043a\u0430\u0437\w*)\b"
)
APPENDIX = re.compile(
    r"(?im)^[# *\t]*(?:appendix|annex|\u043f\u0440\u0438\u043b\u043e\u0436\u0435\u043d\u0438\u0435)\s+([A-Za-z\u0410-\u042f\u0430-\u044f])\b"
)
SHEET_CAPTION = re.compile(
    r"(?im)^[# *_\t]*(?:table|\u0442\u0430\u0431\u043b\u0438\u0446\u0430)[ \t]+([^\W\d_]?[.]?\d+(?:\.\d+)*)(?![^\W_]|\.\d)"
)
# Scans may place the caption after a copyright mark, an HTML underline or the last sentence of a column.
END_CAPTION = re.compile(
    r"(?im)(?:^|[.,][ \t]+)[#*_\t \u00a9]*(?:<u>)?(?:table|\u0442\u0430\u0431\u043b\u0438\u0446\u0430)[ \t]+(\d+(?:\.\d+)*)"
    r"(?=(?:</u>)?[*_ \t]*$|[ \t]+[-\u2013\u2014])"
)


def captions(text):
    return set(SHEET_CAPTION.findall(text)) | set(END_CAPTION.findall(text))


def contents_page(text):
    """Recognize an explicit contents/list heading, including OCR that lost dot leaders."""
    return bool(
        re.search(rf"(?im)^[# *_\t]*(?:{lang.alt('toc_words')})\s*$", text or "")
        or re.search(r"(?im)^[# *_\t]*tables\s*$", text or "")
    )


TYPE = re.compile(
    r"\b(?:guidelines|workbook|\u043c\u0435\u0442\u043e\u0434\u0438\u0447\u0435\u0441\u043a\w*\s+\u0443\u043a\u0430\u0437\u0430\u043d\u0438\w*)\b",
    re.I,
)
SPEC = re.compile(r"(?<![\w-])(?:\u0422\u0423|TU|SPEC)\s+\d+(?:\.\d+){2,4}(?:-\d+){2,5}-(?:19|20)\d{2}(?![\w-])", re.I)


def qualified_title(lib, ids, filters, query, quoted, catalog):
    """Constrain candidate titles before looking for a table, even if the sheet missed lexical recall."""
    specs = SPEC.findall(query)
    guide = len(quoted) == 1 and TYPE.search(query)
    if not guide and not (catalog.search(query) and len(specs) == 1):
        return None
    clause, args = lib._filter_sql(**filters)
    candidates = lib.con.execute(
        f"""SELECT DISTINCT d.code,d.title FROM chunks c JOIN docs d ON d.code=c.code
        WHERE c.id IN ({",".join("?" * len(ids))}) AND c.kind='text' {clause}""",
        [*ids, *args],
    )
    hits = []
    marker = re.compile(r"(?<!\w)[A-Z\u0410-\u042f][A-Za-z\u0410-\u042f\u0430-\u044f]{2,10}(?!\w)")
    acronyms = {w for w in marker.findall(query) if sum(c.isupper() for c in w) >= 2 and w != "SPEC"}
    terms = _words(query)
    for code, title in candidates:
        if not title or not acronyms <= set(marker.findall(title)):
            continue
        score = len(_support(terms, title))
        if guide:
            if (
                (target := TYPE.search(title))
                and guide[0][:4].casefold() == target[0][:4].casefold()
                and quoted[0].casefold() in title.casefold()
                and score >= 4
            ):
                hits.append((score, code, "table"))
        elif catalog.search(title):
            if acronyms and score >= 3:
                hits.append((score, code, "spec"))
    hits.sort(reverse=True)
    if len(hits) == 1 or (len(hits) > 1 and hits[0][2] == "spec" and hits[0][0] > hits[1][0]):
        return hits[0][1:]
    return None


def spec_table(query, text):
    specs = SPEC.findall(query)
    if len(specs) != 1 or specs[0].casefold() not in {x.casefold() for x in SPEC.findall(text)}:
        return False
    sizes = set(re.findall(r"(?<![\w.,-])(\d{2,5})\s*(?:mm|\u043c\u043c)\b", query, re.I))
    if len(sizes) != 1:
        return False
    size = sizes.pop()
    block = text.casefold().split(specs[0].casefold(), 1)[1]
    block = SPEC.split(block, 1)[0]
    return len(re.findall(rf"(?m)^\|\s*\|\s*{size}(?=\s|\||\()", block)) >= 2


def appendix_lead(pages, ref, terms):
    """Treat a digit that resembles an appendix letter only as a lead within that explicit appendix."""
    if not re.fullmatch(r"\u0431\.\d{1,3}", ref):
        return None
    near = "6" + ref[1:]
    hits = []
    for p, body in pages.items():
        if ref in SHEET_CAPTION.findall(body.casefold()):
            return None
        if near not in SHEET_CAPTION.findall(body.casefold()):
            continue
        previous = pages.get(p - 1, "")
        match = next(m for m in SHEET_CAPTION.finditer(body) if m[1] == near)
        prefix = (previous + "\n" + body[: match.start()]).casefold()
        heads = list(APPENDIX.finditer(prefix))
        before = "6." + str(int(ref[2:]) - 1)
        if heads and heads[-1][1] == "\u0431" and before in SHEET_CAPTION.findall(prefix[heads[-1].end() :]):
            digits = {w for w in terms if w.isdigit()}
            if body.count("|") >= 16 and len(_support(terms, body)) >= 4 and digits and digits <= _words(body):
                hits.append(p)
    return hits[0] if len(hits) == 1 else None


CABLE = re.compile(r"(?<![\w.-])\d{1,3}\.\d{1,3}[a-z\u0430-\u044f]\d{1,4}(?![\w-]|\.\w)", re.I)
SHORT = re.compile(r"(?<![\w-])([A-Z\u0410-\u042f]{2,5})(\d)(?![\w-])")
RANGE = re.compile(r"(?<![\d.])(\d{1,3}\.\d{1,2})\s*[-\u2013\u2014]\s*(\d{1,3}\.\d{1,2})(?!\w|\.\d)")
CODE = re.compile(r"(?<![\w-])[a-z]{2,5}-\d{1,4}(?![\w-])")


CABLE_HEADER = re.compile(r"\b(?:\u043a\u0430\u0431\u0435\u043b\w*|cable\w*)\b", re.I)
PLAIN_CABLE = re.compile(r"(?<![\w.-])(\d{1,3}[a-z\u0430-\u044f])(\d{1,4})(?![\w-]|\.\w)")
DASHED_UNIT = re.compile(r"(?<![\w-])[^\W\d_]{2,6}-\d(?![\w-]|\.\d)")


def circuits(query):
    """Keep dotted cable numbers intact. A bare single digit is not a terminal identifier."""
    folded = homoglyphs(query.casefold())
    cables = set(CABLE.findall(folded))
    plain = set(PLAIN_CABLE.findall(folded))
    if not plain and 2 <= len(cables) <= 6:
        return "cable", cables
    if not cables and not SHORT.search(query) and 2 <= len(plain) <= 6 and len({prefix for prefix, _ in plain}) == 1:
        return "cable_rows", {prefix + number for prefix, number in plain}
    short = {(homoglyphs(a.casefold()), b) for a, b in SHORT.findall(query)}
    if len(short) == 2 and len({a for a, _ in short}) == 1:
        return "terminal", short
    return None


def circuit_match(mode, keys, text, terms):
    body = homoglyphs(text.casefold())
    if mode == "cable_rows":
        labels = {line.split("|")[1].strip() for line in body.splitlines() if line.startswith("|") and line.count("|") >= 5}
        hits = _support(terms, text)
        return keys <= labels and (len(hits) >= 3 or (len(hits) >= 2 and CABLE_HEADER.search(text[:300])))
    if mode == "connection":
        return keys <= set(DASHED_UNIT.findall(body)) and len(_support(terms, text)) >= 5
    if mode == "cable":
        return text.count("|") >= 12 and keys <= set(CABLE.findall(body)) and len(_support(terms, text)) >= 4
    if mode == "terminal":
        short, auxiliary = keys
        if not auxiliary <= set(CODE.findall(body)) or len(_support(terms, text)) < 3:
            return False
        seen = {(homoglyphs(a.casefold()), b) for a, b in SHORT.findall(text)}
        return bool(short & seen) and all(
            (a, b) in seen or re.search(rf"(?<!\w){re.escape(a)}\s+\w{{2,6}}\s+{b}\b", body) for a, b in short
        )
    if mode == "positions":
        return text.count("|") >= 6 and keys in RANGE.findall(text) and len(_support(terms, text)) >= 6
    return False


LETTER_NUMBER = re.compile(r"(?:\u2116|\bno\.)\s*(\d{2,6})(?![\w/-])", re.I)


def short_source(lib, query, first, filters, named, names, refs):
    """Resolve a short source only when its leading lexical document agrees with independent identifiers."""
    if not first or (not named and not names) or len(refs) > 1 or (not named and not refs and len(names) != 2):
        return []
    clause, args = lib._filter_sql(**filters)
    # The leading lexical card may already have been dropped from the fused pool.
    doc = lib.con.execute(
        f"""SELECT d.title,d.code FROM docs d JOIN chunks c ON c.code=d.code
        WHERE c.id=? AND d.pages BETWEEN 1 AND 6 {clause}""",
        [first, *args],
    ).fetchone()
    if not doc or not doc[0] or (named and doc[1] != named[0]):
        return []
    title, code = doc
    if not all(n.casefold() in title.casefold() for n in names):
        return []
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", query))
    if not years <= set(re.findall(r"\b(?:19|20)\d{2}\b", title)):
        return []
    numbers = LETTER_NUMBER.findall(query)
    if numbers and numbers != LETTER_NUMBER.findall(title):
        return []
    words = _words(query)
    shared = _support(words, title)
    if not named and not ((len(names) == 2 and len(numbers) == 1) or (refs and years and len(shared) >= 5)):
        return []
    terms = words - shared
    matches = []
    for page, text in lib.con.execute("SELECT page,substr(text,1,16000) FROM pages WHERE code=?", [code]):
        if not text:
            continue
        if refs:
            if refs[0] not in SHEET_CAPTION.findall(text.casefold()):
                continue
            hits = _support(terms, text)
            if len(hits) < 4 or not any(any(c.isdigit() for c in s) and any(c.isalpha() for c in s) for s in hits):
                continue
        elif numbers:
            hits = _support(terms, text)
            if text.count("|") < 8 or len(hits) < 6 or not {s for s in terms if s.isdigit()} <= hits:
                continue
        elif not any(
            len({w for w in _support(terms, line) if w.isalpha()}) >= 6
            for line in text.splitlines()
            if 60 <= len(line) <= 1000
        ):
            continue
        matches.append(page)
    if len(matches) != 1:
        return []
    hit = lib.con.execute(
        "SELECT min(id) FROM chunks WHERE code=? AND page=? AND kind='text'", [code, matches[0]]
    ).fetchone()
    return [hit[0]] if hit and hit[0] else []
