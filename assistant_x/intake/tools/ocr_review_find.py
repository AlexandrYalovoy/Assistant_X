# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Inspect a private OCR review without adding unverified text to the search index."""

import argparse
import json
from pathlib import Path
import re

from assistant_x.intake.tools import ocr_evidence as ev, ocr_review as review


def pages(folder):
    catalog = folder / "review.json"
    if catalog.is_symlink() or catalog.stat().st_size > 32_000_000:
        raise ValueError("Invalid review catalog")
    summary = json.loads(catalog.read_bytes())
    if summary["schema"] != review.SCHEMA:
        raise ValueError("Review format changed")
    for doc in summary["documents"]:
        identity = doc["source"]
        code = identity["code"]
        if not re.fullmatch(r"[A-Z]-[0-9]{5}(?:-[0-9]{2,3})?", code):
            raise ValueError("Invalid code")
        prefix = code + "-" + review.digest(review.encoded(identity))[:16]
        for n, name in enumerate(doc["files"], 1):
            if name != f"{prefix}-{n:04d}.json":
                raise ValueError("Invalid checkpoint name")
            page = review.load_page(folder / name, dict(identity, page=n))
            if not page:
                raise ValueError(f"Changed review for {code} page {n}. Resume the run.")
            yield page


def priorities(page):
    """Limit urgent review to plausible scale errors, bad punctuation and raised numeric endings."""
    for item in page["checks"]:
        raw = page["gpu"]["lines"][item["line"]]["text"]
        flags = []
        if item.get("state") == "scale" or item["reason"] == "scale":
            flags.append("scale")
        # Three dots are a common engineering range delimiter. Keep the raw check, but lower its priority.
        if item["reason"] == "punctuation" and ev.MALFORMED.search(raw.replace("...", " ")):
            flags.append("punctuation")
        if item["raised"] and re.fullmatch(r"[+\-\u2212]?\d+(?:[.,]\d+)?", raw.strip()):
            flags.append("raised_number")
        if flags:
            yield dict(
                flags=flags,
                box=item["box"],
                gpu=raw,
                cpu=item.get("cpu"),
                line=item["line"],
                gpu_crop=item.get("decimal_check", {}).get("text"),
            )


def matches(page, query, *, equivalent=False):
    """Return the actual reading and its source. Do not join readings or discard a leading sign."""
    if not 1 <= len(query) <= 128 or not any(c.isalnum() for c in query) or not query.isprintable():
        raise ValueError("Expected a short literal search term")

    def key(value):
        return (ev.normalized(value) if equivalent else value).casefold()

    needle = key(query)
    # Inside a code or a range an ASCII hyphen separates fields. At a word boundary it can be a sign.
    left = r"(?<!\w)"
    if needle[0].isdecimal():
        left += r"(?<![+\u2212\u00b1])(?<!^-)(?<![^\w]-)(?<!\d[.,])"
    right = r"(?!\w|[.,]\d)" if needle[-1].isdecimal() else r"(?!\w)"
    pattern = re.compile(left + re.escape(needle) + right)

    def lines():
        yield "index", page["indexed"], None
        for line in page["gpu"]["lines"]:
            yield "gpu", line["text"], line["box"]
        for item in page["checks"]:
            if item.get("cpu"):
                yield "cpu_crop", item["cpu"], item["box"]
            retry = item.get("decimal_check", {})
            if retry.get("status") == "candidate":
                yield "gpu_crop", retry["text"], item["box"]

    for source, raw, box in lines():
        for line in raw.splitlines():
            if pattern.search(key(line)):
                yield dict(source=source, box=box, text=line)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--find")
    group.add_argument("--priority", action="store_true")
    p.add_argument("--equivalent", action="store_true")
    a = p.parse_args(argv)
    try:
        for page in pages(a.folder):
            results = priorities(page) if a.priority else matches(page, a.find, equivalent=a.equivalent)
            for item in results:
                print(json.dumps(dict(document=page["source"], review_required=True, result=item), ensure_ascii=True))
    except (OSError, TypeError, ValueError, KeyError, IndexError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
