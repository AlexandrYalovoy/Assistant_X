# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Optional sheet evidence for a guarded rebuild. Never promote OCR to quotations or searchable text."""

from contextlib import closing
import hashlib
import json
from pathlib import Path
import re

from assistant_x.core import common
from assistant_x.core.formats import place_path

VERSION = "sheet_review_v1"
MAX_BYTES = 8 * 1024**2


def _require(condition):
    if not condition:
        raise ValueError("Invalid or stale sheet evidence")


def load(path, approved):
    """The external manifest can select indexed PDF pages, never filesystem paths or replacement text."""
    from assistant_x.server.page_layout import region_ok

    with Path(path).open("rb") as stream:
        raw = stream.read(65537)
    _require(len(raw) <= 65536)
    data = json.loads(raw)
    _require(isinstance(data, dict) and set(data) == {"plan_id", "engine", "sheets"})
    _require(data["plan_id"] == approved and data["engine"] in ("cpu", "compare"))
    jobs = data["sheets"]
    _require(isinstance(jobs, list) and 1 <= len(jobs) <= 64)
    seen = set()
    for job in jobs:
        _require(
            isinstance(job, dict)
            and {"code", "page", "sha256"} <= job.keys() <= {"code", "page", "sha256", "region", "turn", "inspect"}
        )
        code, num = job["code"], job["page"]
        _require(isinstance(code, str) and re.fullmatch(r"[A-Z]-[0-9]{5}(?:-[0-9]{2,3})?", code))
        _require(type(num) is int and 1 <= num < 2**31 and (code, num) not in seen)
        seen.add((code, num))
        _require(isinstance(job["sha256"], str) and re.fullmatch("[a-f0-9]{64}", job["sha256"]))
        turn = job.get("turn", 0)
        if "inspect" in job:
            _require(job["inspect"] in ("table", "formula") and turn == 0)
            if job["inspect"] == "formula":
                _require(job.get("region") is not None)
        _require(region_ok(job.get("region")) and type(turn) is int and turn in (0, 90, 180, 270))
    return data


def _source(cfg, con, code, page):
    row = con.execute(
        "SELECT d.file,d.card_sha,p.sha FROM docs d JOIN pages p USING(code) WHERE d.code=? AND p.page=?", (code, page)
    ).fetchone()
    _require(row and row[0])
    path = Path(place_path(cfg["library_root"], row[0])).resolve(strict=True)
    _require(path.is_relative_to(Path(cfg["originals_dir"]).resolve(strict=True)))
    _require(path.is_file() and path.suffix.lower() == ".pdf")
    return path, tuple(row[1:])


def _encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))


def populate(cfg, con, manifest):
    from assistant_x.server.page_layout import sheet_readers, snapshot

    con.execute("CREATE TABLE sheet_evidence(code TEXT,page INTEGER,payload TEXT NOT NULL,PRIMARY KEY(code,page))")
    checks = []
    with sheet_readers(compare=manifest["engine"] == "compare") as readers:
        for job in manifest["sheets"]:
            code, page = job["code"], job["page"]
            path, identity = _source(cfg, con, code, page)
            with snapshot(path, lambda: None, bind=True) as (doc, digest):
                _require(digest == job["sha256"] and doc.is_pdf and not doc.needs_pass and page <= len(doc))
                results = {}
                for engine, read in readers.items():
                    options = {k: job[k] for k in ("region", "turn", "inspect") if k in job}
                    result = read(doc[page - 1], digest, **options)
                    if "inspect" in job:
                        _require(result.get("inspection", {}).get("kind") == job["inspect"])
                    _require(result.get("status") == "review_required")
                    key = "gpu_check" if engine == "gpu" else "cpu"
                    for view in ("sheet", "detail"):
                        entry = result[view]
                        _require(entry.get(key, {}).get("status") in ("checked", "unread"))
                        if engine == "gpu":
                            _require(entry["image_sha256"] == results["cpu"][view]["image_sha256"])
                    if engine == "gpu" and job.get("inspect") == "table":
                        cpu = results["cpu"]
                        _require([c["region"] for c in result["spans"]] == [c["region"] for c in cpu["spans"]])

                        def fields(data):
                            return [
                                (i["cell"], i["original_sha256"], i["image_sha256"]) for i in data["inspection"]["checks"]
                            ]

                        _require(fields(result) == fields(cpu))
                    results[engine] = result
            payload = _encode(dict(version=VERSION, request=job, identity=identity, readings=results))
            blob = payload.encode()
            _require(len(blob) <= MAX_BYTES)
            checks.append((code, page, hashlib.sha256(blob).hexdigest()))
            con.execute("INSERT INTO sheet_evidence VALUES(?,?,?)", (code, page, payload))
    con.execute("INSERT INTO meta VALUES(?,?)", (VERSION, _encode(sorted(checks))))


def _checked(cfg, con, code, page, payload, expected):
    from assistant_x.server.page_layout import SNAPSHOT_LIMIT

    _require(hashlib.sha256(payload.encode()).hexdigest() == expected)
    data = json.loads(payload)
    job = data["request"]
    _require((job["code"], job["page"]) == (code, page) and data["version"] == VERSION)
    path, identity = _source(cfg, con, code, page)
    _require(list(identity) == data["identity"] and path.stat().st_size <= SNAPSHOT_LIMIT)
    with path.open("rb") as source:
        _require(hashlib.sha256(source.read(SNAPSHOT_LIMIT + 1)).hexdigest() == job["sha256"])
    return data


def verify(cfg, con):
    """Check again at the embedding boundary, including any changes outside the index."""
    stored = common.meta(con, VERSION)
    exists = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sheet_evidence'").fetchone()
    if not stored and not exists:
        return
    _require(stored and exists)
    expected = json.loads(stored)
    _require(len(expected) == con.execute("SELECT count(*) FROM sheet_evidence").fetchone()[0] > 0)
    for (code, num, payload), (ref, page, sha) in zip(
        con.execute("SELECT code,page,payload FROM sheet_evidence ORDER BY code,page"), expected, strict=True
    ):
        _require((code, num) == (ref, page))
        _checked(cfg, con, code, num, payload, sha)


def lookup(cfg, code, page):
    """Local diagnostic access. Never return an old observation after a source or page changed."""
    with closing(common.connect(cfg["db"], readonly=True)) as con:
        con.execute("BEGIN")
        for ref, num, sha in json.loads(common.meta(con, VERSION) or "[]"):
            if (ref, num) == (code, page):
                row = con.execute("SELECT payload FROM sheet_evidence WHERE code=? AND page=?", (code, page)).fetchone()
                _require(row)
                return _checked(cfg, con, code, page, row[0], sha)
    return None
