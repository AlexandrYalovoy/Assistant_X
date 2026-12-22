# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare the searchable inventory to the inputs of a full build without creating a candidate."""

from contextlib import closing
import hashlib, json, os, shutil, sqlite3
from pathlib import Path

from assistant_x.core import common
from assistant_x.search import build_index, check_index

PLAN_KEY = "full_build_plan"


def _active(cfg):
    """Read the active generation and the searchable rows in one transaction."""
    if not os.path.isfile(cfg["db"]):
        return {}, {}, 0
    # Do not fall back to immutable mode on a lock error: the WAL may contain newer document rows.
    uri = Path(cfg["db"]).absolute().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=common.BUSY_S)) as con:
        con.execute("BEGIN")
        current = {r[0]: tuple(r[1:]) for r in con.execute("SELECT code,card_sha,text_sha,pages FROM docs")}
        vector = Path(common.vectors_path(cfg, con))
        dim = common.meta(con, "dim")
        size = vector.stat().st_size if vector.is_file() and dim else 0
        return current, {"updated": common.meta(con, "updated"), "vectors": vector.name, "dim": dim}, size


def inventory(cfg):
    """Use the builder's own part expansion and text hashes, including the page metadata sidecars."""
    cards = build_index.load_cards(cfg["cards_dir"])
    rows = {}
    sparse = blank = 0
    for card, digest in cards.values():
        for item in build_index.doc_rows(card, digest, cfg):
            code = item["code"]
            if code in rows:
                raise ValueError("Duplicate document code in rebuild inputs")
            _, _, sha, pages, _ = build_index.read_text(cfg["texts_dir"], code)
            rows[code] = (digest, sha, len(pages))
            for _, text in pages:
                length = len(text.strip())
                blank += length == 0
                sparse += 0 < length < common.QUALITY["empty_chars"]
    return rows, dict(cards=len(cards), parts=len(rows) - len(cards), blank_pages=blank, short_pages=sparse)


def _counts(rows):
    return dict(
        documents=len(rows), pages=sum(r[2] for r in rows.values()), without_pages=sum(not r[2] for r in rows.values())
    )


def _space(cfg, vector_bytes):
    folder = Path(cfg["index_dir"]).resolve()
    probe = next(p for p in [folder, *folder.parents] if p.exists())
    free = shutil.disk_usage(probe).free
    inputs = common.folder_bytes(cfg["cards_dir"], cfg["texts_dir"])
    db = Path(cfg["db"])
    db_bytes = sum(p.stat().st_size for p in (db, Path(str(db) + "-wal")) if p.is_file())
    # A planning floor for a second generation, not a prediction of the peak during embedding.
    required = max(common.build_space_bytes(inputs, common.disk_limits()), db_bytes + vector_bytes)
    return dict(free=free, input=inputs, database=db_bytes, vectors=vector_bytes, floor=required)


def _identity(cfg, current, generation, size, expected):
    scores = Path(cfg.get("ocr_scores") or Path(cfg["catalog"]).parent / common.OCR_SCORES)
    payload = [
        [str(Path(cfg[k]).resolve()) for k in ("library_root", "cards_dir", "texts_dir", "db", "catalog")],
        cfg["profile"],
        common.BASE_SCHEMA,
        common.CHUNK_VERSION,
        generation,
        size,
        current,
        expected,
        hashlib.sha256(scores.read_bytes()).hexdigest() if scores.is_file() else None,
    ]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def pending_id(cfg):
    pending = common.next_db(cfg["index_dir"])
    if pending and pending != cfg["db"]:
        with closing(common.connect(pending, readonly=True)) as con:
            return common.meta(con, PLAN_KEY) if common.has_meta(con) else None
    return None


def plan(cfg):
    """Run under the regular build lock. Never print card bodies, document paths or search text."""
    issues, count = check_index.check(cfg)
    errors = issues.count("error")
    report = dict(operation="full_index", ocr=False, errors=errors, warnings=issues.count("warning"))
    report["issue_counts"] = {kind: len(items) for (_, kind), items in issues.items.items()}
    stops = []
    report["blockers"] = stops
    if errors:
        stops.append("index_errors")
        return report
    current, generation, size = _active(cfg)
    expected, details = inventory(cfg)
    shared = expected.keys() & current.keys()
    report["active"] = _counts(current)
    report["inputs"] = dict(_counts(expected), **details)
    report["short_below_chars"] = common.QUALITY["empty_chars"]
    report["changes"] = dict(
        added=len(expected.keys() - current.keys()),
        removed=len(current.keys() - expected.keys()),
        changed=sum(current[k][:2] != expected[k][:2] for k in shared),
        fewer_pages=sum(current[k][2] > expected[k][2] for k in shared),
    )
    report["space_bytes"] = space = _space(cfg, size)
    report["switch"] = "after_embed" if size else "on_build"
    if generation.get("dim") and not size:
        stops.append("missing_vectors")
    if not count or count != details["cards"] or not report["inputs"]["pages"]:
        stops.append("empty_or_incomplete_inputs")
    if not os.path.isdir(os.path.join(cfg["library_root"], "library")):
        stops.append("missing_library")
    if os.path.lexists(Path(cfg["index_dir"]) / common.DB_NEXT):
        stops.append("pending_build")
        report["pending_plan_id"] = pending_id(cfg)
    if os.path.lexists(Path(cfg["index_dir"]) / common.DB_CURRENT) and not common._pointer(
        cfg["index_dir"], common.DB_CURRENT
    ):
        stops.append("broken_current_pointer")
    if report["changes"]["removed"] or report["changes"]["fewer_pages"]:
        stops.append("coverage_loss")
    if space["free"] < space["floor"]:
        stops.append("low_space")
    if not stops:
        report["plan_id"] = _identity(cfg, current, generation, size, expected)
    return report


def verify_candidate(cfg, approved, *, pending=False):
    """Recheck the actual rows, source files and live generation before publishing either pointer."""
    folder = cfg["index_dir"]
    active = dict(cfg, db=common.current_db(folder))
    if common.next_db(folder) != (cfg["db"] if pending else None) or (
        not pending and os.path.lexists(Path(folder) / common.DB_NEXT)
    ):
        raise SystemExit("Pending database changed during the rebuild.")
    expected, _ = inventory(cfg)
    if _identity(active, *_active(active), expected) != approved:
        raise SystemExit("Rebuild inputs or active generation changed. Review a new plan.")
    actual, _, _ = _active(cfg)
    if actual != expected or check_index.storage_issues(cfg, deep=True):
        raise SystemExit("Rebuilt database differs from its inputs. The active database was not switched.")
    from assistant_x.search import rebuild_sheets

    try:
        with closing(common.connect(cfg["db"], readonly=True)) as con:
            rebuild_sheets.verify(cfg, con)
    except (ValueError, OSError, KeyError, TypeError, sqlite3.Error) as exc:
        raise SystemExit("Sheet review differs from the approved sources. The active index was not switched.") from exc
    if pending:
        with closing(common.connect(cfg["db"], readonly=True)) as con:
            dim = int(common.meta(con, "dim", 0))
            rows, invalid = con.execute(
                "SELECT coalesce(max(vec_row), -1) + 1, count(*) FILTER (WHERE vec_row IS NULL OR vec_row < 0) FROM chunks"
            ).fetchone()
            path = Path(common.vectors_path(cfg, con))
            if dim <= 0 or invalid or not rows or not path.is_file() or path.stat().st_size < rows * dim * 2:
                raise SystemExit("Incomplete vector file. The active database was not switched.")


def release_candidate(cfg, cards):
    """Publish derived files only after the candidate passed the final checks."""
    build_index.publish_catalog(cfg, cards)
    common.switch_db(cfg, cfg["db"])
    with closing(common.connect(cfg["db"])) as con:
        common.clear_index_stale(cfg, con)
        con.commit()
    print("The search now uses the verified database.")
