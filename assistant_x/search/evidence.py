# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Match extracted text without confusing a string match with an engineering check."""

import re

from assistant_x.core.common import skeleton
from assistant_x.core.textmap import has_formula, PRESSURE, UNCERTAIN_UNIT

PRESSURE_TOKEN = re.compile(PRESSURE.pattern, re.I)
NOT_IN_FORCE = re.compile(
    r"(?:\u043d\u0435\s+\u043f\u0440\u0438\u043c\u0435\u043d\u044f\u0435\u0442\u0441\u044f\s+\u0441\s+\d{2}\.\d{2}\.\d{4}|"
    r"\b(?:not in force|withdrawn)(?:\s+since\s+\d{4}-\d{2}-\d{2})?)",
    re.I,
)


def validity_notice(text):
    """Return a short validity notice only from the page header, never from a cited discussion in its body."""
    head = " ".join((text or "")[:800].split())
    match = NOT_IN_FORCE.search(head)
    return {"status": "not_in_force", "notice": match.group(0), "basis": "page_header"} if match else {}


def _units(text):
    """Preserve numeric case, signs, powers, word order and physical table row boundaries."""
    return " ".join(text.replace("|", " ").split())


def exact_parts(page, parts):
    """Find complete tokens in order. An elision establishes only the presence of its parts."""
    parts = [s.strip() for s in parts if s.strip()]
    if not page or not parts:
        return False
    numeric = any(c.isdigit() for s in parts for c in s)
    # Even a standalone column header must distinguish milli from mega.
    norm = _units if numeric or any(PRESSURE_TOKEN.search(s) for s in parts) else skeleton
    # A prose paragraph can wrap. A line inside a Markdown table cannot join another row.
    rows = page.splitlines() if "|" in page else [page]
    body = "\n".join(norm(line) for line in rows)
    at = 0
    for s in parts:
        term = norm(s)
        if not term:
            return False
        left = r"(?<!\w)" if term[0].isalnum() else ""
        right = r"(?!\w)" if term[-1].isalnum() else ""
        if numeric:
            if term[0].isdigit():
                left += r"(?<![.,+\-−±<>≤≥–—/])(?<![+\-−±<>≤≥–—/] )(?<!\d )"
            if term[-1].isalnum():
                right += r"(?![.,]\d| *[/^·])"
            if term[-1].isdigit():
                right += r"(?! *[–—−\-±%‰]|\x20\d{3}\b)"
        match = re.compile(left + re.escape(term) + right).search(body, at)
        if not match:
            return False
        at = match.end()
    return True


def risks(text, flags=""):
    result = [k for k in ("formula", "complex_table", "garbled", "doubled", "dpi_reduced") if k in (flags or "").split(",")]
    if "ocr_unverified" in (flags or "").split(","):
        result.append("ocr_unverified")
    if "ocr_disagreement" in (flags or "").split(","):
        result.append("ocr_disagreement")
    if "formula" not in result and has_formula(text):
        result.append("formula")
    if "uncertain_unit" in (flags or "").split(",") or UNCERTAIN_UNIT.search(text):
        result.append("uncertain_unit")
    if "\ufffd" in text:
        result.append("replacement_character")
    return result
