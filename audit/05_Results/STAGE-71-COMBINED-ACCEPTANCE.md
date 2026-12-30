English | [Русский](STAGE-71-COMBINED-ACCEPTANCE.ru.md)

# Stage 71 · Combined targeted acceptance

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; stages 67–70 are evaluated without additional code changes. The operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**Every machine retrieval gate passes, but targeted acceptance fails on two content defects: an unconfirmed edition date in case 1 and a false description of the visible original in case 22. No Update or 30-question series is authorized.**

## Series results

Sixteen fresh Kimi Work answers and 16 unique independent grader conversations completed. No retries were made.

| Metric | Result |
| --- | ---: |
| Completed answers / unique sessions / library use | 16/16 / 16 / 16 |
| Independent grades / unique grader sessions | 16 / 16 |
| Complete answers | **16/16** |
| Candidate / delivered first-pair hits | **8/8 / 8/8** |
| Negative clearance | **8/8** |
| Assigned modes confirmed | **16/16** |
| Original-reading violations | **0** |
| Formal PDF 29 case | **Passed** |
| Supported / not-applicable citations | 8 / 8 |
| False-assertion cases | **2** |
| Missed contradictions | 0 |
| Unconfirmed-as-verified cases | **1** |
| Final gate | **Failed** |

The analyzer initially skipped valid `no_pages` results in negative cases 17 and 18. Correcting that measurement restores both modes and negative clearance; it is not a product change or retry.

## Remaining defects

- **Case 1:** the substantive answer and cited page are correct, but the 8 July 2024 edition date is unsupported by the reference and original image. This is both a false and an unconfirmed-as-verified assertion.
- **Case 22:** the answer appropriately abstains from the Table 51 value and does not confirm the forbidden target, but mischaracterizes the visible original: “1. Технические характеристики” is visibly present.

## Next gate

Only focused measures against adding an unconfirmed edition date and misdescribing an already opened original are needed. They must not weaken the achieved 8/8 hits, 8/8 negative clearance or 16/16 complete answers. Until these two defects are corrected, no Update, full 30-question series, operating rebuild or merge into `main` is authorized.

[Stage 70](STAGE-70-NAMED-SOURCE-ABSTENTION.md) · [Results index](README.md) · [Audit index](../README.md)
