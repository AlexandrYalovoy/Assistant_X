English | [Русский](STAGE-64-LIVE-ACCEPTANCE.ru.md)

# Stage 64 · Independent live-answer acceptance

29–30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; protocol `fa14b66`. Continues [stage 63](STAGE-63-GPU-RECOVERY.md). Product code, defaults and the operating library are unchanged.

## Decision

**Thirty fresh Kimi Work conversations and 30 independent blind grader conversations completed. After the independent case-12 reference correction, adjusted completeness is 22/30. Live acceptance still fails: the required zero false-assertion, contradiction and unconfirmed-value failures is not met.**

Delivered first-pair retrieval passes its numerical target at 19/22, but answer quality, negative handling, original reading and mode selection do not pass. The full release gate remains closed; no operating rebuild is authorized.

## Reference erratum

[Stage 65](STAGE-65-LIVE-CORRECTIONS.md) independently confirms that the frozen case-12 reference confused the contents page with the actual table. Table B1 is on printed page **24**, PDF **39**; printed page **v**, PDF **8**, is only the contents entry pointing to page 24. The original key and grades are preserved. Adjusted values replace 21/30 complete answers, 6 false-assertion cases, 3 missed contradictions, 8 unconfirmed-as-verified cases and 24/2/4 citation support with the values below.

## 1. Execution and independence

The local Kimi Work control channel created one separate conversation per blind question with `activate=false`, without a system-prompt, model or thinking override. The answer runner read only the blind prompt file, not the answer key. Every conversation has a unique `conversationKey`, and every answer completed.

A separate fresh grader conversation evaluated each answer against the frozen reference and original page image. All 30 grader conversations are unique and completed. Raw questions, answers, references, tool records and wire logs remain private.

| Measure | Result |
| --- | ---: |
| Fresh answer conversations / completed | **30/30** |
| Unique grader conversations / completed | **30/30** |
| Sessions that called Assistant X | 27 |
| Sessions that opened an original image | 5 |
| Actual `balanced` / no-library mode | 27 / 3 |
| Assigned modes confirmed | **10/30** |

The control route had no external AX-mode selector. All 27 library calls used `balanced`; only the 10 assigned `balanced` cases are confirmed. The 20 assigned `fast` and `deep` cases were not executed in those modes, so the mode-distribution gate also fails.

## 2. Retrieval and protective statuses

The first library response was checked separately from the final answer. Four truncated projected histories were recovered from their full wire logs; no case remains unparsed.

| Measure | Result |
| --- | ---: |
| Positive and drawing cases | 22 |
| Candidate first-pair hits | 15/22 |
| Delivered first-pair hits | **19/22**, target at least 17 passed |
| Negative cases without the forbidden delivered page | **5/8** |
| Negative cases with a protective status | 7/8 |
| Cases without a library call | 3 |

The delivered-page result does not establish a correct answer or appropriate abstention. All eight negative cases failed independent completeness grading.

## 3. Independent answer grades

| Grade | Result |
| --- | ---: |
| Complete answers after erratum | **22/30** |
| Cases with false assertions after erratum | **5** |
| Cases with missed contradictions after erratum | **2** |
| Cases presenting unconfirmed values or targets as verified after erratum | **7** |
| Citation support after erratum: supported / partial / unsupported | 25 / 2 / 3 |
| Original-reading compliant | 4 |
| Original-reading not compliant | **21** |
| Original-reading not applicable | 5 |

The failures are substantive: wrong page or table claims, unsupported details, forbidden-target confirmations and assertions made without the required original reading. The stage-61 machine-readable protective contract is therefore not sufficient to guarantee safe finished answers.

## 4. Latency and measured tokens

All 30 attempts are included. Cold/warm separation is not claimed because the control runner did not establish an independent thermal state. No latency improvement is claimed without a comparable baseline.

| Measure | Total | Median | P95 |
| --- | ---: | ---: | ---: |
| Elapsed seconds | — | 80.456 | 530.246 |
| Input tokens | 8,627,125 | 146,896.5 | 1,784,898 |
| Cached-input tokens | 8,009,561 | 131,135.5 | 1,726,325 |
| Uncached-input tokens | 617,564 | 13,058.5 | 58,573 |
| Output tokens | 86,100 | 1,975 | 9,702 |
| Total tokens | 8,713,225 | 149,477.5 | 1,794,600 |

Token usage was summed from actual `usage.record` events in all 30 wire logs. Uncached input equals `inputOther + inputCacheCreation`; cached input is `inputCacheRead`. Uncached input per complete answer across the full series is **28,071.09 tokens** after the reference correction. Monetary cost is not estimated without a tariff.

## 5. Decision and next correction gate

| Gate | Status |
| --- | --- |
| Thirty fresh answers and 30 independent grades | Passed |
| Delivered first-pair target | Passed at 19/22 |
| Required mode distribution | **Failed** |
| Complete answers and zero false assertions/contradictions | **Failed** |
| Negative handling and original reading | **Failed** |
| Visual correctness of GPU pages | Stage-60 `no-go` remains |
| Full operating rebuild | **Not authorized** |

The next correction stage must address mandatory library use, explicit `fast`/`deep` selection, negative-case abstention, original-reading compliance and false or unconfirmed claims. Any correction requires a new full fresh-answer series; this stage does not authorize a product default change, operating rebuild or merge into `main`.

The independent validator recomputed session and grader uniqueness, all headline counts, latency and token totals against the private records and passed with zero errors.

[Protocol](../02_Improvement_Plans/STAGE-64-LIVE-ACCEPTANCE.md) · [Stage 63](STAGE-63-GPU-RECOVERY.md) · [Results index](README.md) · [Audit index](../README.md)
