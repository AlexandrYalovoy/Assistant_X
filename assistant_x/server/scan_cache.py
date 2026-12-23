# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""One short-lived OCR result per live session. Validate the original before every lookup."""

from copy import deepcopy
import time

from assistant_x.core import env, lang

TTL = 60


def _checked(value, field=None):
    if isinstance(value, dict):
        # A fixed per-grid retry cap is deterministic. Keep its warning on the same unresolved cells.
        if field == "retry" and value.get("status") in ("candidate", "limit", "unread"):
            return True
        return value.get("status") in (None, "checked", "no_aligned_grid", "skipped_by_scope") and all(
            _checked(v, k) for k, v in value.items()
        )
    return not isinstance(value, list) or all(_checked(v) for v in value)


def _reset_times(value):
    if isinstance(value, dict):
        for k in ("seconds", "cached", "reused"):
            if k in value:
                value[k] = 0.0 if k == "seconds" else True
        for v in value.values():
            _reset_times(v)
    elif isinstance(value, list):
        for v in value:
            _reset_times(v)


class Repeat:
    def __init__(self, ctx):
        try:
            request = ctx.request_context
            session = request.session
            # New MCP versions create a ServerSession proxy per request. Only its client connection persists.
            self.session = getattr(request, "connection", None) or getattr(session, "_connection", session)
        except (AttributeError, LookupError, RuntimeError, ValueError):
            self.session = None
        self.key = self.sheet = None

    def lookup(self, digest, source, code, page, region, headers, check_sheet):
        if self.session is None or not digest:
            return None
        from assistant_x.intake import config

        try:
            cfg = config.load()
        except (OSError, ValueError, RuntimeError):
            return None
        options = tuple(env.get(k) for k in ("OCR_ENGINE", "OCR_MODELS", "OCR_COMPARE_SCOPE"))
        identity = (digest, source, code, page, options, cfg.get("tesseract"), cfg.get("tessdata"), lang.tesseract())
        self.key = (identity, tuple(region), headers, check_sheet)
        self.sheet = identity if check_sheet else None
        entry = getattr(self.session, "_ax_scan", None)
        if isinstance(entry, tuple) and entry[0] == self.key and time.monotonic() < entry[1]:
            result = deepcopy(entry[2])
            _reset_times(result["ocr"])
            return dict(result, ocr_reused=True)
        return None

    def boxes(self, key):
        entry = getattr(self.session, "_ax_sheet_boxes", None)
        if self.sheet and isinstance(entry, tuple) and entry[0] == (self.sheet, key) and time.monotonic() < entry[1]:
            return deepcopy(entry[2])
        return None

    def save_boxes(self, key, info, cpu, gpu):
        """Keep one bounded set of sheet words, never a raster, grid or cell decision."""
        if not self.sheet or not _checked(info):
            return
        try:
            self.session._ax_sheet_boxes = ((self.sheet, key), time.monotonic() + TTL, deepcopy((info, cpu, gpu)))
        except (AttributeError, TypeError, ValueError):
            pass

    def remember(self, result):
        if not self.key or result.get("ocr_reused") or result.get("status") not in ("review_required", "ocr_candidates"):
            return
        ocr = result.get("ocr")
        if not ocr or not _checked(ocr):
            return
        try:
            self.session._ax_scan = (self.key, time.monotonic() + TTL, deepcopy(result))
        except (AttributeError, TypeError, ValueError):
            pass
