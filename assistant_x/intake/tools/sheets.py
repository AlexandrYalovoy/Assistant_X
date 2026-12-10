# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The cells of a spreadsheet as Markdown tables, one per sheet, so the search finds them (the PDF LibreOffice makes
of the workbook keeps the pages to cite). XLSX and XLSM are read here (the standard library); XLS, XLSB and ODS are
made XLSX by LibreOffice first (work.prep).
Usage: python -m assistant_x.intake.tools.sheets <book.xlsx>"""

import re, sys, zipfile
import xml.etree.ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
MAX_ROWS, MAX_COLS = 2000, 60  # a bigger sheet keeps its first rows and columns, with a note
CELL_RX = re.compile(r"([A-Z]+)(\d+)")


def _col(ref):
    m = CELL_RX.match(ref or "")
    if not m:
        return None
    n = 0
    for ch in m.group(1):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _text(el):
    return "".join(t.text or "" for t in el.iter(f"{NS}t"))


def read_xlsx(path, max_rows=MAX_ROWS, max_cols=MAX_COLS, *, ranges=None):
    """[(sheet name, rows as lists of strings, cut)] of a workbook, in the order of its sheets; cut: rows or columns
    were left out."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = [_text(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{NS}si")]
        rels = {}
        if "xl/_rels/workbook.xml.rels" in names:
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter(f"{PKG}Relationship"):
                t = r.get("Target", "").lstrip("/")
                rels[r.get("Id")] = t if t.startswith("xl/") else "xl/" + t
        out = []
        for sh in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{NS}sheet"):
            if sh.get("state", "visible") != "visible":
                continue
            part = rels.get(sh.get(f"{REL}id"))
            if not part or part not in names:
                continue
            name = sh.get("name") or f"Sheet{len(out) + 1}"
            rows, cut = [], False
            coordinates = []
            hidden_columns = set()
            with z.open(part) as f:
                for _, el in ET.iterparse(f):
                    if el.tag == f"{NS}col" and el.get("hidden") in ("1", "true"):
                        hidden_columns.update(
                            range(max(0, int(el.get("min", 1)) - 1), min(max_cols, int(el.get("max", max_cols))))
                        )
                    if el.tag != f"{NS}row":
                        continue
                    if el.get("hidden") in ("1", "true"):
                        el.clear()
                        continue
                    if len(rows) >= max_rows:
                        cut = True
                        break
                    row = {}
                    refs = {}
                    for i, c in enumerate(el.iter(f"{NS}c")):
                        col = _col(c.get("r"))
                        col = i if col is None else col
                        if col in hidden_columns:
                            continue
                        if col >= max_cols:
                            cut = True
                            continue
                        t, v = c.get("t"), c.find(f"{NS}v")
                        if t == "s" and v is not None and v.text and v.text.isdigit() and int(v.text) < len(shared):
                            val = shared[int(v.text)]
                        elif t == "inlineStr":
                            val = _text(c)
                        elif t == "b" and v is not None:
                            val = "TRUE" if v.text == "1" else "FALSE"
                        else:
                            val = v.text if v is not None and v.text else ""
                        if val.strip():
                            row[col] = val
                            refs[col] = c.get("r", "")
                    el.clear()
                    if row:
                        rows.append([row.get(k, "") for k in range(max(row) + 1)])
                        if ranges is not None:
                            first, last = refs[min(row)], refs[max(row)]
                            coordinates.append(
                                f"{first}:{last}" if CELL_RX.fullmatch(first) and CELL_RX.fullmatch(last) else ""
                            )
            if ranges is not None:
                ranges[name] = coordinates
            out.append((name, rows, cut))
    return out


def cell(s):
    return re.sub(r"\s+", " ", s).replace("|", "\\|").strip()


def markdown(rows):
    """A GFM table of the rows: the first row is the header, every row as wide as the widest."""
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [[cell(c) for c in r] + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def sheets_markdown(path, *, with_ranges=False):
    """[(sheet name, Markdown of the sheet, a few of its cell values to find its page)] of the sheets with cells."""
    out = []
    ranges = {} if with_ranges else None
    for name, rows, cut in read_xlsx(path, ranges=ranges):
        if not rows:
            continue
        md = markdown(rows) + ("\n\n(the sheet is longer: its first rows and columns only)" if cut else "")
        probe = [c for r in rows[:20] for c in r if len(c.strip()) >= 4 and not re.fullmatch(r"[\d.,\s-]+", c)][:5]
        entry = (name, md, probe)
        out.append((*entry, ranges[name]) if with_ranges else entry)
    return out


def clipped_rows(pdf, sheets):
    """Native rows whose text label was visibly clipped in the PDF beside a matching numeric cell."""
    from collections import defaultdict

    def tokens(line):
        return [re.sub(r"^(-?\d+),(\d{1,2})$", r"\1.\2", word) for word in line.replace("|", " ").split()]

    def numbers(row):
        return tuple(word for word in row if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", word))

    printed = defaultdict(list)
    headers = set()
    for page in pdf:
        lines = [tokens(line) for line in page.get_text(sort=True).splitlines()]
        headers.update((page.number, "".join(line)) for line in lines)
        for line in lines:
            if key := numbers(line):
                printed[key].append((page.number, line))
    candidates = defaultdict(list)
    for name, table, _, *extra in sheets:
        if not extra:
            continue
        lines = table.splitlines()
        header = "".join(tokens(lines[0]))
        for row, ref in zip(lines[2:], extra[0][1:]):
            native = tokens(row)
            if not ref or not native:
                continue
            matches = []
            for n, visible in printed.get(numbers(native), []):
                if (n, header) not in headers or len(native) != len(visible):
                    continue
                if all(a == b or (len(b) >= 3 and b.isalpha() and a.startswith(b)) for a, b in zip(native, visible)):
                    matches.append((n, tuple(visible)))
            if len(matches) == 1:
                extract = f"Sheet: {name}   Cells: {ref}\n{lines[0]}\n{row}"
                candidates[matches[0]].append(extract if tuple(native) != matches[0][1] else "")
    return [rows[0] for rows in candidates.values() if len(rows) == 1 and rows[0]]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    for name, md, _ in sheets_markdown(sys.argv[1]):
        print(f"## Sheet: {name}\n\n{md}\n")
