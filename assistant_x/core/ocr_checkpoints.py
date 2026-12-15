# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Shared on-disk contract for OCR review producers, inspectors and the optional search index."""

from hashlib import sha256
import json
import re

SCHEMA = "ax-ocr-review-1"
MAX_BYTES = 32_000_000


def digest(data):
    return sha256(data).hexdigest()


def encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")


def checkpoint_prefix(identity):
    return identity["code"] + "-" + digest(encoded(identity))[:16]


def load_page(path, identity):
    try:
        if path.is_symlink() or path.stat().st_size > MAX_BYTES:
            return None
        record = json.loads(path.read_bytes())
        data = record["page"]
        if record["sha256"] == digest(encoded(data)) and data["source"] == identity:
            return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def pages(folder):
    catalog = folder / "review.json"
    if catalog.is_symlink() or catalog.stat().st_size > MAX_BYTES:
        raise ValueError("Invalid review catalog")
    summary = json.loads(catalog.read_bytes())
    if summary["schema"] != SCHEMA:
        raise ValueError("Review format changed")
    for doc in summary["documents"]:
        identity = doc["source"]
        code = identity["code"]
        if not re.fullmatch(r"[A-Z]-[0-9]{5}(?:-[0-9]{2,3})?", code):
            raise ValueError("Invalid code")
        prefix = checkpoint_prefix(identity)
        for n, name in enumerate(doc["files"], 1):
            if name != f"{prefix}-{n:04d}.json":
                raise ValueError("Invalid checkpoint name")
            page = load_page(folder / name, dict(identity, page=n))
            if not page:
                raise ValueError(f"Changed review for {code} page {n}. Resume the run.")
            yield page
