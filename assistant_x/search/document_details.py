# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Bounded detail checks for a single source already admitted by the caller's filters."""

import re

from assistant_x.core import common, lang
from assistant_x.search import publication, source_sheets as sheets

SLIDES = re.compile(rf"\b(?:{lang.alt('presentation_words')})\b", re.I)
VARIANT = re.compile(r"[^\W\d_]{2,}-\d{1,6}/\d{1,5}-[^\W\d_]\d")
BRAND = re.compile(r"[^\W\d_]{1,12}-[^\W\d_]{3,16}")


def _best(pages, wanted, minimum):
    scores = sorted(((len(wanted & sheets._terms(body)), p) for p, body in pages.items()), reverse=True)
    if scores and scores[0][0] >= minimum and (len(scores) == 1 or scores[0][0] > scores[1][0]):
        return scores[0][1]
    return None


def _variants(lib, rows, titles, models):
    families = {v.split("-")[0] for v in models}
    matches = [code for code, title in titles if families <= set(common.EXACT_RX.findall(title.lower()))]
    if len(matches) != 1:
        return None, []
    code = matches[0]
    mapping = lang.table("model_digit_confusions")
    alternate = {v[:-1] + mapping.get(v[-1], v[-1]) for v in models}
    exact, possible = [], []
    for p, body in sheets._pages(lib, code).items():
        labels = {w for w in common.EXACT_RX.findall(body.lower()) if VARIANT.fullmatch(w) or w in alternate}
        if models <= labels:
            exact.append(p)
        elif alternate != models and alternate <= labels:
            possible.append(p)
    if len(exact or possible) != 1:
        return None, []
    return sheets._select(lib, rows, code, exact or possible, "model_rows" if exact else "model_rows_uncertain")


def _slides(lib, rows, ids, query, words):
    titles = {r["code"]: r["title"] for r in rows.values() if r.get("doc_type") == "presentation" and r.get("title")}
    matches = [(c, sheets._terms(t)) for c, t in titles.items() if len(words & sheets._terms(t)) >= 3]
    if len(matches) != 1:
        return None, []
    code, title = matches[0]
    wanted = words - title
    if len(wanted) < 3:
        return None, []
    # Only inspect lexical hits from this presentation, even if it has hundreds of slides.
    ids = list(ids[:200])
    pages = dict(
        lib.con.execute(
            f"""SELECT DISTINCT p.page,substr(p.text,1,12000) FROM pages p JOIN chunks c
                ON p.code=c.code AND p.page=c.page WHERE p.code=? AND c.kind='text'
                AND c.id IN ({",".join("?" for _ in ids)}) AND p.text IS NOT NULL ORDER BY p.page LIMIT 25""",
            [code, *ids],
        )
    )
    if len(pages) > 24:
        return None, []
    if len(words & title) < 4:
        cover = lib.con.execute("SELECT substr(text,1,3000) FROM pages WHERE code=? AND page=1", (code,)).fetchone()
        names = {w for w in common.EXACT_RX.findall(query) if w.istitle() and len(w) >= 5}
        front = (cover[0] or "") if cover else ""
        # A surname without the case ending can lose another suffix when stemmed in isolation.
        forms = sheets._terms(front) | set(common.EXACT_RX.findall(front.lower()))
        if not (sheets._terms(" ".join(names)) & wanted & forms):
            return None, []
    if p := _best(pages, wanted, 3):
        return sheets._select(lib, rows, code, [p], "slide_detail")
    return None, []


def _dated(lib, rows, words, names, year):
    sources = {}
    for row in rows.values():
        title = row.get("title") or ""
        if row.get("doc_type") != "datasheet" or not row.get("year"):
            continue
        shared = names.intersection(common.EXACT_RX.findall(title.lower()))
        if shared and len(words & sheets._terms(title)) >= 3:
            sources[row["code"]] = title, str(row["year"]), shared
    if len(sources) != 1:
        return None, []
    code, (title, found, shared) = next(iter(sources.items()))
    if found == year:
        return None, []
    pages = sheets._pages(lib, code)
    front = pages.get(1, "")
    if set(publication.YEAR.findall(front)) != {found} or not shared.intersection(common.EXACT_RX.findall(front.lower())):
        return None, []
    detail = _best(pages, words - sheets._terms(title), 3)
    if not detail or detail == 1 or not shared.intersection(common.EXACT_RX.findall(pages[detail].lower())):
        return None, []
    return sheets._select(lib, rows, code, [1, detail], "source_year_mismatch")


def select(lib, query, rows, ids):
    if not ids or sheets.REVISION.search(query) or sheets.DATE.search(query):
        return None, []
    raw = common.EXACT_RX.findall(query)
    models = {t.lower() for t in raw if VARIANT.fullmatch(t)}
    if len(models) >= 2:
        return _variants(lib, rows, sheets._titles(lib, ids), models)
    words = sheets._terms(query)
    years = publication.YEAR.findall(query)
    names = {w.lower() for w in raw if w.isalpha() and w.isupper() and len(w) >= 4}
    if years:
        if len(years) == 1 and names:
            return _dated(lib, rows, words, names, years[0])
        return None, []
    if SLIDES.search(query):
        return _slides(lib, rows, ids, query, words)
    brands = {t.lower() for t in raw if BRAND.fullmatch(t)}
    numbers = {t for t in raw if t.isdecimal() and len(t) >= 3}
    if len(brands) != 1 or len(numbers) != 1:
        return None, []
    matches = [(c, t) for c, t in sheets._titles(lib, ids) if brands <= set(common.EXACT_RX.findall(t.lower()))]
    if len(matches) != 1:
        return None, []
    code, title = matches[0]
    if len(words & sheets._terms(title)) < 3:
        return None, []
    pages = {p: s for p, s in sheets._pages(lib, code).items() if numbers <= set(common.EXACT_RX.findall(s))}
    if p := _best(pages, words - sheets._terms(title), 3):
        return sheets._select(lib, rows, code, [p], "product_row")
    return None, []
