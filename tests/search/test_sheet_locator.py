# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from types import SimpleNamespace

import pytest

from assistant_x.search.sheet_locator import select


@pytest.fixture
def sheets():
    db = sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE docs(code,title,pages,year);
    CREATE TABLE chunks(id INTEGER PRIMARY KEY, code,page,kind);
    CREATE TABLE pages(code,page,text);
    """)
    rows = {}

    def put(code, title, *pages, short=False):
        db.execute("INSERT INTO docs VALUES (?,?,?,?)", [code, title, len(pages) if short else max(len(pages), 7), 2025])
        for p, body in enumerate(pages, 1):
            db.execute("INSERT INTO pages VALUES (?,?,?)", [code, p, body])
            cid = db.execute("INSERT INTO chunks(code,page,kind) VALUES (?,?,'text')", [code, p]).lastrowid
            rows[cid] = dict(code=code, title=title, page=p, kind="text")

    def text(code, p):
        return db.execute("SELECT text FROM pages WHERE code=? AND page=?", [code, p]).fetchone()[0]

    def where(year=None):
        return (" AND d.year=?", [year]) if year else ("", [])

    lib = SimpleNamespace(con=db, page_text=text, _filter_sql=where)

    def find(q, named=(), anchors=(), **filters):
        return select(lib, q, rows, filters, named, list(rows), anchors)

    try:
        yield put, find
    finally:
        db.close()


def test_printed_table_requires_consecutive_folios_and_matching_table(sheets):
    put, find = sheets
    put("A", "Manual", "Table C.1 pressure\n17", "Table C.1 gas pressure\n18", "Table C.1 pressure\n35")
    q = "Gas pressure table C.1 printed page 18"
    assert find(q, ["A"]) == ("folio_sheet", [2])
    for other in [q.replace("18", "35"), q.replace("C.1", "C.2"), q + " PDF 3", q + " 2023"]:
        assert find(other, ["A"]) == (None, [])
    assert not find(q, ["A"], year=2022)[1]
    put("B", "Notes", "gas pressure\n17", "gas pressure\n18", "gas pressure\n18")
    assert not find("Gas pressure printed page 18", ["B"])[1]


def test_table_numbers_need_topic_evidence_and_ties_are_not_resolved(sheets):
    put, find = sheets
    row = "|minimum|maximum|absolute|air|temperature|limit|"
    put("A", "Conditions", "Table 4 |motor|oil|level|value|flow|", "Table 4 " + row)
    q = "Table 4 minimum maximum absolute air temperature"
    assert find(q, ["A"], ["caption"]) == ("table_sheet", [2])
    assert not find(q.replace("4", "41"), ["A"])[1]
    assert not find(q, ["A", "B"])[1]
    put("B", "Conditions", "Table 4 " + row, "Table 4 " + row)
    assert not find(q, ["B"])[1]


def test_implicit_table_and_trip_row(sheets):
    put, find = sheets
    put("A", "Manual", "|load|spring stiffness|factor|36|25|1000|", "|lube oil level|low|<250|<100|")
    assert find("Tabular spring stiffness load factor 36 25 1000", ["A"])[1] == [1]
    assert not find("Tabular spring stiffness load factor 37 25 1000", ["A"])[1]
    assert find("Oil level alarm and shutdown", ["A"])[1] == [2]
    assert not find("Discharge gas alarm", ["A"])[1]


def test_drawing_needs_exact_part_project_and_both_tags_on_one_sheet(sheets):
    put, find = sheets
    title = "Field Atlas PR-734 AB.02.15 Graphic part 3"
    put("A", title, "PT330 FT137", "\u0420\u0422330 FT138")
    put("B", title.replace("part 3", "part 2"), "PT330 FT138")
    q = 'PR-734 "Atlas" AB.02.15 graphic part 3 PT330 and FT138'
    assert find(q, anchors=["title"]) == ("drawing_sheet", [2])
    for old, new in [
        ("330", "33"),
        ("138", "139"),
        ("138", "138A"),
        ("Atlas", "North"),
        ("734", "733"),
        ("15", "16"),
        ("3 PT", "4 PT"),
    ]:
        assert not find(q.replace(old, new))[1]
    assert not find(q, year=2024)[1]
    put("C", title, "PT330 FT138")
    assert not find(q)[1]


def test_catalog_support_is_a_lead_and_must_yield_to_full_company_name(sheets):
    put, find = sheets
    title = "Pump catalog (Hydraulics)"
    put("A", title, "|twin|seals|fluid|sulfur|gas|volume|pressure|limits|mass|")
    q = 'Pump catalog "AxialHydraulics" twin seals fluid sulfur gas volume pressure limits mass'
    assert find(q) == ("catalog_lead", [1])
    assert not find(q.replace("Axial", "Other").split("fluid")[0])[1]
    assert not find(q, year=2024)[1]
    put("B", "AxialHydraulics catalog", "none")
    assert not find(q)[1]


def test_manual_requires_complete_model_list_and_unique_document(sheets):
    put, find = sheets
    query = "Pump passport ABC 12, ABCD 16 bearing temperature oil drain feed pressure limits"
    text = "bearing temperature oil drain feed pressure limits"
    put("A", "Pump manual ABC 12, ABCD 16", "index", text)
    put("B", "Pump manual ABC 12, ABCD 16A", text)
    assert find(query) == ("volume_passage", [2])
    for extra in (" 2022", " revision 3", " ABC 18"):
        assert not find(query + extra)[1]
    assert not find(query, year=2021)[1]
    put("C", "Pump manual ABC 12, ABCD 16", text)
    assert not find(query)[1]


def test_compound_variant_needs_complete_sheet_and_title_family(sheets):
    put, find = sheets
    text = "adjusting current voltage control setting resistance"
    query = f"{text} Z-FO-R1-115-07-X2"
    put("A", "User manual Z-FO-R1", query + "A", query)
    put("B", "User manual Z-FO-R2", query)
    assert find(query)[1] == [2]
    assert not find(query.replace("-07", "-7"))[1]
    assert not find(query.replace("-X2", "-X3"))[1]


def test_manual_temperature_sign_and_unit_resolve_tie(sheets):
    put, find = sheets
    q = "Manual AB876 XT contact time circuit range"
    put("A", "AB876 XT manual", q + " -12\u00b0C", q + " +12\u00b0F", q + " +12\u00b0C")
    assert not find(q)[1]
    assert find(q + " +12 \u00b0\u0421")[1] == [3]
    assert not find(q + " +2 \u00b0C")[1]
    assert not find(q.replace("XT", "XA") + " +12 \u00b0C")[1]


def test_section_needs_heading_and_multiple_translated_concepts(sheets):
    put, find = sheets
    q = "\u0420\u0430\u0437\u0434\u0435\u043b Fluid Pressure Control, \u043a\u0430\u043a \u0432\u043b\u0438\u044f\u044e\u0442 \u043f\u043b\u043e\u0442\u043d\u043e\u0441\u0442\u044c \u0438 \u0434\u0430\u0432\u043b\u0435\u043d\u0438\u0435?"
    title = "Fluid Pressure Control"
    put("A", "Physics", title, title + " density", title + " density pressure")
    assert find(q, ["A"])[1] == [3]
    assert not find(q.replace("Fluid", "Dynamic"), ["A"])[1]


def test_exception_requires_several_temperatures_and_matching_revision(sheets):
    put, find = sheets
    text = "outlet oil temperature bearing inlet must not exceed 60\u00b0C"
    put("A", "Manual revision 2", text, text + " unless above 40\u00b0C")
    q = "Exception for bearing inlet outlet oil temperature revision 2"
    assert find(q, ["A"])[1] == [2]
    assert not find(q.replace("2", "3"), ["A"])[1]


def test_dashed_tags_are_not_project_codes_or_partial_matches(sheets):
    put, find = sheets
    title = "Atlas PR-349 AB.11.02 Graphic part 2"
    put("A", title, "PX-320 DT-111A", "PX-320 DT111")
    q = 'PR-349 "Atlas" AB.11.02 Graphic part 2 PX-320 DT-111'
    assert find(q) == ("drawing_sheet", [2])
    assert not find(q.replace("320", "32"))[1]
    assert not find(q.replace("349", "359"))[1]
    assert not find(q.replace("DT-111", "DT-111A"))[1]
    assert not find(q.replace("2 PX", "3 PX"))[1]


def test_schedule_rejects_ambiguous_sections_and_conflicting_nodes(sheets):
    put, find = sheets
    title = "Atlas PR-347 BC.01.03 Graphic part"
    caption = "BC.01.03 specification support layout pile count column"
    body = caption + "\n|Node I|\n|A|5|\n|Node II|\n|B|3|"
    put("A", title, body.replace("Node II", "Node V"), body.replace("Node II", "Node"), body.replace("03", "04"))
    q = title.replace("Atlas", '"Atlas"') + " specification support layout pile count column nodes I and II"
    assert find(q, anchors=["title"]) == ("schedule_sheet", [2])
    assert not find(q.replace("I and II", "IV and V"))[1]
    assert not find(q.replace("347", "357"))[1]
    assert not find(q.replace("I and II", "I"))[1]
    assert not find(q, year=2020)[1]
    put("B", title, body)
    assert not find(q)[1]


def test_register_is_not_a_drawing_and_repeated_tags_need_topic_support(sheets):
    put, find = sheets
    title = "Atlas PR-349 AB.11.02 Graphic part 2"
    body = "PX-320 DT-111"
    put("A", title, body, body + " external instrument wiring diagram")
    put("B", title.replace("Graphic", "Register of graphic"), body)
    q = 'PR-349 "Atlas" AB.11.02 Graphic part 2 PX-320 DT-111'
    assert not find(q)[1]
    assert find(q + " external instrument wiring diagram")[1] == [2]


def test_spaced_caption_and_numbered_continuation_need_matching_rows(sheets):
    put, find = sheets
    put("A", "Standard", "T a b l e 4\n|limit|pressure|gas|density|ratio|value|")
    assert find("Table 4 gas pressure density limit", ["A"])[1] == [1]
    first = "Table 7 gas component molecular weight\n|1|Argon|15|A|\n|2|Helium|22|B|"
    second = "|3|Methanol|33|A|\n|4|Benzene|55|C|"
    put("B", "Standard", first, second)
    q = "Molecular weight of methanol and benzene in the component tables"
    assert find(q, ["B"]) == ("continued_sheet", [3, 2])
    put("Z", "Standard", first, second.replace("Methanol", "Methanol Benzene").replace("|Benzene|", "|Other|"))
    assert not find(q, ["Z"])[1]
    assert not find(q.replace("benzene", "zinc"), ["B"])[1]
    for i, bad in enumerate([second.replace("|3|", "|9|"), second.replace("|33|", "|3|3|"), "Table 8\n" + second]):
        code = f"C{i}"
        put(code, "Standard", first, bad)
        assert not find(q, [code])[1]
    put("D", "Standard", first, second, first, second)
    assert not find(q, ["D"])[1]


def test_number_of_wells_must_match_the_requested_block(sheets):
    put, find = sheets
    title = "PR-253 Atlas AB.10.21 Graphic part"
    text = "AB.10.21 specification layout pile support schedule BL-2 for 5 wells\n|Pos|Name|Qty|\n|1|post|4|\n|2|pipe|3|"
    put("A", title, text.replace("5 wells", "7 wells") + "\nStation for 5 wells", text)
    q = 'PR-253 "Atlas" AB.10.21 Graphic part specification layout pile support schedule BL-2 for 5 wells'
    assert find(q, anchors=["title"]) == ("schedule_sheet", [2])
    assert not find(q.replace("BL-2", "BL-3"))[1]
    assert not find(q.replace("5 wells", "6 wells"))[1]


def test_missing_wiring_tags_only_give_a_bound_register_lead(sheets):
    put, find = sheets
    title = "PR-253 Atlas AB.10.21 Graphic part 3"
    register = "|31|Terminal Diagram external wiring connections||"
    text = "AB.10.21-GR03-031 Terminal diagram external wiring connections"
    put("A", title, register, text.replace("031", "032"), text)
    q = 'PR-253 "Atlas" AB.10.21 Graphic part 3 terminal diagram external wiring connections TT-450 PT-502'
    assert find(q) == ("register_lead", [3])
    assert not find(q.replace("terminal", "unit"))[1]
    assert not find(q, year=2024)[1]
    put("B", title.replace("253", "259"), register, text.replace("GR03", "GR04"))
    assert not find(q.replace("253", "259"))[1]


def test_partial_tag_family_cannot_override_full_evidence(sheets):
    put, find = sheets
    title = "PR-253 Atlas AB.10.21 Graphic part 3"
    row = "AB.10.21 |TT301|TT302|TT303|level|input|frequency|signals|"
    put("A", title, row)
    q = 'PR-253 "Atlas" AB.10.21 Graphic part 3 TT301 TT310 level input frequency signals'
    assert find(q) == ("signal_lead", [1])
    assert not find(q.replace("TT310", "PT310"))[1]
    assert not find(q.replace("301", "390"))[1]
    put("B", title.replace("253", "259"), row, row + " TT310")
    assert find(q.replace("253", "259")) == ("drawing_sheet", [3])


def test_order_requires_numbered_heading_and_topic(sheets):
    put, find = sheets
    body = "|Grade|traceability|length|joint|diameter|thread|"
    put("A", "Pipe standard", "Place order\n" + body, "# 3 Ordering information\n" + body)
    q = "Ordering length grade traceability thread diameter joint"
    assert find(q, ["A"]) == ("order_sheet", [2])
    assert not find(q, ["A"], year=2024)[1]


def test_markdown_table_heading_beats_a_reference_but_not_a_tie(sheets):
    put, find = sheets
    rows = "|Length|Diameter|steel|thread|pitch|taper|"
    q = "Table 2 thread diameter pitch length taper steel"
    put("A", "Standard", "See table 2 for steel.\n" + rows, "_Table 2_\n" + rows)
    assert find(q, ["A"], ["caption"]) == ("table_sheet", [2])
    put("B", "Standard", "Table 2\n" + rows, "Table 2\n" + rows)
    assert not find(q, ["B"])[1]


def test_digit_instead_of_letter_needs_ordered_appendix_evidence(sheets):
    put, find = sheets
    q = "Table \u0411.3 molar composition separator condensate 1000"
    body = "Table 6.3 molar composition separator condensate\n" + "|1000|" * 10
    prefix = "Appendix \u0411\nTable 6.2"
    put("A", "Standard", prefix, body)
    assert find(q, ["A"], ["adjacent"]) == ("appendix_lead", [2])
    for i, bad in enumerate(["Appendix X\nTable 6.2", "Table 6.2", "Appendix \u0411\nTable 6.1"]):
        put(f"Z{i}", "Standard", bad, body)
        assert not find(q, [f"Z{i}"])[1]
    assert not find(q.replace("1000", "2000"), ["A"])[1]
    put("B", "Standard", "Appendix \u0411", body + "\nTable 6.2")
    assert not find(q, ["B"])[1]


def test_letters_in_a_manual_and_title_must_agree(sheets):
    put, find = sheets
    text = "lubrication duration service record quarterly interval"
    put("A", "Pump PUMP-G-MO manual", text + " PUMP-G-MX", text + " PUMP-G-MO")
    put("B", "Pump PUMP-G-MOS manual", text + " PUMP-G-MO")
    assert find("PUMP-G-MO manual " + text) == ("volume_passage", [2])
    assert not find("PUMP-G-M manual " + text)[1]


def test_guide_title_needs_institution_and_type(sheets):
    put, find = sheets
    text = "_Table 5.3_\n|pressure|speed|reaction|electrode|units|limits|"
    put("A", "Metal plating handbook LMN", text)
    put("B", "Metal plating guidelines XYZ", text)
    put("C", "Metal plating guidelines LMN", text)
    q = 'LMN guidelines "Metal plating" table 5.3 pressure speed reaction electrode'
    assert find(q) == ("table_sheet", [3])
    assert not find(q.replace("LMN", "ABC"))[1]
    assert not find(q.replace("LMN", ""))[1]


def test_catalog_requires_full_spec_and_sizes_in_the_same_block(sheets):
    put, find = sheets
    q = "ABC technical catalog tubing SPEC 23.28.01-123-11111-2018 compare both rows 560 mm"
    a = "|SPEC 23.28.01-123-11111-2018|diameter|\n||560 (10)|\n"
    b = "||560 (12)|"
    put("A", "ABC technical catalog tubing", a + "|SPEC 23.28.01-123-11111-2019|\n" + b, a + b)
    assert find(q) == ("spec_sheet", [2])
    assert not find(q.replace("2018", "2020"))[1]
    assert not find(q.replace("560", "56"))[1]
    assert not find(q + " 2022 edition")[1]


def test_circuits_use_both_labels_and_keep_dots(sheets):
    put, find = sheets
    title = "PR-253 Atlas AB.10.21 Graphic part 3"
    cable = "AB.10.21 |Cable|length|route|shield|from|project|4.2K8|4.2K9|duct|end|start|"
    box = "AB.10.21 wiring terminal station cabinet routes wiring CY7 CY motor 8 KK-3 TM-1"
    put("A", title, cable.replace("4.2K9", "42K9"), cable, box)
    q = 'PR-253 "Atlas" AB.10.21 Graphic part 3 '
    assert find(q + "cable length route shield 4.2K8 and 4.2\u041a9.")[1] == [2]
    assert not find(q + "cable length route shield 4.2K8 and 4.2K90.")[1]
    assert find(q + "station cabinet wiring terminal CY7 CY8 KK-3 TM-1")[1] == [3]
    assert not find(q + "station cabinet wiring terminal CY7 CY8 KK-3 TM-2")[1]
    assert not find(q + "station cabinet wiring terminal CY7 CY9 KK-3 TM-1")[1]


def test_position_range_needs_the_project_section(sheets):
    put, find = sheets
    q = 'PR-253 "Atlas" AB.10.21 specification support foundation range plate length width 21.1\u201321.4.'
    t = "AB.10.21 specification support foundation range plate length width 21.1-21.4\n|plate|steel|size|width|length|"
    put("A", "PR-253 Atlas AB.10.21 Graphic part", t.replace("10.21", "10.22"), t)
    assert find(q, anchors=["title"]) == ("positions_sheet", [2])
    assert not find(q.replace("21.4", "21.5"))[1]


def test_two_out_of_three_signals_require_a_damaged_label(sheets):
    put, find = sheets
    title = "PR-253 Atlas AB.10.21 Graphic part 3"
    body = "AB.10.21 |PT220|PT207|level|input|frequency|signals|alarm|\n"
    put("A", title, body, body + "PTM!")
    q = 'PR-253 "Atlas" AB.10.21 Graphic part 3 PT220 PT207 PT211 level input frequency signals'
    assert find(q) == ("signal_lead", [2])
    assert not find(q.replace("PT211", "PT211 PT212"))[1]


def test_short_sources_require_article_or_letter_evidence(sheets):
    put, find = sheets
    text = "When printing electronic sheets reproduce the outside border unless the paper dimensions agree with the format."
    put("A", "Standard", text, "Electronic printing of sheets", short=True)
    assert find("Printing electronic sheets reproduce paper dimensions outside border", ["A"]) == ("brief_sheet", [1])
    assert not find("Printing electronic sheets", ["A"])[1]
    assert not find("Printing electronic sheets reproduce paper dimensions outside border", ["A"], year=2024)[1]


def test_short_letter_must_match_both_names_and_number(sheets):
    put, find = sheets
    put("A", "Letter Alpha No. 654 to Beta", "|pipes|water|oil|diameter|thickness|transport|lines|120|", short=True)
    q = 'Letter "Alpha" No. 654 to "Beta" pipes water oil diameter thickness transport lines 120'
    assert find(q, anchors=["title"])[0] == "brief_sheet"
    for bad in [q.replace("654", "656"), q.replace("Beta", "Gamma"), q.replace("120", "150")]:
        assert not find(bad, anchors=["title"])[1]


def test_short_test_report_needs_caption_model_and_year(sheets):
    put, find = sheets
    put(
        "A",
        "Test report 2023 Atlas gas calibration June",
        "See table 2 reference flow pressure GX300 gas",
        "Table 2 flow pressure reference GX300",
        short=True,
    )
    q = 'Test report 2023 "Atlas" gas calibration June table 2 flow pressure reference GX300'
    assert find(q, anchors=["caption"]) == ("brief_sheet", [2])
    assert not find(q.replace("2023", "2021"), anchors=["caption"])[1]
    assert not find(q.replace("GX300", "GX301"), anchors=["caption"])[1]
