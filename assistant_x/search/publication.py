# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Flag a possible book imprint conflict without editing or re-dating a catalog record."""

import re

from assistant_x.core import lang
from assistant_x.core.common import tokens

YEAR = re.compile(r"(?<!\w)(?:18|19|20)\d{2}(?!\w)")
BOOKS = {"book", "handbook", "textbook"}
VOLUME = re.compile(rf"\b(?:{lang.alt('volume_words')})[ \t]+([1-9]\d{{0,2}})\b", re.I)


def volume_number(title, front):
    """The catalog and a separate line on the title page must identify the same volume."""
    named = set(VOLUME.findall(title))
    shown = {m[1] for line in front.splitlines() if (m := VOLUME.fullmatch(line.strip(" \t#*_")))}
    if len(named) == 1 and named == shown:
        return int(named.pop())
    return None


def volume_copyright(title, candidate, reverse):
    """Separate two dated copyright notices only for a volume explicitly dated in its title."""
    if not any(title[m.end() :].lstrip().startswith(f"({candidate})") for m in VOLUME.finditer(title)):
        return None
    parts = reverse.split("\u00a9")
    if len(parts) != 3 or YEAR.search(parts[0]) or YEAR.findall(parts[2]) != [candidate]:
        return None
    earlier = YEAR.findall(parts[1])
    imprint, _, tail = parts[2].partition(candidate)
    if len(earlier) == 1 and earlier[0] < candidate and re.match(r"[ .,)]*(?:\r?\n|$)", tail):
        return imprint[-100:]
    return None


def compare(title, year, front, reverse):
    """Require a matching title and a repeated imprint, not a date elsewhere in the text."""
    years = set(YEAR.findall(front))
    if len(years) != 1 or str(year) in years or not YEAR.fullmatch(str(year)):
        return None
    candidate = years.pop()
    words = {w for w in tokens(title or "", drop_stop=True) if len(w) >= 3}
    prefix = front.partition(candidate)[0]
    if len(words) < 2 or len(words.intersection(tokens(prefix))) < max(2, len(words) * 0.65):
        return None
    volume = volume_number(title, prefix)
    reverse_years = set(YEAR.findall(reverse))
    if candidate not in reverse_years:
        return None
    multiple = len(reverse_years) > 1
    if multiple:
        if not volume or not (publisher := volume_copyright(title, candidate, reverse)):
            return None
    else:
        publisher = reverse.partition(candidate)[0][-100:]
    # A short imprint line ending in the year and a shared publisher or place on the reverse.
    for line in front.splitlines():
        before, match, after = line.partition(candidate)
        if not match or len(before) > 95 or after.strip(" .|"):
            continue
        imprint = {w for w in tokens(before, drop_stop=True) if len(w) >= 3} - words
        if multiple:
            # The publisher may appear on the line above a regional imprint.
            prior = front.partition(line)[0].strip().splitlines()
            if prior and len(prior[-1]) <= 95:
                imprint.update(tokens(prior[-1]))
            imprint = {w for w in imprint - words if w.isalpha() and len(w) >= 6}
        if imprint.intersection(tokens(publisher)):
            result = {
                "status": "year_conflict",
                "catalog_year": int(year),
                "imprint_year_candidate": int(candidate),
                "pdf_pages": [1, 2],
                "note": f"Year conflict: catalog {year}, front matter PDF 1 and 2 suggests {candidate}. "
                "Report both and check the images before citing an edition.",
            }
            if volume:
                result["volume"] = volume
                result["note"] += f" Check volume {volume} separately from the publication dates of the set."
            return result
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
