# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Review-only links in partly ruled tables. Keep the two OCR scales and the printed grid independent."""

from dataclasses import dataclass
import re

from assistant_x.core.textmap import UNIT_RATIO
from assistant_x.intake.tools import sheet_spans

NUMBER = re.compile(
    r"[+\-\u2212\u2013\u2014\u00b1]?(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)"
    r"(?:[.,]\d+)?(?:[Ee][+\-]?\d+)?(?:\u00b1\d+(?:[.,]\d+)?)?"
)
UNIT = re.compile(
    r"(?<![\w/])(?:[kMm]?Pa|bar|[kM]?W|rpm|RPM|kg|mm|m[23\u00b2\u00b3]?|kN|Hz|V|A|Piece|EA|meter|[\u043a\u041aK]-[\u0442\u0422T]|"
    r"[\u043a\u041c]?\u0412\u0442/(?:\u0441\u0443\u0442|\u0447)|\u043e\u0431/\u043c\u0438\u043d|"
    r"[\u043a\u041c\u043c]?\u041f\u0430|\u0431\u0430\u0440|[\u043a\u041c]?\u0412\u0442|"
    r"\u043a?\u0433|\u043c\u043c?[23\u00b2\u00b3]?|\u043a\u041d|\u0410|\u0412|\u0413\u0446|(?i:\u0448\u0442)|\u0435\u0434|\u0440\u0443\u0431|"
    r"\u00b0[C\u0421]|%)(?![\w/]|[^\s\w]/)"
)
TAG = re.compile(r"[A-Z]{1,6}-[0-9]{2,8}[A-Z]?")
RATING = re.compile(r"\d+(?:[.,]\d+)?(?:[kM]V|[\u043a\u041c]\u0412)\.?")
PAIRED = re.compile(rf"{NUMBER.pattern}\s+[^\W\d_]{{1,6}}\s*\[({NUMBER.pattern})\s+([^\W\d_]{{1,6}})\]")
TOLERANCE = re.compile(r"[^\W\d_]{1,8}\s*=\s*\d+(?:[.,]\d+)?\u00b1\d+(?:[.,]\d+)?")
MAX_WORDS = 1200
MAX_LINKS = 320


@dataclass(frozen=True)
class _Token:
    index: int
    box: list
    text: str

    @property
    def x(self):
        return (self.box[0] + self.box[2]) / 2

    @property
    def y(self):
        return (self.box[1] + self.box[3]) / 2

    @property
    def height(self):
        return self.box[3] - self.box[1]


SUSPECT_SUFFIX = re.compile(r"[/][m\u043c][\u2018\u2019\u201c\u201d\u2032\u2033\x60?*]")


def _unit_sources(sources):
    for i, t in enumerate(sources):
        for unit in _units(t.text):
            if unit in ("A", "V", "\u0410", "\u0412") and t.text == unit and i:
                prior = sources[i - 1]
                if (
                    prior.text.casefold() in ("at", "for", "\u043f\u0440\u0438")
                    and abs(t.y - prior.y) <= min(t.height, prior.height) * 0.6
                ):
                    continue
            yield dict(source=t.index, text=unit)


def _units(text):
    # Preserve the exponent, prefix case and literal spelling. Never split a ratio into a standalone unit.
    if text.endswith("%") and NUMBER.fullmatch(text[:-1]):
        return ["%"]
    units = []
    for regex in (UNIT_RATIO, UNIT):
        for m in regex.finditer(text):
            if "/" in m[0] and SUSPECT_SUFFIX.match(text, m.end() - 2):
                continue
            if m[0] in ("A", "V", "\u0410", "\u0412"):
                prefix = text[: m.start()].rstrip()
                if prefix and prefix[-1] not in ",([" and not prefix[-1].isdigit():
                    continue
                if not prefix and text[m.end() :].strip() not in ("", ".", ")", "]"):
                    continue
            units.append(m[0])
    return units


def _numeric(token):
    if paired := PAIRED.fullmatch(token.text):
        return bool(UNIT.fullmatch(paired[2]))
    match = NUMBER.match(token.text)
    if not match:
        return False
    rest = token.text[match.end() :].strip()
    return not rest or bool(UNIT.fullmatch(rest) or UNIT_RATIO.fullmatch(rest))


def _lines(tokens):
    rows = []
    for t in sorted(tokens, key=lambda t: t.y):
        # Compare against a fixed baseline so a tall token cannot connect two lines.
        if not rows or t.y - rows[-1][0].y > 0.60 * min(t.height, rows[-1][0].height):
            rows.append([])
        rows[-1].append(t)
    return [sorted(row, key=lambda t: t.x) for row in rows]


def _aligned(t, other):
    return abs(t.x - other.x) <= min(0.022, max(0.006, (t.box[2] - t.box[0]) * 0.48))


def _axis(rows, i, t):
    """Require a repeated numeric column. Stop at an intervening header or a large break."""
    support = []
    header = []
    for step in (-1, 1):
        last = t
        for j in range(i + step, i + 17 * step, step):
            if not 0 <= j < len(rows):
                break
            row = rows[j]
            if abs(last.y - row[0].y) > 6 * max(last.height, t.height):
                if abs(last.y - row[0].y) > 8 * t.height or not any(
                    _aligned(t, a) and t.text == a.text and len(t.text) > 8 for a in row
                ):
                    break
            peers = [u for u in row if _aligned(t, u)]
            if len(peers) > 1:
                break
            if not peers:
                continue
            peer = peers[0]
            if _numeric(peer) or TAG.fullmatch(peer.text):
                if header and step < 0:
                    break
                support.append(peer.index)
                last = peer
            elif re.fullmatch(r"[\d \u00a0\u202f]+[.,]\d+", peer.text):
                # A damaged thousands group is not a value or a heading. Look past it for separate support.
                continue
            elif peer.text in ("o", "O", "\u043e", "\u041e"):
                # A ring among zero readings is neither a heading nor proof of a zero.
                last = peer
                continue
            elif step > 0:
                break
            elif NUMBER.match(peer.text) or re.search(r"\d.*\d", peer.text) and not _units(peer.text):
                break
            elif sum(c.isalpha() for c in peer.text) >= 2 or _units(peer.text):
                header.append(peer)
                last = peer
                if len(header) == 3:
                    break
            else:
                continue
    return support, header[::-1]


def _label(row, target):
    """Prefer a local descriptor and its unit. A number to the left is never a parameter name."""
    before = [t for t in row if t.box[2] <= target.box[0]]
    if PAIRED.fullmatch(target.text):
        before = [t for t in before if not PAIRED.fullmatch(t.text)]
    end = next(
        (
            j
            for j in range(len(before) - 1, -1, -1)
            if not TAG.fullmatch(before[j].text) and (any(c.isalpha() for c in before[j].text) or before[j].text == "%")
        ),
        None,
    )
    if end is None:
        return []
    selected = []
    # A voltage class next to a panel name describes the equipment, not the measured column.
    if (
        end > 0
        and RATING.fullmatch(before[end].text)
        and before[end - 1].text.isalpha()
        and before[end - 1].text.isupper()
        and 2 <= len(before[end - 1].text) <= 8
        and 0 <= before[end].box[0] - before[end - 1].box[2] <= 0.02
    ):
        selected.append(before[end])
        end -= 1
    for item in reversed(before[max(0, end - 11) : end + 1]):
        if (
            TAG.fullmatch(item.text)
            or NUMBER.match(item.text)
            or not any(c.isalpha() for c in item.text)
            and item.text != "%"
        ):
            break
        if (
            selected
            and selected[-1].box[0] - item.box[2] > 0.18
            and not (_units(selected[0].text) or "/" in selected[0].text or len(selected[0].text) <= 8)
        ):
            break
        selected.append(item)
    return selected[::-1]


def _continuation(rows, i, t, label):
    """A short wrapped line must start at the descriptor and leave the entire value area empty."""
    if not label or i + 1 == len(rows) or any(_units(a.text) for a in label):
        return []
    nxt = rows[i + 1]
    centered = abs(nxt[0].box[0] + nxt[-1].box[2] - label[0].box[0] - label[-1].box[2]) < 0.02
    if len(nxt) > 8 or (not centered and abs(nxt[0].box[0] - label[0].box[0]) > 0.014):
        return []
    if nxt[0].y - t.y > 1.65 * t.height or any(a.box[2] > label[-1].box[2] + 0.04 for a in nxt):
        return []
    if not nxt[0].text[0].islower() or not any(_units(a.text) for a in nxt):
        return []
    return nxt


def _leading(rows, i, t, label):
    """A wrapped descriptor may end with a unit in a dense row of measurements."""
    if not i or not label or not any(_units(a.text) for a in label):
        return []
    previous = rows[i - 1]
    values = [a for a in rows[i] if _numeric(a)]
    if len(values) < 3 or len(previous) > 8 or not 0 < t.y - previous[0].y < 2.2 * t.height:
        return []
    if not previous[0].text[0].isupper() or not previous[-1].text.endswith((",", "-", "\u00ad")):
        return []
    if previous[-1].box[2] > values[0].box[0] or abs(previous[0].box[0] - label[0].box[0]) > 0.055:
        return []
    if any(_numeric(a) or _units(a.text) for a in previous):
        return []
    return previous


def _group(rows, i, t, label):
    """Carry a standalone percent group only through aligned, populated rows."""
    if not label or len(label) > 3 or any(_units(a.text) for a in label):
        return []
    for j in range(i - 1, max(-1, i - 14), -1):
        prior = rows[j]
        if abs(prior[0].box[0] - label[0].box[0]) > 0.018 or rows[j + 1][0].y - prior[0].y > 2.4 * t.height:
            break
        if len(prior) == 1 and prior[0].text.endswith(":") and _units(prior[0].text) == ["%"]:
            return prior
        if not any(_aligned(t, a) and _numeric(a) for a in prior) or any(_units(a.text) for a in prior):
            break
    return []


def _slanted_label(rows, i, target):
    """Allow a slight skew only for a unique descriptor with a unit touching the value baseline."""
    if not i:
        return []
    candidates = [
        a
        for a in rows[i - 1]
        if a.box[2] < target.box[0]
        and a.box[1] <= target.y <= a.box[3]
        and abs(a.y - target.y) <= min(a.height, target.height) * 0.66
        and sum(c.isalpha() for c in a.text) >= 6
        and _units(a.text)
    ]
    if len(candidates) != 1 or any(_aligned(target, a) and a.box[3] >= candidates[0].y for a in rows[i - 1] if _numeric(a)):
        return []
    return candidates


def _titles(rows, result):
    cells = result.get("cell_map", {}).get("cells", [])
    if not cells:
        return []
    top = min(cell["region"][1] for cell in cells)
    region = result["region"]
    center = (region[0] + region[2]) / 2
    out = []
    for row in rows:
        if not 0 < top - row[0].y < 5 * row[0].height:
            continue
        if abs((row[0].box[0] + row[-1].box[2]) / 2 - center) > 0.07:
            continue
        if len(row) <= 16 and sum(c.isalpha() for t in row for c in t.text) >= 8 and not any(map(_numeric, row)):
            out.append([t.index for t in row])
    return out[-2:]


def corroborate(page, result):
    """Compare a pixel-based sign suggestion with one coincident PDF word. Text layers are untrusted."""
    signs = result["detail"].get("sign_review", [])
    if not 1 <= len(signs) <= 32 or page.rotation:
        return
    width, height = page.rect.width, page.rect.height
    for sign in signs:
        x, y, u, v = sign["region"]
        dx, dy = u - x, v - y
        clip = ((x - dx) * width, (y - dy) * height, (u + dx) * width, (v + dy) * height)
        words = [
            word[4]
            for word in page.get_text("words", clip=clip)
            if x < (word[0] + word[2]) / (2 * width) < u and y < (word[1] + word[3]) / (2 * height) < v
        ]
        if len(words) == 1:
            sign["pdf_word_agrees"] = words[0] == sign["suggestion"]


TOTAL = re.compile(r"^(?:total|\u0438\u0442\u043e\u0433\u043e)\b", re.I)
MONEY = re.compile(r"(?<!\w)\u0440\u0443\u0431\b")


def _total_fragments(row):
    """An unruled total can lose one or more spaces between thousands groups."""
    if not any(TOTAL.match(a.text) for a in row):
        return set()
    end = len(row)
    for a, b in zip(reversed(row), reversed(row[:-1])):
        if a.box[0] - b.box[2] > min(a.height, b.height) or not NUMBER.fullmatch(b.text):
            break
        end -= 1
    group = row[end - 1 :]
    if 2 <= len(group) <= 5 and re.fullmatch(r"\d+(?: \d{3}){2,}(?:[,.]\d+)?", " ".join(a.text for a in group)):
        return {a.index for a in group}
    return set()


def _split_amount(path, tokens, view):
    """Never expose one thousands group as a standalone reading in a single ruled cell."""
    if not path or not 2 <= len(ids := path[0][view]) <= 5 or any(i not in tokens for i in ids):
        return False
    lines = _lines([tokens[i] for i in ids])
    return len(lines) == 1 and bool(re.fullmatch(r"\d{1,3}(?: \d{3})+(?:[,.]\d+)?", " ".join(a.text for a in lines[0])))


def _structure(path, tokens, view):
    """Use the enclosing row and search upward through a continuous run of values."""
    if not path:
        return {}
    target, left, above = path

    def words(cell):
        ids = cell[view]
        return [tokens[i] for i in ids] if all(i in tokens for i in ids) else []

    def numeric(cell):
        group = words(cell)
        return len(group) == 1 and _numeric(group[0])

    if len(words(target)) != 1:
        return {}
    labels, keys, heads = [], [], []
    for n, cell in enumerate(left):
        group = words(cell)
        if numeric(cell):
            # Only a leading key, never an intermediate reading or a shared measurement.
            if n == 0 and cell["bounds"][::2] == target["bounds"][::2]:
                keys.append(group[0].index)
        elif group and any(any(c.isalpha() for c in t.text) or _units(t.text) for t in group):
            labels.append(cell)
    cursor = target["bounds"][0]
    barrier = None
    section = max((c["bounds"][0] for c in labels if c["bounds"][2] > target["bounds"][2]), default=0)

    def option(cell):
        return re.fullmatch(
            r"(?i)(?:option|variant|\u0432\u0430\u0440\u0438\u0430\u043d\u0442)\s+\d{1,3}",
            " ".join(a.text for a in words(cell)),
        )

    for cell in reversed(above):
        i, j, k, l = cell["bounds"]
        if k + 1 != cursor or not words(cell):
            break
        if not heads and (numeric(cell) or [a.text for a in words(cell)] == ["A/R"]):
            cursor = i
            continue
        title = " ".join(a.text for a in words(cell))
        if not heads and option(cell):
            heads.append(cell)
            break
        if (
            not heads
            and NUMBER.match(title)
            and "/" in title
            and any(c["bounds"][1::2] == cell["bounds"][1::2] and c["bounds"][2] == i - 1 and option(c) for c in above)
        ):
            cursor = i
            continue
        if heads and re.fullmatch(r"\+[\d ()-]{8,}", title):
            break
        # Ignore item-wide section labels between a purchasing column and its readings.
        purchasing = (
            any(
                c["bounds"][1::2] == target["bounds"][1::2]
                and c["bounds"][2] == i - 1
                and any(re.search(r"\b(?:qty|price|quantity|\u0446\u0435\u043d\u0430)\b", a.text, re.I) for a in words(c))
                for c in above
            )
            if j == 1 and l > j and not heads
            else False
        )
        if (
            j == 1
            and l > j
            and (purchasing or (l > target["bounds"][1] and re.match(r"^\d+\.?(?:\s|$)", title)))
            and not heads
        ):
            cursor = i
            continue
        if section and i >= section:
            break
        if (
            any(re.search(r"\d", t.text) for t in words(cell))
            and not any(_units(t.text) or "/" in t.text for t in words(cell))
            and j == l
        ):
            barrier = cell["region"][3]
            break
        if heads and (numeric(cell) or not (j <= heads[0]["bounds"][1] and l >= heads[0]["bounds"][3])):
            break
        if not numeric(cell) or j < l:
            if not heads and j < l and cursor < target["bounds"][0]:
                # Distinguish a numeric child heading from the repeated body column.
                child = next((c for c in above if c["bounds"][0] == cursor), None)
                if (
                    child
                    and numeric(child)
                    and not numeric(cell)
                    and (child["region"][3] - child["region"][1] > 1.4 * (target["region"][3] - target["region"][1]))
                ):
                    heads.append(child)
            heads.insert(0, cell)
        if len(heads) >= 3:
            break
        cursor = i

    def pack(cells):
        return [dict(bounds=c["bounds"], words=c[view]) for c in cells]

    record = dict(bounds=target["bounds"], row_path=pack(labels[:6]), header_path=pack(heads), row_keys=keys)
    if barrier is not None:
        record["header_barrier"] = barrier
    return record


def _context(structure, tokens, label, headers):
    """Preserve unit scope separately from the larger set of descriptive words."""
    if not structure:
        return label, headers, label + headers
    rows = [[tokens[i] for i in part["words"]] for part in structure["row_path"]]
    levels = [[tokens[i] for i in part["words"]] for part in structure["header_path"]]
    if rows:
        label = [a for group in rows for a in group]
    if rows and any(part["bounds"][2] > structure["bounds"][2] for part in structure["row_path"]):
        headers = []
    if "header_barrier" in structure:
        headers = [a for a in headers if a.y > structure["header_barrier"]]
    if levels:
        headers = [a for group in levels for a in group]
    unit_rows = label
    if rows and len(rows[-1]) == 1 and UNIT.fullmatch(rows[-1][0].text.rstrip(".")):
        # A dedicated unit cell supersedes dimensions embedded in product descriptions.
        unit_rows = rows[-1]
    elif rows and any(_units(t.text) for t in headers):
        # Do not project embedded ratings in a different product column onto this measurement.
        unit_rows = [
            a
            for group in rows
            if not any(re.search(r"\d", UNIT_RATIO.sub("", UNIT.sub("", t.text))) for t in group)
            for a in group
        ]
    unit_headers = next((level for level in reversed(levels) if any(_units(t.text) for t in level)), headers)
    if rows and re.fullmatch(r"[^\W\d_]{1,8}\s*=", rows[-1][-1].text) and any(_units(t.text) for t in label):
        # A printed assignment starts its own measurement, even under a previous section.
        unit_headers = []
    return label, headers, unit_rows + unit_headers


def _column_units(row, t, headers, context):
    """Limit purchasing units to the column for which they were printed."""
    title = " ".join(a.text for a in headers)
    if re.search(
        r"\b(?:price|amount|cost|\u0446\u0435\u043d\u0430|\u0441\u0443\u043c\u043c\u0430|\u0441\u0442\u043e\u0438\u043c\u043e\u0441\u0442\u044c)\b",
        title,
        re.I,
    ):
        return headers
    right = next((a for a in row if a.box[0] >= t.box[2] and a.text != "|"), None)
    if any(a.text.lower().rstrip(".") in ("qty", "quantity", "\u043a\u043e\u043b-\u0432\u043e") for a in headers):
        if right and right.box[0] - t.box[2] <= 0.04 and right.text in ("meter", "EA", "Piece"):
            return [right]
        return [a for a in context if a in headers or UNIT.fullmatch(a.text.rstrip("."))]
    if (
        right
        and right.box[0] - t.box[2] < 0.014
        and UNIT_RATIO.fullmatch(right.text)
        and any(a.text.lower() == "flow" for a in context)
        and not any(_units(a.text) for a in context)
    ):
        return [right]
    # A count column cannot supply the unit for another number past an intervening reading.
    return [
        a
        for a in context
        if not (
            a.text.rstrip(".").lower() in ("ea", "piece", "\u0448\u0442", "\u0435\u0434")
            and a in row
            and any(a.x < b.x < t.x and _numeric(b) for b in row)
        )
    ]


def _class_key(rows, i, target, support, headers):
    """Distinguish an increasing class scale under a named group from data in that column."""
    if not any(t.text.casefold() == "class" for t in headers):
        return None
    for j in range(i - 1, max(-1, i - 17), -1):
        parent = next((p for p in rows[j] if p in headers and p.text.casefold() == "class"), None)
        if not parent or not any(p.text.casefold() == "rating" for p in rows[j]):
            continue
        children = [a for a in rows[j + 1] if re.fullmatch(r"\d{2,5}", a.text)]
        match = [a for a in children if a.index in support and _aligned(target, a)]
        if len(match) != 1 or match[0].y - parent.y > 2 * parent.height:
            return None
        k = children.index(match[0])
        if 0 < k < len(children) - 1 and int(children[k - 1].text) < int(match[0].text) < int(children[k + 1].text):
            return match[0]
    return None


def links(result, view):
    """Indices always refer to the original boxes of this view, including all possible sign corrections."""
    raw = result[view].get("boxes", [])
    x, y, u, v = result["region"]
    tokens = [
        _Token(i, b, text.strip())
        for i, (b, text) in enumerate(raw)
        if text.strip()
        and len(text) <= 256
        and x <= b[0] < b[2] <= u
        and b[1] < b[3] <= v
        and (y <= b[1] or (view == "sheet" and b[1] < y < (b[1] + b[3]) / 2 and _units(text) and not NUMBER.match(text)))
    ]
    if len(tokens) > MAX_WORDS:
        return dict(status="limit", values=[], titles=[])
    signs = {tuple(s["region"]): i for i, s in enumerate(result[view].get("sign_review", []))}
    scripts = {a["source"]: a for a in result[view].get("script_review", [])}
    rows = _lines(tokens)
    path = sheet_spans.paths(result, view)
    indexed = {t.index: t for t in tokens}
    values = []
    for i, row in enumerate(rows):
        fragments = _total_fragments(row)
        for t in row:
            tag = bool(TAG.fullmatch(t.text))
            tolerance = bool(TOLERANCE.fullmatch(t.text))
            notation = re.fullmatch(r"[A-Z][\u2013-]\d+(?:[.,]\d+)?\s+(.+)", t.text)
            if notation and UNIT_RATIO.fullmatch(notation[1]):
                label = _label(row, t)
                if label:
                    values.append(
                        dict(
                            source=t.index,
                            basis="printed",
                            kind="notation",
                            line=i + 1,
                            peers=[],
                            left=[a.index for a in label],
                            above=[],
                            continuation=[],
                            units=[dict(source=t.index, text=notation[1])],
                            unit_conflict=False,
                            check_power=True,
                            sign_ambiguous=True,
                        )
                    )
                    if len(values) >= MAX_LINKS:
                        return dict(status="limit", values=values, titles=[])
                continue
            if not (_numeric(t) or tag or tolerance) or any(other is not t and _aligned(t, other) for other in row):
                continue
            if any(a.text in ("+", "-", "\u2212", "\u00b1") and 0 <= t.box[0] - a.box[2] < 0.012 for a in row):
                continue
            support, headers = _axis(rows, i, t)
            label = [] if tolerance else (_label(row, t) or _slanted_label(rows, i, t))
            extra = _continuation(rows, i, t, label)
            trail = path(t.index)
            if (not trail and t.index in fragments) or _split_amount(trail, indexed, view):
                continue
            structure = _structure(trail, indexed, view)
            label, headers, context = _context(structure, indexed, label + extra, headers)
            if not structure.get("row_path"):
                prefix = _leading(rows, i, t, label)
                if prefix:
                    label = prefix + label
                    extra = prefix + extra
                group = _group(rows, i, t, label)
                if group:
                    structure["group"] = [a.index for a in group]
                    context += group
            if row and row[0].index != t.index and re.fullmatch(r"(?:19|20)\d{2}", row[0].text):
                if any(
                    _aligned(a, row[0]) and a.text.lower() in ("year", "\u0433\u043e\u0434")
                    for before in rows[:i]
                    for a in before
                ):
                    structure["row_keys"] = [row[0].index]
            if key := _class_key(rows, i, t, support, headers):
                headers.append(key)
                support.remove(key.index)
            inline = _units(t.text)
            direct = (inline or any(_units(a.text) for a in label)) and any(
                sum(c.isalpha() for c in a.text) >= 4 for a in label
            )
            scoped = structure and (
                structure.get("header_path")
                or (
                    structure.get("row_path")
                    and structure.get("header_barrier") is not None
                    and len(label) == 1
                    and sum(c.isalpha() for c in label[0].text) >= 6
                )
                or any(c["bounds"][0] < structure["bounds"][0] for c in structure.get("row_path", ()))
            )
            if not support and not (
                direct or scoped and label and not tolerance or (tolerance and any(_units(a.text) for a in headers))
            ):
                continue
            row_title = " ".join(a.text for a in label)
            if re.search(r"(?i)\b\u0441\s+\u043d\u0434\u0441\b", row_title) and re.search(
                r"(?i)\b\u0431\u0435\u0437\s+\u043d\u0434\u0441\b", " ".join(a.text for a in headers)
            ):
                # Preserve separate currency words, never carry a net heading to a gross amount.
                headers = [a for a in headers if MONEY.search(a.text) and not re.search(r"(?i)\u043d\u0434\u0441", a.text)]
                if "header_path" in structure:
                    structure["header_path"] = []
            sources = [t] if inline else _column_units(row, t, headers, context)
            if not inline and any(TOTAL.match(a.text) for a in label) and any(MONEY.search(a.text) for a in label):
                # Row totals can explicitly reverse the tax basis of the body column.
                sources = label
                headers = []
                if "header_path" in structure:
                    structure["header_path"] = []
            units = list(_unit_sources(sources))
            if any(u["text"] == "\u0440\u0443\u0431" for u in units) and (
                any(TOTAL.match(a.text) for a in label)
                or re.search(r"\b1\s+\u0448\u0442\b", " ".join(a.text for a in headers))
            ):
                units = [u for u in units if u["text"] not in ("%", "\u0448\u0442")]
            link = dict(
                source=t.index,
                basis="column" if support else "span" if scoped else "label_unit",
                kind="tag" if tag else "tolerance" if tolerance else "number",
                line=i + 1,
                peers=support[:4],
                left=[a.index for a in label],
                **structure,
                continuation=[a.index for a in extra if a in label],
                above=[a.index for a in headers],
                units=units,
                unit_conflict=len({a["text"] for a in units}) > 1,
                check_power=any(re.search(r"[23\u00b2\u00b3]", a["text"]) for a in units),
            )
            if t.text.startswith("\u2014"):
                link["sign_ambiguous"] = True
            if any(SUSPECT_SUFFIX.search(a.text) for a in sources):
                link.update(check_power=True, unit_conflict=True)
            checks = [scripts[a.index] for a in [*label, *headers] if a.index in scripts]
            if checks:
                link["script_review"] = [s["source"] for s in checks]
                for check in checks:
                    if check["kind"] == "power":
                        link["check_power"] = True
                        if check["status"] == "conflict":
                            link["unit_conflict"] = True
            if tuple(t.box) in signs:
                link["sign_review"] = signs[tuple(t.box)]
            if paired := PAIRED.fullmatch(t.text):
                link["secondary"] = dict(value=paired[1], unit=paired[2])
            values.append(link)
            if len(values) >= MAX_LINKS:
                return dict(status="limit", values=values, titles=[])
    return dict(status="review_required", values=values, titles=_titles(rows, result))
