# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

from copy import deepcopy

import numpy as np
import pytest

from assistant_x.core.textmap import UNCERTAIN_UNIT, value_key
from assistant_x.intake.tools import cell_ocr, region_ocr, script_ocr
from assistant_x.server import page_layout


def sample(*, position="raised", sign=False):
    image = np.full((50, 90), 255, dtype=np.uint8)
    image[14:38, 10:17] = 0
    image[14:38, 22:35] = 0
    top, bottom = {"raised": (7, 22), "lowered": (30, 45), "plain": (14, 38), "mid": (20, 34)}[position]
    start = 51 if sign else 40
    if sign:
        image[14:16, 39:47] = 0
    image[top:bottom, start : start + 9] = 0
    return image


def box(text):
    return (0, 0, 1, 1, text)


@pytest.mark.parametrize("text", ["103", "10\u00b0", "10\u00b3", "10^3"])
def test_displaced_suffix_is_a_cue_not_a_digit(text):
    pixels = sample()
    original = pixels.copy()
    mark = script_ocr.locate(pixels, box(text))
    assert mark["kind"] == "raised" and mark["base_digits"] == 2 and not mark["possible_sign"]
    assert mark["symbol"] == pytest.approx([40 / 90, 7 / 50, 49 / 90, 22 / 50])
    assert "text" not in mark
    assert np.array_equal(original, pixels)


def test_lowered_index_and_horizontal_sign_are_distinct():
    assert script_ocr.locate(sample(position="lowered"), box("103"))["kind"] == "lowered"
    for text in ("10-3", "10\u22123", "103", "10\u207b\u00b3", "10^-3"):
        mark = script_ocr.locate(sample(sign=True), box(text))
        assert mark["kind"] == "raised" and mark["possible_sign"]
        assert mark["symbol"][0] == pytest.approx(39 / 90)


def test_no_guess_from_digits_alone_or_detached_noise():
    for position in ("plain", "mid"):
        assert not script_ocr.locate(sample(position=position), box("103"))
    for text in ("10", "1,03", "10.3", "10/3", "mg/dm3", "mg/dm\u00b3", "A103", "10" * 100):
        assert not script_ocr.locate(sample(), box(text))
    gap = sample()
    gap[:, 65:74] = gap[:, 40:49]
    gap[:, 40:49] = 255
    assert not script_ocr.locate(gap, box("103"))
    for blank in (np.zeros((20, 20)), np.full((30, 60), 255), np.zeros((10, 10))):
        assert not script_ocr.locate(blank, box("103"))


def test_unruled_scan_keeps_verbatim_word_and_absolute_region(monkeypatch):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box("10\u00b0")], "eng"))
    area = [0.5, 0.1, 0.95, 0.6]
    result = region_ocr.read(sample(), 300, area)
    assert result["status"] == "review_required"
    data = result["ocr"]
    assert data["words"] == [{"text": "10\u00b0", "region": area}]
    assert data["scripts"][0]["symbol"] == pytest.approx([0.7, 0.17, 0.745, 0.32])
    normal = region_ocr.read(sample(position="plain"), 300, area)
    assert normal["status"] == "ocr_candidates" and "scripts" not in normal["ocr"]


def test_agreement_cannot_clear_a_displaced_number_in_a_table(monkeypatch):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box("103")], "eng"))
    monkeypatch.setattr(region_ocr, "_geometry", lambda image: (image, [(0, 1), (89, 90)], [(0, 1), (30, 31), (49, 50)]))
    region = [0, 0, 1, 1]
    monkeypatch.setattr(region_ocr, "_grid", lambda *args: [[dict(region=region, state="candidate", text="103")]])
    raw = region_ocr.read(sample(), 300, region)
    out = region_ocr.compare(raw, deepcopy(raw), 0)
    cell = out["ocr"]["grid"][0][0]
    assert out["status"] == "review_required" and cell["script_check"] == "raised"
    assert cell["text"] is None and cell["readings"] == ["103", "103"]
    assert out["ocr"]["scripts"][0]["text"] == "103"


@pytest.mark.parametrize("raw", ["103", "10\u00b0", "10\u00b3", "10^3"])
def test_review_uses_one_leveled_batch_and_keeps_raw(monkeypatch, raw):
    image = sample()
    saved = image.copy()
    spans = [0.62, 0.53, 0.81, 0.6]
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box(raw)], "eng"))
    seen = []

    def check(images, lock, *, numeric):
        assert numeric
        seen.append(len(images))
        glyphs = script_ocr._glyphs(images[0] < 155)
        assert len(glyphs) == 3 and all(b == 0 and d == 42 for _, b, _, d in glyphs)
        return "checked", ["103"]

    monkeypatch.setattr(cell_ocr, "batch", check)
    out = page_layout._read_region("test", 1, spans, lambda: ((image, 360), None, 0), 0, None, None)
    entry = out["ocr"]["scripts"][0]
    assert out["status"] == "review_required" and entry["text"] == raw
    assert out["ocr"]["words"][0]["text"] == raw
    assert entry["retry"] == dict(status="candidate", text="103", candidate="10^3")
    assert seen == [1] and np.array_equal(saved, image)


@pytest.mark.parametrize(
    ("status", "text", "expected"),
    [
        ("checked", "100", "conflict"),
        ("checked", "108", "conflict"),
        ("checked", "103.0", "conflict"),
        ("checked", None, "unread"),
        ("ocr_timeout", None, "ocr_timeout"),
        ("ocr_unavailable", None, "ocr_unavailable"),
    ],
)
def test_retry_cannot_confirm_a_conflict_or_guess_zero(monkeypatch, status, text, expected):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box("103")], "eng"))
    monkeypatch.setattr(cell_ocr, "batch", lambda *_, numeric: (status, [text]))
    result = page_layout._read_region("test", 1, [0, 0, 1, 1], lambda: ((sample(), 360), None, 0), 0, None, None)
    retry = result["ocr"]["scripts"][0]["retry"]
    assert retry["status"] == expected and "candidate" not in retry and result["status"] == "review_required"


def test_limit_and_unsupported_shapes_do_not_start_more_processes(monkeypatch):
    spans = [0, 0, 1, 1]
    calls = []

    def check(images, lock, *, numeric):
        assert numeric
        calls.append(len(images))
        return "checked", ["103"] * len(images)

    monkeypatch.setattr(cell_ocr, "batch", check)
    for raw, pixels in [
        ("10\u207b\u00b3", sample()),
        ("103", sample(sign=True)),
        ("103", sample(position="lowered")),
        ("123", sample()),
        ("10\u2083", sample(position="lowered")),
    ]:
        marked = dict(script_ocr.locate(pixels, box(raw)), region=spans, text=raw)
        region_ocr.recheck(pixels, spans, dict(scripts=[marked], seconds=0))
        assert "retry" not in marked
    assert not calls
    marks = [dict(script_ocr.locate(sample(), box("103")), region=spans, text="103") for _ in range(cell_ocr.MAX_CELLS + 2)]
    region_ocr.recheck(sample(), spans, dict(scripts=marks, seconds=0))
    assert calls == [cell_ocr.MAX_CELLS] and marks[-1]["retry"] == {"status": "limit"}


def test_secondary_geometry_survives_comparison():
    area = [0, 0, 1, 1]
    data = dict(seconds=0, grid=[[dict(region=area, state="candidate", text="103")]])
    first = dict(status="ocr_candidates", ocr=data)
    second = deepcopy(first)
    second["ocr"].update(scripts=[dict(text="103", kind="raised")])
    second["ocr"]["grid"][0][0]["state"] = "uncertain"
    out = region_ocr.compare(first, second, 0)
    assert out["status"] == "review_required" and out["ocr"]["grid"][0][0]["text"] is None
    assert out["ocr"]["comparison_scripts"] == second["ocr"]["scripts"]


def test_large_lowered_digit_can_look_like_a_comma():
    image = sample(position="lowered")
    assert script_ocr.locate(image, box("10,"))["kind"] == "lowered"
    image[30:37, 40:49] = 255
    assert not script_ocr.locate(image, box("10,"))
    assert not script_ocr.locate(sample(), box("10,"))
    assert not script_ocr.locate(sample(position="lowered"), box("10,3"))


@pytest.mark.parametrize("raw", ["mg/dm\u00b0", "mg/dm?", "M\u00b0/cyT", "\u043c\u00b0/\u0441\u0443\u0442"])
def test_suspicious_units_require_review_even_outside_a_grid(monkeypatch, raw):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box(raw)], "eng"))
    area = [0.1, 0.2, 0.9, 0.7]
    result = region_ocr.read(sample(), 300, area)
    data = result["ocr"]
    assert result["status"] == "review_required" and "scripts" not in data
    assert data["uncertain_units"] == [{"text": raw, "region": area}] and value_key(raw) == raw


def test_units_do_not_erase_normal_spellings_angles_or_temperatures():
    for text in ("mg/dm3", "mg/dm\u00b3", "m3/day", "m\u00b3/day", "m/s", "10\u00b0", "W/m\u00b0C", "kg/\u00b0C"):
        assert not UNCERTAIN_UNIT.search(text)
    assert value_key("mg/dm\u00b3") == value_key("mg/dm3") == "mg/dm3"


def test_disputed_unit_on_other_scale_survives_grid_comparison():
    row = [[dict(region=[0, 0, 1, 1], state="candidate", text="12")]]
    first = dict(status="ocr_candidates", ocr=dict(seconds=0, grid=row))
    second = deepcopy(first)
    second["ocr"]["uncertain_units"] = [dict(text="mg/dm?", region=[0, 0, 0.2, 0.2])]
    out = region_ocr.compare(first, second, 0)
    assert out["status"] == "review_required"
    assert out["ocr"]["comparison_uncertain_units"] == second["ocr"]["uncertain_units"]


def signed_power():
    im = sample(sign=True)
    im[18:34, 25:32] = 255
    return im


def positive_power():
    image = signed_power()
    image[10:20, 42:44] = 0
    return image


@pytest.mark.parametrize(
    "raw,repeat,status,candidate",
    [
        ("10*3", "103", "conflict", "10^+3"),
        ("10+3", "103", "candidate", "10^+3"),
        ("10^+3", "103", "candidate", "10^+3"),
        ("10\u207a\u00b3", "103", "candidate", "10^+3"),
        ("10*3", "104", "conflict", None),
        ("10+3", "100", "conflict", None),
        ("10+3", None, "unread", None),
    ],
)
def test_raised_plus_requires_geometry_and_confirmed_digits(monkeypatch, raw, repeat, status, candidate):
    pixels = positive_power()
    saved = pixels.copy()
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box(raw)], "eng"))
    monkeypatch.setattr(cell_ocr, "batch", lambda images, lock, numeric: ("checked", [repeat]))
    result = page_layout._read_region("test", 1, [0, 0, 1, 1], lambda: ((pixels, 360), None, 0), 0, None, None)
    assert result["status"] == "review_required"
    entry = result["ocr"]["scripts"][0]
    assert entry["sign_hint"] == "plus" and entry["possible_sign"]
    assert entry["retry"]["status"] == status and entry["retry"].get("candidate") == candidate
    if candidate:
        assert entry["retry"]["scope"] == "power_only"
    assert entry["text"] == result["ocr"]["words"][0]["text"] == raw
    assert np.array_equal(saved, pixels)


def test_raised_plus_excludes_multiplication_stars_rules_and_baseline_math():
    for case in ("star", "multiply", "gap", "rule", "baseline", "minus"):
        image = positive_power()
        if case == "star":
            image[10:13, 39:41] = 0
        if case == "multiply":
            image[10:20, 39:47] = 255
            np.fill_diagonal(image[11:19, 39:47], 0)
            np.fill_diagonal(image[11:19, 39:47][:, ::-1], 0)
        if case == "gap":
            image[14:16, 42:44] = 255
        if case == "rule":
            image[14:16, :] = 0
        if case == "baseline":
            image[7:22, 51:60] = 255
            image[14:38, 51:60] = 0
        if case == "minus":
            image = signed_power()
        for raw in ("10*3", "10+3"):
            assert "sign_hint" not in (script_ocr.locate(image, box(raw)) or {})
    for raw in ("10-3", "10+0", "10+34", "103", "110+3", "10\u00d73"):
        assert "sign_hint" not in (script_ocr.locate(positive_power(), box(raw)) or {})


def test_explicit_two_digit_positive_power_rejects_an_incomplete_retry():
    im = positive_power()
    im[7:22, 64:72] = 0
    mark = script_ocr.locate(im, box("10+12"))
    assert mark["sign_hint"] == "plus" and mark["exponent_digits"] == 2
    entry = dict(mark, text="10+12", region=[0, 0, 1, 1])
    tiles, pending = script_ocr.prepare(im, [0, 0, 1, 1], [entry])
    assert len(tiles) == 1
    script_ocr.apply_retry(pending, "checked", ["101"])
    assert entry["retry"] == {"status": "conflict", "text": "101"}
    script_ocr.apply_retry(pending, "checked", ["1012"])
    assert entry["retry"]["candidate"] == "10^+12"


@pytest.mark.parametrize(
    ("raw", "second", "candidate", "status"),
    [
        ("10\u00b0", "103", "10^-3", "candidate"),
        ("10\u207b\u00b3", "103", "10^-3", "candidate"),
        ("107", "104", "10^-4", "conflict"),
        ("1073", "103", "10^-3", "conflict"),
        ("10", "104", "10^-4", "conflict"),
        ("10-", "104", "10^-4", "conflict"),
        ("10\u00b04", "104", "10^-4", "conflict"),
        ("2.107", "106", "10^-6", "conflict"),
        ("10\u00b0", "100", None, "conflict"),
        ("103", "113", None, "conflict"),
        ("107", None, None, "unread"),
    ],
)
def test_signed_power_requires_a_visible_bar_and_a_separate_digit(monkeypatch, raw, second, candidate, status):
    pixels = signed_power()
    saved = pixels.copy()
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box(raw)], "eng"))

    def batch(images, lock, *, numeric):
        assert numeric
        assert len(images) == 1 and len(script_ocr._glyphs(images[0] < 155)) == 3
        return "checked", [second]

    monkeypatch.setattr(cell_ocr, "batch", batch)
    out = page_layout._read_region("test", 1, [0.1, 0.1, 0.55, 0.6], lambda: ((pixels, 360), None, 0), 0, None, None)
    entry = out["ocr"]["scripts"][0]
    assert out["status"] == "review_required" and entry["sign_hint"] == "minus"
    assert entry["symbol"] == pytest.approx([0.295, 0.17, 0.4, 0.32])
    assert entry["text"] == raw and out["ocr"]["words"][0]["text"] == raw
    assert entry["retry"]["status"] == status and entry["retry"].get("candidate") == candidate
    if candidate:
        assert entry["retry"]["scope"] == "power_only"
    assert np.array_equal(saved, pixels)


@pytest.mark.parametrize(
    "raw,second,status,candidate",
    [
        ("10^-12", "1012", "candidate", "10^-12"),
        ("10\u207b\u00b9\u00b2", "1012", "candidate", "10^-12"),
        ("10-1?", "1012", "conflict", "10^-12"),
        ("10\u00b0?", "1012", "conflict", "10^-12"),
        ("10-12", "101", "conflict", None),
        ("10-12", "1002", "conflict", None),
    ],
)
def test_second_exponent_digit_must_be_visible_and_reread(monkeypatch, raw, second, status, candidate):
    image = signed_power()
    image[7:22, 64:73] = 0
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([box(raw)], "eng"))

    def batch(images, lock, *, numeric):
        assert numeric
        assert len(script_ocr._glyphs(images[0] < 155)) == 4
        return "checked", [second]

    monkeypatch.setattr(cell_ocr, "batch", batch)
    result = page_layout._read_region("test", 1, [0, 0, 1, 1], lambda: ((image, 360), None, 0), 0, None, None)
    mark = result["ocr"]["scripts"][0]
    assert result["status"] == "review_required" and mark["exponent_digits"] == 2
    assert mark["retry"]["status"] == status and mark["retry"].get("candidate") == candidate
    image[22:38, 64:73] = 0
    assert not (script_ocr.locate(image, box(raw)) or {}).get("sign_hint")


def test_full_size_exponent_requires_a_bar_and_both_edges_raised():
    image = signed_power()
    image[4:28, 51:60] = 0
    for raw in ("1/MPa-1074", "1/MPa10-"):
        assert script_ocr.locate(image, box(raw))["sign_hint"] == "minus"
    image[4:28, 51:60] = 255
    image[8:32, 51:60] = 0
    assert not script_ocr.locate(image, box("10-"))
    image[4:28, 51:60] = 0
    image[28:32, 51:60] = 255
    image[14:16, 39:47] = 255
    assert not script_ocr.locate(image, box("10"))


def test_bar_must_not_be_a_crossed_sign_rule_or_baseline_digit():
    for variant in ("plus", "rule", "gap", "level", "box"):
        image = signed_power()
        if variant == "plus":
            image[10:20, 42:44] = 0
        elif variant == "rule":
            image[14:16, :] = 0
        elif variant == "gap":
            image[14:16, 41:45] = 255
        elif variant == "level":
            image[7:22, 51:60] = 255
            image[14:38, 51:60] = 0
        else:
            image = sample(sign=True)
        assert "sign_hint" not in (script_ocr.locate(image, box("107")) or {})
    for raw in ("10+3", "1103", "10^-34", "10\u207a\u00b3"):
        assert "sign_hint" not in (script_ocr.locate(signed_power(), box(raw)) or {})
