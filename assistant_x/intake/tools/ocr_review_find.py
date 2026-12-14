# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Inspect a private OCR review without adding unverified text to the search index."""

import argparse
import base64
from html import escape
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


def report(source):
    """Stream a static report. A downloaded or modified checkpoint is untrusted data."""
    yield """<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Assistant X | OCR review</title>
<style>
body{font:16px/1.5 system-ui;color:#173142;background:#f1f5f7;margin:2rem auto;padding:0 1rem;max-width:900px}
section{background:white;border:1px solid #cbd8df;border-radius:10px;padding:1rem;margin:1rem 0;break-inside:avoid}
img{max-width:100%;min-height:42px;object-fit:contain}h2{font-size:1.1rem;margin:0 0 .6rem}
small{color:#526473}dt{font-weight:600;color:#076957}dd{margin:0 0 .4rem}body{overflow-wrap:anywhere}
</style><h1>Priority OCR checks</h1>
<p>Private review. Verify the original page, units, signs and tolerances before using a value.
A match or an empty list does not establish accuracy.</p>"""
    count = 0
    for page in source:
        info = page["source"]
        for row in priorities(page):
            item = next(i for i in page["checks"] if i["line"] == row["line"])
            image = item["image"]
            if not base64.b64decode(image, validate=True).startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Invalid review crop")
            title = escape(f"{info['code']} / page {info['page']} / {', '.join(row['flags'])}")
            yield f'<section><h2>{title}</h2><img loading="lazy" alt="Source crop" src="data:image/png;base64,{image}"><dl>'
            for label, name in (("GPU", "gpu"), ("CPU crop", "cpu"), ("GPU retry", "gpu_crop")):
                yield f"<dt>{label}</dt><dd>{escape(row[name] or 'No reading')}</dd>"
            origin = escape(f"Pixels {row['box']} / PDF SHA-256 {info['pdf']}")
            yield f"</dl><small>{origin}</small></section>"
            count += 1
    yield f"<p>Priority checks shown: {count}</p></html>"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--find")
    group.add_argument("--priority", action="store_true")
    group.add_argument("--html", action="store_true", help="Print priority checks with source images as offline HTML")
    p.add_argument("--equivalent", action="store_true")
    a = p.parse_args(argv)
    try:
        if a.html:
            for fragment in report(pages(a.folder)):
                print(fragment.encode("ascii", "xmlcharrefreplace").decode("ascii"))
            return
        for page in pages(a.folder):
            results = priorities(page) if a.priority else matches(page, a.find, equivalent=a.equivalent)
            for item in results:
                print(json.dumps(dict(document=page["source"], review_required=True, result=item), ensure_ascii=True))
    except (OSError, TypeError, ValueError, KeyError, IndexError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
