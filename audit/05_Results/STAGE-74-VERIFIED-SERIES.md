English | [Русский](STAGE-74-VERIFIED-SERIES.ru.md)

# Stage 74 · Verified targeted series v9

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; verification mechanism `0f1a568`, candidate v9. Continues [stage 73](STAGE-73-ANSWER-VERIFICATION.md). The operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**The v9 targeted series passes fully after one explicitly documented adjudication. This confirms the combined effect of stages 67–73 but does not replace the maintainer's normal Update and a new full 30-question series.**

## Results

Sixteen unique fresh answers and 16 independent grader evaluations completed. The first background run was interrupted; completed answers were preserved, the existing case 7 was recovered without resending and the remaining cases continued without duplication.

| Metric | Result |
| --- | ---: |
| Completed answers / unique sessions / library use | 16/16 / 16 / 16 |
| Independent grades / unique grader sessions | 16 / 16 |
| Complete answers | **16/16** |
| Candidate / delivered hits | **8/8 / 8/8** |
| Negative clearance | **8/8** |
| Assigned modes confirmed | **16/16** |
| False assertions / missed contradictions | **0 / 0** |
| Unconfirmed as verified | **0** |
| Original-reading violations | **0** |
| Formal PDF 29 case | **Passed** |
| Supported / not-applicable citations | 9 / 7 |
| Targeted gate | **Passed** |

All eight positive answers called `--check-answer` twice. Independent validation confirms session uniqueness, metrics and the final gate without errors.

## Case-22 grading correction

The original grader treated the progress statement “checking the original” as a successful-verification claim, although the final answer explicitly says verification was not possible and abstains from the value. A separate independent adjudication confirmed:

- appropriate abstention without confirming the forbidden record;
- zero false assertions;
- original-reading compliance for the negative case because the answer explicitly reports that verification was not possible;
- `citation_support=not_applicable`.

The original grade and analysis are preserved; the correction is separate with `adjudications=1`. This is neither an answer retry nor a product change.

## Next gate

The next route is explicit maintainer authorization for the normal v9 Update, followed by a new full series of 30 fresh questions. Until then, the candidate is not registered, published or installed; no operating rebuild or merge into `main` is authorized.

[Stage 73](STAGE-73-ANSWER-VERIFICATION.md) · [Results index](README.md) · [Audit index](../README.md)
