# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Measure retrieved evidence separately from reviewed client answers. See docs/COST.md."""

import argparse
import json
import re
import statistics
import time
from pathlib import Path

from assistant_x.search import context

HERE = Path(__file__).resolve().parent


def score(item, out):
    expected = item["expect"]
    hits = {(h["code"], h.get("pdf_page")) for h in out["matches"] + out["pages"]}
    bodies = {(h["code"], h["pdf_page"]): re.sub(r"^=== page \d+ ===\s*", "", h["text"]) for h in out["pages"] if h["text"]}
    # Match within one expected page, with token boundaries: 5 m must not match 15 mm.
    from assistant_x.core.textmap import value_key
    from assistant_x.search.evidence import exact_parts

    texts = [value_key(bodies[(c, p)]) for c, pages in expected for p in pages if (c, p) in bodies]
    values = item.get("values", [])

    def verified(value):
        cells = item.get("table_evidence", {}).get(value)
        value = value_key(value)
        if not cells:
            return any(exact_parts(text, [value]) for text in texts)
        header, label = map(value_key, cells)
        for body in texts:
            column = None
            for line in body.splitlines():
                if not line.strip().startswith("|"):
                    column = None
                    continue
                fields = [s.strip() for s in line.strip().strip("|").split("|")]
                if header in fields:
                    column = fields.index(header) if fields.count(header) == 1 else None
                elif (
                    column is not None
                    and column < len(fields)
                    and fields[0] == label
                    and " ".join(fields[column].split()) == " ".join(value.split())
                ):
                    return True
        return False

    return dict(
        pages=sum(any((c, p) in hits for p in pages) for c, pages in expected),
        read=sum(any((c, p) in bodies for p in pages) for c, pages in expected),
        pages_of=len(expected),
        values=sum(verified(value) for value in values),
        values_of=len(values),
    )


def step_usage(steps):
    """Reconcile single-turn client events and split first-request cache misses from later input."""
    if not steps:
        raise ValueError("No usage events")
    totals = dict(inputTokens=0, cachedInputTokens=0, outputTokens=0)
    previous = growth = gap = cold = 0
    for index, step in enumerate(steps):
        for key in totals:
            count = step["last"][key]
            if type(count) is not int or count < 0:
                raise ValueError("Invalid token count")
            totals[key] += count
            if totals[key] != step["total"][key]:
                raise ValueError("Missing, duplicated or inconsistent usage event")
        if step["last"]["cachedInputTokens"] > step["last"]["inputTokens"]:
            raise ValueError("Cached input exceeds total input")
        current, cached = step["last"]["inputTokens"], step["last"]["cachedInputTokens"]
        if index:
            # The counters give lengths only. A short cache hit does not prove a changed prefix or an eviction.
            growth += max(0, current - max(previous, cached))
            gap += max(0, min(previous, current) - cached)
            cold += int(current > 0 and not cached)
        previous = current
    first = steps[0]["last"]
    initial = first["inputTokens"] - first["cachedInputTokens"]
    fresh = totals["inputTokens"] - totals["cachedInputTokens"]
    return dict(
        requests=len(steps),
        first_input=first["inputTokens"],
        first_cached_input=first["cachedInputTokens"],
        first_uncached_input=initial,
        later_uncached_input=fresh - initial,
        later_uncached_growth=growth,
        later_cache_gap=gap,
        later_zero_cache_requests=cold,
        uncached_input=fresh,
        cached_input=totals["cachedInputTokens"],
        output=totals["outputTokens"],
    )


def summarize_trials(rows):
    """Each line is one complete, independently graded attempt, including its retries."""
    groups = {}
    for row in rows:
        key = (row["client"], row["model"], row["library_version"], row["route"], row["mode"])
        if not isinstance(row["correct"], bool):
            raise ValueError("correct must be an independently reviewed boolean")
        if "steps" in row:
            usage = step_usage(row["steps"])
            if any(row.get(k) is not None and row[k] != v for k, v in usage.items()):
                raise ValueError("Reported usage differs from the step counters")
            row = {**row, **usage}
        groups.setdefault(key, []).append(row)
    reports = []
    for key, group in sorted(groups.items()):
        correct = sum(r["correct"] for r in group)
        report = dict(zip(("client", "model", "library_version", "route", "mode"), key))
        report.update(
            attempts=len(group),
            correct=correct,
            ids=[r["id"] for r in group],
            calls=sum(r["calls"] for r in group),
            median_seconds=statistics.median(r["seconds"] for r in group),
        )
        metrics = ["uncached_input", "cached_input", "output", "cost_usd"]
        if any("steps" in r for r in group):
            metrics.extend(
                [
                    "requests",
                    "first_input",
                    "first_cached_input",
                    "first_uncached_input",
                    "later_uncached_input",
                    "later_uncached_growth",
                    "later_cache_gap",
                    "later_zero_cache_requests",
                ]
            )
        for metric in metrics:
            measured = all(r.get(metric) is not None for r in group)
            report[metric] = sum(r[metric] for r in group) if measured else None
            report[metric + "_per_correct"] = report[metric] / correct if measured and correct else None
        reports.append(report)
    return reports


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=context.MODES, default="balanced")
    ap.add_argument("--set", choices=("engineering", "blind", "blind2"), default="engineering")
    ap.add_argument("--min-read", type=int, default=0)
    ap.add_argument("--min-values", type=int, default=0)
    ap.add_argument("--trials", type=Path, help="summarize human-graded JSONL from real client sessions")
    ap.add_argument("out", nargs="?", type=Path)
    a = ap.parse_args(argv)
    failed = False
    if a.trials:
        report = summarize_trials([json.loads(s) for s in a.trials.read_text(encoding="utf-8").splitlines() if s.strip()])
    else:
        questions = json.loads((HERE / f"{a.set}_questions.json").read_text(encoding="utf-8"))["questions"]
        rows = []
        for item in questions:
            start = time.monotonic()
            result = context.build(item["q"], *context.MODES[a.mode])
            chars = len(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
            rows.append(
                dict(
                    id=item["id"],
                    **score(item, result),
                    chars=chars,
                    tokens=round(chars / 3),
                    seconds=round(time.monotonic() - start, 3),
                )
            )
        totals = {
            k: sum(r[k] for r in rows) for k in ("pages", "read", "pages_of", "values", "values_of", "tokens", "chars")
        }
        failed = totals["read"] < a.min_read or totals["values"] < a.min_values
        report = dict(mode=a.mode, dataset=a.set, totals=totals, rows=rows)
    data = json.dumps(report, ensure_ascii=False, indent=2)
    print(data)
    if a.out:
        a.out.write_text(data + "\n", encoding="utf-8")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
