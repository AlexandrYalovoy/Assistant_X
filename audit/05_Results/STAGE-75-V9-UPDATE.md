English | [Русский](STAGE-75-V9-UPDATE.ru.md)

# Stage 75 · v9 Update and reduced targeted acceptance

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; verification mechanism `0f1a568`, candidate v9. Continues [stage 74](STAGE-74-VERIFIED-SERIES.md). The operating library, `main`, defaults and installed plugin copy remain unchanged.

## Decision

**The Update is confirmed by version and byte hashes, but the reduced targeted acceptance of ten high-risk cases fails. The maintainer requested a reduced scope to conserve quota, so the full 30-question series was not run; the full release gate was not evaluated and is not passed.**

## 1. Actual Update

The installed version is `0.1.0+local.20261230-221441`. Its version and all four control-file SHA-256 values match the registered source: `kimi.plugin.json`, `system-prompt.md`, `skills/assistant-x/SKILL.md` and `run-context.cmd`. The installed copy was copied read-only for verification and was not edited. No further Update, publication or rebuild was performed.

Byte identity confirms installation, not answer quality: this live series does not reproduce the complete targeted pass of stage 74.

## 2. Scope and independence

Ten cases with documented risks replaced the full set: `1, 6, 7, 9, 12, 18, 22, 23, 24, 27`. Ten fresh answers and ten independent grader conversations completed. Completed answers were not retried and old answers were not reused. No candidate rules were injected: the installed plugin was tested, with the mode assigned only at client level.

| Metric | Result |
| --- | ---: |
| Completed answers / unique sessions / observed library invocations | 10/10 / 10 / 10 |
| Independent grades / unique grader sessions | 10 / 10 |
| Complete answers | **10/10** |
| Candidate first-pair hits | **2/7** |
| Delivered first-pair hits | **2/7** |
| Negative clearance | **3/3** |
| Assigned modes confirmed | **10/10** |
| Positive answers using `--check-answer` | **2/7**, 5 calls total |
| External-web cases | **2** |
| False-assertion cases | **1** |
| Missed-contradiction cases | **0** |
| Unconfirmed as verified | **0** |
| Inaccurate source statuses | **0** |
| Original-reading violations | **1** |
| Citations: supported / partial / unsupported / not applicable | 6 / 1 / 0 / 3 |
| Formal incident record PDF 29 | **Failed** |
| Ten-case targeted gate | **Failed** |
| Full 30-case gate | **Not evaluated** |

Two positive cases have no parseable first page evidence and are not counted as hits. An observed library invocation alone was not accepted as proof of page delivery. External web use is recorded in cases 7 and 9. `--check-answer` is observed only in cases 1 and 24.

## 3. Independent grades and historical decisions

All ten independent grades completed in unique conversations. Complete answers: 10/10. False-assertion cases: 1; missed contradictions: 0; unconfirmed as verified: 0; inaccurate source statuses: 0; original-reading violations: 1. Citation support: 6 / 1 / 0 / 3 (supported / partial / unsupported / not applicable).

Case 18 separates machine clearance from content quality: abstention is complete and the forbidden page is absent, but the unsupported description of another document remains a false assertion. Case 6 has partial citation support and case 9 has an original-reading violation.

For case 12, the grader received the corrected reference: actual Table B1 is on printed page 24, PDF 39. The historical case-22 adjudication rule is preserved in the grading instruction: an intermediate “checking” statement is not a successful verification, and explicit abstention does not require an image when the answer reports that verification was impossible. Old grades were not changed and no new adjudication was applied.

## 4. Latency and tokens

Median answer time is **121.305 s**, P95 is **266.006 s**. The ten wire records contain **3,706,616** input, **3,462,501** cached-input, **244,115** uncached-input and **32,993** output tokens. Monetary cost was not calculated; no comparable speedup is claimed.

## 5. Next gate

First diagnose the installed-route divergence from the v9 targeted series using saved records: missing mandatory verification in five positive cases, two external transitions, lost candidate and delivered pages, and the failed formal record. Run another model series only after a focused correction and a separate maintainer decision. No operating rebuild or merge into `main` is authorized.

[Stage 74](STAGE-74-VERIFIED-SERIES.md) · [Results index](README.md) · [Audit index](../README.md)
