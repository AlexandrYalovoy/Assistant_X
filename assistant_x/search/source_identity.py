# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Distinguish catalog locators from text printed on a source. Never infer a supplier from a logo."""

import re

from assistant_x.core.lang import homoglyphs

NUMBER = re.compile(r"(?:\u2116|\bno\.|(?<!\w)#)\s*(\d[\w./-]{0,45})", re.I)
SUPPLIER = re.compile(r"\b(?:supplier|vendor|\u043f\u043e\u0441\u0442\u0430\u0432\u0449\u0438\u043a\u0430?)\s*[*|:]+", re.I)
QUOTED = re.compile(r'[\u00ab"]([^\u00bb"\n]{3,100})[\u00bb"]')
ASSET = re.compile(r"(?<![\w-])([^\W\d_]{2,12})-(\d{1,6})(?![\w-]|\.\d)")


def asset_tags(text):
    return {(homoglyphs(name.casefold()), num): name + "-" + num for name, num in ASSET.findall(text)}


def _close(a, b):
    if len(a) != len(b) or len(a) < 4 or a[:2] != b[:2] or a == b:
        return False
    # One substituted letter, transposition, or one displaced letter in an abbreviation.
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    if len(diff) == 1:
        return True
    if len(diff) != 2:
        return False
    i, j = diff
    return j == i + 1 and (a[i] == b[j] or a[j] == b[i])


def near_asset(asked, found):
    """One differing label with unchanged digits and a second, exact asset on the same page."""
    if not asked.keys() & found.keys() or len(asked.keys() - found.keys()) != 1:
        return None
    name, num = next(iter(asked.keys() - found.keys()))
    options = [tag for tag in found if tag[1] == num and tag not in asked and _close(name, tag[0])]
    if len(options) == 1:
        return asked[name, num], found[options[0]]
    return None


def _numbers(text):
    return {m.rstrip(".").casefold() for m in NUMBER.findall(text)}


def swapped_name(query, title):
    """Only adjacent letters in a quoted long word. Never correct digits or equipment tags."""
    words = [s for s in QUOTED.findall(query) if s.isalpha() and 7 <= len(s) <= 40]
    if len(words) != 1:
        return None
    word = words[0].casefold()
    labels = {w.casefold() for w in re.findall(r"\b[^\W\d_]+\b", title)}
    if word in labels:
        return None
    alternatives = {word[:i] + word[i + 1] + word[i] + word[i + 2 :] for i in range(len(word) - 1)}
    if len(matches := alternatives & labels) == 1:
        return words[0], matches.pop()
    return None


def identity_check(query, page):
    """Return compact verification instructions, never a correction based on OCR alone."""
    title = page.get("title") or ""
    text = page.get("text") or ""
    if not text or not query:
        return ""
    tags = asset_tags(query)
    checks = []
    if swapped_name(query, title):
        checks.append("Possible spelling difference in the quoted name. Check the original before attribution.")
    if len(tags) >= 2 and (pair := near_asset(tags, asset_tags(text))):
        checks.append(
            f"Different identifiers: requested {pair[0]}, page text {pair[1]}. Verify the image. "
            "Report the difference. Do not transfer values between assets."
        )
    asked = _numbers(query) & _numbers(title)
    if asked and not asked <= _numbers(text):
        checks.append("Catalog number unconfirmed. Check the printed number on PDF 1 and report any mismatch.")
    if page["pdf_page"] == 1 and SUPPLIER.search(text):
        names = {s.casefold() for s in QUOTED.findall(title)}
        if asked or names.intersection(s.casefold() for s in QUOTED.findall(query)):
            checks.append("Use the supplier field on the image. Distinguish it from the catalog name and logos.")
    if page["code"].startswith("J-") and page["pdf_page"] != 1:
        stub = title.partition(" (")[0].strip()
        if len(stub.split()) >= 5 and stub.casefold() in query.casefold() and stub.casefold() not in text.casefold():
            checks.append("Verify the article title on its opening page. Report differences from the catalog.")
    return " ".join(checks)
