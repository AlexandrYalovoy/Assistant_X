# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Find distinctive row keys within one filtered source. A match never certifies OCR values."""

import re

from assistant_x.search.project_lookup import _support, _words
from assistant_x.search.sheet_evidence import captions as caption_numbers
from assistant_x.search.source_identity import QUOTED

SERIAL = re.compile(r"(?<![\w./-])\d{2,5}-\d{2,5}-\d{2,5}(?![\w/-]|\.\d)")
LEVEL = re.compile(r"(?<![\w.-])([A-Z])(\d)(?![\w-]|\.\d)")
INTRO = re.compile(r"(?im)^[#* \t]*(?:introduction|\u0432\u0432\u0435\u0434\u0435\u043d\u0438\u0435)[* \t]*$")
SIZE = re.compile(r"(?<![\w./-])([A-Z\u0410-\u042f\u04010-9]{3,10})[ \t]+(\d{1,4}/\d{1,4})(?![\w/-]|\.\d)")
MANUAL = re.compile(r"(?<!\w)([A-Z\u0410-\u042f\u0401]{3,10})\.(\d{2,6}/\d{1,4}-\d{1,4}/\d{1,4})(?![\w./-])")
TYPE = re.compile(r"\b(?:type|\u0442\u0438\u043f[\u0430\u0443\u0435]?)\s+(\d{1,3})(?![\w/-]|\.\d)", re.I)
DIMENSION = re.compile(r"(?<![\w./-])\d{3,5}(?![\w/-]|[.,]\d)")
VARIANT = re.compile(r"\b[IVX]{1,5}\b")
GUIDE = re.compile(r"\b(?:manual|\u0440\u0443\u043a\u043e\u0432\u043e\u0434\u0441\u0442\u0432\w*)\b", re.I)
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


PASSPORT = re.compile(r"\b(?:\u043f\u0430\u0441\u043f\u043e\u0440\u0442\w*|passport)\b", re.I)
PRODUCT = re.compile(r"(?<![\w-])[A-Z\u0410-\u042f\u0401]{2,6}\d{3,6}(?![\w-])")
ROW_TAG = re.compile(r"(?<![\w-])([A-Z\u0410-\u042f]{2,6})(\d{2,5})(?![\w-])")


def titled_table(lib, ids, filters, query):
    """Only one eligible volume may contain this caption and match the requested title or passport."""
    names = QUOTED.findall(query)
    products = set(PRODUCT.findall(query))
    if len(names) == 1 and len(_words(names[0])) >= 4 and not any(c.isdigit() for c in names[0]):
        words = _words(names[0])
    elif not names and PASSPORT.search(query) and len(products) == 1:
        words = set()
    else:
        return None
    clause, args = lib._filter_sql(**filters)
    rows = lib.con.execute(
        f"""SELECT DISTINCT d.code,d.title FROM chunks c JOIN docs d ON c.code=d.code
        WHERE c.id IN ({",".join("?" * len(ids))}) AND d.pages BETWEEN 7 AND 320 {clause}""",
        [*ids, *args],
    )
    candidates = []
    for code, title in rows:
        if not title:
            continue
        if words:
            if not words <= _words(title):
                continue
        elif not PASSPORT.search(title) or not products <= set(PRODUCT.findall(title)):
            continue
        candidates.append(code)
    return candidates if len(candidates) <= 4 else []


def caption_hit(lib, query, volumes, ref):
    # Multiple parts of one manual may share a catalog title. Resolve only a unique caption.
    if len({c[:7] for c in volumes}) > 1:
        return None, []
    located = []
    for volume in volumes:
        for number, body in lib.con.execute("SELECT page,substr(text,1,16000) FROM pages WHERE code=?", [volume]):
            if body and body.count("|") >= 6 and ref in caption_numbers(body):
                located.append((volume, number, body))
    if len(located) != 1:
        return None, []
    code, number, body = located[0]
    title, year = lib.con.execute("SELECT title,year FROM docs WHERE code=?", [code]).fetchone()
    years = set(YEAR.findall(query))
    if years - {str(year), *YEAR.findall(title), *YEAR.findall(body)}:
        return None, []
    terms = _words(query)
    hits = _support(terms - _support(terms, title) - years, body)
    if len(hits) < 4 or sum(t.isalpha() for t in hits) < 3:
        return None, []
    hit = lib.con.execute("SELECT min(id) FROM chunks WHERE code=? AND page=? AND kind='text'", [code, number]).fetchone()
    return ("table_sheet", [hit[0]]) if hit and hit[0] is not None else (None, [])


def row_tag_lead(query, text):
    """An O in place of zero may locate a second row only beside an exact sibling."""
    tags = set(ROW_TAG.findall(query))
    if len(tags) != 2 or len({prefix for prefix, _ in tags}) != 1:
        return False
    rows = {line.split("|")[1].strip() for line in text.splitlines() if line.startswith("|") and line.count("|") >= 5}
    wanted = {name + number for name, number in tags}
    missing = wanted - rows
    if len(missing) != 1:
        return False
    key = missing.pop()
    return any(key[:i] + letter + key[i + 1 :] in rows for i, c in enumerate(key) if c == "0" for letter in ("O", "\u041e"))


def _request(query, named, refs, catalog):
    if len(refs) > 1:
        return None
    if named:
        serials = set(SERIAL.findall(query))
        if refs and 2 <= len(serials) <= 6:
            return "serial", serials
        levels = set(LEVEL.findall(query))
        if not refs and len(levels) == 2 and len({prefix for prefix, _ in levels}) == 1:
            return "levels", levels
        return None
    names = QUOTED.findall(query)
    if catalog and not refs and len(names) == 1 and len(names[0]) >= 5:
        sizes = set(DIMENSION.findall(query)) - set(YEAR.findall(query))
        types = TYPE.findall(query)
        if len(types) == 1 and 2 <= len(sizes) <= 5 and YEAR.search(query):
            return "dimensions", (types[0], sizes)
    if len(refs) != 1:
        return None
    sizes = SIZE.findall(query)
    manuals = MANUAL.findall(query)
    if len(sizes) == 1:
        family, size = sizes[0]
        if not any(c.isalpha() for c in family):
            return None
        if len(manuals) == 1 and manuals[0][0] == family and not names:
            return "manual", (family, size, manuals[0][1])
        if not manuals and len(names) == 2 and len(_words(names[0])) >= 3 and len(names[1]) >= 4:
            return "inherited", (family, size, names[1])
    variants = set(VARIANT.findall(query))
    if not sizes and not manuals and len(names) == 1 and len(_words(names[0])) >= 3 and 2 <= len(variants) <= 5:
        return "variants", variants
    return None


def _source(lib, ids, filters, named, query, mode, keys):
    clause, args = lib._filter_sql(**filters)
    rows = lib.con.execute(
        f"""SELECT DISTINCT d.code,d.title,d.year FROM chunks c JOIN docs d ON c.code=d.code
        WHERE c.id IN ({",".join("?" * len(ids))}) AND d.pages BETWEEN 7 AND 320 {clause}""",
        [*ids, *args],
    )
    names = QUOTED.findall(query)
    years = set(YEAR.findall(query))
    terms = _words(query)
    candidates = []
    for code, title, year in rows:
        title = title or ""
        if years - {str(year), *YEAR.findall(title)}:
            continue
        if named:
            if code != named[0]:
                continue
        elif mode == "manual":
            if keys[0] not in re.findall(r"\w+", title) or not GUIDE.search(title) or not GUIDE.search(query):
                continue
        elif names[0].casefold() not in title.casefold() or len(_support(terms, title)) < 4:
            continue
        if mode == "dimensions":
            # A maker and year may identify several catalogs. Require the product family as well.
            family = _support(terms, title) - _words(names[0]) - years
            if len({word for word in family if word.isalpha()}) < 3:
                continue
        candidates.append((code, title))
    if len(candidates) != 1:
        return None
    code, title = candidates[0]
    if mode == "manual":
        cover = re.sub(r"\s+", "", lib.page_text(code, 1) or "")
        if not re.search(r"(?<![A-Z\u0410-\u042f\u0401])" + re.escape(keys[0] + "." + keys[2]) + r"(?![\d/-])", cover):
            return None
    return code, terms - _support(terms, title) - years


def _variant_row(text, keys):
    # OCR may turn the first Roman column into a digit. Require the next column on the same row.
    for row in text.splitlines():
        if not row.startswith("|"):
            continue
        cells = [v.strip(" *") for v in row.strip("|").split("|")]
        if keys <= set(cells):
            return True
        if keys == {"I", "II"} and cells == ["1", "II"]:
            return True
    return False


def _match(text, mode, keys, refs, terms):
    if mode == "levels":
        labels = LEVEL.findall(text)
        if not keys <= set(labels):
            return False
        return (all(labels.count(key) >= 2 for key in keys) or INTRO.search(text)) and len(_support(terms, text)) >= 5
    if text.count("|") < 6:
        return False
    if mode == "dimensions":
        kind, sizes = keys
        if kind not in TYPE.findall(text[:200]) or not sizes <= set(DIMENSION.findall(text)):
            return False
        return len({w for w in _support(terms, text) if w.isalpha()}) >= 4
    if mode == "variants":
        return refs[0] in caption_numbers(text) and _variant_row(text, keys) and len(_support(terms, text)) >= 4
    captions = caption_numbers(text)
    if captions and refs[0] not in captions:
        return False
    rows = [line for line in text.splitlines() if line.startswith("|")]
    if mode == "serial":
        return keys <= set(SERIAL.findall("\n".join(rows))) and len({w for w in _support(terms, text) if w.isalpha()}) >= 3
    family, size, extra = keys
    if mode == "inherited":
        # A leading digit may resemble a letter in a scan. Keep the actual spelling for review.
        prefixes = [family]
        if family.startswith("7"):
            prefixes.append("\u0422" + family[1:])
    else:
        prefixes = [family]
    pattern = re.compile(
        r"(?<!\w)(?:" + "|".join(map(re.escape, prefixes)) + r")[ \t]*" + re.escape(size) + r"(?![\w/-]|\.\d)"
    )
    return (
        any(pattern.search(line) and (mode != "inherited" or extra.casefold() in line.casefold()) for line in rows)
        and len(_support(terms, text)) >= 2
    )


def locate(lib, query, ids, filters, named, refs, catalog):
    request = _request(query, named, refs, catalog)
    if not request:
        return None
    mode, keys = request
    source = _source(lib, ids, filters, named, query, mode, keys)
    if not source:
        return None
    code, terms = source
    hits = []
    intro = []
    for p, text in lib.con.execute("SELECT page,substr(text,1,16000) FROM pages WHERE code=?", [code]):
        if text and _match(text, mode, keys, refs, terms):
            (intro if mode == "levels" and INTRO.search(text) else hits).append(p)
    if len(hits) != 1:
        return None
    if len(intro) == 1:
        hits.extend(intro)
    chunks = dict(
        lib.con.execute(
            f"""SELECT page,min(id) FROM chunks WHERE code=? AND kind='text'
        AND page IN ({",".join("?" * len(hits))}) GROUP BY page""",
            [code, *hits],
        )
    )
    if len(chunks) == len(hits):
        return "row_key_lead", [chunks[p] for p in hits]
    return None
