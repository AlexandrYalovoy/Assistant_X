# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import json

import pytest

from assistant_x.intake.tools import ocr_review_find as find


def data():
    return dict(
        indexed="200\n4,0 mg/dm\u00b3\n-25.6\n1200\n0.200\n1+200",
        gpu=dict(lines=[dict(text="2002", box=[0, 0, 30, 12]), dict(text="A 2002", box=[5, 25, 40, 50])]),
        checks=[
            dict(line=0, box=[0, 0, 30, 12], raised=True, reason="possible_loss", cpu="200"),
            dict(line=1, box=[5, 25, 40, 50], raised=True, reason="uncertain_text", cpu="A 2002"),
        ],
    )


def test_search_preserves_disagreement_and_explicit_format_choice():
    p = data()
    hits = list(find.matches(p, "200"))
    assert [x["source"] for x in hits] == ["index", "cpu_crop"]
    assert hits[0]["box"] is None and hits[1]["box"] == [0, 0, 30, 12]
    assert not list(find.matches(p, "25.6"))
    assert not list(find.matches(p, "4.0 mg/dm3"))
    assert list(find.matches(p, "4.0 mg/dm3", equivalent=True))[0]["text"] == "4,0 mg/dm\u00b3"
    with pytest.raises(ValueError):
        list(find.matches(p, ""))


def test_search_distinguishes_signed_values_from_numbered_codes_and_word_lists():
    p = data()
    p["indexed"] = "STD 12345-2016\n-2016\nvalue -2016\n\u22122016\n0.2016\nX2016\n7.Heading\n-Heading"
    assert [hit["text"] for hit in find.matches(p, "2016")] == ["STD 12345-2016"]
    assert [hit["text"] for hit in find.matches(p, "-2016")] == ["-2016", "value -2016"]
    assert len(list(find.matches(p, "heading"))) == 2


def test_priority_does_not_flag_raised_letters_in_prose_as_numbers():
    p = data()
    assert [i["flags"] for i in find.priorities(p)] == [["raised_number"]]
    p["checks"][1].update(state="scale", reason="punctuation")
    p["gpu"]["lines"][1]["text"] = "0,05...0,15"
    assert list(find.priorities(p))[1]["flags"] == ["scale"]
    p["gpu"]["lines"][1]["text"] = "3.,2"
    assert list(find.priorities(p))[1]["flags"] == ["scale", "punctuation"]


def test_review_catalog_cannot_open_arbitrary_files(tmp_path):
    doc = dict(source={"code": "E-12345"}, files=["../file"])
    (tmp_path / "review.json").write_text(json.dumps(dict(schema=find.review.SCHEMA, documents=[doc])))
    with pytest.raises(ValueError, match="checkpoint"):
        list(find.pages(tmp_path))


def test_gpu_crop_has_independent_provenance_and_remains_unverified():
    p = data()
    p["checks"][0]["decimal_check"] = dict(status="candidate", text="4,7")
    assert list(find.matches(p, "4,7")) == [dict(source="gpu_crop", box=[0, 0, 30, 12], text="4,7")]
    p["checks"][0]["decimal_check"]["status"] = "unresolved"
    assert not list(find.matches(p, "4,7"))


def test_html_renders_only_priority_crops_and_escapes_private_text(monkeypatch, capsys):
    p = data()
    p["source"] = dict(code="E-12345", page=8, pdf="d" * 64)
    p["checks"][0].update(cpu="<script>alert(1)</script>\u03a9", image="iVBORw0KGgo=")
    monkeypatch.setattr(find, "pages", lambda folder: iter([p]))
    find.main(["folder", "--html"])
    out = capsys.readouterr().out
    assert "default-src 'none'" in out and out.count("<img ") == 1
    assert "<script>" not in out and "&lt;script&gt;" in out and "&#937;" in out
    assert "page 8" in out and "A 2002" not in out
    p["checks"][0]["image"] = '"><script>'
    with pytest.raises(ValueError):
        list(find.report([p]))
