# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Locate explicit source cues within the filtered OCR pool, using the primary page as well."""

import re
from collections import Counter

from assistant_x.core import common, lang
from assistant_x.search import bookmap, publication
from assistant_x.search.retrieval import QUOTED_RX

PAGE = re.compile(rf"\b(?:{lang.alt('page_words')})\s*(\d{{1,5}})\b", re.I)
PAGE_REQUEST = re.compile(rf"\b(?:{lang.alt('page_words')}|{lang.alt('page_query_words')}|PDF)\s*[#\u2116]?\s*\d+", re.I)
ADJACENT = re.compile(rf"\b(?:{lang.alt('adjacent_words')})\b", re.I)
DOUBLE_NOTE = re.compile(rf"\b(?:{lang.alt('double_footnote_words')})\b", re.I)
NOTE_LINE = re.compile(r"(?m)^[ \t]*\*\*[ \t]+([^\r\n]{1,500})")
LARGE_NUMBER = re.compile(r"(?<![\w.,/-])(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d{4,})(?!\w|[.,/-]\d)")
RATIO = re.compile(r"(?<![\w/])\d{1,4}/\d{1,4}(?![\w/])")
DN = re.compile(r"\bDN\s*(\d{1,4})\b", re.I)
DN_RANGE = re.compile(r"\bDN\s*(\d{1,4})\s*[-\u2013\u2014]\s*(\d{1,4})\b", re.I)
DN_LIST = re.compile(r"\bDN[ \t]*(\d{1,4}(?:[.,;][ \t]+\d{1,4}){2,})[ \t]*\r?$", re.I | re.M)
PAREN_REF = re.compile(r"\((\d{1,4}\.\d{1,4})\)")
PN = re.compile(r"\bPN\s*(\d+(?:[.,]\d+)?)(?![\w/]|[.,]\d)", re.I)


def titles(query):
    return [words for m in QUOTED_RX.finditer(query) if len(words := common.exact_tokens(m[1])) >= 2]


def narrow(query):
    """Supplement broad BM25 hits when terms from other documents drown out an explicit title or folio."""
    phrases = titles(query)
    if phrases:
        return 'exact:"' + " ".join(phrases[0]) + '"', QUOTED_RX.sub(" ", query)
    if page := PAGE.search(query):
        return f'stem:"{page[1]}"', query
    return None


def references(text, captions=False):
    for match in bookmap.REF_RX.finditer(text):
        if match.start() and text[match.start() - 1].isalnum():
            continue
        kind = bookmap.ref_kind(match["k"])
        if kind not in ("t", "r", "f"):
            continue
        if captions:
            before = text[max(0, match.start() - 40) : match.start()].rstrip(" \t*#|")
            if before and not before.endswith(("\n", "<br>", "<br/>")):
                continue
        yield kind, bookmap.norm(match[2])


def catalog_match(body, dn, pn):
    """A pressure heading and a matching size are leads to a table, never proof of a cell."""
    return (
        dn
        and pn
        and any(m[1].replace(",", ".") == pn[1].replace(",", ".") for m in PN.finditer(body))
        and re.search(rf"(?m)^[\s|*]*{dn[1]}(?:\s|\|)", body)
    )


def adjacent_pair(neighbors, explicit):
    pairs = {}
    for (code, number), (left, captions) in neighbors.items():
        right, other = neighbors.get((code, number + 1), (set(), set()))
        if not left - right or not right - left or len(left | right) < 4:
            continue
        if not explicit and (min(len(left), len(right)) < 4 or len(left & right) < 3):
            continue
        pairs[code, number] = (len(left | right), bool(captions or other), min(len(left), len(right)))
    if not pairs:
        return {}
    code, number = max(pairs, key=pairs.get)
    return {(code, number): "adjacent", (code, number + 1): "adjacent"}


def printed_match(number, row, source, gpu):
    """On a two-page scan, the primary OCR may attach a folio to the preceding paragraph."""
    if str(row["label"]) == number or re.search(rf"(?m)^[ \t]*{number}[ \t]*\r?$", source):
        return True
    if row["doc_type"] not in publication.BOOKS or not re.search(rf"(?m)[ \t]{number}[ \t]*\r?$", source):
        return False
    lines = [line.strip() for line in gpu.splitlines() if line.strip()]
    for left, right in zip(lines, lines[1:]):
        if number in (left, right) and all(re.fullmatch(r"[0-9]{1,5}", v) for v in (left, right)):
            if abs(int(left) - int(right)) == 1:
                return True
    return False


def numbers(text):
    return {"".join(m[0].split()) for m in LARGE_NUMBER.finditer(text)}


def table_part(source, wanted):
    """Compare numbers in table rows only. OCR may merge header columns on the first sheet."""
    rows = [line for line in source.splitlines() if line.lstrip().startswith("|") and line.count("|") >= 3]
    if len(rows) < 3:
        return None
    values = wanted.intersection(numbers("\n".join(rows[1:])))
    if not values:
        return None
    header = re.sub(r"<[^>]*>", " ", rows[0])
    return values, {w for w in common.tokens(header) if w.isalpha() and len(w) > 2}


def continuation(first, parts):
    code, page = first
    following = (code, page + 1)
    if first not in parts or following not in parts:
        return None
    left, head = parts[first]
    right, other = parts[following]
    if left - right and right - left and len(head & other) >= 2 and len(head & other) >= len(head | other) / 2:
        return following
    return None


def size_list(body, span):
    """Compare both limits of an ordered nominal size list, not a number anywhere in a catalog."""
    for match in DN_LIST.finditer(body):
        sizes = [int(v) for v in re.findall(r"\d+", match[1])]
        if (sizes[0], sizes[-1]) == (int(span[1]), int(span[2])) and sizes == sorted(set(sizes)):
            return True
    return False


def linked_equations(pages, requested):
    pairs = {}
    for (code, page), (left, words) in pages.items():
        right, other = pages.get((code, page + 1), (set(), set()))
        if left - right and right - left and left | right == requested and len(words & other) >= 2:
            pairs[code, page] = len(words | other)
    if pairs:
        code, page = max(pairs, key=pairs.get)
        return {(code, page): "equation_pair", (code, page + 1): "equation_pair"}
    return {}


def title_support(words, matches, source):
    """Break ties within a named book. Count repeats in the primary text only, once per term."""
    counts = Counter()
    for term in common.tokens(source[:24000]):
        if term in words:
            counts[term] += 1
        elif len(term) >= 6 and term.isalpha() and term[:-1] in words:
            # Inflection can leave the indexed stem one letter longer than the query stem.
            counts[term[:-1]] += 1
    return len(matches | counts.keys()), sum(n > 1 for n in counts.values())


def reviewed_table(lib, query, rows, words, genre):
    """An equipment or site tag can disambiguate short titles, but cannot certify a row label."""
    tags = {w for w in common.exact_tokens(query) if re.fullmatch(r"[^\W\d_]{2,}-\d+(?:[.-]\d+)*", w)}
    if not tags:
        return None, []
    candidates = {}
    for i, row in rows.items():
        key = row["code"], row.get("page")
        if not row.get("ocr_review") or row.get("kind") != "text" or not key[1] or key in candidates:
            continue
        title = row["title"] or ""
        terms = set(common.tokens(title))
        if len(terms & words) < 3 or not terms.intersection(common.tokens(genre)):
            continue
        if tags.issubset(common.exact_tokens(title)):
            candidates[key] = i, words - terms
    if len(candidates) > 12 or len({code for code, _ in candidates}) > 4:
        return None, []
    matches = []
    for key, (i, wanted) in candidates.items():
        body = (lib.page_text(*key) or "")[:12000]
        if sum(line.lstrip().startswith("|") and line.count("|") >= 4 for line in body.splitlines()) < 3:
            continue
        if len(wanted.intersection(common.tokens(body))) >= 4:
            matches.append(i)
    return ("tagged_table", matches) if len(matches) == 1 else (None, [])


def requested_pages(lib, query, rows, word_ids, *, adjacent=False, catalog=False):
    """Find primary evidence in already eligible sources, including pages without a second OCR reading."""
    from assistant_x.search import (
        datasheet_pages,
        document_details,
        model_pages,
        project_pages,
        project_sheets,
        source_sheets,
    )

    quoted = titles(query)
    implicit = bool(word_ids) and not (PAGE_REQUEST.search(query) or ADJACENT.search(query) or any(references(query)))
    if implicit and not adjacent and not QUOTED_RX.search(query):
        cue, preferred = source_sheets.schedule(lib, query, rows, word_ids)
        if preferred:
            return cue, preferred
    if catalog:
        return None, []

    if implicit and not quoted:
        if not adjacent and not QUOTED_RX.search(query) and not PAREN_REF.search(query):
            cue, preferred = document_details.select(lib, query, rows, word_ids)
            if preferred:
                return cue, preferred
        cue, preferred = datasheet_pages.select(lib, query, rows)
        if preferred:
            return cue, preferred
        if not adjacent:
            cue, preferred = model_pages.select(lib, query, rows, word_ids)
            if preferred:
                return cue, preferred
    if adjacent:
        return None, []

    if word_ids:
        cue, preferred = project_pages.select(lib, query, rows)
        if preferred:
            return cue, preferred
    if implicit and len(QUOTED_RX.findall(query)) == len(quoted) and not PAREN_REF.search(query):
        cue, preferred = source_sheets.identity(lib, query, rows, word_ids, quoted)
        if preferred:
            return cue, preferred
    if implicit:
        cue, preferred = project_sheets.select(lib, query, rows, word_ids, quoted)
        if preferred:
            return cue, preferred
        if not QUOTED_RX.search(query) and not PAREN_REF.search(query):
            cue, preferred = source_sheets.locate(lib, query, rows, word_ids)
            if preferred:
                return cue, preferred
            cue, preferred = document_details.translated(lib, query, rows, word_ids)
            if preferred:
                return cue, preferred
            if source_sheets.LOCATE.search(query):
                from assistant_x.search import part_pages

                cue, preferred = part_pages.select(lib, query, rows, word_ids)
                if preferred:
                    return cue, preferred
    labels = set(PAREN_REF.findall(query))
    year = re.search(rf"\b(?:{lang.alt('publication_year_words')})\b", query, re.I)
    genre = re.search(rf"\b(?:{lang.alt('source_genres')})\b", query, re.I)
    if not word_ids or len(quoted) > 1 or not (quoted and (year or len(labels) == 2) or genre and not quoted):
        return None, []
    # Inflected question words can reduce to a stop word only after stemming.
    words = {w for w in common.tokens(query, drop_stop=True) if len(w) >= 3 and w.isalpha() and w not in common.STOP}
    eligible = {}
    for row in rows.values():
        title = row["title"] or ""
        terms = set(common.tokens(title))
        if quoted:
            if " " + " ".join(quoted[0]) + " " not in " " + " ".join(common.exact_tokens(title)) + " ":
                continue
        elif len(words & terms) < 4 or not terms.intersection(common.tokens(genre[0])):
            continue
        eligible[row["code"]] = words - terms
    if not eligible and not quoted and genre:
        return reviewed_table(lib, query, rows, words, genre[0])
    if not eligible or len(eligible) > 4:
        return None, []
    if quoted and year:
        if len(eligible) != 1 or len(set(references(query))) != 1:
            return None, []
        code = next(iter(eligible))
        targets = lib.maps.targets(code, 0, query)
        if len(targets) != 1 or targets[0][1] == 1:
            return None, []
        page = targets[0][1]
        front = lib.page_text(code, 1) or ""
        body = lib.page_text(code, page) or ""
        if (
            len(set(publication.YEAR.findall(front))) != 1
            or " " + " ".join(quoted[0]) + " " not in " " + " ".join(common.exact_tokens(front)) + " "
            or not set(references(query)).intersection(references(body, captions=True))
        ):
            return None, []
        ids = [
            lib.con.execute("SELECT min(id) FROM chunks WHERE code=? AND page=? AND kind='text'", (code, p)).fetchone()[0]
            for p in (page, 1)
        ]
        return ("caption_and_year", ids) if all(ids) else (None, [])

    # Bound the read to distinct text pages in the original word search. Never scan a whole book.
    ids = list(dict.fromkeys(word_ids[:200]))
    candidates = lib.con.execute(
        f"""SELECT min(c.id),c.code,c.page,substr(p.text,1,12000)
        FROM chunks c JOIN pages p ON c.code=p.code AND c.page=p.page
        WHERE c.kind='text' AND c.id IN ({",".join("?" for _ in ids)})
        AND c.code IN ({",".join("?" for _ in eligible)}) GROUP BY c.code,c.page""",
        [*ids, *eligible],
    )
    scores = {}
    for cid, code, _, text in candidates:
        if not text or labels and not labels.issubset(PAREN_REF.findall(text)):
            continue
        terms = Counter(common.tokens(text))
        matched = {w for w in eligible[code] if w in terms or (len(w) >= 7 and w[:-1] in terms)}
        if len(matched) >= 3:
            scores[cid] = len(matched), sum(terms[w] > 1 for w in matched)
    maximum = max(scores.values(), default=None)
    best = [cid for cid in scores if scores[cid] == maximum]
    if len(best) == 1:
        return ("named_equations" if quoted else "named_genre"), best
    return None, []


def choose(query, pool):
    """Return at most two (code, page) hints. Rank ties in the original FTS order."""
    refs, quoted = set(references(query)), titles(query)
    page, adjacent = PAGE.search(query), ADJACENT.search(query)
    ratios = set(RATIO.findall(query))
    dn, pn = DN.search(query), PN.search(query)
    years = set(publication.YEAR.findall(query))
    exact = " " + " ".join(common.exact_tokens(query)) + " "
    note = DOUBLE_NOTE.search(query)
    span = DN_RANGE.search(query)
    labels = set(PAREN_REF.findall(query))
    if not (refs or quoted or page or adjacent or ratios or (dn and pn) or years or note or span or len(labels) == 2):
        return {}
    wanted = numbers(query) if any(kind == "t" for kind, _ in refs) else set()
    parts = {}
    formulas = {number for kind, number in refs if kind == "f"}
    words = {w for w in common.tokens(QUOTED_RX.sub(" ", query), drop_stop=True) if len(w) >= 3 and w.isalpha()}
    figures = {ref for ref in refs if ref[0] == "r"}
    scores, neighbors, equations, mentions = {}, {}, {}, {}
    for row, gpu in pool:
        key = row["code"], row["page"]
        source = row["text"] or ""
        body = source[:24000] + "\n" + gpu[:24000]
        if quoted:
            title = " " + " ".join(common.exact_tokens(row["title"] or "")) + " "
            if not any(" " + " ".join(t) + " " in title for t in quoted):
                continue
        dated_book = row["doc_type"] in publication.BOOKS and str(row["year"]) in years
        captions = set(references(body, captions=True)) if refs or adjacent else set()
        if len(labels) == 2 and (found := labels.intersection(PAREN_REF.findall(source))):
            equations[key] = found, words.intersection(common.tokens(source))
        if figures and (mentioned := figures.intersection(references(source))):
            matches = words.intersection(common.tokens(source))
            if len(matches) >= 3:
                mentions[key] = mentioned, matches, captions
        if len(wanted) >= 2 and not any(kind == "t" and (kind, num) not in refs for kind, num in captions):
            if part := table_part(source, wanted):
                parts[key] = part
        reason = None
        if refs & captions:
            reason = (4, "caption")
        elif any(f"({num})" in body for num in formulas):
            reason = (4, "equation")
        elif note and any(len(words.intersection(common.tokens(line))) >= 2 for line in NOTE_LINE.findall(body)):
            reason = (4, "double_footnote")
        elif page and printed_match(page[1], row, source, gpu):
            reason = (3, "printed_page")
        elif catalog_match(body, dn, pn):
            reason = (3, "catalog_table")
        elif span and size_list(body, span):
            reason = (3, "catalog_sizes")
        elif ratios and ratios.intersection(RATIO.findall(source)):
            designation = " ".join(common.exact_tokens(row["designation"] or ""))
            if designation and f" {designation} " in exact:
                reason = (2, "dimension_pair")
        elif quoted:
            reason = (1, "title")
        if not reason and not adjacent and not dated_book:
            continue
        matches = words.intersection(common.tokens(body))
        if adjacent or dated_book:
            neighbors[key] = matches, captions
        if reason and (reason[0] in (2, 4) or len(matches) >= 2):
            title_matches = words.intersection(common.tokens(row["title"] or "")) if reason[1] == "printed_page" else set()
            support = title_support(words, matches, source) if reason[1] == "title" else (len(matches | title_matches), 0)
            scores[key] = (reason[0], *support, reason[1])
    if not (refs - {("f", n) for n in labels}) and (pair := linked_equations(equations, labels)):
        return pair
    if not scores:
        return adjacent_pair(neighbors, adjacent)
    best = max(scores, key=scores.get)
    result = {best: scores[best][-1]}
    if result[best] == "caption" and (following := continuation(best, parts)):
        result[following] = "table_continuation"
    if result[best] == "caption" and len(result) == 1 and best in mentions:
        _, matches, captions = mentions[best]
        for neighbor in ((best[0], best[1] - 1), (best[0], best[1] + 1)):
            refs_here, other, headings = mentions.get(neighbor, (set(), set(), set()))
            if (refs_here & captions) - headings and len(matches & other) >= 3 and other - matches:
                result[neighbor] = "figure_text"
                break
    return result
