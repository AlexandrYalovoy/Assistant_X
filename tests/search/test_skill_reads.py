# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from tests.golden.skill_reads import EVENT, classify


def session(thread, skill=True, ref=False):
    request = dict(method=EVENT, id="a", kind="custom_tool_call", name="exec", skillPath=skill, referencePath=ref)
    result = dict(method=EVENT, id="a", kind="custom_tool_call_output", skillContent=skill, referenceContent=ref)
    return dict(
        thread_sha=thread,
        host=True,
        ephemeral=True,
        model="model",
        build="client",
        effort="effort",
        status="completed",
        observed=[request, result],
    )


def test_only_a_matching_response_confirms_a_read():
    control = session("control", ref=True)
    run = session("test")
    assert classify(control, run) == "confirmed"
    run["observed"][0]["skillPath"] = False
    run["answer"] = "I opened the skill"
    assert classify(control, run) == "unobserved"
    run["observed"][0]["skillPath"] = True
    run["observed"][1]["skillContent"] = False
    assert classify(control, run) == "unobserved"
    run["observed"][1]["skillContent"] = "true"
    assert classify(control, run) == "unmeasured"


@pytest.mark.parametrize("field", ["build", "model", "effort", "ephemeral", "host", "status", "thread_sha"])
def test_requires_distinct_complete_runs_and_a_valid_control(field):
    run = session("test")
    control = session("control", ref=True)
    assert classify(control, control) == "unmeasured"
    assert classify(session("control"), run) == "unmeasured"
    run[field] = None
    assert classify(control, run) == "unmeasured"


def test_do_not_join_outputs_across_calls_or_count_broken_traces():
    control = session("control", ref=True)
    run = session("test")
    a, b = run["observed"]
    request = dict(a, id="b", skillPath=False)
    output = dict(b, id="b")
    run["observed"] = [a, request, output, dict(b, skillContent=False)]
    assert classify(control, run) == "unobserved"
    for events in ([], [a], [b, a], [a, output], [a, b, a, b], [dict(a, method="item/completed"), b]):
        assert classify(control, dict(run, observed=events)) == "unmeasured"


def test_complete_wait_does_not_hide_or_create_a_skill_read():
    control = session("control", ref=True)
    run = session("test")
    a, b = run["observed"]
    wait = dict(a, id="w", kind="function_call", name="wait")
    done = dict(b, id="w", kind="function_call_output")
    assert classify(control, dict(run, observed=[wait, done])) == "unmeasured"
    assert classify(control, dict(run, observed=[a, wait, done, b])) == "confirmed"
    assert classify(control, dict(run, observed=[wait, done, a, dict(b, skillContent=False)])) == "unobserved"
    for extra in (
        [wait],
        [done],
        [wait, wait, done],
        [wait, done, done],
        [wait, dict(done, id="other")],
        [dict(wait, name="other"), done],
        [dict(wait, id="a"), dict(done, id="a")],
        [wait, dict(b, id="w")],
    ):
        assert classify(control, dict(run, observed=[a, b, *extra])) == "unmeasured"
    assert classify(control, dict(run, observed=[wait, dict(a, id="w"), b, done])) == "unmeasured"
