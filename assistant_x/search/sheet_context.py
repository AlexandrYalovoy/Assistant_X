# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Inspect the row and column of a local review candidate without promoting a neighbor to a heading."""

import argparse
import json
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--code", required=True)
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--row", type=int, required=True)
    parser.add_argument("--column", type=int, required=True)
    parser.add_argument("--grid", choices=("context", "detail"), default="context")
    args = parser.parse_args()
    try:
        cfg = common.load_config(args.config)
        record = rebuild_sheets.lookup(cfg, args.code, args.page)
        if not record:
            parser.error("No sheet evidence for this page")
        result = select(record, args.row, args.column, args.grid)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
