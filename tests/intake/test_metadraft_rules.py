# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The rules of the card draft found wrong by the first real batch (audit 6): a designation the document only cites,
"OST" inside "GOST", truncated numbers, a title from a page of authors, the genre of a slide deck, a contents made of
picture names, the order of the parts of a book in many files, the draft of a file written as soon as it is done."""

import json

import pytest

from assistant_x.core import textmap
from assistant_x.core.formats import natural_key
from assistant_x.intake import build, meta_schema, metadraft, prepare
from assistant_x.intake.state import State


def page(n, text):
    return f"=== page {n} ===\n\n{text}\n"


# ---------- designations ----------


@pytest.mark.parametrize(
    "text, want",
    [
        ("ГОСТ 12124-80", ["ГОСТ 12124-80"]),  # one reference, no "ОСТ 12124-80" inside it
        ("по ГОСТ 8.417-81 и ГОСТ 12.2.063-2015", ["ГОСТ 8.417-81", "ГОСТ 12.2.063-2015"]),
        ("ГОСТ 12.2.0632015", []),  # the year glued to the number by OCR: no designation
        ("РД 0 и СП 2", []),  # pieces of a line
        ("СП 231.1311500.2015", ["СП 231.1311500.2015"]),  # a long group that is a number
        ("ОСТ 39-225-88", ["ОСТ 39-225-88"]),
    ],
)
def test_references(text, want):
    assert [r["designation"] for r in metadraft.references(text)] == want


def test_a_book_citing_a_standard_is_no_standard():
    """Markin's book cites a GOST in its preface: the designation is a reference, the genre is a book (M-021)."""
    md = page(1, "А. Н. МАРКИН\n\nНЕФТЕПРОМЫСЛОВАЯ ХИМИЯ\n\nМосква: Недра, 2005") + page(
        2, "Предисловие\n\nТребования к реагентам приведены в соответствии с\nГОСТ 12.2.063-2015 и другими документами."
    )
    d = metadraft.draft(md, "Маркин.pdf")
    assert "designation" not in d and d["doc_type"] == "book"
    assert {"designation": "ГОСТ 12.2.063-2015"} in d["references"]


def test_own_designation_of_a_standard():
    pages = ["НАЦИОНАЛЬНЫЙ СТАНДАРТ\nРОССИЙСКОЙ ФЕДЕРАЦИИ\n\nГОСТ Р 51858-2002\n\nНЕФТЬ\nОбщие технические условия"]
    assert metadraft.own_designation(pages) == "ГОСТ Р 51858-2002"
    assert metadraft.own_designation(["Требования ГОСТ 1234-80 обязательны"]) is None  # inside a sentence
    assert metadraft.own_designation(["a", "b", "ГОСТ 1234-80"]) is None  # only the first two pages


# ---------- title and genre ----------


def test_title_skips_a_page_of_names():
    pages = [
        "Редакционный совет:\nИванов И. И., Петров П. П.\nСидоров С. С.\nКозлов К. К.",
        "ТЕХНОЛОГИЯ ПОДГОТОВКИ ГАЗА\nУчебное пособие",
    ]
    assert metadraft.title_of(pages) == "Технология подготовки газа"
    assert (
        metadraft.title_of(["ISBN 978-5-00-000000-0\nНаучный редактор\nСЕПАРАЦИЯ НЕФТИ И ГАЗА"]) == "Сепарация нефти и газа"
    )


@pytest.mark.parametrize("ext, want", [("pptx", "presentation"), ("ppt", "presentation"), ("xlsx", "dataset")])
def test_genre_by_format(ext, want):
    assert metadraft.doc_type_of("УСТАНОВКАОСУШКИГАЗА", None, ext) == want
    assert metadraft.draft(page(1, "УСТАНОВКА ОСУШКИ ГАЗА"), f"slides.{ext}")["doc_type"] == want


# ---------- contents ----------


def test_contents_without_picture_names_and_with_chapter_titles():
    pages = [
        (1, "# Глава 1\n\nСепарация нефти и газа\n\nтекст"),
        (2, "# img_12.png\n\nтекст"),
        (3, "# Глава 2\n\nОсушка природного газа\n\nтекст"),
        (4, "# Глава 3\n\nОчистка газа от сероводорода\n\nтекст"),
    ]
    toc, _ = metadraft.contents(pages)
    titles = [t["title"] for t in toc]
    assert titles == [
        "Глава 1. Сепарация нефти и газа",
        "Глава 2. Осушка природного газа",
        "Глава 3. Очистка газа от сероводорода",
    ]


def test_plain_caption_list_is_not_used_as_actual_table_locations():
    pages = [
        (
            1,
            "List of tables\nTable 1 Types of Capacitors . . . . 13\n"
            "Table 2 Types of Transformers . . . . 21\nTable 3 Types of Reactors . . . . 34",
        ),
        (2, "Table 1 — Actual measurements\n| Item | Value |\n|---|---|\n| A | 12 |"),
    ]
    tracker = textmap.SectionTracker(pages)
    assert 1 in tracker.toc and 2 not in tracker.toc
    _, objects = textmap.build(pages)
    assert objects == {("t", "1"): 2}


def test_noisy_contents_left_out():
    """Lines that all point to one page, or most of them service lines: no contents is better than a wrong one."""
    same = [(1, "# Москва, 2005\n# Издательство Недра\n# Редакционный совет\n# Глава")] + [(i, "текст") for i in range(2, 6)]
    assert metadraft.contents(same)[0] == []


def test_heading_ok():
    assert metadraft.heading_ok("5.3 Сепараторы")
    assert metadraft.heading_ok("Осушка природного газа")
    assert metadraft.heading_ok("Введение")  # one word of a contents page
    assert not metadraft.heading_ok("Глава 3")  # a chapter without its title
    assert not metadraft.heading_ok("img_3.png")
    assert not metadraft.heading_ok("2005")
    assert not metadraft.heading_ok("Москва, 2005")
    assert not metadraft.heading_ok("ΔT = T1 - T2")


# ---------- the order of the files and the parts ----------


def test_natural_order():
    names = ["Глава 10.doc", "Глава 2.doc", "Глава 1.doc"]
    assert sorted(names, key=natural_key) == ["Глава 1.doc", "Глава 2.doc", "Глава 10.doc"]


def test_walk_in_natural_order(tmp_path):
    for n in ("Глава 10.doc", "Глава 2.doc", "Глава 1.doc"):
        (tmp_path / n).write_bytes(b"x")
    assert [rel for _, rel in prepare.walk(tmp_path)] == ["Глава 1.doc", "Глава 2.doc", "Глава 10.doc"]


def test_part_order():
    rows = [({"order": 3}, "b/Глава 1.doc", "T0003"), ({}, "b/Глава 10.doc", "T0002"), ({}, "b/Глава 2.doc", "T0004")]
    got = [t for m, rel, t in sorted(rows, key=lambda x: build.part_order(*x))]
    assert got == ["T0003", "T0004", "T0002"]  # a given order first, the rest by name with numbers as numbers
    ordered = sorted([({"order": 2}, "x", "T9"), ({"order": 1}, "y", "T8")], key=lambda x: build.part_order(*x))
    assert [t for *_, t in ordered] == ["T8", "T9"]


def test_part_order_checked():
    meta = {
        "T0001": {"sec": "N", "en": "Book", "title": {"en": "Book", "ru": "Книга"}},
        "T0002": {"part": "T0001", "order": 0},
    }
    errors = meta_schema.check(meta, languages=["ru", "en"])
    assert any("order=0" in e for e in errors)


# ---------- folder books ----------


def test_book_in_a_folder_of_chapters():
    rows = [
        {"tid": "T0001", "rel": "Книга/Введение.doc"},
        {"tid": "T0002", "rel": "Книга/Глава 10.doc"},
        {"tid": "T0003", "rel": "Книга/Глава 2.doc"},
        {"tid": "T0004", "rel": "Книга/Глава 1.doc"},
        {"tid": "T0005", "rel": "Другое/отчёт.pdf"},
    ]
    assert metadraft.book_groups(rows) == [("Книга", "T0004", ["T0001", "T0003", "T0002"])]
    drafts = [{"tid": r["tid"], "title": {"ru": "x"}, "sec": "B"} for r in rows]
    metadraft.group_books(drafts, rows)
    by = {d["tid"]: d for d in drafts}
    assert by["T0004"]["title"] == {"ru": "Книга"} and by["T0004"]["question"]
    assert by["T0003"] == {"tid": "T0003", "part": "T0004", "what": "Глава 2", "order": 3, "draft": True}
    assert by["T0005"]["sec"] == "B"  # a file of another folder stays a document


def test_folder_with_a_contents_file():
    rows = [{"tid": "T0001", "rel": "Книга/Оглавление.doc"}, {"tid": "T0002", "rel": "Книга/Часть первая.doc"}]
    assert metadraft.book_groups(rows) == [("Книга", "T0001", ["T0002"])]
    assert metadraft.book_groups([{"tid": "T1", "rel": "a/x.doc"}, {"tid": "T2", "rel": "a/y.doc"}]) == []


# ---------- drafts during the batch ----------


def _state(tmp_path, rels):
    state = State(tmp_path / "state.sqlite")
    (tmp_path / "md").mkdir()
    for rel in rels:
        t = state.add(rel, 1)
        state.update(t, status="done")
        (tmp_path / "md" / f"{t}.md").write_text(page(1, "СЕПАРАЦИЯ НЕФТИ И ГАЗА\nМосква: Недра, 2005"), encoding="utf-8")
    return state


def test_drafts_appended_per_file(tmp_path):
    state = _state(tmp_path, ["a.pdf", "b.pdf"])
    assert metadraft.write_drafts(tmp_path, state, tids=["T0001"], append=True) == 1
    assert metadraft.write_drafts(tmp_path, state, tids=["T0002"], append=True) == 1
    assert metadraft.write_drafts(tmp_path, state, tids=["T0001"], append=True) == 1  # again: replaced, not doubled
    lines = [json.loads(x) for x in (tmp_path / "meta_draft.jsonl").read_text(encoding="utf-8").splitlines()]
    assert sorted(d["tid"] for d in lines) == ["T0001", "T0002"]
    assert metadraft.write_drafts(tmp_path, state) == 2  # the pass at the end writes the file anew


def test_the_batch_drafts_a_file_as_soon_as_it_is_done(project, monkeypatch):
    from assistant_x.intake import pipeline as intake
    from tests.intake.test_intake_pool import FakePool

    root, cfg = project
    monkeypatch.setenv("AX_FP_CACHE", str(cfg.fingerprints))
    monkeypatch.setattr(intake.Batch, "pool", lambda self: FakePool([]))
    calls, real = [], metadraft.write_drafts

    def spy(work, state, tids=None, **kw):
        calls.append((tids, kw.get("append", False)))
        return real(work, state, tids=tids, **kw)

    monkeypatch.setattr(metadraft, "write_drafts", spy)
    assert intake.main(["--config", str(cfg.path), "run"]) == 0
    per_file = [t for t, append in calls if append]
    assert per_file and all(len(t) == 1 for t in per_file)  # one file at a time, during the batch
    assert calls[-1] == (None, False)  # then the whole file anew


# ---------- standards (audit 7) ----------


def test_a_national_standard_with_an_em_dash():
    md = page(
        1,
        "МЕЖГОСУДАРСТВЕННЫЙ СТАНДАРТ\n\nГОСТ 33000—2014\n\nТРУБЫ БУРИЛЬНЫЕ\nТехнические условия\n\n"
        "Drill pipes. Specifications\n\nИздание официальное",
    )
    d = metadraft.draft(md, "ГОСТ 33000.pdf")
    assert d["designation"]["ru"] == "ГОСТ 33000—2014" and d["year"] == 2014 and d["doc_type"] == "standard"
    assert d["title"]["en"] == "Drill pipes. Specifications"
    assert metadraft.references("по ГОСТ 1234—80 и ISO 10424—2") == [
        {"designation": "ГОСТ 1234—80"},
        {"designation": "ISO 10424—2"},
    ]


def test_a_national_standard_that_adopts_a_foreign_one():
    md = page(
        1,
        "ISO 10424-2:2007\n\nМЕЖГОСУДАРСТВЕННЫЙ СТАНДАРТ\n\nГОСТ 33000-2014\n(ISO 10424-2:2007, NEQ)\n\n"
        "ОБОРУДОВАНИЕ БУРОВОЕ\nЧасть 2",
    )
    d = metadraft.draft(md, "x.pdf")
    assert d["designation"]["ru"] == "ГОСТ 33000-2014"  # the national one, not the foreign one above it
    assert d["adopts"] == ["ISO 10424-2:2007"]
    from assistant_x.core import card as C

    line = {**d, "sec": "N", "title": {"en": "Drilling equipment", "ru": "Оборудование буровое"}, "topics": ["drilling"]}
    line.update(summary="Drilling equipment.", keywords={"en": ["drilling"]}, designation={"en": "GOST 33000-2014"})
    card = meta_schema.card_of(line, "N-00001")
    assert card["doc"]["adopts"] == ["ISO 10424-2:2007"] and not C.validate(card)
    assert "ISO 10424-2:2007" in C.search_text(card)


def test_the_file_name_gives_the_year():
    md = page(1, "НАЦИОНАЛЬНЫЙ СТАНДАРТ\n\nГОСТ Р 51858\n\nНЕФТЬ\nОбщие технические условия")
    assert metadraft.draft(md, "ГОСТ Р 51858-2002.pdf")["designation"]["ru"] == "ГОСТ Р 51858-2002"
    assert metadraft.draft(md, "ГОСТ Р 52000-2005.pdf")["designation"]["ru"] == "ГОСТ Р 51858"  # another number
    assert metadraft.same_number("ГОСТ 33000", "ГОСТ 33000-2014") and not metadraft.same_number("ГОСТ 3300", "ГОСТ 33000")


def test_the_draft_year_is_no_figure_of_a_table_nor_a_number():
    """M-136: the draft year of 9 cards of a real batch was a column of an economic model (2027), a number of a
    certificate (No 1928) or a year the document only mentions (founded in 1941): such years are no year of issue."""
    now = metadraft.datetime.date.today().year
    years = " | ".join(str(y) for y in range(now - 1, now + 3))
    assert metadraft.year_of(f"Показатель | {years}\nNPV | 1 | 2 | 3 | 4") == ""  # a row of a table of years
    column = "\n".join(f"{y}\n0" for y in range(now - 5, now))  # a column of years, a year on a line
    assert metadraft.year_of(f"Вариант 1\n{column}\nВыручка {now - 5}") == ""
    assert metadraft.year_of(f"Поставки начиная с {now + 1} года") == ""  # a year to come is no year of issue
    assert metadraft.year_of("Изделие рег. № 1928; паспорт") == ""  # a number after the number sign
    certificate = "Сертификат соответствия\nрег. № 1928\nвыдан в 2024 году"
    assert metadraft.year_of(certificate) == "2024"
    model = page(1, "Модель | Вариант 1\n" + "".join(f"| {y} |\n| 0 |\n" for y in range(now - 4, now + 3)))
    assert metadraft.draft(model, "Модель.pdf").get("year") is None
    assert metadraft.year_of("Москва Стандартинформ 2015") == "2015"  # the imprint as before
    assert metadraft.year_of("Издание 2009 года\nпереработанное 2010") == "2010"  # the latest year of the title pages


def test_an_amendment_is_no_version_of_its_base():
    from assistant_x.intake import versions

    md = page(1, "Изменение № 1 ГОСТ 33000-2014 Трубы бурильные. Технические условия\n\nДата введения 2016-01-01")
    d = metadraft.draft(md, "Изм 1.pdf")
    assert d["doc_type"] == "standard" and d["amends"] == "ГОСТ 33000-2014" and "designation" not in d
    assert d["title"]["ru"].startswith("Изменение № 1")
    docs = [("N-00001", "Трубы бурильные. Технические условия", "ГОСТ 33000-2014")]
    assert versions.find(d.get("code_hint"), " ".join(d["title"].values()), docs) is None


def test_contents_without_service_lines_and_repeats():
    assert not metadraft.heading_ok("Дата введения 2016-01-01")
    assert not metadraft.heading_ok("Введен в действие впервые")
    pages = [
        (1, "# 1 Область применения\n\n# 1 Область применения\n\n# 2 Нормативные ссылки"),
        (2, "# 3 Термины и определения"),
    ]
    toc, _ = metadraft.contents(pages)
    assert [t["title"] for t in toc].count("1 Область применения") <= 1


def test_a_legal_database_export_quotes_the_amendment_line():
    """Round 1 of the pipeline test: the export of a legal database puts its header first and the amendment line in
    quotes; its web address is no English title."""
    md = (
        "=== page 1 ===\n\nДокумент предоставлен Консультант Дата сохранения: 21.10.2026\n\n"
        '"Изменение N 1 ГОСТ 12.2.063-2015 "Арматура трубопроводная. Общие требования безопасности"\n\n'
        "**www.example.ru**\n\nСтраница 1 из 11\n"
    )
    d = metadraft.draft(md, "Изменение N 1 ГОСТ 12.2.063-2015.pdf")
    assert d["amends"] == "ГОСТ 12.2.063-2015" and d["doc_type"] == "standard"
    assert d["title"]["ru"].startswith("Изменение N 1 ГОСТ 12.2.063-2015") and "en" not in d["title"]


# ---------- titles of the rounds of 2026-10-28 (Q6) ----------


def test_spaced_capitals_of_several_words_are_split_again():
    """A slide title in spaced capitals: joined, the letters of three words are split by the seed vocabulary."""
    md = page(1, "**У С Т А Н О В К А О С У Ш К И Г А З А** Лекция №5\n\n28.02.2023 г.")
    assert metadraft.draft(md, "lecture.pdf")["title"]["ru"] == "Установка осушки газа. Лекция №5"


def test_a_word_ocr_broke_into_pieces_is_joined():
    assert metadraft.tidy("Морские промы словы е сооружения") == "Морские промысловые сооружения"
    assert metadraft.tidy("тепло- и массообменные аппараты") == "тепло- и массообменные аппараты"
    assert metadraft.tidy("Процессы и аппараты нефтегазо- переработки") == "Процессы и аппараты нефтегазопереработки"


def test_a_long_term_is_not_split_into_short_words():
    assert "противовыбросовое" in metadraft.tidy("ОБОРУДОВАНИЕ ПРОТИВОВЫБРОСОВОЕ").lower()


def test_a_series_line_is_no_title_and_the_imprint_gives_the_year():
    md = (
        page(1, "СЕРИЯ «ПРОЦЕССЫ И АППАРАТЫ ХИМИЧЕСКОЙ И НЕФТЕХИМИЧЕСКОЙ ТЕХНОЛОГИИ»")
        + page(
            2,
            "Ю.К. Молоканов\n\n# Процессы и аппараты нефтегазо- переработки\n\nДопущено Министерством "
            "нефтеперерабатывающей промышленности в качестве учебника\n\nМОСКВА «ХИМИЯ» 1980",
        )
        + page(3, "Кунин Л. Промышленное псевдоожижение, 1976. Соколов В. И. Центрифугирование, 1976.")
    )
    d = metadraft.draft(md, "book.pdf")
    assert d["title"]["ru"] == "Процессы и аппараты нефтегазопереработки"
    assert d["year"] == 1980 and d["doc_type"] == "textbook"


def test_the_english_title_of_a_national_standard_is_left_out():
    md = page(
        1,
        "**Н А Ц И О Н А Л Ь Н Ы Й** ГОСТ Р исо **С Т А Н Д А Р Т Р О С С И Й С К О Й** 13680 — **Ф Е Д Е Р А Ц И И** 2011\n\n"
        "ТРУБЫ БЕСШОВНЫЕ ОБСАДНЫЕ\n\nТехнические условия\n\n**ISO 13680:2010**\n\n"
        "**Petroleum and natural gas industries — Corrosion-resistant alloy seamless tubes — Technical delivery "
        "conditions (IDT)**\n\nИздание официальное",
    )
    d = metadraft.draft(md, "ГОСТ Р ИСО 13680-2011.pdf")
    assert d["title"]["ru"] == "Трубы бесшовные обсадные. Технические условия"


def test_a_garbled_head_line_still_gives_the_title_of_a_standard():
    """Two text layers mixed the head line with Latin letters beyond is_head: the title starts at the first line in
    capitals made of words, the subtitle follows."""
    md = page(
        1,
        "ГОСТ 30768-2001\n\nМMEEЕЖГTOОСCYУДDAPАРС CTEEERELE ТВЕННЫЙ\n\nС CTAB ТАНД RAPT А Р Т\n\n"
        "ОБОРУДОВАНИЕ УСТЬЕВОЕ НЕФТЕПРОМЫСЛОВОЕ\n\nМетоды испытаний\n\nИздание официальное",
    )
    d = metadraft.draft(md, "ГОСТ 30768-2001.pdf")
    assert d["title"]["ru"] == "Оборудование устьевое нефтепромысловое. Методы испытаний"


def test_an_ocr_tilde_in_a_designation_reads_as_a_dash():
    assert metadraft.designation("РД 0352 ~ 95-85") == "РД 0352-95-85"


def test_a_drawing_without_words_takes_its_title_from_the_file_name():
    d = metadraft.draft(page(1, "1 2 3 A-A"), "Drawing/66291_005_2014-02 Power Details - Sheet 5.pdf")
    assert d["title"]["en" if "en" in d["title"] else next(iter(d["title"]))] == "66291 005 2014-02 Power Details - Sheet 5"
    assert metadraft.name_title("scan_0001.pdf") == "" and metadraft.name_title("IMG_2041.jpg") == ""


def test_a_photo_with_a_low_score_is_proposed_to_drop(tmp_path):
    """Round b003: OCR reads the shapes of a photo as letters (more than 25 words), its score tells it is no text."""
    state = _state(tmp_path, ["photo/IMG_1.png", "doc.pdf", "doc2.pdf"])
    for tid, score in (("T0001", 8.4), ("T0002", 92.0), ("T0003", 8.4)):
        state.update(tid, ocr_score=score, pages=1)
    (tmp_path / "md" / "T0001.md").write_text(page(1, "ео == fre ait ла за ой но " * 6), encoding="utf-8")
    metadraft.write_drafts(tmp_path, state)
    d = {x["tid"]: x for x in map(json.loads, (tmp_path / "meta_draft.jsonl").read_text(encoding="utf-8").splitlines())}
    assert "readable text" in d["T0001"]["drop"]
    assert "drop" not in d["T0003"]  # a PDF is no picture, whatever its score


def test_a_file_name_spoiled_by_an_old_code_page_is_mended():
    spoiled = "Изображение PNG 4".encode("utf-8").decode("cp866")
    assert metadraft.mended_name(spoiled) == "Изображение PNG 4"
    assert metadraft.name_title(spoiled + ".png") == "Изображение PNG 4"
    assert metadraft.mended_name("Отчёт 2020") == "Отчёт 2020" and metadraft.mended_name("Report") == "Report"


def test_a_slide_deck_with_macros_is_read_as_a_presentation():
    """Trial batch b021: a .pptm was left as a file the intake does not process."""
    from assistant_x.core.formats import file_kind

    assert file_kind("Обзор.pptm") == "office"
    assert metadraft.draft(page(1, "Схема куста скважин"), "Обзор.pptm")["doc_type"] == "presentation"
