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


def test_damaged_table_caption_needs_both_complete_row_keys_and_unique_page(sheets):
    put, find = sheets
    q = "Table 6 load moment length compare 432-315-670 and 432-315-770"
    row = "Table !\n|load|moment|length|432-315-670|432-315-770|units|"
    put("A", "Mechanical standard", row.replace("-770", "-7708"), row)
    assert find(q, ["A"], ["caption"]) == ("row_key_lead", [2])
    assert not find(q, ["A"], year=2020)[1]
    put("B", "Another standard", row, row)
    assert not find(q, ["B"])[1]
    put("C", "Mechanical standard", row.replace("Table !", "Table 8"))
    assert not find(q, ["C"])[1]


def test_level_comparison_prefers_detailed_clause_and_keeps_introduction(sheets):
    put, find = sheets
    topic = "delivery quality records testing approval inspection client"
    q = "Compare V3 and V4 " + topic
    overview = "V3 V4 " + topic
    put("A", "Standard", "## Introduction\n" + overview, overview + " V4", overview + " V3 V4")
    assert find(q, ["A"]) == ("row_key_lead", [3, 1])
    assert find(q.replace("V4", "V40"), ["A"])[0] != "row_key_lead"


def test_fractional_size_requires_full_manual_identifier_on_cover(sheets):
    put, find = sheets
    q = "Pump manual PUMP.612/33-04/17 Table 3 PUMP 50/96 pressure power flow"
    row = "|PUMP 50/96|pressure|power|flow|range|index|"
    put("A", "Pump manual PUMP", "PU MP.612/33-04/17", row.replace("50/96", "50/960"), row)
    put("B", "PUMP pressure rating", "PUMP.612/33-04/17", row)
    assert find(q, anchors=["caption"]) == ("row_key_lead", [3])
    assert not find(q.replace("-04", "-14"), anchors=["caption"])[1]
    assert not find(q.replace("50/96", "50/9"), anchors=["caption"])[1]


def test_dimension_drawing_requires_type_year_and_both_dimensions(sheets):
    put, find = sheets
    title = "AcmeCo Vessel Equipment Catalog 2025"
    q = '"AcmeCo" vessel equipment catalog 2025 type 3 shell quantity outlets width 1400 2300'
    row = "Type 3 shell quantity outlets width\n|1400|800|700|1100|\n|2300|1200|600|1700|"
    put("A", title, row.replace("Type 3", "Type 30"), row)
    put("C", "AcmeCo Filter Equipment Catalog 2025", row)
    assert find(q) == ("row_key_lead", [2])
    assert find(q.replace("2025", "2021"))[0] != "row_key_lead"
    put("B", title, row)
    assert find(q)[0] != "row_key_lead"


def test_inherited_value_requires_phrase_in_same_row_and_distinct_source(sheets):
    put, find = sheets
    q = 'Table 3.2 "Fluid pump stages" handbook mass pressure model 7XYZ 22/5 "As above"'
    row = "|\u0422XYZ22/5|As above|mass|pressure|rating|material|"
    put("A", "Fluid pump stages handbook", row.replace("|As", "|\n|As"), row)
    assert find(q) == ("row_key_lead", [2])
    assert find(q.replace("22/5", "22/6"))[0] != "row_key_lead"


def test_roman_variants_require_a_single_header_row_and_caption(sheets):
    put, find = sheets
    q = 'Table 4 "Thermal cycle calculations" manual entropy formula change loss variants I and II'
    row = "|entropy|formula|change|loss|\n|||1|II|\nTable 4"
    put("A", "Thermal cycle calculations manual", row.replace("|1|II|", "|1|\n|II|"), row)
    assert find(q) == ("row_key_lead", [2])
    assert find(q.replace("Table 4", "Table 40"))[0] != "row_key_lead"


def test_plain_cables_must_match_distinct_first_cells_and_same_part(sheets):
    put, find = sheets
    title = "PR-253 River Field AB.10.21 Graphic part 3"
    q = 'PR-253 "River Field" AB.10.21 Graphic part 3 cable length route 6K57 6K58'
    row = "AB.10.21 cable length route\n|6K57|line|path|30||\n|6\u041a58|line|path|30||"
    put("A", title, row.replace("6K57", "6.1K57"), row, row.replace("6K57", "port|6K57"))
    assert find(q) == ("cable_rows_sheet", [2])
    assert not find(q.replace("part 3", "part 4"))[1]
    assert not find(q.replace("6K57", "6K5"))[1]


def test_connection_requires_both_single_digit_unit_tags_and_section(sheets):
    put, find = sheets
    title = "PR-253 River Field AB.10.21 Graphic part 3"
    q = 'PR-253 "River Field" AB.10.21 Graphic part 3 station terminal switch wiring cabinet cable XL-4 TM-5'
    body = "AB.10.21 station terminal switch wiring cabinet cable XL-4 \u0422\u041c-5"
    put("A", title, body.replace("\u0422\u041c-5", "\u0422\u041c-50"), body, body.replace("AB.10.21", "AB.10.23"))
    assert find(q, anchors=["title"]) == ("connection_sheet", [2])
    assert not find(q.replace("TM-5", "TM-6"))[1]
    assert not find(q + " CY9")[1]
    assert not find(q + " 5.2K77")[1]


def test_rotated_caption_beats_a_more_verbose_continuation(sheets):
    put, find = sheets
    q = "Table 6 external casing diameter width thread profile"
    put(
        "A",
        "Mechanical standard",
        "\u00a9 Table 6 \u2014 external casing diameter\n|x|x|x|x|x|x|",
        "End of Table 6 external casing diameter width thread profile\n|y|y|y|y|y|y|",
    )
    assert find(q, ["A"]) == ("table_sheet", [1])


def test_table_tag_ocr_lead_needs_both_first_cells_and_exact_sibling(sheets):
    put, find = sheets
    text = "Table 4 geometry\n|TR28|material|type|size|unit|\n|TR3O|material|type|size|unit|"
    put("A", "Standard", text)
    q = "Compare TR28 TR30 Table 4 geometry"
    assert find(q, ["A"]) == ("row_key_lead", [1])
    assert not find(q.replace("TR28", "TR27"), ["A"])[1]
    assert not find(q.replace("TR30", "TR31"), ["A"])[1]
    assert not find(q.replace("Table 4", "Table 40"), ["A"])[1]


def test_volume_caption_requires_source_scope_and_no_tie(sheets):
    put, find = sheets
    title = "Calculation of gas compression power losses"
    q = f'"{title}" Table 7.3 pressure temperature entropy'
    body = "A second column, Table 7.3\n|pressure|temperature|entropy|value|range|units|"
    put("A", title, body.replace("7.3", "7.30"), body)
    assert find(q) == ("table_sheet", [2])
    assert not find(q, year=2024)[1]
    put("B", title, body)
    assert not find(q)[1]


def test_passport_needs_exact_model_and_caption_in_one_part(sheets):
    put, find = sheets
    q = "Passport MI4550 table 3.2 power current accuracy"
    body = "# <u>Table 3.2</u>\n|power|current|accuracy|range|rating|units|"
    put("E-12345", "MI4550 passport", body)
    put("E-12345-02", "MI4550 passport annex", body.replace("3.2", "3.12"))
    assert find(q) == ("table_sheet", [1])
    assert not find(q.replace("4550", "455"), anchors=["caption"])[1]
    put("E-12345-03", "MI4550 passport appendix", body)
    assert not find(q, anchors=["caption"])[1]


def test_cable_rows_need_explicit_variant_and_heading_for_sparse_matches(sheets):
    put, find = sheets
    title = "PR-253 River Field AB.10.21 Graphic part, variant 3"
    body = "AB.10.21 cable length\n|5K3|line|path|30||\n|5K4|line|path|30||"
    put("A", title, body)
    q = 'PR-253 "River Field" AB.10.21 Graphic part 3 cable length 5K3 5K4'
    assert find(q) == ("cable_rows_sheet", [1])
    assert not find(q.replace("part 3", "part 2"))[1]
    assert not find(q.replace("5K4", "5K40"))[1]
