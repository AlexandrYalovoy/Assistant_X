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
