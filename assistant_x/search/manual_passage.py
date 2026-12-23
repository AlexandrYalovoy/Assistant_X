# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prefer exact equipment references and qualified passages within filtered lexical hits."""

import re

from assistant_x.search.project_lookup import _support, _words

MANUAL = re.compile(
    r"\b(?:manual|passport|\u0440\u0443\u043a\u043e\u0432\u043e\u0434\u0441\u0442\u0432\w*|\u043f\u0430\u0441\u043f\u043e\u0440\u0442\w*)\b",
    re.I,
)
FAMILY = re.compile(r"(?<![\w-])([A-Z\u0410-\u042f]{2,8})[ \t]+(\d{1,6})(?![\w-]|[.,/]\d)")
MODEL = re.compile(r"(?<![\w-])[A-Z\u0410-\u042f]{2,8}\d{2,6}[ \t]+[A-Z\u0410-\u042f]{2,4}(?![\w-])")
LETTERS = re.compile(r"(?<![\w-])[A-Z\u0410-\u042f]{2,8}(?:-[A-Z\u0410-\u042f]{1,5}){2,4}(?![\w-])")
COMPOUND = re.compile(r"(?<![\w-])[A-Z\u0410-\u042f]{1,8}(?:-[A-Z\u0410-\u042f0-9]{1,10}){3,8}(?![\w-]|[./]\d)")
EDITION = re.compile(r"\b(?:revision|edition|\u0440\u0435\u0434\u0430\u043a\u0446\u0438\w*)\s*(\d+(?:\.\d+)*)\b", re.I)
TEMPERATURE = re.compile(r"\b(?:\u0442\u0435\u043c\u043f\u0435\u0440\u0430\u0442\u0443\u0440\w*|temperature\w*)\b", re.I)
DEGREE = re.compile(r"(?<![\w+\u2212.,-])([+\u2212-]?\d+(?:[.,]\d+)?)\s*\u00b0\s*([C\u0421F])\b", re.I)
LIMIT = re.compile(r"\b(?:\u043f\u0440\u0435\u0432\u044b\u0448\w*|exceed\w*)\b", re.I)
SECTION = re.compile(r"\b(?:\u0440\u0430\u0437\u0434\u0435\u043b\w*|section)\s+([A-Za-z]+(?: +[A-Za-z]+){2,5})\b", re.I)
# Only count translations in the body of the requested section, never in place of its heading.
CONCEPTS = (
    (r"\b\u043c\u0430\u0441\u0441\u043e\u0432\w*", r"\bmass\b"),
    (r"\b\u043e\u0431\u044a\u0435\u043c\u043d\w*", r"\bvolum\w*"),
    (r"\b\u043a\u043e\u043c\u043f\u0435\u043d\u0441\w*", r"\bcompens\w*"),
    (r"\b\u043f\u043b\u043e\u0442\u043d\u043e\u0441\u0442\w*", r"\bdensit\w*"),
    (r"\b\u0434\u0430\u0432\u043b\u0435\u043d\u0438\w*", r"\bpressure\b"),
)


def _model(query):
    families = set(FAMILY.findall(query))
    models = set(MODEL.findall(query))
    parts = set(COMPOUND.findall(query))
    letters = set(LETTERS.findall(query))
    if (
        letters
        and not (families or models or parts)
        and len(letters) == 1
        and (MANUAL.search(query) or re.search(r"\b\u0420\u042d\b", query))
    ):
        return "letters", letters.pop()
    if sum(map(bool, (families, models, parts, letters))) != 1:
        return None
    if 2 <= len(families) <= 10 and MANUAL.search(query):
        return "family", families
    if len(parts) == 1 and sum(c.isdigit() for c in next(iter(parts))) >= 3:
        return "part", parts.pop()
    if len(models) == 1 and MANUAL.search(query):
        return "model", models.pop()
    return None


def _matches(title, mode, key):
    if not MANUAL.search(title):
        return False
    if mode == "letters":
        return key in LETTERS.findall(title)
    if mode == "family":
        return key <= set(FAMILY.findall(title))
    if mode == "part":
        # A title may name a family, but the sheet must carry the full variant.
        return any(
            key.startswith(prefix + "-") or prefix == key
            for prefix in re.findall(r"(?<![\w-])[A-Z\u0410-\u042f]+(?:-[A-Z\u0410-\u042f0-9]+){2,}(?![\w-])", title)
        )
    return key in MODEL.findall(title)


def _qualification(query):
    if TEMPERATURE.search(query) and re.search(
        r"\b(?:\u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u0438\w*|exception\w*)\b", query, re.I
    ):
        return "limit", None
    if heading := SECTION.search(query):
        concepts = [en for ru, en in CONCEPTS if re.search(ru, query, re.I)]
        if len(concepts) >= 2:
            return "section", (heading[1].casefold(), concepts)
    return None


def _temperatures(text):
    return {
        (value.replace("\u2212", "-").replace(",", "."), unit.upper().replace("\u0421", "C"))
        for value, unit in DEGREE.findall(text)
    }


def _score(mode, key, text, terms, temperatures):
    if temperatures and not temperatures <= _temperatures(text):
        return 0
    if mode == "section":
        heading, concepts = key
        start = text[:240].casefold().find(heading)
        body = text[start + len(heading) :]
        return int(start >= 0 and all(re.search(p, body, re.I) for p in concepts))
    if mode == "limit":
        if len(DEGREE.findall(text)) < 2 or not LIMIT.search(text):
            return 0
    if mode == "part" and key not in COMPOUND.findall(text):
        return 0
    if mode == "letters" and key not in LETTERS.findall(text):
        return 0
    if mode == "model" and key not in MODEL.findall(text):
        return 0
    hits = _support(terms, text)
    threshold = {"limit": 5, "letters": 4, "part": 4, "model": 3, "family": 5}[mode]
    return len(hits) if sum(w.isalpha() for w in hits) >= threshold else 0


def find(lib, query, ids, filters, named):
    intent = _qualification(query) if named else _model(query)
    if not intent:
        return []
    mode, key = intent
    clause, args = lib._filter_sql(**filters)
    # Never search an unrestricted title index or resolve competing editions by rank.
    candidates = lib.con.execute(
        f"""SELECT c.id,c.code,c.page,d.title,d.year,d.pages FROM chunks c JOIN docs d ON d.code=c.code
        WHERE c.id IN ({",".join("?" * len(ids))}) AND c.kind='text' {clause}""",
        [*ids, *args],
    )
    titles = {}
    pages = {}
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", query))
    editions = EDITION.findall(query)
    eligible = {}
    for cid, code, page, title, year, count in candidates:
        if not page or not title or not 7 <= (count or 0) <= 320:
            continue
        if named and code != named[0]:
            continue
        if not named:
            if title not in eligible:
                eligible[title] = _matches(title, mode, key)
            if not eligible[title]:
                continue
        if years - {str(year), *re.findall(r"\b(?:19|20)\d{2}\b", title)} or (
            editions and editions != EDITION.findall(title)
        ):
            continue
        titles[code] = title
        pages[cid] = (code, page)
    if len(titles) != 1:
        return []
    code, title = titles.popitem()
    terms = _words(query)
    terms -= _support(terms, title)
    by_page = {}
    for cid in ids:
        if cid in pages:
            by_page.setdefault(pages[cid][1], cid)
    texts = lib.con.execute(
        f"SELECT page,substr(text,1,16000) FROM pages WHERE code=? AND page IN ({','.join('?' * len(by_page))})",
        [code, *by_page],
    )
    temperatures = _temperatures(query)
    scores = {p: _score(mode, key, t or "", terms, temperatures) for p, t in texts}
    best = max(scores.values(), default=0)
    winners = [by_page[p] for p, v in scores.items() if v == best]
    return winners if best and len(winners) == 1 else []
