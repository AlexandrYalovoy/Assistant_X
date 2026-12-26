# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The key norms of the design topics (search/key_norms.py): a page is kept only when the quote with its value is of
the topic, a question finds its topic by the groups of its words, the pages come first in search_library in the order
of the hierarchy, and a base package carries them with its codes renamed on install."""

import json, os

import pytest

from assistant_x.server import mcp_server
from assistant_x.base import export as X, install as B, package as P
from assistant_x.core import config as settings
from assistant_x.core.common import load_config
from assistant_x.search import key_norms as K
from tests.base import libraries
from tests.search.conftest import build, make_library

TOPIC = {
    "id": "gas-velocity",
    "name": {"en": "Gas velocity"},
    "ask": [["скорост", "диаметр"], ["газ"], ["трубопров", "газопров"]],
    "queries": ["скорость газа в трубопроводах таблица"],
    "verify": [["скорост"], ["газ"]],
    "value": "\\d+(?:[,.]\\d+)?\\s*(?:-|–)?\\s*\\d*\\s*м/с|\\|\\s*\\d+(?:[,.]\\d+)?\\s*(?:-|–)\\s*\\d+",
}
PAGE = """6.2.1.9 Скорости движения технологических потоков принимать по таблице 1.

|Наименование потоков|Скорость, м/с|
|---|---|
|Газуглеводородный в трубопроводах|5-20|
"""


def test_store_complete_excerpts_including_original_markup():
    topic = dict(ask=[["gas"]], verify=[["rate"]], value=r"\d+ m/s", queries=["gas rate"])
    long = "Gas rate " + "recommended " * 32 + "12 m/s."
    marked = "Gas **rate** at the inlet is 12 m/s."
    assert not K.evidence(topic, long)
    assert not K.evidence(topic, "| Gas | Rate |\n| test | " + "number " * 52 + "12 m/s |")
    assert K.evidence(topic, long + "\n" + marked) == marked
    assert K.quotes.cached_on_page(marked, K.evidence(topic, marked))
    assert not K.evidence(topic, "Gas rate is 12_m/s.")


def test_a_page_is_kept_only_with_a_value_of_the_topic():
    assert K.evidence(TOPIC, PAGE) == "Наименование потоков | Скорость, м/с: Газуглеводородный в трубопроводах | 5-20"
    assert K.evidence(TOPIC, "Скорость газа выбирают по расчёту.") == ""  # no value
    assert K.evidence(TOPIC, "Скорость газа выбирают по расчёту. Ускорение силы тяжести 9,81 м/с.") == ""  # not of it
    assert K.evidence(TOPIC, "Давление 5 МПа.") == ""  # not the words of the topic


def test_a_question_finds_its_topic_and_its_pages_in_the_order_of_the_hierarchy():
    e = lambda code, level, page=1: dict(code=code, pdf_page=page, level=level, quote="q")  # noqa: E731
    data = {"topics": [dict(TOPIC, entries=[e("N-00390", 5.5), e("N-00001", 5), e("N-00763", 7)])]}
    assert [t["id"] for t in K.match(data, "как выбрать диаметр промыслового газопровода по скорости газа")] == [
        "gas-velocity"
    ]
    assert K.match(data, "как выбрать диаметр сепаратора") == []  # not every group
    assert [x["code"] for x in K.entries_for(data, "скорость газа в трубопроводе", n=2)] == ["N-00001", "N-00390"]


def test_specific_key_method_precedes_hierarchy():
    topic = dict(
        TOPIC,
        ask=[["retention"], ["separator"]],
        entries=[
            dict(code="N-00001", pdf_page=2, level=1, quote="retention time of liquid in a separator", title="Standard"),
            dict(
                code="N-00002",
                pdf_page=3,
                level=7,
                quote="retention time by density and viscosity in a three-phase separator",
                title="Method",
            ),
        ],
    )
    data = {"topics": [topic]}
    got = K.entries_for(data, "retention time by density and viscosity in a three-phase separator")
    assert [e["code"] for e in got] == ["N-00002", "N-00001"]


def test_oil_question_excludes_a_water_only_key_quote():
    conflict = {
        "query": [["\u043d\u0435\u0444\u0442"]],
        "quote": [["\u0432\u043e\u0434"]],
        "unless": [["\u043d\u0435\u0444\u0442", "\u044d\u043c\u0443\u043b\u044c\u0441"]],
    }
    topic = dict(
        TOPIC,
        ask=[
            ["\u0432\u0440\u0435\u043c"],
            ["\u0441\u0435\u043f\u0430\u0440\u0430\u0446"],
            ["\u0441\u0435\u043f\u0430\u0440\u0430\u0442", "\u0430\u043f\u043f\u0430\u0440\u0430\u0442"],
        ],
        quote_conflicts=[conflict],
        entries=[
            dict(
                code="N-00001",
                pdf_page=102,
                level=5,
                quote="\u0412\u0440\u0435\u043c\u044f \u043f\u0440\u0435\u0431\u044b\u0432\u0430\u043d\u0438\u044f \u0432\u043e\u0434\u044b \u0432 \u0430\u043f\u043f\u0430\u0440\u0430\u0442\u0430\u0445 20 \u043c\u0438\u043d",
                title="Standard",
            ),
            dict(
                code="N-00002",
                pdf_page=6,
                level=6,
                quote="\u0412\u0440\u0435\u043c\u044f \u043f\u0440\u0435\u0431\u044b\u0432\u0430\u043d\u0438\u044f \u0436\u0438\u0434\u043a\u043e\u0441\u0442\u0438 \u0432 \u0441\u0435\u043f\u0430\u0440\u0430\u0442\u043e\u0440\u0435 10 \u043c\u0438\u043d",
                title="Typical solution",
            ),
            dict(
                code="N-00003",
                pdf_page=51,
                level=6,
                quote="\u0412\u0440\u0435\u043c\u044f \u0432 \u0442\u0440\u0435\u0445\u0444\u0430\u0437\u043d\u043e\u043c \u0441\u0435\u043f\u0430\u0440\u0430\u0442\u043e\u0440\u0435: \u043f\u043b\u043e\u0442\u043d\u043e\u0441\u0442\u044c \u0438 \u0432\u044f\u0437\u043a\u043e\u0441\u0442\u044c \u043d\u0435\u0444\u0442\u0438",
                title="Oil treatment method",
            ),
        ],
    )
    query = "\u0432\u0440\u0435\u043c\u044f \u0441\u0435\u043f\u0430\u0440\u0430\u0446\u0438\u0438 \u043d\u0435\u0444\u0442\u0438 \u0432 \u0442\u0440\u0435\u0445\u0444\u0430\u0437\u043d\u043e\u043c \u0441\u0435\u043f\u0430\u0440\u0430\u0442\u043e\u0440\u0435"
    got = K.entries_for({"topics": [topic]}, query)
    assert [e["code"] for e in got] == ["N-00003", "N-00002"]


def test_identical_parent_and_part_quotes_do_not_consume_two_key_slots():
    topic = dict(
        TOPIC,
        ask=[["retention"], ["separator"]],
        entries=[
            dict(code="N-00002", pdf_page=34, level=5, quote="retention time is 10 minutes", title="Typical solution"),
            dict(code="N-00002-106", pdf_page=21, level=5, quote="retention time is 10 minutes", title="HAZOP appendix"),
            dict(
                code="N-00003",
                pdf_page=108,
                level=6,
                quote="retention time by density and water cut in a three-phase separator",
                title="Method",
            ),
        ],
    )
    got = K.entries_for({"topics": [topic]}, "retention time by density and water cut in a three-phase separator")
    assert [e["code"] for e in got][:2] == ["N-00003", "N-00002"]
    assert "N-00002-106" not in [e["code"] for e in got]


def test_water_phase_is_preserved_in_an_oil_treatment_source():
    conflict = {
        "query": [["\u043d\u0435\u0444\u0442"]],
        "quote": [["\u0432\u043e\u0434"]],
        "unless": [["\u043d\u0435\u0444\u0442", "\u044d\u043c\u0443\u043b\u044c\u0441"]],
        "title_unless": [["\u043d\u0435\u0444\u0442"], ["\u043f\u043e\u0434\u0433\u043e\u0442\u043e\u0432\u043a"]],
    }
    topic = dict(
        TOPIC,
        ask=[["\u0432\u0440\u0435\u043c"], ["\u0441\u0435\u043f\u0430\u0440\u0430\u0446"]],
        quote_conflicts=[conflict],
        entries=[dict(code="N-00002", pdf_page=1, level=5, quote="oil retention time")],
    )
    data = {"topics": [topic]}
    query = "\u0432\u0440\u0435\u043c\u044f \u0441\u0435\u043f\u0430\u0440\u0430\u0446\u0438\u0438 \u043d\u0435\u0444\u0442\u0438"
    water = "\u0432\u0440\u0435\u043c\u044f \u043f\u0440\u0435\u0431\u044b\u0432\u0430\u043d\u0438\u044f \u0432\u043e\u0434\u044b"
    treatment = "\u043f\u0440\u043e\u0435\u043a\u0442\u0438\u0440\u043e\u0432\u0430\u043d\u0438\u0435 \u043e\u0431\u044a\u0435\u043a\u0442\u043e\u0432 \u043f\u043e\u0434\u0433\u043e\u0442\u043e\u0432\u043a\u0438 \u043d\u0435\u0444\u0442\u0438"
    generic = "\u043e\u0431\u0443\u0441\u0442\u0440\u043e\u0439\u0441\u0442\u0432\u043e \u043c\u0435\u0441\u0442\u043e\u0440\u043e\u0436\u0434\u0435\u043d\u0438\u0439 \u043d\u0435\u0444\u0442\u0438"
    assert not K.medium_conflict(data, query, water, treatment)
    assert K.medium_conflict(data, query, water, generic)


def test_load_applies_runtime_medium_rules_to_cached_key_norms(tmp_path, monkeypatch):
    rule = {"query": [["oil"]], "quote": [["water"]], "unless": [["oil", "emulsion"]]}
    data = {"topics": [{"id": "separator-residence", "ask": [["time"]], "entries": []}]}
    catalog = tmp_path / "index" / "catalog.json"
    catalog.parent.mkdir()
    (catalog.parent / K.FILE).write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(K, "topics_of", lambda cfg: [dict(data["topics"][0], quote_conflicts=[rule])])
    monkeypatch.setattr(K, "_cache", {})
    got = K.load({"catalog": str(catalog), "profile": "oil-gas-ru"})
    assert got["topics"][0]["quote_conflicts"] == [rule]


def test_direct_water_hit_cannot_bypass_the_oil_medium_filter(server, monkeypatch):
    conflict = {
        "query": [["\u043d\u0435\u0444\u0442"]],
        "quote": [["\u0432\u043e\u0434"]],
        "unless": [["\u043d\u0435\u0444\u0442", "\u044d\u043c\u0443\u043b\u044c\u0441"]],
    }
    topic = dict(
        TOPIC,
        ask=[["\u0432\u0440\u0435\u043c"], ["\u0441\u0435\u043f\u0430\u0440\u0430\u0446"]],
        quote_conflicts=[conflict],
        entries=[dict(code="N-00002", pdf_page=1, level=5, quote="oil retention time", designation="", title="")],
    )
    K.write(K.path_of(server.lib().cfg), {"topics": [topic]})
    rows = [
        dict(
            kind="text",
            code="N-00001",
            page=1,
            title="Water standard",
            text="\u0432\u0440\u0435\u043c\u044f \u043f\u0440\u0435\u0431\u044b\u0432\u0430\u043d\u0438\u044f \u0432\u043e\u0434\u044b",
        ),
        dict(
            kind="text",
            code="N-00002",
            page=1,
            title="Oil method",
            text="\u0432\u0440\u0435\u043c\u044f \u0441\u0435\u043f\u0430\u0440\u0430\u0446\u0438\u0438 \u043d\u0435\u0444\u0442\u0438",
        ),
    ]
    monkeypatch.setattr(server.lib(), "search", lambda *args, **kwargs: rows)
    try:
        hits = server.find_fragments(
            "\u0432\u0440\u0435\u043c\u044f \u0441\u0435\u043f\u0430\u0440\u0430\u0446\u0438\u0438 \u043d\u0435\u0444\u0442\u0438",
            3,
            {},
        )
        assert {hit["code"] for hit in hits} == {"N-00002"}
    finally:
        os.remove(K.path_of(server.lib().cfg))


def test_merge_and_remap():
    e = lambda code, level, page=1: dict(code=code, pdf_page=page, level=level, quote="q")  # noqa: E731
    own = {"topics": [dict(TOPIC, entries=[e("N-00002", 7)])]}
    pkg = {"topics": [dict(TOPIC, entries=[e("N-00001", 5), e("N-00009", 5)]), dict(TOPIC, id="flare", entries=[])]}
    got = K.merge(own, K.remap(pkg, {"N-00001": "N-00003"}), skip={"N-00009"})
    by = {t["id"]: t for t in got["topics"]}
    assert [x["code"] for x in by["gas-velocity"]["entries"]] == ["N-00003", "N-00002"] and "flare" in by


@pytest.fixture
def server(lib, monkeypatch):
    monkeypatch.setattr(mcp_server, "_lib", lib)
    monkeypatch.setattr(mcp_server, "_owner", object())  # the models lock is this process's
    return mcp_server


def test_the_key_pages_come_first_in_search_library(server):
    """A key norm of the topic of a question leads the hits of search_library, with its quote, whatever the search
    finds; a page no longer in the library is skipped."""
    data = {
        "topics": [
            dict(
                TOPIC,
                ask=[["обводнен"]],
                entries=[
                    dict(code="N-00001", pdf_page=2, level=5, quote="обводнённости", designation="", title=""),
                    dict(code="N-00001", pdf_page=999, level=5, quote="gone", designation="", title=""),
                ],
            )
        ]
    }
    K.write(K.path_of(server.lib().cfg), data)
    try:
        hits = server.find_fragments("обводнённости газового фактора", 3, {})
        assert (hits[0]["code"], hits[0]["page"], hits[0].get("key")) == ("N-00001", 2, True)
        assert all(h["page"] != 999 for h in hits)
        assert "[N-00001, PDF 2]" in server.search_library("обводнённости газового фактора", k=3, quotes=True)
        named = server.find_fragments("ГОСТ Р 00002-2024: что сказано об обводнённости?", 3, {})
        assert named and {h["code"] for h in named} == {"N-00002"}
        assert not any(h.get("key") for h in named)
        explicit = server.find_fragments("ГОСТ Р 00002-2024: обводнённость", 3, {}, codes=["N-00001"])
        assert explicit and {h["code"] for h in explicit} == {"N-00001"}
    finally:
        os.remove(K.path_of(server.lib().cfg))


def test_agreed_direct_page_precedes_but_does_not_remove_key_norms(server, monkeypatch):
    data = {"topics": [dict(TOPIC, ask=[["обводнен"]], entries=[dict(code="N-00001", pdf_page=2, level=5, quote="q")])]}
    K.write(K.path_of(server.lib().cfg), data)
    original = server.lib().search

    def direct(query, k, stats=None, **kwargs):
        hits = original("сепаратор", k, stats=stats, **kwargs)
        if stats is not None:
            page = next(hit for hit in hits if hit["kind"] == "text")
            stats["agreed_page"] = [page["code"], page["page"]]
        return hits

    monkeypatch.setattr(server.lib(), "search", direct)
    try:
        hits = server.find_fragments("обводнённости газового фактора", 4, {})
        assert (hits[0]["code"], hits[0]["page"]) == ("N-00002", 1)
        assert any(hit.get("key") and hit["code"] == "N-00001" for hit in hits)
    finally:
        os.remove(K.path_of(server.lib().cfg))


def test_exact_objects_survive_jurisdiction_reordering(server, monkeypatch):
    original = server.lib().search
    expected = []

    def with_object(query, k, stats=None, **kwargs):
        hits = original(query, k, stats=stats, **kwargs)
        if stats is not None:
            page = next(hit for hit in hits if hit["kind"] == "text")
            expected[:] = [page["code"], page["page"]]
            stats["object_pages"] = [expected]
        return hits

    from assistant_x.search import jurisdiction

    monkeypatch.setattr(server.lib(), "search", with_object)
    monkeypatch.setattr(jurisdiction.Jurisdictions, "arrange", lambda self, res, query, k, country="": list(reversed(res)))
    hits = server.find_fragments("обводнённости газового фактора", 3, {}, bounded=True)
    assert [hits[0]["code"], hits[0]["page"]] == expected


def test_a_package_carries_the_key_norms_with_its_codes_renamed(tmp_path, monkeypatch):
    a = make_library(str(tmp_path / "A"))
    build(a)
    cfg = load_config(a)
    e = dict(
        code="N-00001",
        pdf_page=2,
        level=5,
        quote="\u043e\u0431\u0432\u043e\u0434\u043d\u0451\u043d\u043d\u043e\u0441\u0442\u0438",
        designation="",
        title="",
    )
    K.write(K.path_of(cfg), {"topics": [dict(TOPIC, entries=[e, dict(e, code="N-07777")])]})
    pkg = str(tmp_path / "a.axbase")
    X.export(cfg, settings.load(a)[1], pkg, "test-a", "1.0", say=lambda _: None)
    with P.Package(pkg) as package:
        carried = json.loads(package.read(K.FILE).decode("utf-8"))
    assert [x["code"] for x in carried["topics"][0]["entries"]] == ["N-00001"]  # only documents of the package
    b = libraries.make_b(str(tmp_path / "B"))  # its N-00001 keeps its code: the package's becomes N-00003
    prepare = B.prepare_package

    def add_staging_artifact(folder, *args):
        prepare(folder, *args)
        (folder / "library" / "staging.tmp").write_bytes(b"temporary file outside the package")

    monkeypatch.setattr(B, "prepare_package", add_staging_artifact)
    assert B.install(pkg, confirm=True, config=b, say=print, keep="own") == 0
    assert not (tmp_path / "B" / "library" / "staging.tmp").exists()
    got = K.read(os.path.join(str(tmp_path / "B"), "index", K.FILE))
    assert [x["code"] for x in got["topics"][0]["entries"]] == ["N-00003"]


def test_an_installed_base_gives_every_app_its_key_norms_and_hierarchy(tmp_path, monkeypatch):
    """A colleague installs the base into an empty workspace: the key norms and the hierarchy of the library it was made
    of come with it, and the search of the library server (every app: Claude, Codex, LM Studio) puts the key pages
    first."""
    from tests.base.test_install import empty

    a = make_library(str(tmp_path / "A"))
    build(a)
    cfg = load_config(a)
    e = dict(code="N-00001", pdf_page=2, level=5, quote="обводнённости", designation="", title="")
    K.write(K.path_of(cfg), {"topics": [dict(TOPIC, ask=[["обводнен"]], entries=[e])]})
    own = {"levels": [{"rank": 1, "name": {"en": "Ours"}, "patterns": ["^OUR"]}]}
    with open(os.path.join(cfg["workspace"], "hierarchy.json"), "w", encoding="utf-8") as f:
        json.dump(own, f)
    pkg = str(tmp_path / "a.axbase")
    X.export(cfg, settings.load(a)[1], pkg, "test-a", "1.0", say=lambda _: None)
    root = str(tmp_path / "colleague")
    path = empty(root)
    assert B.install(pkg, confirm=True, config=path, say=lambda _: None) == 0
    assert json.load(open(os.path.join(root, "hierarchy.json"), encoding="utf-8")) == own
    from assistant_x.search.retrieval import Library

    monkeypatch.setattr(mcp_server, "_lib", Library(load_config(path)))
    monkeypatch.setattr(mcp_server, "_owner", object())
    hits = mcp_server.find_fragments("обводнённости газового фактора", 3, {})
    assert (hits[0]["code"], hits[0]["page"], hits[0].get("key")) == ("N-00001", 2, True)
    assert mcp_server._lib.hierarchy.source == os.path.join(root, "hierarchy.json")


def test_a_reworded_question_still_finds_its_topic():
    """A small model drops a word of the user's question: a topic of three groups or more is still found when the
    first group (what is asked) is there and only one other is missing."""
    data = {"topics": [dict(TOPIC, entries=[dict(code="N-00001", pdf_page=36, level=5, quote="q")])]}
    assert K.match(data, "допустимая скорость газа")  # no pipeline word, the velocity and the gas are there
    assert not K.match(data, "газопровод для газа")  # what is asked (the velocity) is missing
    assert not K.match({"topics": [dict(TOPIC, ask=[["скорост"], ["газ"]], entries=[{}])]}, "скорость нефти")


def test_the_bridge_gives_the_first_search_of_a_question_as_the_context_of_the_next():
    from assistant_x.server import toolsets as T

    state, ctx = T.first_search((None, None), "скорость газа в газопроводе", 0)
    assert ctx is None
    state, ctx = T.first_search(state, "gas velocity table", 10)
    assert ctx == "скорость газа в газопроводе"
    state, ctx = T.first_search(state, "сепаратор", 10 + T.QUESTION_GAP + 1)  # a new question
    assert ctx is None and state[0] == "сепаратор"
    assert T.compact_tools([{"name": "search_library", "inputSchema": {"properties": {"query": {}, "context": {}}}}])[0][
        "inputSchema"
    ]["properties"] == {"query": {}}


def test_a_build_adds_the_key_norms_of_a_new_norm_and_drops_those_of_one_taken_out(tmp_path, monkeypatch):
    """After an apply the build brings the list up to date without a search: a new norm with a table of the topic gets
    an entry, the entry goes when the norm is taken out; the base check warns of an entry the base lacks."""
    from assistant_x.core import card as C
    from assistant_x.search import check_index
    from tests.search.conftest import TEXT, card, write

    monkeypatch.setattr(K, "topics_of", lambda cfg: [TOPIC])
    path = make_library(str(tmp_path / "lib"))
    cfg = load_config(path)
    K.write(K.path_of(cfg), {"topics": [dict(TOPIC, entries=[])]})  # a list made before "seen": the base is seen
    build(path)
    assert K.read(K.path_of(cfg))["topics"][0]["entries"] == []
    idx = os.path.join(str(tmp_path / "lib"), "index")
    new = card(
        "N-00009", "Field facilities", "Обустройство месторождений", "standard", "01_Standards", "N-00009.pdf", TEXT, 1
    )
    new["doc"]["designation"] = {"ru": "ГОСТ Р 99999-2026"}
    C.dump(new, os.path.join(idx, "cards", "N-00009.json"))
    write(os.path.join(idx, "texts", "N-00009.md"), "=== page 1 ===\n\n" + PAGE + "\n")
    build(path)
    got = K.read(K.path_of(cfg))
    assert [(e["code"], e["pdf_page"], e["level"]) for e in got["topics"][0]["entries"]] == [("N-00009", 1, 5)]
    assert "N-00009" in got["seen"]
    K.write(
        K.path_of(cfg),
        dict(
            got,
            topics=[
                dict(
                    got["topics"][0],
                    entries=got["topics"][0]["entries"] + [dict(got["topics"][0]["entries"][0], pdf_page=77)],
                )
            ],
        ),
    )
    rep, _ = check_index.check(load_config(path))
    assert any("N-00009 PDF 77 is not in the base" in t for k, ts in rep.items.items() for t in ts)
    # The source fingerprint is still current. The old quotation itself is not.
    other = dict(got["topics"][0], id="imported", entries=[dict(got["topics"][0]["entries"][0])])
    got["topics"].append(other)
    got["topics"][0]["entries"][0]["quote"] = "truncated..."
    K.write(K.path_of(cfg), got)
    build(path)
    repaired = K.read(K.path_of(cfg))
    assert repaired["topics"][0]["entries"][0]["quote"] == K.evidence(TOPIC, PAGE)
    assert repaired["topics"][1] == other
    assert repaired["seen"] == got["seen"]
    os.remove(os.path.join(idx, "cards", "N-00009.json"))
    os.remove(os.path.join(idx, "texts", "N-00009.md"))
    build(path)
    got = K.read(K.path_of(cfg))
    assert got["topics"][0]["entries"] == [] and "N-00009" not in got["seen"]


def test_a_build_makes_the_key_norms_of_a_library_that_has_none(tmp_path, monkeypatch):
    """I-05: a library without index/key_norms.json (an install or update that never ran --refresh) gets one at its
    next build, its norms verified without a search; a file that cannot be read is left alone."""
    from assistant_x.core import card as C
    from tests.search.conftest import TEXT, card, write

    monkeypatch.setattr(K, "topics_of", lambda cfg: [TOPIC])
    path = make_library(str(tmp_path / "lib"))
    cfg = load_config(path)
    idx = os.path.join(str(tmp_path / "lib"), "index")
    new = card(
        "N-00009", "Field facilities", "Обустройство месторождений", "standard", "01_Standards", "N-00009.pdf", TEXT, 1
    )
    new["doc"]["designation"] = {"ru": "ГОСТ Р 99999-2026"}
    C.dump(new, os.path.join(idx, "cards", "N-00009.json"))
    write(os.path.join(idx, "texts", "N-00009.md"), "=== page 1 ===\n\n" + PAGE + "\n")
    if os.path.exists(K.path_of(cfg)):
        os.remove(K.path_of(cfg))
    build(path)
    got = K.read(K.path_of(cfg))
    assert got and [(e["code"], e["pdf_page"]) for e in got["topics"][0]["entries"]] == [("N-00009", 1)]
    assert "N-00009" in got["seen"]
    with open(K.path_of(cfg), "w", encoding="utf-8") as f:
        f.write("{not json")
    assert K.update(cfg, cfg["db"], say=lambda s: None) is None
    assert open(K.path_of(cfg), encoding="utf-8").read() == "{not json"


def test_an_install_keeps_the_key_norms_of_the_package_when_the_cards_are_written_anew(tmp_path):
    """Release test 0.6: a list with "seen" (the sums of the cards of the library that made it) lost every entry at the
    build after the install, which writes the cards anew, and got 5 496 candidates verified again instead."""
    from tests.base.test_install import empty

    a = make_library(str(tmp_path / "A"))
    build(a)
    cfg = load_config(a)
    e = dict(code="N-00001", pdf_page=2, level=5, quote="обводнённости", designation="", title="")
    K.write(K.path_of(cfg), {"topics": [dict(TOPIC, ask=[["обводнен"]], entries=[e])], "seen": {"N-00001": "x" * 16}})
    pkg = str(tmp_path / "a.axbase")
    X.export(cfg, settings.load(a)[1], pkg, "test-a", "1.0", say=lambda _: None)
    root = str(tmp_path / "colleague")
    assert B.install(pkg, confirm=True, config=empty(root), say=lambda _: None) == 0
    got = K.read(os.path.join(root, "index", K.FILE))
    assert [(x["code"], x["pdf_page"]) for t in got["topics"] for x in t["entries"]] == [("N-00001", 2)]
