# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import threading

import numpy as np
import pymupdf as fitz
import pytest

from assistant_x.intake.tools import cell_ocr as cells, region_ocr as scan


def field(broken=True):
    image = np.full((60, 90), 255, np.uint8)
    image[16:42, 24:27] = image[16:42, 49:53] = image[16:42, 64:68] = 0
    image[16:19, 49:68] = image[39:42, 49:68] = 0
    if broken:
        image[26:30] = 255
    return image


def test_dropout_requires_shared_strokes_and_never_modifies_original():
    pixels = field()
    before = pixels.copy()
    repaired, flag = cells.tile(pixels)
    assert flag and np.array_equal(before, pixels)
    assert not cells.tile(field(False))[1]
    assert (repaired < 155).any(axis=1).all()
    pixels[:, 40:] = 255
    assert not cells.tile(pixels)[1]
    pixels[0, 12] = 0
    assert cells.tile(pixels) is None
    assert cells.tile(np.full((20, 40), 255, np.uint8)) is None
    assert cells.tile(np.zeros((401, 100), np.uint8)) is None


def test_tile_preserves_detached_minus_and_decimal_mark():
    ink = field(False)
    ink[26:29, 5:15] = 0
    ink[41:45, 37:40] = 0
    image, repaired = cells.tile(ink)
    assert not repaired
    assert (image[:, :12] == 0).any() and (image[-2:, :] == 0).any()


def result(value, state="candidate"):
    cell = dict(text=value, region=[0.2, 0.3, 0.8, 0.7], state=state)
    return dict(status="ocr_candidates", ocr=dict(grid=[[cell]], words=[value], dpi=300, seconds=0))


def check(left, right, pixels, headers=0, lock=None):
    return scan.compare(left, right, headers, pixels=pixels, region=[0.2, 0.3, 0.8, 0.7], image_lock=lock)


def test_two_identical_wrong_readings_do_not_outvote_a_damaged_image(monkeypatch):
    lock = threading.Lock()

    def read(data, dpi, psm):
        assert not lock.locked() and (dpi, psm) == (300, 6)
        assert fitz.Pixmap(data).height == cells.PITCH
        return [(0.1, 0.2, 0.5, 0.8, "80")], "eng"

    monkeypatch.setattr(scan, "tesseract", read)
    out = check(result("86"), result("86"), field(), lock=lock)
    assert out["status"] == "review_required" and "words" not in out["ocr"]
    item = out["ocr"]["grid"][0][0]
    assert item["text"] is None and item["readings"] == ["86", "86"]
    assert item["retry"] == dict(dropout=True, text="80", status="candidate")


def test_no_retry_on_headers_open_borders_or_mismatched_geometry(monkeypatch):
    monkeypatch.setattr(scan, "tesseract", lambda *_: pytest.fail("unexpected retry"))
    for state, headers in (("open_border", 0), ("candidate", 1)):
        item = check(result("-2", state), result("2"), field(), headers)["ocr"]["grid"][0][0]
        assert item["text"] is None and "retry" not in item
    other = result("86")
    other["ocr"]["grid"][0][0]["region"][0] = 0.25
    assert check(result("80"), other, field())["ocr"]["comparison"] == "grid_mismatch"


def test_recheck_matching_digits_for_a_lost_decimal(monkeypatch):
    monkeypatch.setattr(scan, "tesseract", lambda *_: ([(0.1, 0.2, 0.9, 0.8, "8,6")], "eng"))
    value = check(result("86"), result("86"), field(False))
    assert value["status"] == "review_required" and "words" not in value["ocr"]
    cell = value["ocr"]["grid"][0][0]
    assert cell["text"] is None and cell["readings"] == ["86", "86"]
    assert cell["retry"]["text"] == "8,6" and not cell["retry"]["dropout"]
    clean = check(result("8,6"), result("8,6"), field(False))
    assert clean["status"] == "ocr_candidates" and clean["ocr"]["grid"][0][0]["text"] == "8,6"


@pytest.mark.parametrize("state", ["open_border", "uncertain"])
def test_duplicate_digits_are_withheld_even_without_a_usable_retry(state):
    out = check(result("12", state), result("12", state), np.full_like(field(), 255))
    cell = out["ocr"]["grid"][0][0]
    assert out["status"] == "review_required" and cell["text"] is None
    assert cell["readings"] == ["12", "12"] and cell["state"] == state


def test_remote_speckles_do_not_hide_digits_or_discard_a_sign():
    pixels = np.full((60, 510), 255, np.uint8)
    pixels[:, 300:390] = field(False)
    pixels[15, 5] = pixels[0, 501] = 0
    assert cells.interior(pixels) is not None
    pixels[24:26, 147:160] = 0
    assert cells.interior(pixels) is None


@pytest.mark.parametrize("ink,background", [(0, 255), (250, 220)])
def test_tight_single_column_dark_or_light_rules(ink, background):
    image = np.full((180, 120), background, np.uint8)
    image[:, [10, 108]] = ink
    image[[12, 72, 142], :] = ink
    mask, columns, rows = scan._geometry(image)
    grid = scan._grid(mask, columns, rows, [], [0, 0, 1, 1])
    assert len(grid) == 2 and all(len(row) == 1 and row[0]["state"] == "unread" for row in grid)
    image[:, 108] = background
    image[:, 40] = ink
    assert not scan._geometry(image)[1]


def test_aligned_glyphs_do_not_split_a_column_or_erase_a_partial_divider():
    image = np.full((156, 360), 255, np.uint8)
    image[[2, 52, 102, 152], :] = 0
    image[:, [4, 120, 240, 350]] = 0
    for y in (9, 59, 109):
        image[y : y + 35, 65:67] = 0
        image[y + 8 : y + 11, 58:68] = 0
        image[y : y + 34, 179] = 0
    image[5:50, 240] = 255
    image[30:35, 235:241] = 0
    mask, cols, lines = scan._geometry(image)
    # The plain broken line is uncertain. The real divider is still needed below a merged header.
    assert [a for a, _ in cols] == [4, 120, 179, 240, 350]
    assert scan._grid(mask, cols, lines, [], [0, 0, 1, 1])[0][-1]["state"] == "open_border"
    image[:, 179] = 255
    assert len(scan._geometry(image)[1]) == 4


def test_sloping_rules_stay_inside_their_local_column_and_text_is_not_a_rule():
    image = np.full((225, 1200), 255, np.uint8)
    image[:, [10, 600, 1180]] = 0
    for y in (30, 100, 170):
        for x in range(image.shape[1]):
            image[y + x // 75 : y + x // 75 + 2, x] = 0
    image[75:81, 60:210] = 0
    mask, columns, rows = scan._geometry(image)
    assert len(columns) == len(rows) == 3
    grid = scan._grid(mask, columns, rows, [], [0, 0, 1, 1])
    assert all(cell["state"] == "unread" for row in grid for cell in row)
    assert grid[0][0]["region"][1] < grid[0][1]["region"][1]


@pytest.mark.parametrize("error", [RuntimeError(), scan.proc.TimeoutExpired("ocr", 30)])
def test_retry_failure_never_resolves_conflict(monkeypatch, error):
    def fail(*args):
        raise error

    monkeypatch.setattr(scan, "tesseract", fail)
    item = check(result("-2,5"), result("25"), field(False))["ocr"]["grid"][0][0]
    assert item["text"] is None and item["readings"] == ["-2,5", "25"]
    assert item["retry"]["status"] in ("ocr_timeout", "ocr_unavailable")


def test_retry_does_not_silently_choose_a_sign_or_unit(monkeypatch):
    monkeypatch.setattr(scan, "tesseract", lambda *_: ([(0, 0.3, 0.8, 0.7, "-2,5 MPa")], "eng"))
    item = check(result("-2,5 MPa"), result("25 MPa"), field(False))["ocr"]["grid"][0][0]
    assert item["text"] is None and item["retry"]["text"] == "-2,5 MPa"


def test_crossing_words_and_overflow():
    assert cells._split([(0, 0.3, 1, 0.6, "12"), (0, 0.75, 1, 0.9, "-4")], 3) == [None, None, "-4"]
    with pytest.raises(ValueError):
        cells._split([(0, 0, 1.1, 1, "10")], 1)
    with pytest.raises(ValueError):
        cells.batch([field()] * (cells.MAX_CELLS + 1))
