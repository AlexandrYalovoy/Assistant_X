# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from contextlib import closing
import sqlite3

import pytest

from assistant_x.core import common
from assistant_x.search import ocr_index


@pytest.mark.parametrize(
    "plain,raised",
    [
        ("mg/dm3", "mg/dm\u00b3"),
        ("\u043c3/\u0441\u0443\u0442", "\u043c\u00b3/\u0441\u0443\u0442"),
        ("m3/(m2\u00b7h)", "m\u00b3/(m\u00b2\u00b7h)"),
        ("m2/g", "m\u00b2/g"),
    ],
)
def test_both_spellings_find_old_rows_in_both_indexes(lib, plain, raised):
    with closing(sqlite3.connect(":memory:")) as con:
        con.execute(
            """CREATE VIRTUAL TABLE idx USING fts5(stem,exact,tokenize="unicode61 remove_diacritics 2 tokenchars '-./'")"""
        )
        con.execute("CREATE VIRTUAL TABLE lookup USING fts5(stem,exact)")
        for text in (plain, raised):
            con.execute("INSERT INTO idx VALUES ('',?)", (common.exact_text(text),))
            con.execute("INSERT INTO lookup VALUES ('',?)", (common.exact_text(text),))
        assert common.exact_text(plain) != common.exact_text(raised)
        for query in (plain, raised):
            assert sorted(con.execute("SELECT rowid FROM idx WHERE idx MATCH ?", (lib.fts_query(query),))) == [(1,), (2,)]
            rows = con.execute("SELECT rowid FROM lookup WHERE lookup MATCH ?", (ocr_index.query_terms(query),))
            assert sorted(rows) == [(1,), (2,)]


def test_bounded_unit_phrases_leave_model_numbers_and_signs_alone():
    for query in ("X-kg/m3", "mg/dm3-S", "m2/g.42", "10\u207b\u00b3", "m\u00b2", "w/m3", "m/s", "kg/m?"):
        assert common.unit_phrases(query) == []
    assert len(common.unit_phrases("mg/dm3 m3/h kg/m3 m2/g W/(m2*K) cm3/s")) == 8
    assert common.unit_phrases("mg/dm2") != common.unit_phrases("mg/dm3")
    assert ocr_index.query_terms(" ".join(f"A{i}" for i in range(25)) + " m3/h").count("exact:") == 16
