# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Inspect the row and column of a local review candidate without promoting a neighbor to a heading."""

import argparse
import json
import re
import sqlite3

from assistant_x.core import common
from assistant_x.search import rebuild_sheets


def _cells(reading, grid):
    if grid == "detail":
        for i, row in enumerate(reading["detail"]["grid"], 1):
            for j, cell in enumerate(row, 1):
                if cell["state"] in ("candidate", "grouped_candidate"):
                    yield dict(cell, row=i, column=j)
        return
    for cell in reading.get("cell_map", {}).get("cells", ()):
        item = dict(cell)
        for scale in ("sheet", "detail"):
            item[scale] = [reading[scale]["boxes"][index] for index in cell.get(scale, ())]
        item["sign_review"] = [reading["detail"]["sign_review"][index] for index in cell["sign_review"]]
        yield item


def _neighbors(cells):
    # Retain the leading labels and closest unit even in a wide table. Report every omission.
    return dict(cells=cells if len(cells) <= 4 else cells[:3] + cells[-1:], omitted=max(0, len(cells) - 4))


def select(record, row, column, grid="context"):
    """Local coordinates start at one. The two grid origins and their row numbers can differ."""
    if grid not in ("context", "detail") or any(type(v) is not int or v < 1 for v in (row, column)):
        raise ValueError("Invalid grid position")
    result = {}
    for engine, reading in record["readings"].items():
        cells = {(c["row"], c["column"]): c for c in _cells(reading, grid)}
        if (row, column) not in cells:
            continue
        left = [c for (i, j), c in sorted(cells.items()) if i == row and j < column]
        above = [c for (i, j), c in sorted(cells.items()) if i < row and j == column]
        result[engine] = dict(target=cells[row, column], left=_neighbors(left), above=_neighbors(above))
    return dict(
        status="review_required" if result else "unmapped",
        request=record["request"],
        grid=grid,
        row=row,
        column=column,
        readings=result,
    )


def _unit_options(link, boxes):
    """Show where an alternative came from, even in previously built review data."""
    for candidate in link["unit_options"]:
        index = candidate.get("source")
        if index is None:
            yield dict(candidate, axis="header")
            continue
        raw = boxes[index]
        if candidate["text"] in ("m", "\u043c") and any(
            w.get("source") == index and re.search(r"(?i)(?<!\w)\u043f\u043e\u0433\.\s*[m\u043c](?!\w)", w["text"])
            for w in link.get("witnesses", ())
        ):
            # The suffix of a running-meter abbreviation is not a standalone unit.
            continue
        axis = "header" if index in link["above"] else "row"
        yield dict(candidate, axis=axis, word=raw)


def _point(reading, view, x, y):
    links = reading.get("links", {}).get(view, {})
    boxes = reading.get(view, {}).get("boxes", ())

    def covers(index):
        a, b, u, v = boxes[index][0]
        return a <= x <= u and b <= y <= v

    matches = []
    for link in links.get("values", ()):
        if not covers(link["source"]):
            continue
        item = dict(link, target=boxes[link["source"]])
        for key in ("left", "above", "continuation", "peers"):
            item[key] = [boxes[i] for i in link.get(key, ())]
        for key in ("row_path", "header_path"):
            if key in link:
                item[key] = [dict(c, words=[boxes[i] for i in c["words"]]) for c in link[key]]
        if "unit_options" in link:
            item["unit_options"] = list(_unit_options(link, boxes))
        if "group" in link:
            item["group"] = [boxes[i] for i in link["group"]]
        if "row_keys" in link:
            item["row_keys"] = [boxes[i] for i in link["row_keys"]]
        if "script_review" in link:
            item["script_review"] = [s for s in reading[view]["script_review"] if s["source"] in link["script_review"]]
        if "sign_review" in link:
            item["sign_review"] = reading[view]["sign_review"][link["sign_review"]]
        matches.append(item)
    for title in links.get("titles", ()):
        if any(map(covers, title)):
            matches.append(dict(kind="title", words=[boxes[i] for i in title]))
    if len(matches) == 1:
        return matches[0]
    if matches:
        return dict(status="ambiguous", count=len(matches))
    return None


def at_point(record, x, y):
    """Show literal observations at a displayed point. Never snap a miss to a nearby number."""
    if not all(type(v) in (int, float) and 0 <= v <= 1 for v in (x, y)):
        raise ValueError("Expected two displayed page fractions")
    readings = {}
    for engine, reading in record["readings"].items():
        for view in ("detail", "sheet"):
            if value := _point(reading, view, x, y):
                readings.setdefault(engine, {})[view] = value
    result = dict(
        status="review_required" if readings else "unmapped", request=record["request"], point=[x, y], readings=readings
    )
    # Surface differing literal readings without taking a majority vote or inferring a correction.
    targets = {item["target"][1] for views in readings.values() for item in views.values() if "target" in item}
    if len(targets) > 1:
        result["different_readings"] = sorted(targets)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--code", required=True)
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--row", type=int)
    parser.add_argument("--column", type=int)
    parser.add_argument("--grid", choices=("context", "detail"))
    parser.add_argument("--at", type=float, nargs=2, metavar=("X", "Y"))
    args = parser.parse_args()
    if args.at is None:
        if args.row is None or args.column is None:
            parser.error("Supply --row and --column or --at X Y")
    elif any(v is not None for v in (args.grid, args.row, args.column)):
        parser.error("Use --at without grid indices")
    try:
        cfg = common.load_config(args.config)
        record = rebuild_sheets.lookup(cfg, args.code, args.page)
        if not record:
            parser.error("No sheet evidence for this page")
        result = at_point(record, *args.at) if args.at else select(record, args.row, args.column, args.grid or "context")
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
