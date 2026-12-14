# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Failure and call journal in the debug folder of the workspace (.assistant_x/debug): failures.log (tracebacks), calls.log
(one line per MCP call) and changes.log (every call of a command that changes the library: planned, refused, started).
Standard library only, so it works even when the other packages are missing or broken."""

import datetime, functools, hashlib, json, os, platform, re, sys, threading, time, traceback

from assistant_x.core import env, workspace

# the debug folder of the workspace (.assistant_x/debug); made at the first line written
# the journals of the workspace in use, found when written (not at import); a test or a tool may set them itself
LOG_DIR = ERRORS = CALLS = None


def pc_id():
    """A short id of this PC for the names and headers of the reports meant to be passed on: a hash of its name, so
    the reports of one PC go together without telling the name of the PC."""
    return hashlib.sha256(platform.node().encode("utf-8")).hexdigest()[:8]


def log_dir():
    return LOG_DIR or str(workspace.current().debug)


def errors_path():
    return ERRORS or os.path.join(log_dir(), "failures.log")


def calls_path():
    return CALLS or os.path.join(log_dir(), "calls.log")


def changes_path():
    return os.path.join(log_dir(), "changes.log")


# AX_NO_OPEN=1: no window opens by itself (tests, trial runs, background runs): no Notepad, no Explorer
def may_open():
    return os.name == "nt" and not env.flag("NO_OPEN")


REPORT_HINT = 'run "assistant-x debug-report" and review the file it creates, "debug_report_….md"'


def _append(path, text, limit):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path) and os.path.getsize(path) > limit:  # keep one previous file, drop older
            os.replace(path, path + ".1")
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass  # logging must never break the search itself


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _short(args, allow_query=False):
    """Select safe scalar fields before serialization. Never stringify an arbitrary nested value."""
    args = args if isinstance(args, dict) else {}
    result = {}
    for key in ("auto", "compact", "k", "norms", "pages", "chars", "truncated", "hits"):
        value = args.get(key)
        if type(value) in (int, bool) and 0 <= value <= 10**9:
            result[key] = value
    if args.get("mode") in ("fast", "balanced", "deep"):
        result["mode"] = args["mode"]
    if args.get("outcome") in ("empty", "not_found", "ok", "failed", "no_pages", "pages_available"):
        result["outcome"] = args["outcome"]
    if allow_query and env.get("LOG_QUERIES") == "1" and isinstance(args.get("query"), str):
        result["query"] = args["query"][:300]
    return json.dumps(result, ensure_ascii=False)


def _metrics(note):
    return ", ".join(re.findall(r"\b(?:by words \d+|closeness -?\d+\.\d+|found \d+|\d+ chars)\b", note))


def log_error(where, exc=None, args=None):
    exc = exc or sys.exc_info()[1]
    frames = traceback.extract_tb(exc.__traceback__) if exc else []
    tb = "Traceback (locations only)\n" + "\n".join(f"{os.path.basename(f.filename)}:{f.lineno} {f.name}" for f in frames)
    tb += "\n" + type(exc).__name__
    _append(errors_path(), f"=== {_now()} | {where} | pid {os.getpid()}\narguments: {_short(args or {})}\n{tb}\n", 2_000_000)


def log_text(where, trace, args=None):
    """A failure whose traceback is text already (it came from a worker process)."""
    _append(
        errors_path(),
        f"=== {_now()} | {where} | pid {os.getpid()}\narguments: {_short(args or {})}\nTraceback withheld ({len(trace)} chars)\n",
        2_000_000,
    )


_local = threading.local()


def note(text):
    """Add a remark to the journal line of the MCP call running in this thread (e.g. how strong the match was)."""
    _local.note = text


def log_call(tool, seconds, ok, args=None, note=""):
    _append(
        calls_path(),
        f"{_now()}\t{tool}\t{seconds * 1000:.0f} ms\t{'ok' if ok else 'FAILED'}\t{_short(args, tool in ('answer_context', 'search_library', 'search_library_data'))}\t{_metrics(note)}\n",
        1_000_000,
    )


def log_change(tool, args, outcome):
    """A line of changes.log for every call of a command that changes the library (planned, refused, started)."""
    _append(changes_path(), f"{_now()}\t{tool}\t{outcome}\t{_short(args or {})}\n", 1_000_000)


def logged(fn):
    """Wrap an MCP tool: time every call, write failures to the journal and answer Claude with a readable message
    instead of a bare 'Error executing tool'."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        t = time.time()
        _local.note = ""
        _local.action_logged = False
        shown = {k: v for k, v in kwargs.items() if k != "ctx"}  # the request context of the MCP SDK is no argument
        try:
            res = fn(*args, **kwargs)
        except Exception as e:
            _local.action_logged = True
            log_error(fn.__name__, e, shown)
            log_call(fn.__name__, time.time() - t, False, shown, f"{type(e).__name__}: {e}")
            return (
                f"Library command failed {fn.__name__}: {type(e).__name__}: {e}\n"
                f"The failure was logged. To pass it on for a look, {REPORT_HINT}. An assistant that can run commands: "
                "assistant-x doctor --json names the known causes, each with the command that fixes it."
            )
        size = f"{len(res)} chars" if isinstance(res, str) else ""
        if isinstance(res, dict):
            shown["outcome"] = res.get("evidence_status") or res.get("status")
            if fn.__name__ == "answer_context":
                pages = res.get("pages") or []
                shown.update(
                    pages=len(pages),
                    chars=sum(len(p.get("text", "")) for p in pages),
                    truncated=any(p.get("truncated") for p in pages),
                )
            if fn.__name__ == "search_library_data":
                shown["hits"] = len(res.get("hits") or [])
        if fn.__name__ != "library" or not getattr(_local, "action_logged", False):
            log_call(fn.__name__, time.time() - t, True, shown, "; ".join(x for x in (_local.note, size) if x))
        _local.action_logged = True
        return res

    return wrapper


def run(main, name):
    """Run a script's main(): a crash goes to the journal and is still shown in the console."""
    try:
        return main()
    except SystemExit:
        raise
    except BaseException as e:
        log_error(name, e)
        print(f"\nThe failure was logged in {errors_path()}. To pass it on for a look, {REPORT_HINT}.", file=sys.stderr)
        raise
