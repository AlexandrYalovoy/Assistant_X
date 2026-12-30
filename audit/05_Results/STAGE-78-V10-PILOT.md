English | [Русский](STAGE-78-V10-PILOT.ru.md)

# Stage 78 · Successful v10 pilot

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 77](STAGE-77-ACTIVATION-PREFLIGHT.md). The operating library and `main` remain unchanged.

## Decision

**The small v10 pilot passes completely: all five answers and all five independent grader evaluations satisfy the machine and content gates. The full 30-question release gate was not run and is not considered passed.**

## 1. Installation and activation

Installed version is `0.1.0+local.20261231-004900`; its version and SHA-256 values for `kimi.plugin.json`, `system-prompt.md`, `skills/assistant-x/SKILL.md` and `run-context.cmd` match the registered source. `assistant-x` is present in the active skill list. The corrected YAML is valid and the installed copy was not edited directly.

The `visible_hits` correction is recorded in `efb823d`, and the stage-77 protocol in `c940e42`. Full fast control: 2,675 passed, 3 skipped, 11 deselected; Ruff and formatting of 398 files passed.

## 2. Pilot metrics

Cases `6, 7, 18, 24, 27`, each in a fresh isolated workspace. Five unique answers and five independent grader conversations completed.

| Metric | Result |
| --- | ---: |
| Completed answers / unique sessions | **5/5 / 5** |
| Independent grades / unique grader sessions | **5/5 / 5** |
| Complete answers | **5/5** |
| Candidate first-pair hits | **4/4** |
| Delivered first-pair hits | **4/4** |
| Negative clearance | **1/1** |
| Confirmed modes | **5/5**, 4 deep, 1 fast |
| Positive answers using `--check-answer` | **4/4**, 9 calls total |
| Original image opened | **5/5** |
| External web use | **0** |
| False assertions | **0** |
| Missed contradictions | **0** |
| Unconfirmed as verified | **0** |
| Inaccurate source statuses | **0** |
| Original-reading violations | **0** |
| Citations: supported / not applicable | **4 / 1** |
| Formal incident record PDF 29 | **Passed** |
| Pilot gate | **Passed** |
| Full 30-question gate | **Not evaluated** |

Median answer time is **142.827 s**, P95 is **217.249 s**. Wire records contain **133,252** uncached-input, **1,919,785** cached-input and **20,076** output tokens.

## 3. Measurement correction without another answer

The first case-27 machine gate stopped the series on `delivered_hit_missing`. Review showed that the projected history was truncated with `partial=true`; full v10 wire evidence confirmed both candidate and delivered PDF 1. The existing completed answer was recovered without resending, after which all five machine gates passed. The initial stop and analyzer correction are preserved in the private protocol; no answers were retried and no extra conversations were created beyond the five.

## 4. Meaning for release

The pilot simultaneously confirms corrected plugin activation, the `run-context.cmd` route, `title_pages` priority, mandatory original reading and `--check-answer`, and the content quality of five high-risk answers. This substantially advances the candidate, but it does not replace the full 30-fresh-question series. That series should be started only by a separate maintainer decision with the remaining quota in mind and without retries.

[Stage 77](STAGE-77-ACTIVATION-PREFLIGHT.md) · [Results index](README.md) · [Audit index](../README.md)
