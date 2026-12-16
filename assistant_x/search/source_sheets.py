# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Verify short sources inside the original filtered lexical results."""

import re
from collections import Counter

from assistant_x.core import common, lang
from assistant_x.search import datasheet_pages
from assistant_x.search.retrieval import QUOTED_RX

REVISION = re.compile(r"\brev[. \t-]*(\d{1,5})\b", re.I)
PAIR = re.compile(r"\bDN\s*(\d{1,4})\s+PN\s*(\d{1,4}(?:[.,]\d+)?)\b", re.I)
BREAK = re.compile(r"<br\s*/?>", re.I)
MODEL = re.compile(
    rf"\b(?:{lang.alt('equipment_model_words')})[ \t:#]*(?:\u2116\s*)?([a-z]{{2,12}})\s*(\d{{2,8}}[a-z]?)(?![\w.-])", re.I
)
DATE = re.compile(r"\b\d{2}\.\d{2}\.\d{4}\b")
PROPOSAL = re.compile(r"(?=[\w-]*\d)[^\W_]+(?:-[^\W_]+){2,}")
LOCATE = re.compile(rf"\b(?:{lang.alt('location_words')}|{lang.alt('page_words')}|{lang.alt('page_query_words')})\b", re.I)
NUMBER = re.compile(r"(?:\u2116|#|\bno\.)\s*(\d\w*(?:[./-]\w+)*)", re.I)
SPLIT_LETTER = re.compile(r"(?<=[^\W\d_])[ \t]*~~([^\W\d_])~~[ \t]*(?=[^\W\d_])")
# Compact product identifiers only. Leave hyphenated equipment tags to the site lookup.
MODEL_ID = re.compile(r"\b[^\W\d_]{2,}(?:\d{2,}|-\d+[^\W\d_]{2,})[\w./-]*")
MODEL_KINDS = {k: re.compile(r"\b(?:" + "|".join(v) + r")\b", re.I) for k, v in lang.lists("model_document_kinds").items()}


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


def _source_terms(query, titles):
    """Match an unquoted source by its number, model or acronym, never a year alone."""
    numbers = NUMBER.findall(query.lower())
    if len(numbers) > 1 or REVISION.search(query):
        return {}
    tokens = common.EXACT_RX.findall(query)
    numeric = {t.lower() for t in tokens if any(c.isdigit() for c in t)}
    acronyms = {t.lower() for t in tokens if t.isalpha() and t.isupper() and len(t) >= 3}
    models = {t for t in numeric if len(t) >= 4 and any(c.isalpha() for c in t)}
    words = _terms(LOCATE.sub(" ", query)) - common.STOP
    matched = {}
    for code, title in titles:
        if numbers and NUMBER.findall(title.lower()) != numbers:
            continue
        identity = set(common.EXACT_RX.findall(title.lower()))
        if not numeric <= identity or (not numbers and not acronyms <= identity):
            continue
        terms = _terms(title)
        if not (numbers or models or acronyms):
            if numeric or len(terms) < 5 or not terms <= words or any(c.isdigit() for c in title):
                continue
        if len(words & terms) >= (1 if models and not numbers else 3):
            matched[code] = (words - terms, acronyms - identity)
    return matched


def _detail_pages(lib, code, query, word_ids, single, wanted):
    pages = _pages(lib, code)
    if pages:
        return pages
    # A number can displace the detail page from the original hits. Restrict
    # supplemental hits to the same filtered code even if it has other parts.
    ids = list(word_ids[:200])
    if single and NUMBER.search(query):
        detail = " ".join(w for w in query.split() if wanted & _terms(w))
        if detail:
            ids.extend(lib.word_search(detail, n=48, codes=[code]))
    return dict(
        lib.con.execute(
            f"""SELECT DISTINCT p.page,substr(p.text,1,12000) FROM chunks c
            JOIN pages p ON p.code=c.code AND p.page=c.page
            WHERE c.code=? AND c.kind='text' AND c.id IN ({",".join("?" for _ in ids)})""",
            [code, *ids],
        )
    )


def _runs(tokens):
    return set(zip(tokens, tokens[1:], tokens[2:]))


def _detail_score(text, wanted, phrases):
    # Some PDF converters mark every occurrence of a letter as struck out.
    # Use this spelling only for ranking. Never rewrite a quote, number or sign.
    if "~~" in text:
        counts = Counter(SPLIT_LETTER.findall(text))
        text = SPLIT_LETTER.sub(lambda m: m[1] if counts[m[1]] >= 3 else m[0], text)
    tokens = common.tokens(BREAK.sub(" ", text), drop_stop=True)
    matched = wanted.intersection(tokens)
    ordered = phrases & _runs(tokens) if len(matched) >= 3 else set()
    return len(matched), len(ordered)


def _matching_rows(text, wanted):
    """Keep punctuation, signs and values when comparing two repeated table rows."""
    pairs = set()
    previous = None
    for line in text.splitlines():
        line = " ".join(BREAK.sub(" ", line).split())
        terms = wanted & _terms(line) if line.startswith("|") and line.count("|") >= 3 else set()
        if len(terms) < 3:
            previous = None
            continue
        if previous and len(terms | previous[1]) >= 6:
            pairs.add((previous[0], line))
        previous = line, terms
    return pairs


def locate(lib, query, rows, word_ids):
    """Find a unique detail or a repeated table within one filtered source and its linked parts."""
    implicit_model = not LOCATE.search(query)
    if implicit_model and (len(MODEL_ID.findall(query)) != 1 or NUMBER.search(query)):
        return None, []
    titles = _titles(lib, word_ids)
    if implicit_model:
        # A passport and a type description may share every product term.
        kinds = [pattern for pattern in MODEL_KINDS.values() if pattern.search(query)]
        if len(kinds) > 1:
            return None, []
        if kinds:
            titles = [(code, title) for code, title in titles if kinds[0].search(title)]
    matched = _source_terms(query, titles)
    if not 1 <= len(matched) <= 4 or any(len(terms) < 3 for terms, _ in matched.values()):
        return None, []
    # A manual and a type description can share a model. Require two more
    # matching title words before preferring one over an unrelated record.
    if implicit_model and len(matched) > 1:
        by_missing = sorted((len(terms), c) for c, (terms, _) in matched.items())
        if by_missing[0][0] + 2 <= by_missing[1][0]:
            code = by_missing[0][1]
            matched = {code: matched[code]}
    if len(matched) > 1:
        roots = lib.con.execute(
            f"SELECT DISTINCT coalesce(nullif(parent,''),code) FROM docs WHERE code IN ({','.join('?' for _ in matched)})",
            list(matched),
        ).fetchall()
        if len(roots) != 1 or roots[0][0] not in matched:
            return None, []
    scores, bodies = {}, {}
    runs = _runs(common.tokens(query, drop_stop=True))
    for code, (wanted, body_tags) in matched.items():
        pages = _detail_pages(lib, code, query, word_ids, len(matched) == 1, wanted)
        if not pages:
            return None, []
        phrases = {run for run in runs if len(set(run)) == 3 and set(run) <= wanted}
        for p, text in pages.items():
            if text and (not body_tags or body_tags.issubset(common.EXACT_RX.findall(text.lower()))):
                scores[code, p] = _detail_score(text, wanted, phrases)
                bodies[code, p] = text
    best = max(scores.values(), default=(0, 0))
    leaders = [key for key, score in scores.items() if score == best]
    if len(leaders) == 2 and best[0] >= 6 and leaders[0][0] == leaders[1][0]:
        code = leaders[0][0]
        left, right = (_matching_rows(bodies[key], matched[code][0]) for key in leaders)
        if left and left == right:
            return _select(lib, rows, code, sorted(p for _, p in leaders), "repeated_rows")
    if best[0] < (4 if implicit_model else 3) or len(leaders) != 1:
        return None, []
    code, page = leaders[0]
    if implicit_model and (code, page + 1) in bodies:
        end = bodies[code, page].rstrip()
        start = re.sub(r"^\s*(?:\d{1,5}\s+)?", "", bodies[code, page + 1])[:500]
        wanted = matched[code][0]
        if (
            end[-1:].isalpha()
            and start[:1].islower()
            and len(wanted & _terms(end[-280:])) >= 2
            and len((wanted & _terms(start)) - _terms(end)) >= 2
        ):
            return _select(lib, rows, code, [page, page + 1], "source_detail_pair")
    return _select(lib, rows, code, [page], "source_detail")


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


def _detail(pages, words, minimum):
    """Only prefer a clear leader for requested terms absent from the cover and title."""
    scores = [(len(words & _terms(text)), p) for p, text in pages.items() if p > 1]
    scores.sort(reverse=True)
    if not scores or scores[0][0] < minimum or (len(scores) > 1 and scores[0][0] - scores[1][0] < 2):
        return None
    return scores[0][1]


def _cover_pair(lib, rows, code, query, title, pages, cue, minimum):
    words = _terms(query) - _terms(title) - _terms(pages[1])
    p = _detail(pages, words, minimum)
    if not p:
        return None, []
    return _select(lib, rows, code, (1, p) if cue == "model_mismatch" else (p, 1), cue)


def _model(lib, query, rows, word_ids, model):
    # The alternate source may disprove the question. It must never be treated as the requested model.
    tags = datasheet_pages._tags(query)
    if len(tags) != 1:
        return None, []
    family, number = model
    family_code = re.compile(rf"\b{re.escape(family)}\s*(\d{{2,8}}[a-z]?)(?![\w.-])", re.I)
    if len(family_code.findall(query)) != 1:
        return None, []
    candidates = []
    words = _terms(query)
    for code, title in _titles(lib, word_ids):
        variants = family_code.findall(title)
        if not variants or not tags <= datasheet_pages._tags(title):
            continue
        if len(variants) != 1:
            return None, []
        candidates.append((code, title, variants[0].lower()))
    if not 1 <= len(candidates) <= 4 or len({v for _, _, v in candidates}) != 1:
        return None, []
    verified = []
    for code, title, actual in candidates:
        if len(words & _terms(title)) < 3:
            continue
        front = lib.con.execute("SELECT substr(text,1,1800) FROM pages WHERE code=? AND page=1", (code,)).fetchone()
        if not front or not front[0]:
            return None, []
        cover = front[0]
        if MODEL.findall(cover.lower()) == [(family, actual)] and len(words & _terms(cover)) >= 4:
            verified.append((code, title, actual))
    if len(verified) != 1:
        return None, []
    code, title, actual = verified[0]
    pages = _pages(lib, code)
    if not pages or MODEL.findall(pages.get(1, "").lower()) != [(family, actual)]:
        return None, []
    cue = "model_conditions" if actual == number else "model_mismatch"
    return _cover_pair(lib, rows, code, query, title, pages, cue, 3)


def _passages(query, pages):
    """Require an ordered run outside the title. Common terms spread across a page do not qualify."""

    def runs(text):
        words = common.exact_tokens(text)
        for i in range(len(words) - 4):
            yield tuple(words[i : i + 5])

    requested = {
        group
        for part in QUOTED_RX.split(query)[::2]
        for group in runs(part)
        if len({w for w in group if w.isalpha() and len(w) >= 3}) >= 3
    }
    if not requested:
        return []
    matches = {n: hits for n, text in pages.items() if (hits := requested.intersection(runs(text)))}
    if len(matches) > 2 or (len(matches) == 2 and not set.intersection(*matches.values())):
        return None
    return list(matches)


def identity(lib, query, rows, word_ids, quoted):
    """Check the exact title, equipment model or dated proposal before proposing evidence pages."""
    if not word_ids:
        return None, []
    if quoted:
        if len(quoted) != 1 or len(quoted[0]) < 5 or REVISION.search(query):
            return None, []
        tokens = quoted[0]
        candidates = [(c, t) for c, t in _titles(lib, word_ids) if common.exact_tokens(t) == tokens]
        if len(candidates) != 1:
            return None, []
        code, title = candidates[0]
        pages = _pages(lib, code)
        passages = _passages(query, pages)
        if passages is None:
            return None, []
        if passages:
            return _select(lib, rows, code, passages, "title_passage")
        if common.exact_tokens(pages.get(1, ""))[: len(tokens)] != tokens:
            return None, []
        return _cover_pair(lib, rows, code, query, title, pages, "quoted_source", 4)
    models = MODEL.findall(query.lower())
    if len(models) == 1 and not REVISION.search(query):
        return _model(lib, query, rows, word_ids, models[0])
    rev = REVISION.findall(query)
    dates = DATE.findall(query)
    if len(rev) != 1 or len(dates) != 1 or models:
        return None, []
    tags = [w for w in common.exact_tokens(query) if PROPOSAL.fullmatch(w)]
    if len(tags) != 1:
        return None, []
    candidates = [(c, t) for c, t in _titles(lib, word_ids) if tags[0] in common.exact_tokens(t)]
    if len(candidates) != 1:
        return None, []
    code, title = candidates[0]
    if len(_terms(query) & _terms(title)) < 4:
        return None, []
    cover = _pages(lib, code).get(1, "")
    versions = REVISION.findall(cover.replace("_", " "))
    if len(versions) != 1 or DATE.findall(cover) != dates or tags[0] not in common.exact_tokens(cover):
        return None, []
    cue = "revision_cover" if versions == rev else "revision_mismatch"
    return _select(lib, rows, code, (1,), cue)
