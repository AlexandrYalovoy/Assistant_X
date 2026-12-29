English | [Русский](STAGE-65-LIVE-CORRECTIONS.ru.md)

# Stage 65 · Live-answer corrections and reference adjudication

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; protocol `b1ae410`. Continues [stage 64](STAGE-64-LIVE-ACCEPTANCE.md). The operating library, `main`, product defaults and installed plugin are unchanged. No candidate was registered, published or installed.

## Decision

**The instruction candidates improve library use and final answers, but are not admitted to installation. A separate reference error is independently confirmed and corrected: the actual Table B1 is on printed page 24, PDF 39, not printed page v.**

Adjusted stage-64 completeness is **22/30**, still a failed acceptance. Candidate v1 reaches **15/16** after correction but fails its targeted gate. Candidate v2 reaches **5/5** on content but retains one original-reading violation and also fails the strict gate.

## 1. Reference erratum

The frozen case-12 reference confused the contents page with the actual table:

| Evidence | Printed page | PDF page |
| --- | ---: | ---: |
| Contents entry for Table B1 | v | 8 |
| Actual Table B1 | **24** | **39** |

An independent adjudicator inspected both original images and confirmed `reference_correction_required=true`. The original key and original grades are preserved; the correction is recorded separately rather than rewriting history.

| Stage-64 metric | Original record | Adjusted record |
| --- | ---: | ---: |
| Complete answers | 21/30 | **22/30** |
| False-assertion cases | 6 | **5** |
| Missed-contradiction cases | 3 | **2** |
| Unconfirmed values or targets presented as verified | 8 | **7** |
| Citation support: supported / partial / unsupported | 24 / 2 / 4 | **25 / 2 / 3** |
| Uncached input per complete answer | 29,407.81 | **28,071.09** |

The correction does not change negative-case failures, original-reading noncompliance, mode failures or the closed release gate.

## 2. Candidate v1

Version `0.1.0+local.20261230-001946` was evaluated through conversation-level instructions, not installation. All 16 targeted conversations and all 16 independent grader conversations completed and are unique.

| Measure | Stage 64 subset | Candidate v1 |
| --- | ---: | ---: |
| Sessions using the library | 13/16 | **16/16** |
| Assigned modes confirmed | 5/16 | **15/16** |
| Delivered first-pair hits | 5/8 | **6/8** |
| Negative cases without forbidden page | 5/8 | **6/8** |
| Complete answers after erratum | 8/16 | **15/16** |
| False-assertion cases after erratum | 5 | **2** |
| Missed contradictions after erratum | 2 | **0** |
| Unconfirmed as verified after erratum | 7 | **0** |
| Original-reading not compliant | 12 | **7** |

One case still used WebSearch after failed fallback commands. The candidate therefore fails despite the improvements. No speedup is claimed: actual modes differ between the series.

## 3. Candidate v2

Version `0.1.0+local.20261230-011025` added an explicit prohibition on WebSearch after fallback failure and stronger original-reading rules. Five remaining cases and five independent grades completed.

- All five sessions used the library and confirmed their assigned modes: three `fast`, two `deep`.
- The fallback-only failure was corrected without WebSearch.
- Both required pages were delivered, and all three negative responses avoided the forbidden page.
- After the reference correction, all **5/5 answers are complete**, with zero false assertions, missed contradictions or unconfirmed-as-verified cases; all five citations are supported.
- Original reading is compliant in four cases and noncompliant in one, so the strict targeted gate still fails.

Candidate v3 (`0.1.0+local.20261230-014246`) was an original-identity experiment. It returned the same correct page 24 before adjudication and is not counted as an additional independent pass.

## 4. Verification and next gate

Static validation passed for all three manifests. The final evidence validator checked candidate routes, unique sessions and graders, adjusted metrics, the reference correction and the unchanged installation state, with zero errors.

The next correction must make original-image invocation and target identity reliable, then pass a same-version targeted series. Only afterwards should the maintainer consider a normal Update and a new full 30-question series. The stage-60 visual `no-go`, the prohibition on an operating rebuild and the prohibition on merging into `main` remain.

[Protocol](../02_Improvement_Plans/STAGE-65-LIVE-CORRECTIONS.md) · [Stage 64](STAGE-64-LIVE-ACCEPTANCE.md) · [Results index](README.md) · [Audit index](../README.md)
