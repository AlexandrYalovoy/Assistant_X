# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import numpy as np
import pytest

from assistant_x.intake.tools import cell_ocr, region_ocr, unit_ocr
from assistant_x.server import page_layout

REGION = [0.15, 0.25, 0.65, 0.75]
BASE = "\u043c\u0433/\u0434\u043c"


def pressure_sample(upper, inverse=False):
    p = np.full((40, 140 if inverse else 51), 255, dtype=np.uint8)
    x = 20 if inverse else 0
    p[12 if upper else 20 : 36, x : x + 20] = 0
    p[12:36, x + 22 : x + 38] = 0
    p[20:36, x + 40 : x + 51] = 0
    if inverse:
        p[12:36, :5] = p[10:37, 9:17] = 0
        p[25:28, 74:78] = 0
        p[12:36, 81:88] = p[12:36, 91:107] = 0
        p[16:32, 95:103] = 255
        p[9:11, 110:118] = p[1:20, 120:133] = 0
    return p


@pytest.mark.parametrize("letters", ["MPa", "mPa", "\u041c\u041f\u0430", "\u043c\u041f\u0430"])
def test_case_retry_never_confirms_the_unit_automatically(letters):
    upper = letters[0].isupper()
    word = (0, 0, 1, 1, letters)
    assert unit_ocr.locate(pressure_sample(upper), word) is None
    image = pressure_sample(not upper)
    entry = unit_ocr.locate(image, word)
    assert entry["case_check"] == "required"
    images, pending = unit_ocr.prepare(image, [0, 0, 1, 1], [entry])
    assert len(images) == 1 and images[0].shape[0] == 40
    unit_ocr.apply_retry(pending, "checked", [letters])
    assert entry["retry"] == {"status": "conflict", "text": letters}
    unit_ocr.apply_retry(pending, "ocr_timeout", [None])
    assert entry["retry"] == {"status": "ocr_timeout"}
    image[:, 18:24] = 0
    assert unit_ocr.locate(image, word) is None


def test_inverse_pressure_case_check_does_not_suppress_signed_power(monkeypatch):
    pixels = pressure_sample(True, inverse=True)
    original = pixels.copy()
    raw = "1/mPa:10-4"
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0, 0, 1, 1, raw)], "eng"))
    calls = []

    def batch(images, lock, *, numeric):
        assert len(images) == 1
        calls.append(numeric)
        return "checked", ["104" if numeric else "MPa"]

    monkeypatch.setattr(cell_ocr, "batch", batch)
    out = page_layout._read_region("test", 1, REGION, lambda: ((pixels, 360), None, 0), 0, None, None)
    assert calls == [True, False]
    assert out["status"] == "review_required"
    assert out["ocr"]["scripts"][0]["retry"]["candidate"] == "10^-4"
    entry = out["ocr"]["uncertain_units"][0]
    assert entry["case_region"] == pytest.approx([0.15 + 10 / 140, 0.4, 0.15 + 35.5 / 140, 0.7], abs=1e-6)
    assert entry["retry"] == dict(status="conflict", text="MPa")
    assert entry["text"] == out["ocr"]["words"][0]["text"] == raw
    assert np.array_equal(pixels, original)


def test_case_review_keeps_the_retry_limit_and_skips_ambiguous_shapes():
    p = pressure_sample(False)
    entry = unit_ocr.locate(p, (0, 0, 1, 1, "MPa"))
    entries = [entry.copy() for _ in range(cell_ocr.MAX_CELLS + 1)]
    images, pending = unit_ocr.prepare(p, (0, 0, 1, 1), entries)
    assert len(images) == len(pending) == cell_ocr.MAX_CELLS
    assert entries[-1]["retry"] == dict(status="limit")
    for text in ("kPa", "MPaPump", "x/MPa", "MPA", "Mila"):
        assert unit_ocr.locate(p, (0, 0, 1, 1, text)) is None
    p[16:20, :20] = 0
    assert unit_ocr.locate(p, (0, 0, 1, 1, "MPa")) is None


def sample(first=False, flat=False):
    pixels = np.full((40, 90), 255, dtype=np.uint8)
    pixels[15:38, 1:23] = 0
    i = 24 if first else 70
    pixels[0 : 21 if not flat else 38, i : i + 14] = 0
    j = 40 if first else 28
    pixels[7:39, j : j + 6] = 0
    pixels[15:38, j + 10 : 68] = 0
    return pixels


def inspect(monkeypatch, pixels, raw, result):
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0, 0, 1, 1, raw)], "rus+eng"))
    saved = pixels.copy()

    def batch(images, image_lock, *, numeric):
        assert numeric == (len(result) == 1)
        assert [i.shape[0] for i in images] == ([42] if len(result) == 1 else [32, 42])
        return "checked", result

    monkeypatch.setattr(cell_ocr, "batch", batch)
    out = page_layout._read_region("test", 1, REGION, lambda: ((pixels, 360), None, 0), 0, None, None)
    assert out["status"] == "review_required"
    assert np.array_equal(pixels, saved)
    assert out["ocr"]["words"] == [dict(text=raw, region=REGION)]
    return out["ocr"]["uncertain_units"][0]


@pytest.mark.parametrize(
    "raw",
    [
        "\u043c\u00b0/(\u043c*:\u0447)",
        "\u0412\u0442/(\u043c?:\u041a)",
        "\u043a\u0433/(\u043c\u00ae:\u0447)",
        "m?/(m2*h).",
        "W/(m?-K)",
        "kg/(h\u00b7m\u00ae)",
    ],
)
def test_compound_unit_holds_damaged_powers_for_review_without_guessing(monkeypatch, raw):
    entry = inspect(monkeypatch, sample(), raw, [])
    assert entry == dict(text=raw, region=REGION, compound_check="required")


@pytest.mark.parametrize(
    "raw",
    ["m3/(m2*h)", "W/(m*K)", "kg/(m\u00b3\u00b7h)", "m/(s*h)", "x/(m?:y)", "m?/(m2:", "W/(M?:K)", "m?/(m:h)/s"],
)
def test_compound_check_requires_a_complete_known_unit_and_damaged_power(raw):
    assert unit_ocr.locate(sample(), (0, 0, 1, 1, raw)) is None


@pytest.mark.parametrize(
    "raw,digit,side,expected",
    [
        ("kg/m;", "3", "denominator", "kg/m3"),
        ("m/g.", "2", "numerator", "m2/g"),
        ("m/h", "3", "numerator", "m3/h"),
        (BASE, "3", "denominator", BASE + "3"),
    ],
)
def test_only_restore_the_displaced_digit(monkeypatch, raw, digit, side, expected):
    entry = inspect(monkeypatch, sample(side == "numerator"), raw, [digit])
    assert entry["side"] == side
    assert entry["retry"] == dict(status="candidate", digit=digit, candidate=expected)


@pytest.mark.parametrize(
    "raw,retry", [("mr/gm>", BASE + "\u00ae"), ("mAb/CD3", BASE + "\u0417"), (BASE + "\u0417", BASE + "\u0417")]
)
def test_changed_letters_remain_in_conflict(monkeypatch, raw, retry):
    entry = inspect(monkeypatch, sample(flat=True), raw, [retry, "3"])
    assert entry["text"] == raw
    assert entry["retry"] == dict(status="conflict", text=retry, digit="3", candidate=BASE + "3")


@pytest.mark.parametrize("readings", [("kg/m2", "3"), ("KG/M", "2"), ("kg/m", "0"), (None, "2"), ("kg/m", None)])
def test_no_guess_when_retries_disagree_or_fail(monkeypatch, readings):
    entry = inspect(monkeypatch, sample(), "mr/gm>", list(readings))
    assert "candidate" not in entry["retry"]


@pytest.mark.parametrize(
    "raw", ["kg/m3", "mg/dm\u00b3", "10\u00b0", "kg/\u00b0C", "m/s", "A/m", "12/34", "file/path", "kg/m-3"]
)
def test_leave_clean_or_unrelated_words_alone(raw):
    assert unit_ocr.locate(sample(), (0, 0, 1, 1, raw)) is None
    assert unit_ocr.locate(sample(flat=True), (0, 0, 1, 1, "kg/m")) is None


@pytest.mark.parametrize("raw,first,expected", [("m\u00b0/h", True, "m3/h"), ("kg/m?", False, "kg/m3")])
def test_placeholder_needs_matching_geometry_and_review(monkeypatch, raw, first, expected):
    entry = inspect(monkeypatch, sample(first), raw, ["3"])
    assert entry["retry"] == dict(status="conflict", digit="3", candidate=expected)
    assert not unit_ocr.locate(sample(not first), (0, 0, 1, 1, raw))
    assert not unit_ocr.locate(sample(first), (0, 0, 1, 1, "m?/m?"))


def test_one_bounded_batch_with_timeout(monkeypatch):
    entries = [dict(text="kg/m", region=REGION, symbol=REGION, reread_letters=False) for _ in range(19)]
    out = dict(seconds=0, uncertain_units=entries)
    calls = []

    def batch(images, image_lock, *, numeric):
        calls.append(len(images))
        return "ocr_timeout", [None] * len(images)

    monkeypatch.setattr(cell_ocr, "batch", batch)
    region_ocr.recheck(sample(), REGION, out)
    assert calls == [16]
    assert [item["retry"]["status"] for item in entries] == ["ocr_timeout"] * 16 + ["limit"] * 3


@pytest.mark.parametrize("raw", ["m%/h", "m\u201c/h", "m\x60/h"])
def test_punctuation_requires_visible_raised_digit(monkeypatch, raw):
    entry = inspect(monkeypatch, sample(first=True), raw, ["3"])
    assert entry["retry"] == dict(status="conflict", digit="3", candidate="m3/h")
    assert not unit_ocr.locate(sample(first=True, flat=True), (0, 0, 1, 1, raw))


def test_preserve_source_words_and_reread_damaged_neighbor(monkeypatch):
    left, right = (0, 0, 0.42, 1, "m3"), (0.44, 0, 1, 1, "/u")
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([left, right], "eng"))

    def read(images, lock, *, numeric):
        assert not numeric and len(images) == 2
        return "checked", ["m/h", "3"]

    monkeypatch.setattr(cell_ocr, "batch", read)
    pixels = sample(first=True)
    out = page_layout._read_region("test", 1, REGION, lambda: ((pixels, 360), None, 0), 0, None, None)
    assert [w["text"] for w in out["ocr"]["words"]] == ["m3", "/u"]
    entry = out["ocr"]["uncertain_units"][0]
    assert entry["text"] == "m3 /u" and entry["region"] == REGION
    assert entry["retry"] == dict(status="conflict", text="m/h", digit="3", candidate="m3/h")
    assert not unit_ocr.joined(left, (0.65, 0, 1, 1, "/u"), pixels.shape)
    assert not unit_ocr.joined((0, 0, 0.42, 0.45, "m3"), (0.44, 0.5, 1, 1, "/u"), pixels.shape)
    assert not unit_ocr.joined(left, (0.44, 0, 1, 1, "/h"), pixels.shape)


@pytest.mark.parametrize("letters,digit", [("M/4", "3"), ("m/h", "2"), ("m/s3", "3")])
def test_unknown_or_contradictory_numerator_is_not_silently_replaced(monkeypatch, letters, digit):
    entry = inspect(monkeypatch, sample(first=True), "m3/u", [letters, digit])
    assert entry["retry"]["status"] == "conflict"
    assert "candidate" not in entry["retry"]


def test_clipped_unit_never_borrows_a_neighbor(monkeypatch):
    image = np.full((100, 200), 255, dtype=np.uint8)
    image[40:80, 10:100] = sample(flat=True)
    image[29:52, 102:115] = 0
    main = (0.05, 0.4, 0.5, 0.8, "kg/m")
    mark = unit_ocr.locate(image, main)
    assert mark["outside_word"] and mark["symbol"] == pytest.approx([0.51, 0.29, 0.575, 0.52])
    assert not unit_ocr.locate(image, main, [(0.51, 0.29, 0.575, 0.52, "3")])
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([main], "eng"))
    monkeypatch.setattr(cell_ocr, "batch", lambda *_, numeric: ("checked", ["3"]))
    result = page_layout._read_region("test", 1, REGION, lambda: ((image, 360), None, 0), 0, None, None)
    entry = result["ocr"]["uncertain_units"][0]
    assert entry["retry"] == dict(status="conflict", digit="3", candidate="kg/m3")
    image[65, 117] = 0
    assert not unit_ocr.locate(image, main)


@pytest.mark.parametrize("shape", ["dot", "colon", "dash", "low", "broken"])
def test_product_needs_a_single_centered_dot_and_never_replaces_raw(monkeypatch, shape):
    image = np.full((40, 128), 255, dtype=np.uint8)
    raw = "W/(m2:K)" if shape == "colon" else "W/(m2-K)"
    for i in (0, 1, 2, 3, 4, 6, 7):
        image[4:36, 16 * i : 16 * i + 12] = 0
    image[18:22, 81:85] = 0
    if shape == "colon":
        image[11:15, 81:85] = 0
    elif shape == "dash":
        image[18:22, 85:94] = 0
    elif shape == "low":
        image[18:22, 81:85] = 255
        image[32:36, 81:85] = 0
    elif shape == "broken":
        image[:, 40:44] = 255
        image[4:36, 46:47] = 0
    monkeypatch.setattr(region_ocr, "tesseract", lambda *_: ([(0, 0, 1, 1, raw)], "eng"))
    monkeypatch.setattr(cell_ocr, "batch", lambda *a, **kw: pytest.fail("unexpected numeric pass"))
    out = page_layout._read_region("test", 1, REGION, lambda: ((image, 360), None, 0), 0, None, None)
    assert out["status"] == "review_required"
    entry = out["ocr"]["uncertain_units"][0]
    assert entry["operator_check"] == "required" and entry["text"] == raw and "retry" not in entry
    if shape == "dot":
        assert entry["operator_candidate"] == "W/(m2\u00b7K)" and "symbol" in entry
    else:
        assert "operator_candidate" not in entry
    for valid in ("W/(m2*K)", "W/(m2\u00b7K)", "W/(m2/K)", "ID/(x2-K)"):
        assert unit_ocr.locate(image, (0, 0, 1, 1, valid)) is None


def separate_glyphs(text):
    image = np.full((40, 24 * len(text)), 255, dtype=np.uint8)
    for i in range(len(text)):
        image[4:36, i * 24 + 2 : i * 24 + 20] = 0
    return image


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("kg/m5", "kg/m3"),
        ("\u043c\u0417/\u0447\u0430\u0441", "\u043c3/\u0447\u0430\u0441"),
    ],
)
def test_unusual_power_requires_review_and_separate_digit(monkeypatch, raw, expected):
    image = separate_glyphs(raw)
    entry = inspect(monkeypatch, image, raw, ["3"])
    assert entry["retry"] == dict(status="conflict", digit="3", candidate=expected)
    assert entry["power_check"] == "required" and entry["text"] == raw
    assert "candidate" not in inspect(monkeypatch, image, raw, ["5"])["retry"]
    unresolved = unit_ocr.locate(np.zeros_like(image), (0, 0, 1, 1, raw))
    assert "symbol" not in unresolved and unresolved["power_check"] == "required"
    for text in ("pump/m5", "kg/m23", "m5/s", "m3/h", "\u043c\u0417/\u043c5"):
        assert unit_ocr.locate(image, (0, 0, 1, 1, text)) is None


def test_uppercase_ratio_and_trailing_punctuation_need_review(monkeypatch):
    entry = inspect(monkeypatch, sample(flat=True), "KG/M3", ["kg/m3,", "3"])
    assert entry["retry"] == dict(status="conflict", text="kg/m3,", digit="3", candidate="kg/m3")
    entry = inspect(monkeypatch, sample(flat=True), "KG/M3", ["kg/m2,", "3"])
    assert "candidate" not in entry["retry"]


def test_raised_star_gets_a_conflicting_digit_retry_only(monkeypatch):
    raw = "mg/dm*"
    image = separate_glyphs(raw)
    assert "symbol" not in unit_ocr.locate(image, (0, 0, 1, 1, raw))
    image[:, -24:] = 255
    image[1:20, -22:-9] = 0
    entry = inspect(monkeypatch, image, raw, ["3"])
    assert entry["retry"] == dict(status="conflict", digit="3", candidate="mg/dm3")
    assert "candidate" not in inspect(monkeypatch, image, raw, ["*"])["retry"]
    for clean in ("mg/dm3", "mg/dm\u00b3", "mg/dm*5", "ID/dm*", "mg/dm**"):
        assert not unit_ocr.locate(image, (0, 0, 1, 1, clean))


def test_an_untranscribed_period_is_not_the_digit(monkeypatch):
    raw = BASE + "5"
    image = separate_glyphs(raw + ".")
    image[:, -24:] = 255
    image[32:36, -22:-18] = 0
    entry = inspect(monkeypatch, image, raw, ["3"])
    assert entry["retry"] == dict(status="conflict", digit="3", candidate=BASE + "3")
    assert entry["symbol"][2] < REGION[0] + (REGION[2] - REGION[0]) * 6 / 7
    for y, x in ((10, -22), (32, -7)):
        image[:, -24:] = 255
        image[y : y + 4, x : x + 4] = 0
        assert "symbol" not in unit_ocr.locate(image, (0, 0, 1, 1, raw))


def test_cyrillic_be_at_the_end_of_a_length_ratio_is_not_a_verified_digit(monkeypatch):
    raw = BASE + "\u0431."
    image = separate_glyphs(raw)
    image[:, -24:] = 255
    image[32:36, -22:-18] = 0
    entry = inspect(monkeypatch, image, raw, ["3"])
    assert entry["text"] == raw and entry["power_check"] == "required"
    assert entry["retry"] == dict(status="conflict", digit="3", candidate=BASE + "3")
    assert "candidate" not in inspect(monkeypatch, image, raw, ["6"])["retry"]
    for label in (BASE + "3", BASE + "\u00b3", BASE + "\u0431\u0430", "tag/\u043c\u0431", "kg/mb"):
        assert unit_ocr.locate(image, (0, 0, 1, 1, label)) is None


def test_extra_letter_before_unusual_power_has_no_automatic_correction():
    raw = BASE + "\u04315."
    image = separate_glyphs(raw)
    assert unit_ocr.locate(image, (0, 0, 1, 1, raw)) == dict(side="denominator", power_check="required")
    for label in ("kg/m23", "pump/mA5", "kg/m3", "m/s5"):
        assert unit_ocr.locate(image, (0, 0, 1, 1, label)) is None


def test_light_bridge_must_preserve_the_position_of_the_exponent(monkeypatch):
    image = sample(first=True)
    image[15, 38:41] = 130
    entry = inspect(monkeypatch, image, "m\u00b0\\/h", ["3"])
    assert entry["retry"] == dict(status="conflict", digit="3", candidate="m3/h")
    image[15, 38:41] = 0
    assert unit_ocr.locate(image, (0, 0, 1, 1, "m\u00b0\\/h")) is None
