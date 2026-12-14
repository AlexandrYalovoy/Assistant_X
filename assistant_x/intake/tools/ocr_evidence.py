# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Page evidence for isolated OCR review. Keep verbatim readings separate from search keys."""

from collections import Counter, defaultdict
import re
import unicodedata

from assistant_x.core.textmap import value_key

TOKEN = re.compile(r"[+\-\u2212\u00b1]?\w+(?:(?<=\d)[.,]\d+\w*)*")
DECIMAL = re.compile(r"([+\-\u2212\u00b1]?\d+),(\d{1,2})")
MALFORMED = re.compile(r"\d[.,]{2,}\d")
MAX_CHECKS = 6


def normalized(text):
    """Fold a narrow set of spelling variants. Never guess a thousands separator, sign or exponent."""
    text = value_key(unicodedata.normalize("NFC", text))
    return TOKEN.sub(lambda m: DECIMAL.sub(r"\1.\2", m[0]) if DECIMAL.fullmatch(m[0]) else m[0], text)


def keys(text):
    return TOKEN.findall(normalized(text).casefold())


def difference(indexed, candidate):
    """Count missing occurrences too. A page match does not establish row or column identity."""
    old = Counter(keys(indexed))
    new = Counter(keys(candidate))
    losses, additions = old - new, new - old
    scale = []
    for token in losses:
        if re.fullmatch(r"[+\-\u2212\u00b1]?\d+[.,]\d+", token):
            integer = re.sub("[.,]", "", token)
            if integer in additions:
                scale.append([token, integer])
    return dict(lost=dict(losses), added=dict(additions), scale=scale)


def anchors(token):
    if len(token) > 64:
        return ()
    if any(c.isdigit() for c in token):
        return (token,)
    return (token[:3], token[-3:]) if len(token) >= 5 else ()


def prioritize(lines, delta):
    """Spend one bounded CPU batch on likely scale errors and ambiguous matching regions first."""
    missing = delta["lost"]
    pieces = defaultdict(set)
    for token in missing:
        for part in anchors(token):
            if len(pieces[part]) < 16:
                pieces[part].add(token)
    scale = {after for _, after in delta["scale"]}
    choices = []
    for i, line in enumerate(lines):
        text, prob = line["text"], line["confidence"]
        tokens = keys(text)
        if not tokens or (len(text.strip()) == 1 and not text.isdecimal()):
            continue
        hints = set()
        for token in tokens:
            for part in anchors(token):
                hints.update(pieces.get(part, ()))
            for number in re.findall(r"\d{2,}", token):
                if 3 <= len(number) <= 16:
                    for value in (number, number[1:], number[:-1]):
                        if value in missing:
                            hints.add(value)
            for word in token.split("_"):
                if len(word) >= 2 and word in missing:
                    hints.add(word)
        numeric = any(ch.isdigit() for ch in text)
        if MALFORMED.search(text):
            rank, reason = 0, "punctuation"
        elif scale.intersection(tokens):
            rank, reason = 1, "scale"
        elif any(word.isdecimal() and len(word) >= 3 for word in hints):
            rank, reason = 2, "possible_loss"
        elif hints and (numeric or prob < 0.95 or "_" in text):
            rank, reason = 3, "possible_loss"
        elif numeric and prob < 0.92:
            rank, reason = 4, "uncertain_number"
        elif 0.35 <= prob < 0.8:
            rank, reason = 5, "uncertain_text"
        else:
            continue
        choices.append((rank, abs(prob - 0.78), i, reason, sorted(hints)[:5]))
    return [dict(line=i, reason=reason, hints=hints) for _, _, i, reason, hints in sorted(choices)[:MAX_CHECKS]]


def compare(first, second):
    """A matching reading is only a transcription result."""
    if not second.strip():
        return "unread"
    if first == second:
        return "same"
    if normalized(first) == normalized(second):
        return "format"
    if difference(first, second)["scale"] or difference(second, first)["scale"]:
        return "scale"
    return "conflict"
