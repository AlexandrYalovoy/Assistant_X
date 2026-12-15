# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Check sanitized host skill call pairs offline. Never store raw calls or document content here."""

CLIENT = ("build", "model", "effort")
EVENT = "rawResponseItem/completed"


def _reads(run):
    """Return None for missing or incomplete instrumentation, even if the answer claims a read."""
    if (
        run.get("status") != "completed"
        or run.get("host") is not True
        or run.get("ephemeral") is not True
        or not run.get("thread_sha")
        or not run.get("observed")
    ):
        return None
    pending, waiting, seen, confirmed = {}, set(), set(), set()
    has_exec = False
    for event in run["observed"]:
        key = event.get("id")
        if event.get("method") != EVENT or not key:
            return None
        if event.get("kind") == "function_call" and event.get("name") == "wait":
            if key in seen:
                return None
            waiting.add(key)
            seen.add(key)
        elif event.get("kind") == "function_call_output" and key in waiting:
            # A wait can accompany a long search. Never treat its output as a file read.
            waiting.remove(key)
        elif event.get("kind") == "custom_tool_call":
            if key in seen or event.get("name") != "exec":
                return None
            seen.add(key)
            pending[key] = event
        elif event.get("kind") == "custom_tool_call_output" and key in pending:
            has_exec = True
            request = pending.pop(key)
            for target in ("skill", "reference"):
                path, content = request.get(target + "Path"), event.get(target + "Content")
                if type(path) is not bool or type(content) is not bool:
                    return None
                if path and content:
                    confirmed.add(target)
        else:
            return None
    return None if pending or waiting or not has_exec else confirmed


def classify(control, run):
    """Require a separate prompted positive control for the skill and its reference on the same client."""
    if (
        control.get("thread_sha") == run.get("thread_sha")
        or any(not control.get(k) or control[k] != run.get(k) for k in CLIENT)
        or _reads(control) != {"skill", "reference"}
    ):
        return "unmeasured"
    seen = _reads(run)
    if seen is None:
        return "unmeasured"
    return "confirmed" if "skill" in seen else "unobserved"
