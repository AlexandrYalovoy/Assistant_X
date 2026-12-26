# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The key norms of the library: for the typical design topics of a profile (key_topics.json: the words of a
question, the searches, what a page must show), the pages of the norms that answer them, verified on their text, in
the order of the hierarchy of documents. search_library puts the key norms of the topic of a question first: the
governing standard of a design question is found even when its table is far from the words of the question by
meaning (the velocity table of GOST R 58367 for "how to choose the diameter of a gas pipeline").

    assistant-x key-norms --refresh  build index/key_norms.json of the workspace anew (searches, verifies, writes)
    assistant-x key-norms --show     the topics and their pages

After every build of the search base (an intake applied, a base package installed or updated, documents taken out)
update() brings the list up to date without a search: the entries of documents gone or changed are dropped, the pages
of new or changed norms are verified against every topic by the same rule; "seen" keeps the sha of the card of every
norm verified. New topics are a deliberate step (key_topics.json of the profile), never automatic.

index/key_norms.json is library data: a base package carries it (its codes remapped on install).
Every entry was verified: its page has the words of the topic and a value (a number with its unit, a table row);
its evidence is the quote of the page. The others are dropped and counted."""

import argparse, datetime, json, os, re, sys

from assistant_x.server import quotes

FILE = "key_norms.json"
PER_TOPIC = 5  # verified pages kept for a topic
PER_DOC = 2  # of one document
MAX_LEVEL = 8  # the organization standards and higher: methodical documents and books are not key norms
FIRST = 4  # key norm pages put first in an answer
FIRST_DOC = 2  # of one document
CANDIDATES = 20  # pages of shelf N looked at per search of a topic


def topics_of(cfg):
    """The topics of the profile of the workspace ([] when the profile has none)."""
    from assistant_x.core import config

    p = config.profile_file("key_topics.json", {"profile": cfg.get("profile")})
    return json.loads(p.read_text(encoding="utf-8"))["topics"] if p else []


def path_of(cfg):
    return os.path.join(os.path.dirname(cfg["catalog"]), FILE)


def words(text):
    """The words of a text in lower case, the Cyrillic yo read as ye (the stems of the topics are written without it)."""
    return quotes.WORD.findall((text or "").lower().replace(chr(0x451), chr(0x435)))


def has(groups, ws):
    """Does every group have a stem that starts one of the words ws?"""
    return all(any(any(w.startswith(s) for w in ws) for s in g) for g in groups)


def _excerpt(text, kind, full, value):
    if len(full) > quotes.QUOTE_CHARS:
        return ""
    if quotes.cached_on_page(text, full):
        return full
    if kind == "text":
        # Formatting removed for topic matching can be part of a variable or a mark next to the value.
        # Keep the original sentence, including its formatting, only if the value itself still matches.
        for line in text.splitlines():
            if line.lstrip().startswith("|"):
                continue
            for sentence in quotes.SENTENCE.split(line.strip()):
                if len(sentence) <= quotes.QUOTE_CHARS and quotes.clean(sentence) == full:
                    if value.search(sentence) and quotes.cached_on_page(text, sentence):
                        return sentence
    return ""


def evidence(topic, text):
    """The quote of a page that proves the topic: the sentence or table row with a value (topic["value"]) and the most
    words of the topic's searches; "" when the page shows no value or lacks the words of the topic."""
    ws = words(text)
    if not has(topic["verify"], ws) or not has(topic["ask"], ws):  # the object of the topic too, not only its value
        return ""
    value = re.compile(topic["value"], re.I)
    want = quotes.stems(" ".join(topic["queries"]))
    best, score = "", -1.0
    for kind, unit, header in quotes.units(text):
        if not value.search(unit):
            continue
        full = f"{header}: {unit}" if kind == "row" and header else unit
        if not has(topic["verify"], words(full)):  # the value must be of the topic, not one elsewhere on the page
            continue
        sc = len(quotes.found(want, full)) + (0.5 if kind == "row" else 0)
        # Never turn a clipped sentence, partial value or truncated row into a stored quotation.
        # A lower-ranked complete extract can still support this topic.
        if sc > score and (excerpt := _excerpt(text, kind, full, value)):
            best, score = excerpt, sc
    return best if score > 0 else ""


def _profile_key(cfg, topics):
    import hashlib

    spec = json.dumps([2, cfg.get("profile"), topics], sort_keys=True, default=str)
    return hashlib.sha256(spec.encode()).hexdigest()


def _fingerprint(profile_key, card, text):
    import hashlib

    return hashlib.sha256(f"{profile_key}:{card}:{text}".encode()).hexdigest()


def build(lib, topics, say=print):
    """{topics: [{id, name, ask, entries: [{code, designation, title, level, pdf_page, quote}]}], verified, dropped}.
    The norms of a supplement jurisdiction (American, European… of the profile) are no key norms: the key norms are
    the ones that govern."""
    from assistant_x.search import jurisdiction

    jur = jurisdiction.load(lib.cfg.get("profile"))
    out, verified, dropped = [], 0, 0
    for t in topics:
        seen, entries, per_doc = set(), [], {}
        for q in t["queries"]:
            for r in lib.search(q, k=CANDIDATES, sections=["N"]):
                at = (r["code"], r["page"])
                if at in seen or r.get("kind") == "card" or (r.get("level") or 99) > MAX_LEVEL:
                    continue
                if jur and jur.of(r) in jur.extra:
                    continue
                seen.add(at)
                row = lib.con.execute("SELECT text FROM pages WHERE code=? AND page=?", at).fetchone()
                quote = evidence(t, row[0] if row else "")
                if not quote:
                    dropped += 1
                    continue
                verified += 1
                if per_doc.get(r["code"], 0) >= PER_DOC:
                    continue
                per_doc[r["code"]] = per_doc.get(r["code"], 0) + 1
                doc = lib.con.execute("SELECT designation, title FROM docs WHERE code=?", (r["code"],)).fetchone()
                entries.append(
                    dict(
                        code=r["code"],
                        designation=(doc[0] or "").split(" / ")[-1] if doc else "",
                        title=doc[1] if doc else r.get("title", ""),
                        level=r.get("level"),
                        pdf_page=r["page"],
                        quote=quote,
                    )
                )
        entries.sort(key=lambda e: e["level"] if e["level"] is not None else 99)  # stable: the search order in a level
        out.append(dict(id=t["id"], name=t["name"], ask=t["ask"], entries=entries[:PER_TOPIC]))
        say(f"{t['id']}: {len(entries[:PER_TOPIC])} pages ({', '.join(e['code'] for e in entries[:PER_TOPIC])})")
    profile_key = _profile_key(lib.cfg, topics)
    seen = {
        c: _fingerprint(profile_key, s, t)
        for c, s, t in lib.con.execute("SELECT code,card_sha,text_sha FROM docs WHERE code LIKE 'N-%'")
    }
    return dict(
        version=1,
        built=datetime.date.today().isoformat(),
        topics=out,
        verified=verified,
        dropped=dropped,
        seen=seen,
    )


def update(cfg, db=None, say=print):
    """The key norms after a build of the search base, without a search: (added, dropped), or None when the profile
    has no topics or the file cannot be read (left alone). A library without the file (a new or updated install that
    never ran --refresh) gets one: every norm of the base is verified against the topics as a new one. The entries of documents no longer in the base, or whose card changed
    (a new edition under its code, a card corrected), are dropped; the pages of the norms not seen yet (new or changed)
    are verified against every topic (evidence: the words of the topic and its value in one line), the best page of a
    document for a topic kept; a topic keeps PER_TOPIC pages, the highest level first. A list built before "seen"
    existed takes the norms of the base as seen (assistant-x key-norms --refresh verifies them all)."""
    from assistant_x.core import config, hierarchy
    from assistant_x.core.common import connect
    from assistant_x.search import jurisdiction

    data, topics = read(path_of(cfg)), topics_of(cfg)
    if not topics or (data is None and os.path.exists(path_of(cfg))):
        return None
    if not data:  # no list yet: built here from the pages of the norms, "seen" empty so that every norm is verified
        data = dict(version=1, built=datetime.date.today().isoformat(), topics=[], verified=0, dropped=0, seen={})
    con = connect(db or cfg["db"], readonly=True)
    try:
        profile_key = _profile_key(cfg, topics)
        docs = {
            r[0]: (r[0], _fingerprint(profile_key, r[1], r[5]), r[2], r[3], r[4])
            for r in con.execute(
                "SELECT code, card_sha, designation, title, json_extract(card, '$.doc.jurisdiction'),text_sha FROM docs "
                "WHERE code LIKE 'N-%'"
            )
        }
        seen = data.get("seen")
        if seen is None:
            seen = {c: r[1] for c, r in docs.items()}
        gone = {c for c in seen if c not in docs or (docs[c][1] or "") != seen[c]}
        prof = config.profile_dir(cfg.get("profile")) if cfg.get("profile") else None
        hier = hierarchy.load(cfg.get("workspace"), prof)
        jur = jurisdiction.load(cfg.get("profile"))
        # Fingerprints cover the sources, not excerpts made by earlier versions. Preserve other
        # verified topics of the same unchanged document, including those imported from a package.
        dropped, retry = 0, set()
        for t in data.get("topics", []):
            keep = []
            for e in t.get("entries", []):
                if e["code"] not in docs or e["code"] in gone:
                    continue
                if _problem(con, e):
                    retry.add(e["code"])
                else:
                    keep.append(e)
            dropped += len(t.get("entries", [])) - len(keep)
            t["entries"] = keep
        fresh = [c for c, r in docs.items() if seen.get(c) != (r[1] or "") or c in retry]
        added = 0
        by_id = {t["id"]: t for t in data.get("topics", [])}
        for code in fresh:
            _, sha, designation, title, field = docs[code]
            level = hier.rank(designation, title, code)
            row = {"designation": designation, "title": title, "jurisdiction": field or ""}
            if level > MAX_LEVEL or (jur and jur.of(row) in jur.extra):
                seen[code] = sha or ""
                continue
            pages = [(p, t, words(t)) for p, t in con.execute("SELECT page, text FROM pages WHERE code=?", (code,))]
            for topic in topics:
                best = None
                for page, text, ws in pages:
                    if not (has(topic["verify"], ws) and has(topic["ask"], ws)):
                        continue
                    quote = evidence(topic, text)
                    score = len(quotes.found(quotes.stems(" ".join(topic["queries"])), quote)) if quote else 0
                    if quote and (best is None or score > best[0]):
                        best = (score, page, quote)
                if not best:
                    continue
                t = by_id.setdefault(topic["id"], dict(id=topic["id"], name=topic["name"], ask=topic["ask"], entries=[]))
                if not any(e["code"] == code for e in t["entries"]):
                    t["entries"].append(
                        dict(
                            code=code,
                            designation=(designation or "").split(" / ")[-1],
                            title=title,
                            level=level,
                            pdf_page=best[1],
                            quote=best[2],
                        )
                    )
                    added += 1
            seen[code] = sha or ""
        for c in [c for c in seen if c not in docs]:
            del seen[c]
        for t in by_id.values():
            t["entries"] = sorted(t["entries"], key=lambda e: e["level"] if e.get("level") is not None else 99)
            t["entries"] = t["entries"][:PER_TOPIC]
        data["topics"], data["seen"] = list(by_id.values()), seen
    finally:
        con.close()
    write(path_of(cfg), data)
    say(f"Key norms: +{added}, -{dropped} (assistant-x key-norms --show lists them).")
    return added, dropped


def _problem(con, entry, topic=None):
    row = con.execute("SELECT text FROM pages WHERE code=? AND page=?", (entry["code"], entry["pdf_page"])).fetchone()
    if row is None:
        return "is not in the base"
    if not quotes.cached_on_page(row[0], entry.get("quote", "")):
        return "no longer contains the quoted extract"
    # Imported topic keywords can differ from the local profile. Report that separately from source drift.
    if topic and not has(topic.get("ask") or [], words(row[0])):
        return "no longer has the words of the topic"
    return ""


def check(cfg, con):
    """[warnings] of index/key_norms.json against the base: a code not in it, a page it lacks, a quote no longer on
    its page; [] when the library has no key norms."""
    data = read(path_of(cfg))
    if not data:
        return []
    out = []
    for t in data.get("topics", []):
        for e in t.get("entries", []):
            if reason := _problem(con, e, t):
                out.append(f"key norms, {t['id']}: {e['code']} PDF {e['pdf_page']} {reason}")
    return out


_cache = {}


def load(cfg):
    """The key norms of the workspace ({} when none), read again when the file changes."""
    p = path_of(cfg)
    try:
        st = os.stat(p)
        stamp = (st.st_mtime_ns, st.st_size)  # two writes within one tick of the clock differ by their size
    except OSError:
        return {}
    if _cache.get(p, (None,))[0] != stamp:
        try:
            data = json.loads(open(p, encoding="utf-8").read())
            # Runtime topic rules refine cached evidence without requiring an operating-index rebuild.
            profile = {t["id"]: t for t in topics_of(cfg)}
            for topic in data.get("topics", []):
                source = profile.get(topic.get("id"), {})
                if "quote_conflicts" in source:
                    topic["quote_conflicts"] = source["quote_conflicts"]
                if "coverage_queries" in source:
                    topic["coverage_queries"] = source["coverage_queries"]
            _cache[p] = (stamp, data)
        except (OSError, ValueError):
            _cache[p] = (stamp, {})
    return _cache[p][1]


def asks(groups, ws):
    """Is a question of a topic: every group of its 'ask' in the words ws, or, for a topic of three groups or more,
    all but the last (the object or the place: a pipeline, a site) — a small model rewords the question of the user
    and drops that word; what is asked and of what medium (a velocity of gas, not of oil) must stay."""
    hit = [any(any(w.startswith(s) for w in ws) for s in g) for g in groups]
    return all(hit) or (len(groups) >= 3 and all(hit[:-1]))


def match(data, query):
    """The topics of the key norms a question is about (asks)."""
    ws = words(query)
    return [t for t in (data or {}).get("topics", []) if t.get("entries") and asks(t["ask"], ws)]


def quote_conflict(topic, entry, query_words):
    """Reject a key quote about another medium, but only when the topic declares that explicit conflict."""
    quote_words = words(entry.get("quote") or "")
    title_words = words(entry.get("title") or "")
    for rule in topic.get("quote_conflicts", []):
        unless = rule.get("unless") or []
        title_unless = rule.get("title_unless") or []
        if title_unless and has(title_unless, title_words):
            continue
        if (
            has(rule.get("query") or [], query_words)
            and has(rule.get("quote") or [], quote_words)
            and (not unless or not has(unless, quote_words))
        ):
            return True
    return False


def medium_conflict(data, query, text, title=""):
    """Apply a matched topic's explicit quote-medium conflict to an ordinary search fragment too."""
    ws = words(query)
    return any(quote_conflict(t, {"quote": text, "title": title}, ws) for t in match(data, query))


def supplemental_queries(data, query):
    """Topic-specific complementary searches for a complete engineering evidence bundle."""
    out = []
    for topic in match(data, query):
        out.extend(topic.get("coverage_queries") or [])
    return list(dict.fromkeys(out))


def entries_for(data, query, n=FIRST):
    """The key norm pages most relevant to the question, n at most, no page twice and FIRST_DOC pages of one document.
    Specific evidence wins; hierarchy and topic fit break ties instead of displacing a closer method automatically."""
    got, seen, evidence_seen, ws = [], set(), set(), words(query)
    want = quotes.stems(query)
    for t in match(data, query):
        fit = sum(1 for g in t["ask"] for s in g if any(w.startswith(s) for w in ws))  # the words of the question
        for e in t["entries"]:
            signature = quotes.clean(e.get("quote") or "")
            duplicate = (e["code"], e["pdf_page"]) in seen or (e["code"][:7], signature) in evidence_seen
            if duplicate or quote_conflict(t, e, ws):
                continue
            seen.add((e["code"], e["pdf_page"]))
            if signature:
                evidence_seen.add((e["code"][:7], signature))
            text = " ".join(e.get(key) or "" for key in ("quote", "title", "designation"))
            got.append((e, fit, len(quotes.found(want, text))))
    got = [
        e
        for e, _, _ in sorted(
            got,
            key=lambda x: (-x[2], x[0]["level"] if x[0].get("level") is not None else 99, -x[1]),
        )
    ]
    out, per = [], {}
    for e in got:
        if per.get(e["code"], 0) < FIRST_DOC:
            per[e["code"]] = per.get(e["code"], 0) + 1
            out.append(e)
    return out[:n]


def read(path):
    try:
        return json.loads(open(path, encoding="utf-8").read())
    except (OSError, ValueError):
        return None


def write(path, data):
    path = str(path)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)
    _cache.pop(path, None)


def merge(own, other, skip=()):
    """The key norms of a library and of a package together: a topic of both keeps the pages of both (no page twice,
    the highest level first, PER_TOPIC * 2 at most); skip: codes of the package not installed."""
    topics = {t["id"]: dict(t, entries=list(t.get("entries", []))) for t in own.get("topics", [])}
    for t in other.get("topics", []):
        es = [e for e in t.get("entries", []) if e["code"] not in skip]
        if t["id"] not in topics:
            topics[t["id"]] = dict(t, entries=[])
        have = {(e["code"], e["pdf_page"]) for e in topics[t["id"]]["entries"]}
        topics[t["id"]]["entries"] += [e for e in es if (e["code"], e["pdf_page"]) not in have]
    for t in topics.values():
        t["entries"] = sorted(t["entries"], key=lambda e: e["level"] if e.get("level") is not None else 99)
        t["entries"] = t["entries"][: PER_TOPIC * 2]
    return dict(other or own, topics=list(topics.values()))


def remap(data, codes):
    """The key norms with the codes renamed by an install ({old: new}); merge() leaves out the ones not installed."""
    out = dict(data, topics=[])
    for t in data.get("topics", []):
        es = [dict(e, code=codes.get(e["code"], e["code"])) for e in t.get("entries", [])]
        out["topics"].append(dict(t, entries=es))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="assistant-x key-norms", description=__doc__.split("\n\n")[0])
    ap.add_argument("--show", action="store_true", help="the topics and their pages")
    ap.add_argument("--refresh", action="store_true", help="build the list anew (the default)")
    a = ap.parse_args(argv)
    from assistant_x.core.common import load_config
    from assistant_x.search.retrieval import Library

    cfg = load_config()
    if a.show:
        data = load(cfg)
        for t in data.get("topics", []):
            print(f"{t['id']}: " + "; ".join(f"{e['code']} p.{e['pdf_page']}" for e in t["entries"]))
        return 0
    topics = topics_of(cfg)
    if not topics:
        print("The profile of this workspace has no key topics (key_topics.json).")
        return 0
    lib = Library(cfg)
    lib.warm_up()
    data = build(lib, topics)
    p = path_of(cfg)
    write(p, data)
    n = sum(len(t["entries"]) for t in data["topics"])
    print(f"Written {p}: {len(data['topics'])} topics, {n} pages ({data['verified']} verified, {data['dropped']} dropped).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
