# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Review-only links in partly ruled tables. Keep the two OCR scales and the printed grid independent."""

from dataclasses import dataclass
import re

from assistant_x.core.textmap import UNIT_RATIO

NUMBER = re.compile(
    r"[+\-\u2212\u2013\u00b1]?(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)"
    r"(?:[.,]\d+)?(?:[Ee][+\-]?\d+)?(?:\u00b1\d+(?:[.,]\d+)?)?"
)
UNIT = re.compile(
    r"(?<![\w/])(?:[kMm]?Pa|bar|[kM]?W|rpm|RPM|kg|mm|m[23\u00b2\u00b3]?|kN|Hz|V|A|Piece|"
    r"[\u043a\u041c]?\u0412\u0442/(?:\u0441\u0443\u0442|\u0447)|\u043e\u0431/\u043c\u0438\u043d|"
    r"[\u043a\u041c\u043c]?\u041f\u0430|\u0431\u0430\u0440|[\u043a\u041c]?\u0412\u0442|"
    r"\u043a?\u0433|\u043c\u043c?[23\u00b2\u00b3]?|\u043a\u041d|\u0410|\u0412|\u0413\u0446|\u0448\u0442|\u0440\u0443\u0431|"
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


def _units(text):
    # Preserve the exponent, prefix case and literal spelling. Never split a ratio into a standalone unit.
    units = []
    for regex in (UNIT_RATIO, UNIT):
        for m in regex.finditer(text):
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


def links(result, view):
    """Indices always refer to the original boxes of this view, including all possible sign corrections."""
    raw = result[view].get("boxes", [])
    x, y, u, v = result["region"]
    tokens = [
        _Token(i, b, text.strip())
        for i, (b, text) in enumerate(raw)
        if text.strip() and len(text) <= 256 and x <= b[0] < b[2] <= u and y <= b[1] < b[3] <= v
    ]
    if len(tokens) > MAX_WORDS:
        return dict(status="limit", values=[], titles=[])
    signs = {tuple(s["region"]): i for i, s in enumerate(result[view].get("sign_review", []))}
    rows = _lines(tokens)
    values = []
    for i, row in enumerate(rows):
        for t in row:
            tag = bool(TAG.fullmatch(t.text))
            tolerance = bool(TOLERANCE.fullmatch(t.text))
            if not (_numeric(t) or tag or tolerance) or any(other is not t and _aligned(t, other) for other in row):
                continue
            if any(a.text in ("+", "-", "\u2212", "\u00b1") and 0 <= t.box[0] - a.box[2] < 0.012 for a in row):
                continue
            support, headers = _axis(rows, i, t)
            label = [] if tolerance else (_label(row, t) or _slanted_label(rows, i, t))
            extra = _continuation(rows, i, t, label)
            inline = _units(t.text)
            direct = (inline or any(_units(a.text) for a in label + extra)) and any(
                sum(c.isalpha() for c in a.text) >= 4 for a in label
            )
            if not support and not (direct or (tolerance and any(_units(a.text) for a in headers))):
                continue
            sources = [t] if inline else [*label, *extra, *headers]
            units = [dict(source=a.index, text=unit) for a in sources for unit in _units(a.text)]
            link = dict(
                source=t.index,
                basis="column" if support else "label_unit",
                kind="tag" if tag else "tolerance" if tolerance else "number",
                line=i + 1,
                peers=support[:4],
                left=[a.index for a in label + extra],
                continuation=[a.index for a in extra],
                above=[a.index for a in headers],
                units=units,
                unit_conflict=len({a["text"] for a in units}) > 1,
                check_power=any(re.search(r"[23\u00b2\u00b3]", a["text"]) for a in units),
            )
            if tuple(t.box) in signs:
                link["sign_review"] = signs[tuple(t.box)]
            if paired := PAIRED.fullmatch(t.text):
                link["secondary"] = dict(value=paired[1], unit=paired[2])
            values.append(link)
            if len(values) >= MAX_LINKS:
                return dict(status="limit", values=values, titles=[])
    return dict(status="review_required", values=values, titles=_titles(rows, result))
