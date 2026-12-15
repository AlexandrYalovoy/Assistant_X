# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Flag a possible book imprint conflict without editing or re-dating a catalog record."""

import re

from assistant_x.core.common import tokens

YEAR = re.compile(r"(?<!\w)(?:18|19|20)\d{2}(?!\w)")
BOOKS = {"book", "handbook", "textbook"}


def compare(title, year, front, reverse):
    """Require a matching title and a repeated imprint, not a date elsewhere in the text."""
    years = set(YEAR.findall(front))
    if len(years) != 1 or str(year) in years or not YEAR.fullmatch(str(year)):
        return None
    candidate = years.pop()
    if set(YEAR.findall(reverse)) != {candidate}:
        return None
    words = {w for w in tokens(title or "", drop_stop=True) if len(w) >= 3}
    prefix = front.partition(candidate)[0]
    if len(words) < 2 or len(words.intersection(tokens(prefix))) < max(2, len(words) * 0.65):
        return None
    # A short imprint line ending in the year and a shared publisher or place on the reverse.
    for line in front.splitlines():
        before, match, after = line.partition(candidate)
        if not match or len(before) > 95 or after.strip(" .|"):
            continue
        imprint = {w for w in tokens(before, drop_stop=True) if len(w) >= 3} - words
        if imprint.intersection(tokens(reverse.partition(candidate)[0][-100:])):
            return {
                "status": "year_conflict",
                "catalog_year": int(year),
                "imprint_year_candidate": int(candidate),
                "pdf_pages": [1, 2],
                "note": f"Year conflict: catalog {year}, front matter PDF 1 and 2 suggests {candidate}. "
                "Report both and check the images before citing an edition.",
            }
    return None


def annotate(library, rows):
    """Check only returned books, with one bounded lookup per distinct book."""
    checked = {}
    for row in rows:
        if row.get("doc_type") not in BOOKS or not row.get("year"):
            continue
        code = row["code"]
        if code not in checked:
            pages = dict(
                library.con.execute(
                    "SELECT page, substr(text,1,CASE page WHEN 1 THEN 1800 ELSE 600 END) "
                    "FROM pages WHERE code=? AND page IN (1,2)",
                    (code,),
                )
            )
            checked[code] = compare(row["title"], row["year"], pages.get(1) or "", pages.get(2) or "")
        if checked[code]:
            row["publication"] = checked[code]


def notice(row):
    info = row.get("publication")
    return info["note"] if info else ""
