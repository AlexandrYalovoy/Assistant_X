# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Locate short project attachments by printed identifiers before generic subject recommendations."""

import re
from decimal import ROUND_HALF_UP, Decimal

from assistant_x.core import common
from assistant_x.search.source_identity import asset_tags, near_asset

DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.((?:19|20)\d{2})\b")
PART = re.compile(
    r"\b(?:appendix|attachment|annex|\u043f\u0440\u0438\u043b(?:\.\s*|\u043e\u0436\u0435\u043d\u0438\w*))\s*(?:\u2116\s*)?(\d+)\b",
    re.I,
)
TAG = re.compile(r"(?<!\w)[^\W_]+(?:[-.][^\W_]+)+(?!\w)")
WORD = re.compile(r"[^\W_]+")
TABLE = re.compile(
    r"\b(?:pric\w*|cost\w*|\u0446\u0435\u043d\w*|\u0441\u0442\u043e\u0438\u043c\u043e\u0441\u0442\w*)\b", re.I
)
MAX_PARTS = 36
FLOW = re.compile(r"\b(\d{3,})\s*[m\u043c][3\u00b3]/([^\W\d_]+)\b", re.I)
COUNT = re.compile(r"\b(?:quantity|count|\u0441\u043a\u043e\u043b\u044c\u043a\u043e)\b", re.I)
KIT = re.compile(r"\|\s*(?:set|kit|\u043a-\u0442|\u0448\u0442\.?)\s*\|\s*\d+\s*\|", re.I)


def title_in_query(query, title):
    return len(_words(title)) >= 6 and _key(title) in _key(query)


def _dates(text):
    return {tuple(map(int, m)) for m in DATE.findall(text)}


def unconfirmed_attachment_dates(query, pages):
    """A parent's catalog date is not evidence of the issue date printed on an attachment."""
    asked = _dates(query)
    if not asked:
        return set()
    pending = {}
    for page in pages:
        code = page["code"]
        if len(code) > 7 and code[7] == "-":
            pending.setdefault(code, set()).update(asked & _dates(page.get("title") or ""))
    for page in pages:
        if pending.get(page["code"]):
            pending[page["code"]].difference_update(_dates(page.get("text") or ""))
    return {code for code, dates in pending.items() if dates}


def paired_tax_totals(query, text):
    """Require a cross-check only for a requested tax total with both labels on one page."""
    if not re.search(r"\b(?:vat|\u043d\u0434\u0441)\b", query, re.I):
        return False
    lines = (re.sub(r"[\s|*_]+", "", line.casefold()) for line in text.splitlines())
    labels = set()
    for line in lines:
        if not any(c.isdigit() for c in line):
            continue
        labels.update(
            re.findall(
                r"(?:\u0438\u0442\u043e\u0433\u043e|\u0441\u0443\u043c\u043c\u0430)"
                r"(\u0431\u0435\u0437|\u0441)(?:\u0443\u0447[\u0435\u0451]\u0442(?:\u0430|\u043e\u043c))?\u043d\u0434\u0441",
                line,
            )
        )
        labels.update(re.findall(r"total(excl|incl)(?:uding|\.)?vat", line))
    return {"\u0431\u0435\u0437", "\u0441"} <= labels or {"excl", "incl"} <= labels


# Only compare adjacent totals that independently state their tax rate and currency.
# Keep column delimiters in the amount so two cells can never be joined into one price.
_PRICED = re.compile(
    r"(?P<rate>[0-9]{1,2}(?:[.,][0-9]{1,2})?)\s*%\s*,?\s*(?:\u0440\u0443\u0431\.?|rub)\s*:?\s*\|\s*"
    r"(?P<amount>(?:[0-9]{1,3}(?:\s[0-9]{3}){1,4}|[0-9]{1,15})[,.][0-9]{2})\s*\|?\s*$"
)
_NET = {
    "\u0438\u0442\u043e\u0433\u043e\u0431\u0435\u0437" + word + "\u043d\u0434\u0441"
    for word in ("", "\u0443\u0447\u0435\u0442\u0430")
}
_GROSS = {
    "\u0438\u0442\u043e\u0433\u043e\u0441" + word + "\u043d\u0434\u0441"
    for word in ("", "\u0443\u0447\u0435\u0442\u043e\u043c")
}


def tax_arithmetic(text):
    """A consistency check on extracted figures only. The image is the authority."""
    candidates = []
    for i, raw in enumerate(text.splitlines()):
        line = raw.casefold().replace("\u0451", "\u0435").replace("*", "")
        if "%" not in line or "|" not in line:
            continue
        match = _PRICED.search(line)
        if not match:
            continue
        label = re.sub(r"[\s|]+", "", line[: match.start()])
        if label not in _NET and label not in _GROSS:
            continue
        amount = Decimal("".join(match["amount"].split()).replace(",", "."))
        rate = Decimal(match["rate"].replace(",", "."))
        candidates.append((i, label in _NET, rate, amount))
    if len(candidates) != 2:
        return None
    (start, net_first, rate, net), (end, net_last, other, gross) = candidates
    if not net_first or net_last or end != start + 1 or rate != other or not rate or not net or not gross:
        return None
    calculated = (net * (100 + rate) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if calculated != gross:
        return (
            f"Possible arithmetic discrepancy in RUB. Extracted net {net:.2f} at {rate}% gives {calculated:.2f} gross. "
            f"Extracted gross {gross:.2f} minus calculated gross = {gross - calculated:+.2f}. "
            "Check both rows on the original. If confirmed, report the printed total AND the discrepancy separately."
        )
    return (
        f"Extracted net {net:.2f} RUB at {rate}% gives {calculated:.2f} RUB, matching the extracted gross. "
        "Check the rate, scope and both amounts on the original image before citing."
    )


def _words(text):
    return {w for w in common.tokens(text, drop_stop=True) if len(w) >= 3 and w not in common.STOP}


def _key(text):
    return " " + " ".join(WORD.findall(text.casefold())) + " "


def _anchors(query):
    stripped = DATE.sub(" ", query)
    tags = {_key(t) for t in TAG.findall(stripped) if len(t) >= 7 and sum(c.isdigit() for c in t) >= 3}
    tags.update(
        _key(t)
        for t in WORD.findall(stripped)
        if len(t) >= 5 and any(c.isdigit() for c in t) and any(c.isalpha() for c in t)
    )
    return tags


def _support(words, text):
    stems = _words(text)
    # Inflection can shorten a long noun by one extra letter. Never shorten an identifier.
    return {w for w in words if w in stems or (len(w) >= 6 and w.isalpha() and w[:-1] in stems)}


def _numbered_line(query, text):
    for i, stem in enumerate(("\u043f\u0435\u0440\u0432", "\u0432\u0442\u043e\u0440", "\u0442\u0440\u0435\u0442"), 1):
        if re.search(
            rf"\b{stem}\w*\s+\u0442\u0435\u0445\u043d\u043e\u043b\u043e\u0433\u0438\u0447\w*\s+\u043b\u0438\u043d\u0438\w*",
            query,
            re.I,
        ):
            return bool(
                re.search(
                    rf"\b{i}\s+\u0442\u0435\u0445\u043d\u043e\u043b\u043e\u0433\u0438\u0447\w*\s+\u043b\u0438\u043d\u0438\w*",
                    text,
                    re.I,
                )
            )
    return False


def _catalog_lead(lib, query, rows, filters, lexical, words):
    """Use a short, uniquely identified lexical leader only with additional evidence on one page."""
    lead = rows.get(lexical[0]) if lexical else None
    if not lead or lead["code"].startswith("N-"):
        return []
    code = lead["code"]
    title = (lead["title"] or "")[:600]
    match = _support(words, title)
    if len(match) < 4 or sum(w.isalpha() for w in match) < 3:
        return []
    ids = {t.casefold() for t in WORD.findall(query) if len(t) >= 3 and any(c.isdigit() for c in t)}
    acronyms = {t.casefold() for t in WORD.findall(query) if len(t) >= 3 and t.isupper()}
    title_words = {t.casefold() for t in WORD.findall(title)}
    compounds = {t.casefold() for t in TAG.findall(query) if any(c.isdigit() for c in t) and any(c.isalpha() for c in t)}
    if not (ids & title_words or len(match) >= 5 and acronyms & title_words):
        return []
    # A competing title, a different date or a reused identifier needs normal ranking.
    rivals = {r["code"]: (r["title"] or "")[:600] for r in rows.values() if r["code"] != code}
    if any(len(_support(words, other)) >= len(match) for other in rivals.values()):
        return []
    sql, args = lib._filter_sql(**filters)
    doc = lib.con.execute(
        f"SELECT d.pages FROM docs d WHERE d.code=? AND d.pages BETWEEN 1 AND 6 {sql}", [code, *args]
    ).fetchone()
    if not doc:
        return []
    asked = asset_tags(query)
    allow_variant = 2 <= len(asked) == len(compounds) and ids <= title_words | {num for _, num in asked}
    variants = []
    exact = False
    scored = []
    for page in range(1, doc[0] + 1):
        text = (lib.page_text(code, page) or "")[:12000]
        if not ids.issubset(title_words | {t.casefold() for t in WORD.findall(text)}):
            continue
        if allow_variant:
            found = asset_tags(text)
            exact |= asked.keys() <= found.keys()
            if near_asset(asked, found):
                variants.append((page, text))
        if compounds and not compounds.issubset({t.casefold() for t in TAG.findall(title + " " + text)}):
            continue
        extra = _support(words - match, text)
        if len(extra) >= 3:
            scored.append((len(extra), page))
    scored.sort(reverse=True)
    if not scored and not exact and len(variants) == 1:
        page, text = variants[0]
        for row in rows.values():
            if row["code"] != code:
                other = asset_tags((row.get("title") or "")[:600] + " " + (row.get("text") or "")[:4000])
                if asked.keys() <= other.keys() or near_asset(asked, other):
                    return []
        extra = _support(words - match - _words(" ".join(asked.values())), text)
        if len(extra) >= 3:
            scored.append((len(extra), page))
    if not scored or (len(scored) > 1 and scored[0][0] == scored[1][0]):
        return []
    row = lib.con.execute(
        "SELECT min(id) FROM chunks WHERE code=? AND page=? AND kind='text'", (code, scored[0][1])
    ).fetchone()
    return [row[0]] if row and row[0] else []


def select(lib, query, rows, filters, named=(), lexical=()):
    """Require a single matching source family. Reapply every caller filter to its siblings."""
    if not rows or len(query) > 600:
        return []
    dates = _dates(query)
    parts = set(PART.findall(query))
    tags = _anchors(query)
    words = _words(query)
    if named and not (parts or any(len(t) > 25 for t in tags)):
        return []
    if len(dates) > 1 or len(parts) > 1 or len(words) < 3:
        return []
    candidates = {}
    for row in rows.values():
        code = row["code"]
        if named and code[:7] not in {k[:7] for k in named}:
            continue
        if code in candidates or not re.fullmatch(r"[A-Z]-\d{5}(?:-\d+)?", code):
            continue
        title = (row["title"] or "")[:600]
        candidates[code] = title
    families = set()
    acronyms = {w.casefold() for w in WORD.findall(query) if len(w) >= 3 and w.isupper()}
    rates = set(FLOW.findall(query.casefold()))
    for code, title in candidates.items():
        norm = _key(title)
        if dates and not dates.intersection(_dates(title)):
            continue
        if rates and (stated := set(FLOW.findall(title.casefold()))) and not rates <= stated:
            continue
        match = _support(words, title)
        letters = {w for w in match if w.isalpha()}
        # A date, a compound identifier, or a long literal title plus topical evidence.
        if not letters:
            continue
        if (
            dates
            and (len(letters) >= 2 or bool(acronyms.intersection(letters)))
            or (any(t in norm for t in tags) and len(match) >= 3)
            or (len(letters) >= 6 and norm in _key(query))
            or (
                len(letters) >= 3
                and len(match) >= 5
                and " (part " in title
                and not tags
                and not dates
                and all(w in match for w in words if w.isdigit())
                and any(w.isdigit() for w in match)
            )
        ):
            families.add(code[:7])
    if not families and not named and not (dates or parts or rates):
        return _catalog_lead(lib, query, rows, filters, lexical, words)
    if not families and len(named) == 1 and parts and tags:
        # A unique designation and an explicit appendix can identify a sheet absent from the candidate pool.
        if any(code == named[0] and any(tag in _key(title) for tag in tags) for code, title in candidates.items()):
            families.add(named[0][:7])
    if len(families) > 1:
        # Different projects may reuse a quotation number. Require the stated throughput as well.
        if rates:
            families = {
                code[:7]
                for code, title in candidates.items()
                if code[:7] in families and rates <= set(FLOW.findall(title.casefold()))
            }
    if len(families) != 1:
        # A drawing number may span several explicitly numbered, separately cataloged sheets.
        # Require the complete long tag and a single sheet with at least two extra query terms.
        long = [t for t in tags if len(t) > 25]
        if len(long) != 1 or parts or dates or not 1 <= len(families) <= 8:
            return []
        wanted = words - _words(long[0])
        winners = []
        if sum(code[:7] in families for code in candidates) > 8:
            return []
        for code, title in candidates.items():
            if code[:7] not in families or long[0] not in _key(title):
                continue
            if len(_support(wanted - _support(words, title), (lib.page_text(code, 1) or "")[:12000])) >= 2:
                winners.append(code)
        if len(winners) != 1:
            return []
        families = {winners[0][:7]}
    parent = families.pop()
    clause, params = lib._filter_sql(**filters)
    docs = lib.con.execute(
        f"""SELECT d.code,d.title,d.pages FROM docs d
        WHERE (d.code=? OR d.code GLOB ?) AND d.pages BETWEEN 1 AND 6 {clause}
        ORDER BY d.code LIMIT ?""",
        [parent, parent + "-[0-9]*", *params, MAX_PARTS + 1],
    ).fetchall()
    if not docs or len(docs) > MAX_PARTS:
        return []
    options = []
    for code, title, count in docs:
        title = (title or "")[:600]
        if named and not any(code == k or code.startswith(k + "-") for k in named):
            continue
        if dates and not dates.intersection(_dates(title)):
            continue
        if parts and not parts.intersection(PART.findall(title)):
            continue
        if tags and not any(t in _key(title) for t in tags) and not dates:
            continue
        if rates and (stated := set(FLOW.findall(title.casefold()))) and not rates <= stated:
            continue
        suffix = title.partition(" (part ")[2].partition(":")[2]
        terms = _support(words, suffix)
        extra = len(terms) if len(terms) > 1 or any(len(w) >= 6 for w in terms) else 0
        options.append((extra, code, count))
    if not options:
        return []
    best = max(x[0] for x in options)
    short = [(code, count) for extra, code, count in options if extra == best]
    if sum(n for _, n in short) > 18:
        return []
    matches = []
    for code, count in short:
        title_terms = _support(words, next(t or "" for c, t, _ in docs if c == code))
        for page in range(1, count + 1):
            text = (lib.page_text(code, page) or "")[:12000]
            if not text.strip():
                continue
            overlap = _support(words, text)
            if best and not parts and not (overlap - title_terms):
                continue
            score = len(overlap) + 2 * bool(TABLE.search(query) and TABLE.search(text)) + 10 * _numbered_line(query, text)
            if COUNT.search(query) and KIT.search(text):
                score += 3
            matches.append((score, code, page))
    matches.sort(key=lambda r: -r[0])
    if not matches or any(m[0] == matches[0][0] and m[1] != matches[0][1] for m in matches[1:]):
        return []
    chosen = [m for m in matches if m[1] == matches[0][1]][:2]
    ids = [
        lib.con.execute("SELECT min(id) FROM chunks WHERE code=? AND page=? AND kind='text'", (code, page)).fetchone()[0]
        for _, code, page in chosen
    ]
    return ids if all(ids) else []
