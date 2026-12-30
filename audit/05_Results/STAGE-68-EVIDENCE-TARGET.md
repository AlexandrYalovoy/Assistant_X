English | [Русский](STAGE-68-EVIDENCE-TARGET.ru.md)

# Stage 68 · Formal-record evidence target

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; implementation `04225a2`. Continues [stage 67](STAGE-67-FORMAL-RECORD-RETRIEVAL.md). The operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**The `evidence_target` contract passes the incident pilot, but the same-version targeted series fails. No Update or new 30-question series is authorized.**

## Change and pilot

Retrieval preserves the exact `formal_record_target`; context turns it into `evidence_target` with mandatory original reading and citation, prohibiting substitution by a repeated header or narrative page. The field survives agent and merged context without changing the remaining ranking.

- Focused tests: **48 passed**; Ruff and formatting passed.
- Pilot: PDF 29 is the first candidate, first delivered page, opened original and citation.
- The independent grader and deterministic pilot target check pass.

## Targeted series

The series contains the pilot and 15 new answers, with 16 unique grader conversations including the reused pilot grader. No retries or full retrieval panels were run.

| Metric | Result |
| --- | ---: |
| Completed answers / unique sessions / library use | 16/16 / 16 / 16 |
| Independent grades / unique grader sessions | 16 / 16 |
| Complete answers | **15/16** |
| False assertions / missed contradictions / unconfirmed as verified | 0 / 0 / 0 |
| Original-reading violations | 0 |
| Assigned modes confirmed | 12/16 |
| Candidate / delivered first-pair hits | 5/8 / 5/8 |
| Negative clearance | 5/8 |
| Supported / not-applicable citations | 10 / 6 |
| Formal PDF 29 case | **Passed** |
| Final gate | **Failed** |

Case 18 is incomplete. Negative cases 17, 20 and 21 fail clearance. The actual library mode is unconfirmed for cases 3, 9, 17 and 21. Positive cases 3, 9 and 12 have no delivered hit. No citation is partial or unsupported.

## Next gate

Keep `evidence_target`, but separately correct negative clearance, assigned-mode confirmation and target-page delivery. Before those corrections and their acceptance, no Update, full 30-question series, operating rebuild or merge into `main` is authorized.

[Stage 67](STAGE-67-FORMAL-RECORD-RETRIEVAL.md) · [Results index](README.md) · [Audit index](../README.md)
