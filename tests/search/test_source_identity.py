# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from assistant_x.search import context
from assistant_x.search.source_identity import identity_check


def test_source_number_stays_unconfirmed_on_a_different_sheet():
    title = "Report No. 371/22"
    pages = [
        dict(code="P-00001", pdf_page=1, title=title, text="Report No. 371/222"),
        dict(code="P-00002", pdf_page=1, title=title, text="Report No. 371/22."),
    ]
    result = context.for_agent(dict(query=title, pages=pages, matches=[]))
    a, b = result["pages"]
    assert "unconfirmed" in a["identity_check"] and a["text"] == pages[0]["text"]
    assert "identity_check" not in b and "identity_check" not in pages[0]
    assert not identity_check("Report No. 42", pages[0])


@pytest.mark.parametrize(
    "label",
    [
        "Supplier:",
        "Vendor |",
        "\u041d\u0430\u0438\u043c\u0435\u043d\u043e\u0432\u0430\u043d\u0438\u0435 \u043f\u043e\u0441\u0442\u0430\u0432\u0449\u0438\u043a\u0430:**",
    ],
)
def test_catalog_name_and_supplier_must_be_checked_independently(label):
    page = dict(code="X-00001", pdf_page=1, title='Offer "Delta" \u2116 821A', text=label + " Otter")
    assert "supplier" in identity_check('Offer "Delta"', page)
    assert "supplier" in identity_check("Offer \u2116 821A", page)
    assert not identity_check("Pipe size", page)
    assert not identity_check('Offer "Delta"', dict(page, text="Advert for Delta"))


def test_an_article_title_is_not_verified_by_a_catalog_entry():
    title = "Stability of the oil emulsion"
    page = dict(code="J-00001", pdf_page=2, title=title + " (Journal, 2021)", text="Results")
    assert "opening page" in identity_check(title, page)
    assert not identity_check("emulsion", page)
    assert not identity_check(title, dict(page, text=title))


def test_nearby_identifiers_never_become_silent_corrections():
    q = "STN-12 ABBB-5"
    page = dict(code="P-00001", pdf_page=1, text="STN-12 ABBC-5")
    warning = identity_check(q, page)
    assert "ABBB-5" in warning and "ABBC-5" in warning and "Do not transfer" in warning
    assert not identity_check("ABBB-5", page)
    assert not identity_check(q, dict(page, text=page["text"] + " ABBB-5"))
    assert not identity_check(q, dict(page, text=page["text"] + " ABBD-5"))


def test_quoted_name_typo_is_only_a_hint():
    page = dict(code="L-00001", pdf_page=7, text="Findings", title="Overland report")
    assert "spelling" in identity_check('From "Ovelrand"', page)
    assert not identity_check('From "Overland"', page)
    assert not identity_check('From "Ovelrand-2"', page)
