# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Audit paired search logs offline without printing questions or answers."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def _selective_backend(enabled, call, search):
    """Selective reranking can skip only a balanced context for a recorded reason."""
    skip = search.get("skip")
    if search["dense"] is not True or search.get("err"):
        raise ValueError("Missing dense search or failed reranker")
    if skip is not None:
        if (
            not enabled
            or skip not in ("linked_pages", "page_agreement")
            or call["action"] != "answer_context"
            or call["mode"] != "balanced"
        ):
            raise ValueError("Unexpected selective skip")
    if search["rerank"] is not (enabled and skip is None):
        raise ValueError("Unexplained reranking setting")


def _check_guide(arm, calls):
    """Use the recorded guide delivery, never the model's answer, to assign exposure."""
    guides = [c for c in calls if c["action"] == "library_guide"]
    if len(guides) != 1 or calls[0] is not guides[0]:
        raise ValueError("Expected a single guide before other library calls")
    guide = guides[0]
    if guide.get("detail") != "evidence" or guide.get("covered") is not True or guide.get("guided") is not (arm == "B"):
        raise ValueError("Missing or incorrectly assigned evidence guide")


def _check_calls(run, calls, plan):
    compare_rerank = plan.get("comparison") == "rerank"
    guide_trial = plan.get("comparison") == "guide"
    selective = guide_trial or plan.get("comparison") == "selective"
    hybrid = selective or compare_rerank or run["arm"] == "B"
    review = plan["ocr"] if hybrid else None
    events = [e for e in run["events"] if e.get("server")]
    if any(e["server"] != "assistant-x" or not e["ok"] for e in events):
        raise ValueError("Unexpected server or failed client operation")
    if any(e.get("op") in ("webSearch", "read_thread") for e in run["events"]):
        raise ValueError("Outside evidence in an isolated trial")
    if len(calls) != run["actions"] or Counter(e["op"] for e in events) != Counter(c["action"] for c in calls):
        raise ValueError("Client and server operations differ")
    if guide_trial:
        _check_guide(run["arm"], calls)
    contexts = [c for c in calls if c["action"] == "answer_context"]
    if len(contexts) != 1 or not contexts[0]["searches"]:
        raise ValueError("Expected one answer context with a recorded search")
    context_search = contexts[0]["searches"][0]
    backend = (context_search["dense"], context_search["rerank"])
    for call in calls:
        if not call["ok"] or call["arm"] != run["arm"] or call["db"] != plan["sha"] or call["review"] != review:
            raise ValueError("Failed operation or inconsistent snapshot or arm")
        for search in call["searches"]:
            if compare_rerank and (search["dense"] is not True or search["rerank"] is not (run["arm"] == "B")):
                raise ValueError("Expected dense search and the planned reranking setting")
            if selective:
                _selective_backend(guide_trial or run["arm"] == "B", call, search)
            elif (search["dense"], search["rerank"]) != backend:
                raise ValueError("Search backend changed within a session")
            count = search["ocr"]
            if hybrid:
                if type(count) is not int or count < 0:
                    raise ValueError("Missing hybrid search trace")
            elif count is not None or search["reserved"] or any(page[2] for page in search["ranked"]):
                raise ValueError("OCR evidence in ordinary search")
        if not hybrid and any(page[2] for page in call["pages"]):
            raise ValueError("OCR evidence in ordinary context")
    return contexts[0]["mode"], backend[0] if compare_rerank or selective else backend


def verify(plan, runs, calls):
    """Validate one fresh session per arm and question against a preselected plan."""
    if plan.get("comparison", "ocr") not in ("ocr", "rerank", "selective", "guide"):
        raise ValueError("Unknown comparison")
    items = plan["items"]
    slots = {item["slot"]: item for item in items}
    if not slots or len(slots) != len(items) or not plan["sha"] or not plan["ocr"]:
        raise ValueError("Invalid plan or duplicate slot")
    pairs = Counter((item["id"], item["query"], item["arm"]) for item in items)
    ids = {item["id"]: item["query"] for item in items}
    if pairs != Counter((key, query, arm) for key, query in ids.items() for arm in ("A", "B")):
        raise ValueError("Expected identical questions in both arms")
    grouped = defaultdict(list)
    for call in calls:
        grouped[call["slot"]].append(call)
    if set(grouped) != slots.keys() or Counter(run["slot"] for run in runs) != Counter(slots.keys()):
        raise ValueError("Session logs do not match the plan")
    threads = set()
    settings = set()
    for run in runs:
        item = slots[run["slot"]]
        digest = hashlib.sha256(item["query"].encode()).hexdigest()
        if run["query_sha"] != digest or run["arm"] != item["arm"] or run["id"] != item["id"]:
            raise ValueError("Question or arm mismatch")
        if not run["ok"] or not run["answer"].strip() or not run["ephemeral"]:
            raise ValueError("Incomplete or persistent session")
        if not run["thread_sha"] or run["thread_sha"] in threads:
            raise ValueError("Missing or reused session ID")
        threads.add(run["thread_sha"])
        mode = _check_calls(run, grouped[run["slot"]], plan)
        settings.add((run["model"], run["effort"], mode, run.get("build"), run.get("tool_sha"), run.get("host")))
    if len(settings) != 1:
        raise ValueError("Model, reasoning effort or context mode changed")
    return len(ids)


def audit(root):
    plan = json.loads((root / "plan.json").read_bytes())
    after = json.loads((root / "after.json").read_bytes())
    if any(not plan[key] or plan[key] != after[key] for key in ("sha", "ocr", "snapshot", "questions")):
        raise ValueError("Input fingerprints changed during the trial")
    runs = [json.loads(path.read_bytes()) for path in (root / "runs").glob("*.json")]
    with (root / "calls.jsonl").open(encoding="utf-8-sig") as stream:
        calls = [c for c in map(json.loads, stream) if c["slot"] not in ("testA", "testB")]
    return verify(plan, runs, calls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    try:
        print(f"Verified {audit(parser.parse_args().directory)} pairs")
    except (KeyError, OSError, TypeError, ValueError, IndexError) as error:
        parser.error(str(error))
