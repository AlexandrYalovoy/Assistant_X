# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Find technical details in linked attachments without treating a family title as a variant."""

import re

from assistant_x.core import common, lang
from assistant_x.search import datasheet_pages, source_sheets

PART = re.compile(r"(.+) \(part (\d+): (.+)\)$")
LIMITS = [re.compile(rf"\b(?:{lang.alt(key)})\b", re.I) for key in ("maximum_labels", "minimum_labels")]


def _family(lib, query, word_ids, words):
    numbers = {w.lower() for w in common.EXACT_RX.findall(query) if any(c.isdigit() for c in w)}
    tokens = common.EXACT_RX.findall(query)
    # Preserve both acronyms and mixed-case product names such as NorthFlow.
    tags = {w.lower() for w in tokens if len(w) >= 3 and any(c.isupper() for c in w[1:])}
    candidates = {}
    for code, title in source_sheets._titles(lib, word_ids):
        match = PART.fullmatch(title)
        if not match or not code.endswith("-" + match[2]):
            continue
        base, _, attachment = match.groups()
        support = words & source_sheets._terms(base)
        if len(support) < 3 or not tags.issubset(common.EXACT_RX.findall(title.lower())):
            continue
        # Other variants' identifiers often appear in the common parent title.
        if not numbers.issubset(common.EXACT_RX.findall(attachment.lower())):
            continue
        candidates[code] = len(support), base
    if not candidates:
        return {}
    best = max(score for score, _ in candidates.values())
    family = {code: title for code, (score, title) in candidates.items() if score == best}
    if len(family) > 12 or len(set(family.values())) != 1:
        return {}
    parents = lib.con.execute(
        f"SELECT code,parent FROM docs WHERE code IN ({','.join('?' for _ in family)})", list(family)
    ).fetchall()
    if len({p for _, p in parents}) != 1 or any(not p or c.rsplit("-", 1)[0] != p for c, p in parents):
        return {}
    return family


def _score(text, wanted, phrases, limit):
    terms, ordered = source_sheets._detail_score(text, wanted, phrases)
    if terms < 4:
        return None
    if limit:
        # Count distinct requested parameters immediately following a limit label.
        labels = set()
        for m in limit.finditer(text):
            word = re.match(r"\.?[ \t]+([^\W\d_]+)", text[m.end() : m.end() + 65])
            if word:
                labels.update(source_sheets._terms(word[1]) & wanted)
        if len(labels) < 2:
            return None
        return len(labels), terms, ordered
    return (0, terms, ordered) if ordered else None


def select(lib, query, rows, word_ids):
    if not word_ids or source_sheets.REVISION.search(query) or source_sheets.NUMBER.search(query):
        return None, []
    limits = [pattern for pattern in LIMITS if pattern.search(query)]
    if len(limits) > 1:
        return None, []
    words = source_sheets._terms(source_sheets.LOCATE.sub(" ", query)) - common.STOP
    family = _family(lib, query, word_ids, words)
    if not family:
        return None, []
    wanted = words - source_sheets._terms(next(iter(family.values())))
    if len(wanted) < 4:
        return None, []
    phrases = {run for run in source_sheets._runs(common.tokens(query, True)) if len(set(run)) == 3 and set(run) <= wanted}
    if not phrases and not limits:
        return None, []
    ids = list(word_ids[:200])
    if limits:
        detail = " ".join(w for w in query.split() if wanted & source_sheets._terms(w))
        ids.extend(lib.word_search(detail, n=48, codes=list(family)))
    pages = lib.con.execute(
        f"""SELECT DISTINCT c.code,c.page,substr(p.text,1,12000)
        FROM chunks c JOIN pages p ON p.code=c.code AND p.page=c.page
        WHERE c.kind='text' AND c.id IN ({",".join("?" for _ in ids)})
        AND c.code IN ({",".join("?" for _ in family)})""",
        [*ids, *family],
    )
    scores = {}
    for code, page, text in pages:
        score = _score(text or "", wanted, phrases, limits[0] if limits else None)
        if score:
            scores[code, page] = score
    best = max(scores.values(), default=None)
    leaders = sorted(key for key, score in scores.items() if score == best)
    if not 1 <= len(leaders) <= 2 or len({code for code, _ in leaders}) != len(leaders):
        return None, []
    selected = []
    for code, page in leaders:
        selected.extend(datasheet_pages.page_ids(lib, rows, code, [page]))
    if len(selected) != len(leaders):
        return None, []
    return ("part_choices" if len(selected) == 2 else "part_detail"), selected
