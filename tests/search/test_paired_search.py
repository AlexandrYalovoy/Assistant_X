# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import json

import pytest

from tests.golden import paired_search


@pytest.fixture
def trial():
    query = "Which dimension appears in the drawing?"
    plan = dict(sha="db", ocr="index", snapshot="pages", questions="bank", items=[])
    runs, calls = [], []
    for slot, arm in enumerate(("A", "B")):
        item = dict(slot=str(slot), arm=arm, id="question")
        plan["items"].append(dict(**item, query=query))
        event = dict(server="assistant-x", op="answer_context", ok=True)
        runs.append(
            dict(
                **item,
                query_sha=hashlib.sha256(query.encode()).hexdigest(),
                thread_sha=str(slot),
                ok=True,
                answer="Length",
                ephemeral=True,
                model="sample",
                effort="high",
                events=[event],
                actions=1,
            )
        )
        search = dict(ocr=None if arm == "A" else 0, dense=True, rerank=False, reserved=0, ranked=[])
        calls.append(
            dict(
                slot=str(slot),
                arm=arm,
                action="answer_context",
                ok=True,
                mode="balanced",
                db="db",
                review=None if arm == "A" else "index",
                searches=[search],
                pages=[],
            )
        )
    return plan, runs, calls


def test_offline_logs_ignore_only_named_probes(tmp_path, trial):
    plan, runs, calls = trial
    (tmp_path / "runs").mkdir()
    for run in runs:
        (tmp_path / "runs" / (run["slot"] + ".json")).write_text(json.dumps(run))
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    (tmp_path / "after.json").write_text(json.dumps(plan))
    calls.append({"slot": "testA"})
    (tmp_path / "calls.jsonl").write_text("\n".join(map(json.dumps, calls)))
    assert paired_search.audit(tmp_path) == 1
    (tmp_path / "after.json").write_text(json.dumps(dict(plan, sha="other")))
    with pytest.raises(ValueError, match="fingerprints"):
        paired_search.audit(tmp_path)


@pytest.mark.parametrize(
    "section,index,change",
    [
        ("items", 1, dict(query="Different question")),
        ("items", 1, dict(arm="A")),
        ("items", 1, dict(slot="0")),
        ("runs", 1, dict(query_sha="wrong")),
        ("runs", 1, dict(thread_sha="0")),
        ("runs", 1, dict(ephemeral=False)),
        ("runs", 1, dict(model="other")),
        ("runs", 0, dict(actions=2)),
        ("calls", 0, dict(slot="extra")),
        ("calls", 0, dict(db="other")),
        ("calls", 0, dict(review="index")),
        ("calls", 1, dict(review=None)),
        ("calls", 0, dict(pages=[["doc", 1, True]])),
        ("calls", 1, dict(searches=[])),
        ("calls", 0, dict(mode="deep")),
        ("searches", 0, dict(ocr=0)),
        ("searches", 1, dict(ocr=None)),
        ("searches", 1, dict(rerank=True)),
    ],
)
def test_reject_inconsistent_trials(trial, section, index, change):
    plan, runs, calls = trial
    rows = dict(items=plan["items"], runs=runs, calls=calls, searches=[c["searches"][0] for c in calls])
    rows[section][index].update(change)
    with pytest.raises(ValueError):
        paired_search.verify(plan, runs, calls)


def test_incomplete_pair(trial):
    plan, runs, calls = trial
    with pytest.raises(ValueError):
        paired_search.verify(plan, runs[:1], calls[:1])


def test_rerank_pair_requires_review_and_dense_search_on_both_sides(trial):
    plan, runs, calls = trial
    plan["comparison"] = "rerank"
    calls[0]["review"] = plan["ocr"]
    calls[0]["searches"][0]["ocr"] = 2
    calls[1]["searches"][0]["rerank"] = True
    assert paired_search.verify(plan, runs, calls) == 1
    for field, value in (("dense", False), ("rerank", False), ("rerank", 1), ("ocr", None)):
        invalid = dict(calls[1]["searches"][0], **{field: value})
        calls[1]["searches"].append(invalid)
        with pytest.raises(ValueError):
            paired_search.verify(plan, runs, calls)
        calls[1]["searches"].pop()
    calls[0]["review"] = None
    with pytest.raises(ValueError):
        paired_search.verify(plan, runs, calls)


@pytest.mark.parametrize("op", ["webSearch", "read_thread"])
def test_paired_sessions_reject_external_evidence(trial, op):
    plan, runs, calls = trial
    runs[0]["events"].append({"op": op})
    with pytest.raises(ValueError, match="Outside evidence"):
        paired_search.verify(plan, runs, calls)


def test_selective_trial_requires_explained_skips_and_matching_clients(trial):
    plan, runs, calls = trial
    plan["comparison"] = "selective"
    calls[0]["review"] = plan["ocr"]
    calls[0]["searches"][0]["ocr"] = 0
    selected = calls[1]["searches"][0]
    selected["skip"] = "page_agreement"
    extra = dict(selected, skip=None, rerank=True)
    calls.append(dict(calls[1], action="search_library", searches=[extra]))
    runs[1]["actions"] = 2
    runs[1]["events"].append(dict(server="assistant-x", op="search_library", ok=True))
    assert paired_search.verify(plan, runs, calls) == 1
    for reason in (None, "linked_pages"):
        selected.update(skip=reason, rerank=reason is None)
        assert paired_search.verify(plan, runs, calls) == 1
    for item, changes in (
        (selected, dict(skip=None)),
        (selected, dict(skip="timeout")),
        (selected, dict(err="RuntimeError")),
        (selected, dict(rerank=True)),
        (selected, dict(dense=False)),
        (extra, dict(skip="page_agreement", rerank=False)),
        (calls[0]["searches"][0], dict(skip="linked_pages")),
        (runs[0], dict(tool_sha="different")),
        (runs[0], dict(build="other")),
        (runs[0], dict(host=True)),
    ):
        previous = item.copy()
        item.update(changes)
        with pytest.raises(ValueError):
            paired_search.verify(plan, runs, calls)
        item.clear()
        item.update(previous)


def test_guide_trial_holds_search_fixed_and_requires_delivery_before_search(trial):
    plan, runs, contexts = trial
    plan["comparison"] = "guide"
    guides = []
    for run, ctx in zip(runs, contexts):
        run["events"].insert(0, dict(server="assistant-x", op="library_guide", ok=True))
        run["actions"] = 2
        ctx["review"] = plan["ocr"]
        ctx["searches"][0].update(ocr=0, rerank=True)
        guides.append(
            dict(ctx, action="library_guide", searches=[], detail="evidence", covered=True, guided=run["arm"] == "B")
        )
    calls = guides + contexts
    assert paired_search.verify(plan, runs, calls) == 1
    with pytest.raises(ValueError, match="before"):
        paired_search.verify(plan, runs, contexts + guides)
    for idx in (0, 1):
        for change in (dict(covered=False), dict(detail="reader"), dict(guided=None), dict(guided=idx == 0)):
            invalid = calls.copy()
            invalid[idx] = dict(guides[idx], **change)
            with pytest.raises(ValueError, match="guide"):
                paired_search.verify(plan, runs, invalid)
        search = contexts[idx]["searches"][0]
        search["rerank"] = False
        with pytest.raises(ValueError, match="reranking"):
            paired_search.verify(plan, runs, calls)
        search["skip"] = "linked_pages"
        assert paired_search.verify(plan, runs, calls) == 1


def test_unknown_experiment_is_not_silently_an_ocr_trial(trial):
    plan, runs, calls = trial
    with pytest.raises(ValueError, match="Unknown comparison"):
        paired_search.verify(dict(plan, comparison="other"), runs, calls)
