# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""An opt-in FTS5 index of OCR candidates for a specific search snapshot. Never write the primary base."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from assistant_x.core import common, lock, ocr_checkpoints

VERSION = 1


def checksum(text):
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def identity(base, path):
    return (str(Path(path).resolve()), common.meta(base, "updated", ""), VERSION)


def readings(page):
    """Keep alternatives separate. CPU crops do not form a new table or a new reading order."""
    if page["status"] not in ("checked", "no_checks"):
        raise ValueError("Incomplete OCR checkpoint")
    gpu = "\n".join(row["text"] for row in page["gpu"]["lines"] if row["text"].strip())
    candidates = []
    for check in page["checks"]:
        for name, value in (("cpu_crop", check.get("cpu")), ("gpu_crop", check.get("decimal_check", {}).get("text"))):
            if value:
                candidates.append(dict(source=name, text=value, box=check["box"]))
    return gpu, candidates


def populate(base, db_path, con, pages):
    con.executescript("""
        CREATE TABLE snapshot(path TEXT, updated TEXT, version INTEGER);
        CREATE TABLE readings(code TEXT, page INTEGER, original TEXT, pdf TEXT, gpu TEXT, checks TEXT,
                              PRIMARY KEY(code,page));
        CREATE VIRTUAL TABLE lookup USING fts5(stem,exact);
    """)
    con.execute("INSERT INTO snapshot VALUES (?,?,?)", identity(base, db_path))
    count = 0
    for p in pages:
        key = p["source"]
        code, number = key["code"], key["page"]
        current = base.execute(
            """SELECT p.text,d.title FROM pages p JOIN docs d USING(code)
                                WHERE p.code=? AND p.page=?""",
            (code, number),
        ).fetchone()
        if not current or (current[0] or "").strip() != p["indexed"].strip():
            raise ValueError(f"Index text mismatch for {code} page {number}")
        gpu, checks = readings(p)
        if not gpu and not checks:
            continue
        packed = json.dumps(checks, ensure_ascii=False)
        cur = con.execute(
            "INSERT INTO readings VALUES(?,?,?,?,?,?)", (code, number, checksum(current[0] or ""), key["pdf"], gpu, packed)
        )
        # The title helps tie the hit to a document. The primary page remains the only quote source.
        text = "\n".join([current[1] or "", gpu, *(c["text"] for c in checks)])
        con.execute(
            "INSERT INTO lookup(rowid,stem,exact) VALUES(?,?,?)",
            (cur.lastrowid, common.stem_text(text), " ".join(common.exact_tokens(text))),
        )
        count += 1
    if not count:
        raise ValueError("No searchable review pages")
    con.commit()
    return count


def build(db_path, output, pages):
    """Use a new destination only. An incomplete build has no committed snapshot row."""
    db_path = Path(db_path).resolve(strict=True)
    output = Path(output)
    if output.suffix != ".sqlite":
        raise ValueError("Use a new .sqlite file")
    with output.open("xb"):
        pass
    with closing(common.connect(str(db_path), readonly=True)) as base, closing(sqlite3.connect(output)) as con:
        base.execute("BEGIN")
        return populate(base, db_path, con, pages)


def query_terms(query):
    words = list(dict.fromkeys(common.tokens(query, drop_stop=True)))[:48]
    exact = list(dict.fromkeys(t for t in common.exact_tokens(query) if any(c.isdigit() for c in t)))[:16]
    for phrase in common.unit_phrases(query):
        token = " ".join(phrase)
        if len(exact) < 16 and token not in exact:
            exact.append(token)
    terms = [f'stem:"{word}"' for word in words if len(word) > 1]
    terms.extend(f'exact:"{token}"' for token in exact)
    return " OR ".join(terms)


def lookup(base, db_path, path, query):
    """Open the private index read-only. A test snapshot cannot affect a different production database."""
    from assistant_x.search import review_rank

    terms = query_terms(query)
    if not terms:
        return []
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError("Expected an absolute review index path")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as con:
        con.execute("PRAGMA trusted_schema=OFF")
        if con.execute("SELECT * FROM snapshot").fetchone() != identity(base, db_path):
            raise ValueError("Review snapshot changed")
        con.row_factory = sqlite3.Row
        sql = """SELECT r.rowid,r.* FROM lookup f JOIN readings r ON r.rowid=f.rowid
                 WHERE lookup MATCH ? ORDER BY bm25(lookup),r.rowid LIMIT ?"""
        hits = con.execute(sql, (terms, 60)).fetchall()
        if extra := review_rank.narrow(query):
            anchor, rest = extra
            body = query_terms(rest)
            if body:
                seen = {r["rowid"] for r in hits}
                more = con.execute(sql, (f"{anchor} AND ({body})", 128))
                hits.extend(r for r in more if r["rowid"] not in seen)
        return hits


def focus(text, terms, n=1200):
    """Choose a contiguous window without changing the reading or assembling new sentences."""
    if len(text) <= n:
        return text
    starts = list(range(0, len(text) - n, max(n // 2, 1))) + [len(text) - n]
    best = max(starts, key=lambda i: len(terms.intersection(common.tokens(text[i : i + n]))))
    return text[best : best + n]


def candidates(lib, path, query, filters):
    """Apply the primary library's visibility filters before returning any OCR reading."""
    from assistant_x.search import review_rank
    from assistant_x.search.retrieval import DOC_SQL, QUALITY_SQL, PAGE_SQL

    terms = set(common.tokens(query, drop_stop=True))
    sql, args = lib._filter_sql(**filters)
    eligible = []
    for hit in lookup(lib.con, lib.cfg["db"], path, query):
        r = lib.con.execute(
            f"""SELECT d.code,p.page,p.text,d.title,d.section,d.year,d.page_offset,
                            {DOC_SQL},{QUALITY_SQL},{PAGE_SQL}
                            FROM docs d JOIN pages p ON p.code=d.code WHERE d.code=? AND p.page=? {sql}""",
            [hit["code"], hit["page"], *args],
        ).fetchone()
        if r is None or checksum(r["text"] or "") != hit["original"]:
            continue
        gpu = hit["gpu"]
        if not isinstance(gpu, str) or len(gpu) > 80000:
            raise ValueError("Invalid OCR reading")
        eligible.append((r, hit))
    anchors = review_rank.choose(query, ((r, hit["gpu"]) for r, hit in eligible))
    eligible.sort(key=lambda pair: (pair[0]["code"], pair[0]["page"]) not in anchors)
    result = []
    for r, hit in eligible:
        checks = json.loads(hit["checks"])
        gpu = hit["gpu"]
        if not isinstance(checks, list) or len(checks) > 12:
            raise ValueError("Invalid OCR reading")
        variants = []
        for item in checks:
            source, text, box = item["source"], item["text"], item["box"]
            if (
                source not in ("cpu_crop", "gpu_crop")
                or not isinstance(text, str)
                or len(box) != 4
                or any(type(x) != int for x in box)
            ):
                raise ValueError("Invalid OCR crop")
            variants.append(dict(source=source, text=text[:300], box=box))
        alternatives = gpu + "\n" + "\n".join(x["text"] for x in variants)
        overlap = terms.intersection(common.tokens(alternatives))
        if len(overlap) < min(2, len(terms)) or not overlap:
            continue
        variants.sort(key=lambda x: -len(terms.intersection(common.tokens(x["text"]))))
        gpu_excerpt = focus(gpu, terms)
        evidence = dict(
            status="unverified",
            pdf_sha256=hit["pdf"],
            gpu=gpu_excerpt,
            crops=variants[:2],
            truncated=gpu_excerpt != gpu or len(variants) > 2,
        )
        row = dict(
            r,
            id=-int(hit["rowid"]),
            kind="text",
            heading="",
            text=focus(r["text"] or "", terms),
            model_src=focus(alternatives, terms),
            ocr_review=evidence,
            anchor=anchors.get((r["code"], r["page"])),
        )
        result.append(row)
        if len(result) >= 12:
            break
    return result


def augment(lib, path, query, filters, order, rows, fused, stats, rrf_k):
    """Add a retrieval channel, not a replacement page. Fail closed on any stale or damaged index."""
    try:
        additions = candidates(lib, path, query, filters)
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, IndexError):
        stats["ocr_review"] = "unavailable"
        return
    stats["ocr_review"] = len(additions)
    for rank, row in enumerate(additions):
        weight = 1 / (rrf_k + rank)
        if row["anchor"]:
            # A structural match can outrank a generic two-channel hit.
            weight += 2 / rrf_k
            stats.setdefault("source_anchors", []).append(row["anchor"])
        matches = [
            i
            for i in order
            if rows[i]["kind"] == "text" and (rows[i]["code"], rows[i]["page"]) == (row["code"], row["page"])
        ]
        if matches:
            for i in matches:
                rows[i]["ocr_review"] = row["ocr_review"]
            best = matches[0]
            if row["anchor"]:
                rows[best]["anchor"] = row["anchor"]
            fused[best] += weight
        else:
            key = row["id"]
            rows[key] = row
            fused[key] = weight
            order.append(key)


def leading_sources(order, rows):
    """Keep a cue only if the page also made the leading two text pages after quality penalties."""
    pages = {}
    for cid in order:
        row = rows[cid]
        if row["kind"] == "text":
            pages.setdefault((row["code"], row["page"]), cid)
            if len(pages) == 2:
                break
    return [i for i in pages.values() if rows[i].get("anchor")]


def skip_reason(query, order, rows, channels, sources, named):
    """Opt-in two-page context only. Require independent support for the leading text page."""
    if len(channels) != 2 or not all(channels) or not order or len(named) > 1:
        return None
    lead = rows[order[0]]
    if lead["kind"] != "text" or not lead.get("page") or (named and lead["code"] not in named):
        return None
    if any({"garbled", "doubled"} & set((rows[i].get("page_flags") or "").split(",")) for i in sources or order[:1]):
        return None
    if len(sources) == 2 and sources[0] == order[0]:
        other = rows[sources[1]]
        if lead["code"] == other["code"] and abs(lead["page"] - other["page"]) == 1:
            return "linked_pages"
    if sources and sources != [order[0]]:
        return None
    # A single title or a coincidentally matching reference number is not sufficient.
    for ids in channels:
        top = rows.get(ids[0])
        if not top or top["kind"] != "text" or (top["code"], top["page"]) != (lead["code"], lead["page"]):
            return None
    terms = {word for word in common.tokens(query, drop_stop=True) if len(word) >= 4 and word.isalpha()}
    if len(terms.intersection(common.tokens(lead["text"]))) >= 3:
        return "page_agreement"
    return None


def bounded(evidence, limit):
    """Count every character sent to the answer model, including crop readings."""
    gpu = evidence["gpu"][:limit]
    remaining = limit - len(gpu)
    crops = []
    for row in evidence["crops"]:
        if len(row["text"]) <= remaining:
            crops.append(row)
            remaining -= len(row["text"])
    cut = len(crops) < len(evidence["crops"]) or gpu != evidence["gpu"]
    return dict(evidence, gpu=gpu, crops=crops, truncated=evidence["truncated"] or cut), limit - remaining


def reserve_pages(query, hits, stats):
    """Leave two source pages visible when generic topic norms would consume the answer budget."""
    from assistant_x.core import lang
    from assistant_x.search.bookmap import REF_RX
    from assistant_x.search.retrieval import QUOTED_RX

    if not (
        stats.get("primary_cue")
        or any(cue in ("double_footnote", "catalog_sizes", "catalog_table") for cue in stats.get("source_anchors", ()))
        or any(m.start() == 0 or not query[m.start() - 1].isalnum() for m in REF_RX.finditer(query))
        or re.search(rf"\b(?:{lang.alt('page_words')})\s*\d+", query, re.I)
        or any(len(common.tokens(m[1])) >= 2 for m in QUOTED_RX.finditer(query))
        or any(re.fullmatch(r"[^\W\d_]+-\d+(?:[.-]\d+)+", word) for word in common.exact_tokens(query))
    ):
        return []
    pages = {}
    for item in hits:
        if item.get("page") and item.get("kind") not in ("card", "card_q"):
            pages.setdefault((item["code"], item["page"]), item)
        if len(pages) == 2:
            break
    stats["reserved_source_pages"] = len(pages)
    return list(pages.values())


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("folders", nargs="+", type=Path)
    args = p.parse_args(argv)
    db = common.load_config()["db"]
    with lock.heavy_task("Build isolated OCR search index"):
        pages = (page for folder in args.folders for page in ocr_checkpoints.pages(folder))
        print(build(db, args.output, pages), "review pages")


if __name__ == "__main__":
    main()
