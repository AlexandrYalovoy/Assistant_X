# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Read a drawing or table at two scales in a locked, local review job."""

from dataclasses import replace
import hashlib
import math
import re

from assistant_x.intake.tools import (
    cell_gpu,
    region_ocr,
    sheet_grid,
    sheet_links,
    sheet_numbers,
    sheet_ocr,
    sheet_spans,
    sheet_scripts,
    sheet_stamp,
    sheet_witness,
)


def title_block(rect):
    """Suggest the lower right of a displayed sheet. This is a search area, not a detected frame."""
    width = min(0.68, max(0.18, 210 * 72 / 25.4 / rect.width))
    height = min(0.30, max(0.14, 90 * 72 / 25.4 / rect.height))
    return [round(1 - width, 6), round(1 - height, 6), 1, 1]


def _focus(page, scan):
    import numpy as np
    import pymupdf as fitz

    w, h = page.rect.width, page.rect.height
    rect = fitz.Rect([x * n for x, n in zip(scan.region, (w, h, w, h))])
    dpi = min(450, math.floor(72 * 2300 / max(rect.width, rect.height)))
    scale = dpi / 72
    if dpi < 12 or min(rect.width, rect.height) * scale < 16:
        return None
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=rect, colorspace=fitz.csGRAY, alpha=False)
    # The raster origin is rounded out to a pixel. Keep that offset even on a rotated page.
    bounds = [pix.x, pix.y, pix.x + pix.width, pix.y + pix.height]
    area = tuple(x / (n * scale) for x, n in zip(bounds, (w, h, w, h)))
    pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    return replace(scan, pixels=pixels, dpi=dpi, region=area)


def _read(scan, session, *, detail, turn=0):
    import numpy as np
    from assistant_x.intake.tools.cuda_ocr import rotate_box

    if turn:
        scan = replace(scan, pixels=np.rot90(scan.pixels, turn // 90).copy())
    area = scan.region if detail else (0, 0, 1, 1)
    pixels = scan.pixels
    meta = dict(dpi=scan.dpi, size=list(reversed(pixels.shape)), image_sha256=hashlib.sha256(pixels).hexdigest())
    if session is None:
        words = sheet_ocr._cpu(scan, None, meta, psm=11 if detail else 3)
    else:
        words = session.boxes(pixels, [0, 0, 1, 1], meta, sheet=True)
        if meta.get("gpu_check", {}).get("status") == "inference_failed" and min(pixels.shape) >= 32:
            # Keep the original for geometry. Sample at pixel centers and retain the hash of each attempt.
            h, w = pixels.shape
            reduced = pixels[np.ix_(*[np.arange(1, n, 2) for n in (h, w)])]
            meta["first_attempt"] = meta.pop("gpu_check")
            meta["retry_size"] = list(reversed(reduced.shape))
            words = session.boxes(reduced, [0, 0, 1, 1], meta, sheet=True)

    def displayed(box):
        # Undo the operator's counterclockwise turn in normalized coordinates.
        return [min(1, max(0, x)) for x in region_ocr._rect(area, rotate_box(box, 1, 1, turn))]

    boxes = [(displayed(box), text) for box, text in words]
    meta.update(boxes=boxes, turn=turn)
    if detail:
        mask, cols, lines = region_ocr._geometry(pixels)
        grid = []
        signs = [
            dict(region=displayed(b), text=t, suggestion="\u00b1" + t[1:])
            for b, t in words
            if re.fullmatch(r"\+[0-9]{1,8}(?:[,.][0-9]{1,6})?", t) and sheet_numbers.lower_bar(mask, b)
        ]
        if 2 <= len(cols) <= 25 and 3 <= len(lines) <= 40 and (len(cols) - 1) * (len(lines) - 1) <= 256:
            grid = region_ocr._grid(mask, cols, lines, [], [0, 0, 1, 1])
            matches = cell_gpu.enclosed(words, grid)
            for i, row in enumerate(grid):
                for j, cell in enumerate(row):
                    if value := matches.get((i, j)):
                        box = displayed(value["region"])
                        state = "uncertain" if any(s["region"] == box for s in signs) else "candidate"
                        cell.update(text=value["text"], state=state, box=box)
                    elif parts := sheet_numbers.grouped(cell, words, mask):
                        parts["parts"] = [(displayed(b), t) for b, t in parts["parts"]]
                        cell.update(parts)
                    cell["region"] = displayed(cell["region"])
        meta.update(grid=grid, sign_review=signs)
    return meta


def _designations(result):
    """Keep scale and printed location separate, even for an apparent filename repeat."""
    from assistant_x.core.common import skeleton

    x, y, u, v = result["region"]
    evidence = []
    for view in ("sheet", "detail"):
        for box, text in result[view].get("boxes", ()):
            a, b, c, d = box
            if not (x <= (a + c) / 2 <= u and y <= (b + d) / 2 <= v):
                continue
            for token in text.split():
                if not 6 <= len(token) <= 96:
                    continue
                raw = token.partition("_")[0]
                key = skeleton(raw)
                if not (any(t.isalpha() for t in raw) and any(t.isdigit() for t in raw)):
                    continue
                if not re.fullmatch(r"[^\W_]+(?:[-./][^\W_]+){2,}", key):
                    continue
                evidence.append(dict(view=view, region=box, printed=token, key=key, suffix=raw != token))
                if len(evidence) == 64:
                    return evidence
    return evidence


def review(page, digest, *, region=None, session=None, turn=0, inspect=None):
    """Call inside heavy_task with a bound PDF. Supply a full comparison session for a separate GPU run."""
    if type(turn) is not int or turn not in (0, 90, 180, 270):
        raise ValueError("Expected a quarter turn in degrees")
    if inspect not in (None, "table", "formula") or (inspect and turn) or (inspect == "formula" and region is None):
        raise ValueError("Invalid raster inspection")
    if inspect == "table" and region is None:
        region = [0, 0, 1, 1]
    automatic = region is None and not turn
    if region is None:
        region = title_block(page.rect)
    x, y, u, v = region
    if not (0 <= x < u <= 1 and 0 <= y < v <= 1):
        raise ValueError("Expected a displayed sheet region")
    if session is not None and (not session.enabled or session.selective):
        raise ValueError("A full GPU comparison session is required")
    scan = sheet_ocr.capture(page, region, (), digest)
    if scan.status != "ready":
        return dict(status=scan.status)
    method = "selected"
    frame = None
    if automatic:
        frame = sheet_stamp.find(scan.pixels)
        method = "estimated_corner"
        if frame:
            left, top, right, bottom = frame["frame"]
            # Preserve the full standard block when only its revision panel was detected.
            if (left + right) / 2 >= x and (top + bottom) / 2 >= y:
                method = "corner_with_rules"
            else:
                region = frame["region"]
                turn = frame["turn"]
                scan = replace(scan, region=tuple(region))
                method = "located_frame"
    result = dict(
        selection=dict(method=method, frame=frame),
        status="review_required",
        pdf_sha256=digest,
        page=scan.page,
        rotation=page.rotation,
        region=list(region),
        sheet=_read(scan, session, detail=False),
    )
    try:
        focus = _focus(page, scan)
        result["detail"] = _read(focus, session, detail=True, turn=turn) if focus else dict(status="limit")
    except (OSError, RuntimeError, ValueError, MemoryError):
        result["detail"] = dict(status="unavailable")
    if inspect and "boxes" in result["detail"]:
        from assistant_x.intake.tools import formula_marks, sheet_table

        result["inspection"] = dict(kind=inspect, status="review_required")
        if inspect == "formula":
            result["inspection"]["formula"] = formula_marks.inspect(focus.pixels)
    if not turn and "boxes" in result["detail"]:
        try:
            expanded = _focus(page, replace(scan, region=sheet_grid.context(region)))
            result["cell_map"] = sheet_grid.locate(expanded, result) if expanded else dict(status="limit")
            if expanded and inspect != "table":
                result["spans"] = sheet_spans.locate(expanded, result)
        except (OSError, RuntimeError, ValueError, MemoryError):
            result["cell_map"] = dict(status="unavailable")
        try:
            result["detail"]["script_review"] = sheet_scripts.read(focus, result["detail"]["boxes"])
        except (OSError, RuntimeError, ValueError, MemoryError):
            result["detail"]["script_check"] = "unavailable"
        if inspect == "table":
            result["spans"] = sheet_table.locate(focus, result)
            result["inspection"]["checks"] = sheet_table.checks(focus, result, session)
        result["links"] = {view: sheet_links.links(result, view) for view in ("detail", "sheet")}
        if inspect == "table":
            for view in result["links"]:
                sheet_table.bind(result, view)
        try:
            sheet_witness.attach(page, focus, result)
        except (OSError, RuntimeError, ValueError, MemoryError):
            result["detail"]["witness_check"] = "unavailable"
        try:
            sheet_links.corroborate(page, result)
        except (OSError, RuntimeError, ValueError, MemoryError):
            result["detail"]["pdf_sign_check"] = "unavailable"
    result["designation_candidates"] = _designations(result)
    return result


def main(argv=None):
    """Inspect one frozen PDF page locally. A missing engine must be visible to the caller."""
    import argparse
    from contextlib import closing, nullcontext
    import json
    from pathlib import Path

    from assistant_x.core import lock
    from assistant_x.server.page_layout import snapshot

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--region", nargs=4, type=float)
    parser.add_argument("--turn", choices=[0, 90, 180, 270], type=int, default=0)
    parser.add_argument("--gpu", action="store_true")
    args = parser.parse_args(argv)
    try:
        if not args.pdf.is_file():
            raise ValueError("Expected a local PDF file")
        with lock.heavy_task("Sheet review"), snapshot(args.pdf, lambda: None, bind=True) as (doc, digest):
            if not digest or not doc.is_pdf or doc.needs_pass or not 1 <= args.page <= doc.page_count:
                raise ValueError("Expected an accessible PDF up to 64 MiB and a valid page")
            with closing(cell_gpu.Session()) if args.gpu else nullcontext() as session:
                result = review(doc[args.page - 1], digest, region=args.region, turn=args.turn, session=session)
    except lock.Busy:
        return 3
    except (OSError, RuntimeError, ValueError, MemoryError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, allow_nan=False))
    key = "gpu_check" if args.gpu else "cpu"
    return 0 if all(result.get(k, {}).get(key, {}).get("status") == "checked" for k in ("sheet", "detail")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
