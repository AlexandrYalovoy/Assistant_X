# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Locate a sheet in a bounded, already eligible volume. Treat OCR as a locator only."""

import re

from assistant_x.core.lang import homoglyphs
from assistant_x.search import sheet_evidence as evidence, sheet_keys
from assistant_x.search.project_lookup import DATE, PART, _support, _words
from assistant_x.search.source_identity import QUOTED

PRINTED = re.compile(
    r"\b(?:printed\s+(?:page|p\.?)|\u043f\u0435\u0447\u0430\u0442\u043d\w*\s+\u0441\u0442\u0440\w*\.?)\s*(\d{1,5})\b", re.I
)
PRINTED_PAGE_CUE = re.compile(
    r"\bprinted\s+(?:page|p\.?)\b|\u043f\u0435\u0447\u0430\u0442\u043d\w*\s+\u0441\u0442\u0440\w*\.?", re.I
)
TABLE = re.compile(
    r"\b(?:t[ \t]*a[ \t]*b[ \t]*l[ \t]*e|\u0442[ \t]*\u0430[ \t]*\u0431[ \t]*\u043b[ \t]*\u0438[ \t]*\u0446[ \t]*[\u0430\u0435\u044b\u0443])\s+([^\W\d_]?[.]?\d+(?:\.\d+)*)\b",
    re.I,
)
TABULAR = re.compile(r"\b(?:tabulat\w+|tabular|\u0442\u0430\u0431\u043b\u0438\u0447\u043d\w*)\b", re.I)
ALARMS = re.compile(
    r"\b(?:alarm\w*|shutdown|\u0430\u0432\u0430\u0440\u0438\w*|\u043f\u0440\u0435\u0434\u0443\u043f\u0440\u0435\u0436\u0434\w*)\b",
    re.I,
)
BOUND = re.compile(r"[<>\u2264\u2265]=?\s*[-+]?\d")
GRAPHIC = re.compile(
    r"\b(?:graphic(?:al)?\s+part|\u0433\u0440\u0430\u0444\u0438\u0447\u0435\u0441\u043a\w*\s+\u0447\u0430\u0441\u0442\w*)\b",
    re.I,
)
SCHEDULE = re.compile(r"\b(?:specification|\u0441\u043f\u0435\u0446\u0438\u0444\u0438\u043a\u0430\u0446\u0438\w*)\b", re.I)
REGISTER = re.compile(
    r"\b(?:register|index|\u0432\u0435\u0434\u043e\u043c\u043e\u0441\u0442\w*|\u043f\u0435\u0440\u0435\u0447\u0435\u043d\u044c)\s+(?:(?:of|\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\w*)\s+)?"
    + GRAPHIC.pattern,
    re.I,
)
NODE = re.compile(r"\b(?:node|\u0443\u0437\u0435\u043b)\b", re.I)
DASHED = re.compile(r"(?<![\w-])([^\W\d_]{2,8})-(\d+)(?![\w-]|\.\d)")
DRAWING = re.compile(
    GRAPHIC.pattern + r"(?:\s*,\s*(?:\u0432\u0430\u0440\u0438\u0430\u043d\u0442|variant))?\s*(\d{1,3})\b", re.I
)
ROMAN = re.compile(r"\b[IVX]+\b")
PART_CODE = re.compile(r"(?<!\w)[^\W\d_]{2,6}\.\d{2}(?:\.\d{2})+(?!\w|\.\d)", re.I)
TAG = re.compile(r"(?<![\w-])[^\W\d_]{2,6}\d{2,6}(?![\w-]|\.\d)")
NUMBER = re.compile(r"(?<![\w.,/-])\d{2,6}(?!\w|[.,/-]\d)")
CATALOG = re.compile(r"\b(?:catalog\w*|\u043a\u0430\u0442\u0430\u043b\u043e\u0433\w*)\b", re.I)


def drawing_request(query):
    """The single requested graphic-part number and document part code, or None for a general question."""
    parts = DRAWING.findall(query)
    keys = PART_CODE.findall(query.casefold())
    return (parts[0], keys[0]) if len(parts) == 1 and len(keys) == 1 else None


def drawing_title_status(query, title):
    """present/conflict/unconfirmed for a requested graphic part; other for a different document part."""
    request = drawing_request(query)
    if request is None:
        return None
    part, key = request
    title = title or ""
    if key not in PART_CODE.findall(title.casefold()):
        return "other"
    if not GRAPHIC.search(title) or REGISTER.search(title):
        return "unconfirmed"
    actual = DRAWING.findall(title)
    if actual == [part]:
        return "present"
    return "conflict" if actual else "unconfirmed"


def _drawing_title(lib, query, ids, filters):
    parts = DRAWING.findall(query)
    keys = PART_CODE.findall(query.casefold())
    tags = {homoglyphs(v.casefold()) for v in TAG.findall(query)}
    dashed = set(DASHED.findall(query.casefold()))
    if len(parts) > 1 or len(keys) != 1 or len(tags) > 6:
        return None
    circuit = evidence.circuits(query) if parts else None
    if not parts and not (SCHEDULE.search(query) and dashed and QUOTED.search(query)):
        return None
    clause, args = lib._filter_sql(**filters)
    candidates = lib.con.execute(
        f"""SELECT DISTINCT d.code,d.title FROM chunks c JOIN docs d ON c.code=d.code
        WHERE c.id IN ({",".join("?" * len(ids))}) {clause}""",
        [*ids, *args],
    )
    matches = []
    for code, title in candidates:
        title = title or ""
        if (
            not GRAPHIC.search(title)
            or REGISTER.search(title)
            or parts != DRAWING.findall(title)
            or keys[0] not in PART_CODE.findall(title.casefold())
        ):
            continue
        if not all(
            name.casefold() in title.casefold()
            or (circuit and circuit[0] == "cable_rows" and len(_words(name)) >= 2 and _words(name) <= _words(title))
            for name in QUOTED.findall(query)
        ):
            continue
        projects = set(DASHED.findall(title.casefold()))
        if dashed and not dashed & projects:
            continue
        remaining = dashed - projects
        if projects & dashed and not tags:
            if circuit and circuit[0] == "cable_rows" and not remaining:
                matches.append((code, circuit))
                continue
            if (
                not circuit
                and parts
                and len(remaining) == 2
                and all(len(b) == 1 for _, b in remaining)
                and not evidence.SHORT.search(query)
                and not evidence.CABLE.search(query)
                and not evidence.PLAIN_CABLE.search(query.casefold())
            ):
                matches.append((code, ("connection", {homoglyphs(f"{a}-{b}") for a, b in remaining})))
                continue
            if circuit and circuit[0] == "cable" and len(remaining) <= 1:
                matches.append((code, circuit))
                continue
            if circuit and circuit[0] == "terminal" and 2 <= len(remaining) <= 4:
                aux = {homoglyphs(f"{a}-{b}") for a, b in remaining}
                matches.append((code, ("terminal", (circuit[1], aux))))
                continue
            if not parts and not remaining and len(ranges := evidence.RANGE.findall(query)) == 1:
                matches.append((code, ("positions", ranges[0])))
                continue
        if not parts and len(remaining) == 1 and len(evidence.capacity(query)) == 1 and not tags:
            matches.append((code, remaining))
            continue
        if any(len(prefix) > 6 or not 2 <= len(digits) <= 6 for prefix, digits in remaining):
            continue
        requested = tags | {homoglyphs(a + b) for a, b in remaining}
        if parts and 2 <= len(requested) <= 6:
            matches.append((code, requested))
        elif not parts and not requested and 2 <= len(set(ROMAN.findall(query))) <= 8:
            matches.append((code, set()))
    return matches[0] if len(matches) == 1 else None


def _footer(text):
    tail = text.rstrip().split("\n")[-1].strip()
    return int(tail) if re.fullmatch("[0-9]{1,5}", tail) else None


def _unique(scores):
    if not scores:
        return None
    best = max(scores.values())
    wins = [p for p, v in scores.items() if v == best]
    return wins[0] if len(wins) == 1 else None


def _locate(lib, code, query, topical, tags, mode, leads):
    if mode == "folio":
        numbers = PRINTED.findall(query)
        if len(numbers) != 1 or re.search(r"\bPDF\s*\d", query, re.I):
            return None
        wanted = int(numbers[0])
        tails = {
            p: _footer(t or "") for p, t in lib.con.execute("SELECT page,substr(text,-100) FROM pages WHERE code=?", [code])
        }
        locations = [p for p, v in tails.items() if v == wanted]
        if len(locations) != 1:
            return None
        p = locations[0]
        if not any(tails.get(p + d) == wanted + d for d in (-1, 1)):
            return None
        text = lib.page_text(code, p) or ""
        requested = TABLE.findall(query.casefold())
        return p if set(requested) <= set(TABLE.findall(text.casefold())) and len(_support(topical, text)) >= 2 else None

    values = set(NUMBER.findall(query))
    refs = TABLE.findall(query.casefold())
    if mode == "table" and (len(refs) > 1 or (not refs and len(values) < 2)):
        return None
    scores = {}
    drawings = {}
    captions = {}
    partial = []
    row_leads = []
    for p, text in lib.con.execute("SELECT page,substr(text,1,16000) FROM pages WHERE code=?", [code]):
        if not text:
            continue
        if mode in ("cable", "terminal", "positions", "cable_rows", "connection"):
            section = homoglyphs(PART_CODE.findall(query.casefold())[0])
            if section not in PART_CODE.findall(homoglyphs(text.casefold())):
                continue
            if mode == "positions" and not SCHEDULE.search(text):
                continue
            if evidence.circuit_match(mode, tags, text, topical):
                scores[p] = 1
        elif mode == "order":
            if evidence.ORDER_HEADING.search(text) and text.count("|") >= 6:
                hits = _support(topical, text)
                if sum(w.isalpha() for w in hits) >= 5:
                    scores[p] = len(hits)
        elif mode == "spec":
            if evidence.spec_table(query, text) and len(_support(topical, text)) >= 3:
                scores[p] = 1
        elif mode == "drawing":
            found = {homoglyphs(v.casefold()) for v in TAG.findall(text)}
            found.update(homoglyphs(a.casefold() + b) for a, b in DASHED.findall(text))
            drawings[p] = text
            if evidence.signal_candidate(query, tags, found, text, topical) and PART_CODE.findall(query.casefold())[
                0
            ] in PART_CODE.findall(text.casefold()):
                partial.append(p)
            if tags <= found:
                # The same wire tags can occur on a cable list and on the actual circuit.
                independent = {w for w in topical if w.isalpha() and len(w) >= 4}
                scores[p] = max(2, len(_support(independent, text)))
        elif mode == "schedule":
            if not SCHEDULE.search(text) or PART_CODE.findall(query.casefold())[0] not in PART_CODE.findall(text.casefold()):
                continue
            if tags:
                if (
                    tags <= set(DASHED.findall(text.casefold()))
                    and evidence.matches_unit(query, text, tags)
                    and text.count("|") >= 12
                ):
                    if len(hits := _support(topical, text)) >= 5:
                        scores[p] = len(hits)
                continue
            headings = [line for line in text.splitlines() if line.startswith("|") and NODE.search(line)]
            requested = set(ROMAN.findall(query))
            visible = set(ROMAN.findall(" ".join(headings)))
            if len(headings) == len(requested) and visible <= requested and len(_support(topical, text)) >= 5:
                scores[p] = 1
        elif text.count("|") >= (4 if mode == "alarm" else 6):
            if mode == "alarm":
                for row in text.splitlines():
                    if row.startswith("|") and sum(bool(BOUND.match(cell.strip())) for cell in row.split("|")) >= 2:
                        hits = _support(topical, row)
                        if len(hits) >= 2 and sum(t.isalpha() for t in hits) >= 2:
                            scores[p] = max(scores.get(p, 0), len(hits))
            else:
                heading = refs and refs[0] in evidence.captions(text)
                if heading and wrong_connection(query, text, refs[0]):
                    continue
                if (
                    heading
                    or (refs and refs[0] in TABLE.findall(text.casefold()))
                    or (not refs and values <= set(NUMBER.findall(text)))
                ):
                    if len(hits := _support(topical, text)) >= 4 and sum(t.isalpha() for t in hits) >= 3:
                        (captions if heading else scores)[p] = len(hits)
                    elif (
                        heading
                        and len(hits) >= 3
                        and evidence.TABLE_WORD.search(text)
                        and sheet_keys.row_tag_lead(query, text)
                    ):
                        row_leads.append(p)
    if captions:
        return _unique(captions)
    if len(row_leads) == 1:
        leads.append("row_key_lead")
        return row_leads[0]
    if mode == "drawing" and not scores:
        if len(partial) == 1:
            leads.append("signal_lead")
            return partial[0]
        if not partial:
            lead = evidence.register_lead(
                query, drawings, topical, DRAWING.findall(query)[0], PART_CODE.findall(query.casefold())[0], tags
            )
            if lead:
                leads.append("register_lead")
                return lead
    return _unique(scores)


CONNECTION_TYPE = re.compile(
    r"\b(?i:connection|\u0441\u043e\u0435\u0434\u0438\u043d\u0435\u043d\u0438\w*)\s+([A-Z\u0410-\u042f]{2,6})\b"
)


def wrong_connection(query, text, reference):
    """Check a stated connection family against the heading, never infer it from a row."""
    requested = CONNECTION_TYPE.findall(query)
    if len(requested) != 1:
        return False
    actual = {
        homoglyphs(tag.casefold())
        for line in text.splitlines()
        if reference in evidence.captions(line)
        for tag in CONNECTION_TYPE.findall(line)
    }
    return len(actual) == 1 and homoglyphs(requested[0].casefold()) not in actual


def caption_status(text, reference, query, named, code):
    """Retain missing captions and continuations as leads. Reject an explicit conflict."""
    numbered = {ref.casefold() for ref in evidence.captions(text)}
    if reference in numbered:
        if (len(named) == 1 and code not in named) or wrong_connection(query, text, reference):
            return "conflict"
        return "present"
    # A strong caption at the start of a line is enough to reject a different requested table even when the PDF text
    # layer lost every table rule. End markers and pages without a strong caption remain unconfirmed continuations.
    strong = set(evidence.SHEET_CAPTION.findall(text))
    if numbered and (strong or text.count("|") >= 6) and reference not in TABLE.findall(text.casefold()):
        return "conflict"
    return "unconfirmed"


def select(lib, query, rows, filters, named, lexical, anchors):
    if not lexical or len(query) > 600 or DATE.search(query) or PART.search(query) or len(named) > 1:
        return None, []
    ids = lexical[:200]
    if "adjacent" in anchors and not (len(named) == 1 and len(TABLE.findall(query)) == 1):
        return None, []
    if not anchors or set(anchors) <= {"caption", "title"}:
        if not PRINTED.search(query) and (
            short := evidence.short_source(
                lib, query, ids[0], filters, named, QUOTED.findall(query), TABLE.findall(query.casefold())
            )
        ):
            return "brief_sheet", short
        if not PRINTED.search(query) and not GRAPHIC.search(query):
            if match := sheet_keys.locate(
                lib, query, ids, filters, named, TABLE.findall(query.casefold()), CATALOG.search(query)
            ):
                return match
    if not anchors and not (PRINTED.search(query) or TABLE.search(query) or QUOTED.search(query)):
        from assistant_x.search import manual_passage

        if found := manual_passage.find(lib, query, ids, filters, named):
            return "volume_passage", found
    tags = set()
    if named:
        code = named[0]
        if PRINTED.search(query):
            mode = "folio"
        elif TABLE.search(query) or TABULAR.search(query):
            mode = "table"
        elif not anchors and evidence.ORDER.search(query):
            mode = "order"
        elif evidence.TABLE_WORD.search(query) and not anchors:
            mode = "continuation"
        elif ALARMS.search(query) and not anchors:
            mode = "alarm"
        else:
            return None, []
    elif (GRAPHIC.search(query) or (SCHEDULE.search(query) and evidence.RANGE.search(query))) and set(anchors) <= {"title"}:
        if not (source := _drawing_title(lib, query, ids, filters)):
            return None, []
        code, tags = source
        if isinstance(tags, tuple):
            mode, tags = tags
        else:
            mode = "drawing" if DRAWING.search(query) else "schedule"
    elif (
        len(refs := TABLE.findall(query.casefold())) == 1
        and not PRINTED.search(query)
        and not CATALOG.search(query)
        and (volumes := sheet_keys.titled_table(lib, ids, filters, query))
    ):
        return sheet_keys.caption_hit(lib, query, volumes, refs[0])
    elif not anchors and (qualified := evidence.qualified_title(lib, ids, filters, query, QUOTED.findall(query), CATALOG)):
        code, mode = qualified
    elif not anchors and CATALOG.search(query) and len(names := QUOTED.findall(query)) == 1:
        # A shortened catalog name is only a lead. Require the top lexical page and strong topic evidence.
        lead = rows.get(ids[0])
        if not lead or lead["kind"] != "text" or not lead.get("page") or not names[0].isalpha():
            return None, []
        code = lead["code"]
        mode = "catalog"
    else:
        return None, []
    clause, args = lib._filter_sql(**filters)
    doc = lib.con.execute(
        f"SELECT d.title,d.year FROM docs d WHERE d.code=? AND d.pages BETWEEN 7 AND 320 {clause}", [code, *args]
    ).fetchone()
    if not doc:
        return None, []
    title = doc[0] or ""
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", query))
    publication_years = years - {ref[-4:] for ref in evidence.SPEC.findall(query)} if mode == "spec" else years
    if publication_years - {str(doc[1]), *re.findall(r"\b(?:19|20)\d{2}\b", title)}:
        return None, []
    terms = _words(query)
    topical = terms - _support(terms, title) - years
    if mode == "catalog":
        name = names[0].casefold()
        if not CATALOG.search(title) or not any(
            name.endswith(s) and len(s) < len(name) for s in re.findall(r"\b[^\W\d_]{6,}\b", title.casefold())
        ):
            return None, []
        if any(r["code"] != code and name in (r.get("title") or "").casefold() for r in rows.values()):
            return None, []
        body = lib.page_text(code, lead["page"]) or ""
        if body.count("|") < 6 or len(_support(topical, body)) < 7:
            return None, []
        return "catalog_lead", [ids[0]]
    if mode == "continuation":
        bodies = {
            p: text
            for p, text in lib.con.execute("SELECT page,substr(text,1,16000) FROM pages WHERE code=?", [code])
            if text
        }
        pair = evidence.continued(bodies, topical)
        if pair:
            chunks = dict(
                lib.con.execute(
                    "SELECT page,min(id) FROM chunks WHERE code=? AND page IN (?,?) AND kind='text' GROUP BY page",
                    [code, *pair],
                )
            )
            if len(chunks) == 2:
                return "continued_sheet", [chunks[p] for p in pair]
        return None, []
    leads = []
    page = _locate(lib, code, query, topical, tags, mode, leads)
    if (
        not page
        and mode == "table"
        and named
        and len(refs := TABLE.findall(query.casefold())) == 1
        and refs[0].startswith("\u0431.")
    ):
        bodies = {
            p: text
            for p, text in lib.con.execute("SELECT page,substr(text,1,16000) FROM pages WHERE code=?", [code])
            if text
        }
        page = evidence.appendix_lead(bodies, refs[0], topical)
        leads.append("appendix_lead")
    if page:
        hit = lib.con.execute(
            "SELECT id FROM chunks WHERE code=? AND page=? AND kind='text' ORDER BY id LIMIT 1", [code, page]
        ).fetchone()
        if hit:
            return (leads[0] if leads else mode + "_sheet"), [hit[0]]
    return None, []
