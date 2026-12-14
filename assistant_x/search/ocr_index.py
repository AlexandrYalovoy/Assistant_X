# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""An opt-in FTS5 index of OCR candidates for a specific search snapshot. Never write the primary base."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from assistant_x.core import common, lock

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
    terms = [f'stem:"{word}"' for word in words if len(word) > 1]
    terms.extend(f'exact:"{token}"' for token in exact)
    return " OR ".join(terms)


def lookup(base, db_path, path, query):
    """Open the private index read-only. A test snapshot cannot affect a different production database."""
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
        return con.execute(
            """SELECT r.rowid,r.* FROM lookup f JOIN readings r ON r.rowid=f.rowid
                              WHERE lookup MATCH ? ORDER BY bm25(lookup),r.rowid LIMIT 60""",
            (terms,),
        ).fetchall()


def main(argv=None):
    from assistant_x.intake.tools.ocr_review_find import pages

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("folders", nargs="+", type=Path)
    args = p.parse_args(argv)
    db = common.load_config()["db"]
    with lock.heavy_task("Build isolated OCR search index"):
        print(build(db, args.output, (page for folder in args.folders for page in pages(folder))), "review pages")


if __name__ == "__main__":
    main()
