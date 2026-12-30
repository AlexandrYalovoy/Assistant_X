English | [Русский](STAGE-79-REDUCED10.ru.md)

# Stage 79 · Reduced ten-case acceptance

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 78](STAGE-78-V10-PILOT.md). The operating library and `main` remain unchanged.

## Decision

**The reduced acceptance of ten independent answers and ten independent grader evaluations fails. Machine gates pass, but the case-9 grader confirms one false assertion in the citation: printed page 17 is stated instead of 18. The full 30-question gate was not evaluated and is not passed.**

## 1. Scope and machine results

The set contains five previous cases `6, 7, 18, 24, 27` and five new cases `1, 9, 12, 22, 23`. Full set: `1, 6, 7, 9, 12, 18, 22, 23, 24, 27`. Old answers and grades were not repeated. All ten unique answers and ten independent grader conversations completed.

| Metric | Result |
| --- | ---: |
| Answers / unique sessions | **10/10 / 10** |
| Independent grades / unique grader sessions | **10/10 / 10** |
| Candidate hits | **7/7** |
| Delivered hits | **7/7** |
| Negative clearance | **3/3** |
| Confirmed modes | **10/10** |
| Positive answers using `--check-answer` | **7/7**, 15 calls total |
| Originals opened | **8/10** |
| External web use | **0** |
| Machine gate | **Passed** |

Installed version `0.1.0+local.20261231-004900` is confirmed by hashes and the active skill. The retrieval and YAML corrections are preserved.

## 2. Content result

| Metric | Result |
| --- | ---: |
| Complete answers | **10/10** |
| False assertions | **1**, case 9 |
| Missed contradictions | **0** |
| Unconfirmed as verified | **0** |
| Inaccurate source statuses | **0** |
| Original-reading violations | **0** |
| Citations: supported / partial / not applicable | **6 / 1 / 3** |
| Reduced gate | **Failed** |
| Full 30-question gate | **Not evaluated** |

The main case-9 answer is complete, but its citation is partially undermined by printed page 17 instead of 18. The document code and PDF 18 are correct, but the printed-page statement is false. No answer retry or new adjudication was performed.

The grader process was asked to stop to conserve quota, but all ten grader conversations had already completed. Case 23 also has a complete grade with zero false assertions.

## 3. Latency and tokens

Median answer time is **134.8495 s**, P95 is **217.249 s**. Wire records contain **223,830** uncached-input, **3,222,463** cached-input and **35,783** output tokens.

## 4. Meaning for release

The pilot and reduced acceptance confirm installation, retrieval, modes and answer checks, but **no release can be claimed**: even the reduced content gate fails. The full 30-question series is not needed to establish this no-go. No answers were retried and no new model series was started; the next decision belongs to the maintainer.

[Stage 78](STAGE-78-V10-PILOT.md) · [Results index](README.md) · [Audit index](../README.md)
