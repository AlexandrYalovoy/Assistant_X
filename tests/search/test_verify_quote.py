# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""verify_quote (search/retrieval.py, the MCP tool): a quote compared with the page by its skeleton (common.skeleton):
Russian and English, yo and ye, the kinds of dashes and quotes, OCR Latin letters in Cyrillic words, Markdown marks;
a quote on the next page, a quote with a wrong number, a quote that is not there."""

import pytest

from assistant_x.core.common import skeleton
from assistant_x.server import mcp_server

PAGES = {  # code -> {page: text}
    "L-00009": {
        4: "Глава 3\n\nДебит скважины определяют по табл. 1 с учётом обводнённости продукции и газового фактора.",
        5: "Коэффициент сжимаемости находят по графику Стэндинга — Каца; «газовый фактор» берут по замеру.\n\n"
        "| Способ | Дебит, м3/сут |\n|---|---|\n| ЭЦН | 120 |",
        6: "Опытные испытания насоса: наработка на отказ составила 400 суток, вибрация в норме, утечек нет. "
        "Корпус сепар\u0061тора проверяют на прочность.",  # an OCR Latin "a" in a Cyrillic word
    },
    "B-00002": {
        10: "The allowable gas velocity is found by the Souders–Brown equation with the factor of the mesh pad.",
        11: "Sizing of “vertical” separators — see the chart; don’t exceed the allowable velocity.",
    },
}


@pytest.fixture
def pages(lib, monkeypatch):
    """The Library of the mini base answering with the pages above (no labels, no flags)."""
    monkeypatch.setattr(lib, "page_text", lambda code, page: PAGES.get(code, {}).get(page))
    monkeypatch.setattr(lib, "page_info", lambda code, start, end: {})
    return lib


def test_skeleton():
    assert skeleton("  С учётом\nОБВОДНЁННОСТИ ") == skeleton("с учетом обводненности")
    assert skeleton("Стэндинга — Каца") == skeleton("Стэндинга - Каца") == skeleton("Стэндинга – Каца")
    assert skeleton("«газовый фактор»") == skeleton('"газовый фактор"') == skeleton("“газовый фактор”")
    assert skeleton("сепар\u0061тор") == skeleton("сепаратор")  # a Latin a in a Cyrillic word
    assert skeleton("**Таблица** | ЭЦН | 120 |") == skeleton("Таблица ЭЦН 120")
    assert skeleton("мягкий\u00adперенос") == skeleton("мягкийперенос") and skeleton("ﬁ") == "fi"  # NFKC
    # night of 2026-10-28: two quotes of the library were "not word for word" for these only
    assert skeleton("должны быть забрако- ваны или") == skeleton("должны быть забракованы или")
    assert skeleton("_прямолинейность_ измеряют на длине гладкой _части_") == skeleton(
        "прямолинейность измеряют на длине гладкой части"
    )
    assert skeleton("|_DN_300 и менее|75|") == skeleton("DN 300 и менее 75")  # italics glued to a number (N-00273)
    assert skeleton("snake_case") == "snake_case" and skeleton("нефте- и газо-") != skeleton("нефтеи газо-")


@pytest.mark.parametrize(
    "code, page, quote",
    [
        ("L-00009", 4, "с учетом обводненности продукции"),  # ye for yo
        ("L-00009", 5, "по графику Стэндинга - Каца"),  # a hyphen for the dash of the page
        ("L-00009", 5, '"газовый фактор" берут по замеру'),  # straight quotes for guillemets
        ("L-00009", 5, "ЭЦН 120"),  # a row of a Markdown table
        ("L-00009", 6, "Корпус сепаратора проверяют"),  # the page has an OCR Latin letter
        ("B-00002", 10, "the allowable gas velocity is found by the Souders-Brown equation"),
        ("B-00002", 11, 'Sizing of "vertical" separators - see the chart; don\'t exceed'),
    ],
)
def test_found_word_for_word(pages, code, page, quote):
    r = pages.verify_quote(code, page, quote)
    assert (r["status"], r["page"], r["exact"], r["ratio"]) == ("found", page, True, 1.0)
    assert skeleton(quote) in skeleton(r["closest"]) or r["ratio"] == 1.0


def test_found_on_the_next_page(pages):
    r = pages.verify_quote("l-00009", 5, "наработка на отказ составила 400 суток")
    assert (r["status"], r["code"], r["page"], r["asked"], r["exact"]) == ("found_nearby", "L-00009", 6, 5, True)


def test_found_with_a_wrong_number(pages):
    r = pages.verify_quote("L-00009", 6, "наработка на отказ составила 450 суток, вибрация в норме")
    assert r["status"] == "found" and not r["exact"] and 0.9 <= r["ratio"] < 1
    assert r["diff"] == "«450» → «400»" and "400 суток" in r["closest"]


def test_not_found(pages):
    r = pages.verify_quote("B-00002", 10, "the separator is sized by the residence time of the liquid")
    assert r["status"] == "not_found" and r["page"] in (9, 10, 11) and r["ratio"] < 0.9
    assert r["closest"] and r["diff"]
    assert pages.verify_quote("B-00002", 40, "anything")["diff"] == "no text of this page in the library"
    assert pages.verify_quote("B-00002", 10, "  ")["diff"] == "an empty quote"


def test_an_elided_quote(pages):
    """A quote cut with "…" or "..." (the live test of 0.4: "Перепад давления … равен …"): its parts are found in
    order on one page; parts out of order, or a part that is not there, are not."""
    r = pages.verify_quote("L-00009", 6, "наработка на отказ … вибрация в норме ... утечек нет")
    assert (r["status"], r["page"], r["exact"]) == ("found", 6, True) and "elided" in r["diff"]
    r = pages.verify_quote("L-00009", 5, "наработка на отказ… утечек нет")
    assert (r["status"], r["page"], r["exact"]) == ("found_nearby", 6, True)
    assert pages.verify_quote("L-00009", 6, "утечек нет … наработка на отказ")["exact"] is False  # not in order
    assert pages.verify_quote("L-00009", 6, "наработка на отказ … 500 часов")["exact"] is False


def test_a_quote_too_long_to_check(pages):
    r = pages.verify_quote("L-00009", 6, "наработка на отказ " * 200)
    assert r["status"] == "not_found" and "longer than" in r["diff"] and not r["closest"]


def test_the_tool_on_the_mini_base(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    assert (
        mcp_server.verify_quote("N-00001", 2, "с учетом обводненности продукции")
        == "Found word for word on PDF 2 of N-00001."
    )
    near = mcp_server.verify_quote("N-00001", 1, "Замер выполняют на замерной установке")
    assert (
        near.startswith("Not on PDF 1, but on the neighbouring PDF 2 of N-00001, word for word.") and "Cite PDF 2." in near
    )
    cut = mcp_server.verify_quote("N-00001", 2, "с учетом … продукции")
    assert cut.startswith("Found on PDF 2 of N-00001: an elided quote") and "word for word" in cut
    out = mcp_server.verify_quote("N-00001", 2, "сепаратор рассчитывают по времени пребывания жидкости")
    assert out.startswith("Not found on PDF 1–3 of N-00001.") and '"(paraphrase)"' in out


def test_the_tool_warns_about_the_page(rich, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", rich)
    out = mcp_server.verify_quote("N-00001", 3, "ЭЦН 120")
    assert out.startswith("Found word for word on PDF 3 (p. 9) of N-00001.")
    assert "\nPage: recognition score 55 of 100" in out and "complex table on this page" in out


def test_quantities_keep_token_boundaries_sign_and_unit_case(pages, monkeypatch):
    monkeypatch.setattr(
        pages, "page_text", lambda code, number: "Limits are 15 mm, -8 kPa, 0.7 MPa and 6 MW." if number == 4 else None
    )
    for wrong in ("5 mm", "15 m", "8 kPa", "7 MPa", "6 mW", "Limits are … 5 mm"):
        assert not pages.verify_quote("L-00009", 4, wrong)["exact"], wrong
    for right in ("15 mm", "-8 kPa", "0.7 MPa", "6 MW", "Limits are … 15 mm"):
        assert pages.verify_quote("L-00009", 4, right)["exact"], right


@pytest.mark.parametrize(
    "source,wrong",
    [
        ("Pressure MPa", "Pressure mPa"),
        ("mPa", "MPa"),
        ("\u041c\u041f\u0430", "\u043c\u041f\u0430"),
        ("Pressures at the separator outlet in MPa", "Pressures at the separator outlet in mPa"),
        ("1/MPa", "1/mPa"),
    ],
)
def test_pressure_prefix_change_is_not_a_near_match(pages, monkeypatch, source, wrong):
    monkeypatch.setattr(pages, "page_text", lambda code, number: source if number == 4 else None)
    check = pages.verify_quote("L-00009", 4, wrong)
    assert check["status"] == "not_found" and not check["exact"]
    assert "pressure prefix" in check["diff"]
    assert pages.verify_quote("L-00009", 4, source)["exact"]


def test_same_page_and_nearby_candidates_keep_pressure_case(pages, monkeypatch):
    data = {4: "| MPa | mPa |", 5: "Pressure MPa", 6: "Pressure mPa"}
    monkeypatch.setattr(pages, "page_text", lambda code, number: data.get(number))
    result = pages.verify_quote("L-00009", 4, "mPa")
    assert result["exact"] and result["closest"] == "mPa"
    result = pages.verify_quote("L-00009", 5, "Pressure mPa")
    assert result["exact"] and result["status"] == "found_nearby" and result["page"] == 6
    assert pages.verify_quote("L-00009", 5, "PRESSURE")["exact"]
