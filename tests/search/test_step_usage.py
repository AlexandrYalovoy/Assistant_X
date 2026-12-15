# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from tests.golden.context_cost import step_usage, summarize_trials


def counts(total, cached, output):
    return dict(inputTokens=total, cachedInputTokens=cached, outputTokens=output)


FIRST = dict(last=counts(100, 90, 3), total=counts(100, 90, 3))
NEXT = dict(last=counts(140, 100, 20), total=counts(240, 190, 23))


def test_split_uncached_tokens_without_double_counting():
    row = dict(
        client="test",
        model="mock",
        id="1",
        library_version="v1",
        route="agent",
        mode="balanced",
        calls=3,
        seconds=1,
        correct=True,
        steps=[FIRST, NEXT],
    )
    result = summarize_trials([row])[0]
    assert result["requests"] == 2 and result["calls"] == 3
    assert result["uncached_input"] == 50 and result["cached_input"] == 190
    assert result["first_uncached_input"] == 10 and result["later_uncached_input"] == 40
    assert result["output"] == 23 and result["cost_usd"] is None
    with pytest.raises(ValueError, match="differs"):
        summarize_trials([dict(row, uncached_input=240)])
    without = {k: v for k, v in row.items() if k != "steps"}
    assert summarize_trials([row, without])[0]["first_uncached_input"] is None


@pytest.mark.parametrize(
    "steps",
    [
        [],
        [NEXT],
        [FIRST, FIRST],
        [dict(last=counts(5, 6, 0), total=counts(5, 6, 0))],
        [dict(last=counts(-1, 0, 0), total=counts(-1, 0, 0))],
        [dict(last=counts(1, True, 0), total=counts(1, 1, 0))],
    ],
)
def test_invalid_step_series(steps):
    with pytest.raises(ValueError):
        step_usage(steps)
