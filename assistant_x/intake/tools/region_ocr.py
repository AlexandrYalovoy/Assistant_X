# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Bounded, on-demand Tesseract inspection. No index writes or mandatory GPU dependency."""

from contextlib import nullcontext
import re
import struct
import time

from assistant_x.core import lang, proc
from assistant_x.core.textmap import UNCERTAIN_UNIT
from assistant_x.intake import config
from assistant_x.intake.tools import ocr_page

MAX_PIXELS = 4_000_000
MAX_WORDS = 240


def tesseract(png, dpi, psm, *, numeric=False):
    """Only local intake settings can select the executable. Do not modify the server process environment."""
    # Our PNG encoder puts dimensions in IHDR. Avoid another decode while other threads use PyMuPDF.
    if len(png) < 24 or png[12:16] != b"IHDR":
        raise ValueError("Expected a PNG image.")
    w, h = struct.unpack_from(">II", png, 16)
    cfg = config.load()
    if not config.can_ocr(cfg):
        raise RuntimeError("Tesseract or required languages unavailable.")
    language = lang.tesseract()
    # A leveled number or an isolated digit needs no second language. Do not require a new language pack.
    if numeric and "eng" in language.split("+"):
        language = "eng"
    env = config.tool_env(cfg)
    args = [
        cfg["tesseract"],
        "stdin",
        "stdout",
        *ocr_page.tessdata_args(env),
        "-l",
        language,
        "--oem",
        "1",
        "--dpi",
        str(dpi),
        "--psm",
        str(psm),
        "tsv",
    ]
    out = proc.run(args, input=png, capture_output=True, timeout=30, env=env)
    if out.returncode:
        raise RuntimeError("Tesseract failed.")
    _, _, items = ocr_page.parse_tsv(out.stdout.decode("utf-8", errors="replace"))
    return [
        (x / w, y / h, (x + dx) / w, (y + dy) / h, s)
        for x, y, dx, dy, s, _ in items
        if 0 <= x < x + dx <= w and 0 <= y < y + dy <= h
    ], language


def _rules(mask, axis):
    """Axes of long strokes in a tightly selected, axis-aligned grid. Keep the full stroke widths."""
    import numpy as np

    density = mask.mean(axis=axis)
    indices = np.flatnonzero(density > 0.47)
    if not len(indices):
        return []
    runs = np.split(indices, np.where(np.diff(indices) > 2)[0] + 1)
    rules = []
    for run in runs:
        if len(run) > max(3, len(mask) // 36):
            continue
        lo, hi = int(run[0]), int(run[-1]) + 1
        # Include the faint sides of a rule. A partial stroke can look like a digit in the neighboring cell.
        for _ in range(2):
            if lo and density[lo - 1] > 0.10:
                lo -= 1
            if hi < len(density) and density[hi] > 0.10:
                hi += 1
        rules.append((lo, hi))
    return rules


def _sloped_rows(mask):
    """Bound shallow slopes by their entire ink band. Do not warp pixels or move page coordinates."""
    import numpy as np

    indices = np.flatnonzero(mask.mean(axis=1) > 0.10)
    if not len(indices):
        return []
    bands = []
    for run in np.split(indices, np.flatnonzero(np.diff(indices) > 2) + 1):
        a, b = int(run[0]), int(run[-1]) + 1
        if b - a > min(36, mask.shape[1] * 0.02):
            continue
        block = mask[a:b]
        if block.any(axis=0).mean() < 0.85:
            continue
        # Real rules have narrow continuous support across the page, unlike a row of text.
        parts = np.array_split(block, 8, axis=1)
        if all(part.mean(axis=1).max() > 0.45 for part in parts):
            bands.append((a, b))
    return bands


def _repeated_stroke(mask, column, lines):
    """A stack of aligned digits can mimic a divider. Retain any rule spanning even one complete row."""
    x, u = column
    if x < 3 or u + 3 > mask.shape[1]:
        return False
    touches = 0
    for top, bottom in zip(lines, lines[1:]):
        a, b = top[1], bottom[0]
        if b - a < 8:
            return False
        stroke = mask[a:b, x:u].any(axis=1)
        if stroke.mean() >= 0.85:
            return False
        # Require ink extending sideways inside a row, away from the horizontal rules.
        margin = max(2, (b - a) // 10)
        side = mask[a:b, x - 3 : x].all(axis=1) | mask[a:b, u : u + 3].all(axis=1)
        touches += int((stroke & side)[margin:-margin].sum())
    return touches >= 2


def _geometry(pixels):
    mask = pixels < 155
    columns, lines = _rules(mask, 0), _rules(mask, 1)
    if len(columns) >= 2 and len(lines) < 3:
        lines = _sloped_rows(mask)
    if len(columns) < 2 or len(lines) < 3:
        light = pixels > 238
        if 0.01 < light.mean() < 0.25:
            mask = light
            columns, lines = _rules(mask, 0), _rules(mask, 1)
    if 3 <= len(columns) <= 25 and 3 <= len(lines) <= 40:
        inside = [c for c in columns[1:-1] if not _repeated_stroke(mask, c, lines)]
        columns = [columns[0], *inside, columns[-1]]
    # A single column must occupy most of the crop and have two explicit side rules.
    if len(columns) == 2 and columns[1][0] - columns[0][1] < pixels.shape[1] * 0.55:
        columns = []
    return mask, columns, lines


def _rect(region, coords):
    x, y, u, v = region
    return [round(a + b * d, 6) for a, b, d in zip((x, y, x, y), coords, (u - x, v - y) * 2)]


def _local_edge(mask, span, x, u):
    """A sloping rule only covers part of the full band in this particular column."""
    import numpy as np

    a, b = span
    if b - a >= 6:
        ink = np.flatnonzero(mask[a:b, x:u].mean(axis=1) > 0.10)
        if len(ink):
            return a + int(ink[0]), a + int(ink[-1]) + 1
    return span


def _side(mask, span, y, v, *, left):
    """A tilted divider can leave its global band by one pixel. Never borrow ink from inside the cell."""
    s, e = span
    fraction = mask[y:v, s:e].any(axis=1).mean()
    if fraction > 0.75 or fraction < 0.2 or v - y < 16:
        return fraction
    strip = mask[y:v, max(0, s - 1) : e] if left else mask[y:v, s : e + 1]
    support = strip.any(axis=1)
    if support.mean() >= 0.95 and support[:2].any() and support[-2:].any():
        return 1.0
    return fraction


def _grid(mask, columns, lines, words, region):
    height, width = mask.shape
    rows = []
    for top, bottom in zip(lines, lines[1:]):
        row = []
        for left, right in zip(columns, columns[1:]):
            x, u = left[1], right[0]
            if u - x < 4:
                return []
            upper, lower = (_local_edge(mask, span, x, u) for span in (top, bottom))
            y, v = upper[1], lower[0]
            if v - y < 4:
                return []
            rect = [x / width, y / height, u / width, v / height]
            sides = (_side(mask, left, y, v, left=True), _side(mask, right, y, v, left=False))
            edges = (mask[s:e, x:u].any(axis=0).mean() for s, e in (upper, lower))
            complete = all(q > 0.75 for q in (*sides, *edges))
            candidates = [w for w in words if x <= (w[0] + w[2]) * width / 2 < u and y <= (w[1] + w[3]) * height / 2 < v]
            text = " ".join(w[4] for w in candidates)
            state = "candidate" if text else "unread"
            if not complete:
                state = "open_border"
            elif UNCERTAIN_UNIT.search(text) or any(
                a * width < x - 2 or c * width > u + 2 or b * height < y - 2 or d * height > v + 2
                for a, b, c, d, _ in candidates
            ):
                state = "uncertain"
            row.append(dict(text=text, state=state, region=_rect(region, rect)))
        rows.append(row)
    return rows


TAG = re.compile(r"[FPLTAXHYSV][A-Z]{1,5}-?[0-9]{1,6}(?:-[0-9]{1,3})?[A-Z]?")


DAMAGED_TAG = re.compile(r"[FPLTAXHYSV][A-Z]{1,5}-?[0-9]{0,5}[!?|]{1,3}")
CABLE = re.compile(r"[0-9]{1,3}\.[0-9]{1,3}[A-Z][0-9]{1,4}")
TERMINAL = re.compile(r"CY[0-9]{1,3}")


def _tag_form(text):
    return lang.homoglyphs(text.casefold()).upper()


def _tags(pixels, dpi, region, entries, image_lock):
    """Re-read up to four isolated tags without adjacent rules. Preserve both readings and the box."""
    import numpy as np
    import pymupdf as fitz

    checks = []
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("region"):
            continue
        text = entry["text"]
        form = _tag_form(text)
        if CABLE.fullmatch(form):
            pattern = CABLE
        elif TERMINAL.fullmatch(form):
            pattern = TERMINAL
        elif text.isupper() and (TAG.fullmatch(form) or DAMAGED_TAG.fullmatch(form)):
            pattern = TAG
        else:
            continue
        x, y, u, v = entry["region"]
        if not (region[0] < x < u < region[2] and region[1] < y < v < region[3]):
            continue
        crop = _cell_pixels(pixels, region, entry)
        if crop is None or not (8 <= crop.shape[0] <= 160 and 12 <= crop.shape[1] <= 800):
            continue
        tile = np.pad(crop, 16, constant_values=255)
        with image_lock if image_lock is not None else nullcontext():
            png = fitz.Pixmap(fitz.csGRAY, tile.shape[1], tile.shape[0], tile.tobytes(), False).tobytes("png")
        try:
            # The same English-only language selection as for isolated numbers.
            retry, _ = tesseract(png, dpi, 7, numeric=True)
        except (proc.TimeoutExpired, OSError, RuntimeError, ValueError):
            checks.append(dict(entry, status="unavailable"))
            break
        raw = " ".join(w[4] for w in retry)
        other = raw if len(retry) == 1 and pattern.fullmatch(_tag_form(raw)) else None
        # Only join a split prefix and number inside one original box. Never infer a missing decimal point.
        if pattern is TAG and len(retry) == 2 and re.fullmatch(r"[A-Z]{2,6} [0-9]{1,6}", raw):
            joined = raw.replace(" ", "")
            if TAG.fullmatch(joined) and form.startswith(retry[0][4]):
                other = joined
        item = dict(entry, alternate=other, agrees=text == other)
        if form != text and pattern.fullmatch(form):
            item["visual_key"] = form
        if raw and raw != other and len(raw) <= 32:
            item["retry_text"] = raw
        checks.append(item)
        if len(checks) == 4:
            break
    return checks


def read(pixels, dpi, region, image_lock=None):
    """A raster result never certifies empty fields, a reading order or a critical engineering value."""
    import pymupdf as fitz
    from assistant_x.intake.tools import script_ocr, unit_ocr

    t0 = time.monotonic()
    if pixels.ndim != 2 or pixels.size > MAX_PIXELS or min(pixels.shape) < 8:
        return {"status": "limit"}
    mask, cols, lines = _geometry(pixels)
    grid_ok = 2 <= len(cols) <= 25 and 3 <= len(lines) <= 40 and (len(lines) - 1) * (len(cols) - 1) <= 100
    image = pixels.copy()
    if grid_ok:
        for a, b in lines:
            image[a:b, :] = 255
        for a, b in cols:
            image[:, a:b] = 255
    with image_lock if image_lock is not None else nullcontext():
        png = fitz.Pixmap(fitz.csGRAY, image.shape[1], image.shape[0], image.tobytes(), False).tobytes("png")
    try:
        words, language = tesseract(png, dpi, 6 if grid_ok else 11)
    except proc.TimeoutExpired:
        return {"status": "ocr_timeout"}
    except (OSError, RuntimeError, ValueError):
        return {"status": "ocr_unavailable"}
    if len(words) > MAX_WORDS or sum(len(w[4]) for w in words) > 6000:
        return {"status": "limit"}
    cells = _grid(mask, cols, lines, words, region) if grid_ok else []
    meta = dict(
        engine="tesseract",
        language=language,
        dpi=dpi,
        seconds=round(time.monotonic() - t0, 3),
        words=[dict(text=w[4], region=_rect(region, w[:4])) for w in words],
        grid=cells,
        note="OCR candidates only. An unread cell is not an empty cell. Check units, signs and open borders with page_image.",
    )
    scripts = []
    units = []
    for index, (word, entry) in enumerate(zip(words, meta["words"])):
        mark = script_ocr.locate(pixels, word)
        unit = unit_ocr.locate(pixels, word, words)
        if not unit and not mark and index + 1 < len(words):
            pair = unit_ocr.joined(word, words[index + 1], pixels.shape)
            if pair and (unit := unit_ocr.locate(pixels, pair)):
                entry = dict(text=word[4] + " " + words[index + 1][4], region=_rect(region, pair[:4]))
        if mark:
            mark["symbol"] = _rect(region, mark["symbol"])
            scripts.append(dict(entry, **mark))
        if unit and (not mark or "case_region" in unit):
            if "symbol" in unit:
                unit["symbol"] = _rect(region, unit["symbol"])
            if "case_region" in unit:
                unit["case_region"] = _rect(region, unit["case_region"])
            units.append(dict(entry, **unit))
        elif not mark and UNCERTAIN_UNIT.search(entry["text"]):
            units.append(entry.copy())
        elif not mark:
            continue
        x, y, u, v = entry["region"]
        for row in cells:
            for cell in row:
                a, b, c, d = cell["region"]
                if a <= (x + u) / 2 < c and b <= (y + v) / 2 < d:
                    if mark:
                        cell["script_check"] = mark["kind"]
                    if cell["state"] == "candidate":
                        cell["state"] = "uncertain"
    if units:
        meta["uncertain_units"] = units
    if scripts:
        meta["scripts"] = scripts
    if not cells and len(words) <= 12 and (checks := _tags(pixels, dpi, region, meta["words"], image_lock)):
        meta["instrument_checks"] = checks
        if not all(item.get("agrees") for item in checks):
            meta["note"] = "Uncertain instrument tag. Verify all letters, digits, signs and units with page_image."
            return dict(status="review_required", ocr=meta)
    if scripts or units:
        meta["note"] = "Possible exponent, index or unit. Check the original image before using the digits."
        return dict(status="review_required", ocr=meta)
    return dict(status="ocr_candidates" if words else "image_required", ocr=meta)


def recheck(pixels, region, ocr, image_lock=None):
    """Share one numeric pass within a region. Keep words and oversized groups on separate bounded sheets."""
    from assistant_x.intake.tools import cell_ocr, script_ocr, unit_ocr

    start = time.monotonic()
    powers, scripts = script_ocr.prepare(pixels, region, ocr.get("scripts", ()))
    symbols, units = unit_ocr.prepare(pixels, region, ocr.get("uncertain_units", ()))
    letters = any(entry["reread_letters"] for entry, _ in units)
    if powers and symbols and not letters and len(powers) + len(symbols) <= cell_ocr.MAX_CELLS:
        status, values = cell_ocr.batch(powers + symbols, image_lock, numeric=True)
        script_ocr.apply_retry(scripts, status, values[: len(powers)])
        unit_ocr.apply_retry(units, status, values[len(powers) :])
    else:
        if powers:
            script_ocr.apply_retry(scripts, *cell_ocr.batch(powers, image_lock, numeric=True))
        if symbols:
            unit_ocr.apply_retry(units, *cell_ocr.batch(symbols, image_lock, numeric=not letters))
    ocr["seconds"] = round(ocr["seconds"] + time.monotonic() - start, 3)


def _cell_pixels(pixels, region, cell):
    left, top, right, bottom = region
    h, w = pixels.shape
    x, y, u, v = cell["region"]
    x, u = (round((n - left) * w / (right - left)) for n in (x, u))
    y, v = (round((n - top) * h / (bottom - top)) for n in (y, v))
    if not (0 <= x < u <= w and 0 <= y < v <= h):
        return None
    return pixels[y:v, x:u]


def _cell_tile(pixels, region, cell, other):
    from assistant_x.intake.tools import cell_ocr

    if "open_border" in (cell["state"], other["state"]):
        return None
    texts = (cell["text"], other["text"])
    if max(map(len, texts)) > 24 or not any(ch.isdecimal() for text in texts for ch in text):
        return None
    crop = _cell_pixels(pixels, region, cell)
    return cell_ocr.interior(crop) if crop is not None else None


def _recheck(pending, image_lock):
    """Give damaged entries priority over disagreements, then check apparent agreements for lost punctuation."""
    from assistant_x.intake.tools import cell_ocr

    ordered = sorted(pending, key=lambda x: x[0])
    chosen = ordered[: cell_ocr.MAX_CELLS]
    status, strings = cell_ocr.batch([image for _, _, image in chosen], image_lock)
    conflict = False
    for (priority, cell, _), text in zip(chosen, strings, strict=True):
        if text and cell["text"] is not None and text != cell["text"]:
            cell.update(state="conflict", readings=[cell["text"], cell["text"]], text=None)
            conflict = True
        if cell["text"] is None:
            state = ("candidate" if text else "unread") if status == "checked" else status
            cell["retry"] = dict(status=state, text=text, dropout=priority == 0)
    for priority, cell, _ in ordered[len(chosen) :]:
        if cell["text"] is None:
            cell["retry"] = dict(status="limit", text=None, dropout=priority == 0)
    return conflict


def _check_marks(pairs, pixels, comparison_pixels, region):
    from assistant_x.intake.tools import cell_marks

    review = False
    for cell, alternate in pairs:
        first = _cell_pixels(pixels, region, cell)
        last = _cell_pixels(comparison_pixels, region, alternate)
        if first is None or last is None:
            continue
        if evidence := cell_marks.separator(cell, first, last):
            key = "separator_check"
        elif evidence := cell_marks.edge_digit(cell, first, last):
            key = "digit_check"
        else:
            continue
        result, box = evidence
        cell[key] = dict(result, region=_rect(cell["region"], box))
        if cell["text"] is not None:
            cell.update(state="conflict", readings=[cell["text"], alternate["text"]], text=None)
        review = True
    return review


def compare(
    first,
    second,
    header_rows,
    *,
    pixels=None,
    region=None,
    image_lock=None,
    gpu_session=None,
    sheet_reader=None,
    comparison_pixels=None,
):
    """Only compare the same grid coordinates. Equal readings are still candidates, never ground truth."""
    primary = first["ocr"]
    alternate = second.get("ocr", {})
    if alternate.get("scripts"):
        primary["comparison_scripts"] = alternate["scripts"]
    if alternate.get("uncertain_units"):
        primary["comparison_uncertain_units"] = alternate["uncertain_units"]
    rows = primary["grid"]
    other = alternate.get("grid", [])
    primary["comparison_dpi"] = alternate.get("dpi")
    primary["seconds"] = round(primary["seconds"] + alternate.get("seconds", 0), 3)
    primary["header_rows"] = header_rows
    matched = len(rows) == len(other) and all(
        len(a) == len(b) and all(max(abs(v - w) for v, w in zip(c["region"], d["region"])) < 0.004 for c, d in zip(a, b))
        for a, b in zip(rows, other)
    )
    if not matched:
        first["status"] = "review_required"
        primary.pop("words", None)
        for row in rows:
            for cell in row:
                cell.update(state="unverified", readings=[cell["text"]], text=None)
        primary.update(
            comparison="grid_mismatch" if other else second["status"],
            note="No aligned second reading. Check the selected region on the original.",
        )
        return first
    from assistant_x.intake.tools import cell_gpu, unit_ocr

    started = time.monotonic()
    # Only the selective path needs CPU sheet observations before checking the crop.
    early_sheet = sheet_reader is not None and gpu_session is not None and gpu_session.selective
    sheet = sheet_reader(primary) if early_sheet else {}
    gpu = (
        cell_gpu.inspect(pixels, region, primary, gpu_session, alternate=alternate, sheet=sheet)
        if pixels is not None
        else {}
    )
    if sheet_reader is not None and not early_sheet:
        sheet = sheet_reader(primary)
    primary["comparison"] = "aligned"
    pending = []
    pairs = []
    review = any(result.get("scripts") or result.get("uncertain_units") for result in (primary, alternate))
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            c = other[i][j]
            if (
                comparison_pixels is not None
                and i >= header_rows
                and not cell.get("header_check")
                and "open_border" not in (cell["state"], c["state"])
            ):
                pairs.append((cell, c))
            retry = _cell_tile(pixels, region, cell, c) if pixels is not None and i >= header_rows else None
            conflict = cell["text"] != c["text"] or cell["state"] != c["state"]
            match = gpu.get((i, j)) if c["state"] != "open_border" else None
            full = sheet.get((i, j)) if c["state"] != "open_border" else None
            values = [box["text"] for box in full.values()] if full else []
            # Pressure headers often contain no digits. A prefix error changes the scale by a billion.
            texts = [cell["text"], c["text"], *values]
            if match:
                texts.append(match["text"])
            prefixes = {unit_ocr.pressure_prefixes(text) for text in texts}
            pressure = any(prefixes)
            if pressure and len(prefixes) > 1:
                cell["case_check"] = "required"
            if match and (pressure or any(ch.isdecimal() for ch in cell["text"] + c["text"] + match["text"])):
                cell["gpu"] = match
                conflict = conflict or cell["text"] != match["text"]
            if full and (pressure or any(ch.isdecimal() for text in [cell["text"], c["text"], *values] for ch in text)):
                cell["sheet"] = full
                conflict = conflict or any(cell["text"] != text for text in values)
            if conflict:
                cell.update(state="conflict", readings=[cell["text"], c["text"]], text=None)
            elif cell["state"] in ("uncertain", "open_border") and any(ch.isdecimal() for ch in cell["text"]):
                cell.update(readings=[cell["text"], c["text"]], text=None)
                review = True
            if retry:
                image, repaired = retry
                if cell["text"] is not None and repaired:
                    cell.update(state="unverified", readings=[cell["text"], c["text"]], text=None)
                priority = 0 if repaired else 1 if cell["text"] is None else 2
                pending.append((priority, cell, image))
            disputed = cell["state"] in ("conflict", "uncertain", "unverified") or UNCERTAIN_UNIT.search(cell["text"] or "")
            if disputed:
                review = True
            if i < header_rows and (disputed or cell["state"] in ("open_border", "unread")):
                for dependent in rows[header_rows:]:
                    dependent[j]["header_check"] = "required"
    if pending and _recheck(pending, image_lock):
        review = True
    if pixels is not None and pairs and _check_marks(pairs, pixels, comparison_pixels, region):
        review = True
    if (
        pixels is not None
        and len(rows) <= 6
        and all(len(row) == 1 for row in rows)
        and 0 < len(primary.get("words", ())) <= 12
        and (checks := _tags(pixels, primary["dpi"], region, primary["words"], image_lock))
    ):
        primary["instrument_checks"] = checks
        review = review or any(not item.get("agrees") for item in checks)
    if "gpu_check" in primary:
        primary["gpu_check"]["matched_cells"] = sum("gpu" in cell for row in rows for cell in row)
    primary["seconds"] = round(primary["seconds"] + time.monotonic() - started, 3)
    if review:
        first["status"] = "review_required"
        primary.pop("words", None)
        primary["note"] = (
            "Disputed or uncertain readings. A retry is only a candidate. Do not choose by confidence or vote. "
            "Inspect row, header, units and cell with page_image before calculating."
        )
    return first
