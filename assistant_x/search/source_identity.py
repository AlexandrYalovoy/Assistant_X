# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Distinguish catalog locators from text printed on a source. Never infer a supplier from a logo."""

import re

NUMBER = re.compile(r"(?:\u2116|\bno\.|(?<!\w)#)\s*(\d[\w./-]{0,45})", re.I)
SUPPLIER = re.compile(r"\b(?:supplier|vendor|\u043f\u043e\u0441\u0442\u0430\u0432\u0449\u0438\u043a\u0430?)\s*[*|:]+", re.I)
QUOTED = re.compile(r'[\u00ab"]([^\u00bb"\n]{3,100})[\u00bb"]')


def _numbers(text):
    return {m.rstrip(".").casefold() for m in NUMBER.findall(text)}


def identity_check(query, page):
    """Return compact verification instructions, never a correction based on OCR alone."""
    title = page.get("title") or ""
    text = page.get("text") or ""
    if not title or not text or not query:
        return ""
    asked = _numbers(query) & _numbers(title)
    checks = []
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
