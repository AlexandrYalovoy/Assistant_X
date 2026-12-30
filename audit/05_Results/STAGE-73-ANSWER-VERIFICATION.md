English | [Русский](STAGE-73-ANSWER-VERIFICATION.ru.md)

# Stage 73 · Mandatory final-answer verification

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; implementation `0f1a568`. Continues [stage 72](STAGE-72-FINAL-ANSWER-CONTRACT.md). The operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**Both remaining cases are corrected and pass independent grading. The fallback now supports mandatory draft verification through `--check-answer`. No full series or Update was performed.**

## Mechanism

The existing `context` command accepts `--check-answer`: instead of searching, it calls `verify_answer` for a finished draft and returns machine-readable JSON. The same `run-context.cmd` can therefore verify answers without a new MCP or any ranking change.

A draft with an unconfirmed edition date returns `ok=false`, `claim_status=needs_review` and `stop_reason=expert_review_required`. Focused context, protocol and regression tests: **73 passed**; Ruff and formatting passed.

Candidate v9 requires every positive answer to be checked with `--check-answer`, unsupported details removed and the check repeated once. Negative answers must not describe another document's original or guess its page.

## Live checks of cases 1 and 22

- **Case 1:** `--check-answer` was called twice. The final answer contains the correct clause 105 and PDF 10 citation without the unconfirmed edition date. Grader: complete answer, `citation_support=supported`, correct code and PDF page, compliant original reading.
- **Case 22:** the answer appropriately abstains without describing another original or citing the forbidden page. Grader: complete answer, `citation_support=not_applicable`, compliant original reading.

Both cases have zero false assertions, missed contradictions and unconfirmed-as-verified values. Grader conversations are unique.

## Limits and next gate

Candidate v9 was not registered, published or installed. The full targeted series has not been repeated after introducing mandatory verification. Next rerun the same-version series while preserving 8/8 hits, 8/8 negative clearance and 16/16 confirmed modes. Until then, no Update, 30-question series, operating rebuild or merge into `main` is authorized.

[Stage 72](STAGE-72-FINAL-ANSWER-CONTRACT.md) · [Results index](README.md) · [Audit index](../README.md)
