English | [Русский](STAGE-81-RELEASE-READINESS.ru.md)

# Stage 81 · Release readiness after reduced acceptance

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 80](STAGE-80-CITATION-IDENTITY.md). No new model conversations were performed.

## Decision

**Candidate v10 is ready for the maintainer's decision based on independent reduced acceptance of ten cases. The full 30-question series was not run, so the strict release gate is not passed and no release is authorized under the previous protocol.**

## 1. Candidate status

Installed `0.1.0+local.20261231-004900`; its version and four control SHA-256 values match the registered source. `assistant-x` is active. The `title_pages` correction is recorded in `efb823d`, protocols in `c940e42`, `14488ae` and `7fedefe`. Acceptance cases: `1, 6, 7, 9, 12, 18, 22, 23, 24, 27`.

| Metric | Result |
| --- | ---: |
| Answers / unique sessions | **10/10 / 10** |
| Independent grades / grader sessions | **10/10 / 10** |
| Complete answers | **10/10** |
| Candidate and delivered hits | **7/7 / 7/7** |
| Negative clearance | **3/3** |
| Confirmed modes | **10/10** |
| Positive answers using `--check-answer` | **7/7**, 15 calls total |
| False assertions | **0** |
| Missed contradictions | **0** |
| Unconfirmed values and statuses | **0** |
| Original-reading violations | **0** |
| External web use | **0** |
| Citations: supported / not applicable | **7 / 3** |
| Formal PDF 29 | **Passed** |
| Reduced acceptance | **Passed after one evidence-based adjudication** |
| Full 30-case acceptance | **Not evaluated** |

Full fast control: **2,675 passed, 3 skipped, 11 deselected**; Ruff and formatting of 398 files passed. Document and Git checks: **353 passed**; 344 relative links checked.

## 2. Limitations that must remain visible

- The full series of 30 fresh answers and 30 independent grades was not run. Reduced acceptance does not replace it.
- The stage-60 visual GPU-page `no-go` remains in force and was not re-evaluated.
- `mcpServerNames` is empty in the registry; the working route uses the documented fallback.
- The case-9 `printed_page=18` metadata conflicts with the original footer 17. The original takes precedence; no global library correction was made.
- No comparable speedup or monetary cost improvement is established. Median answer time is **134.8495 s**, P95 is **217.249 s**. Wire totals: **223,830** uncached-input, **3,222,463** cached-input and **35,783** output tokens.

## 3. Maintainer decision

Two options remain:

1. **Accept reduced evidence for a limited release**, explicitly retaining the status “ten-case acceptance passed, full 30-question series not run”.
2. **Defer the strict release** until the full 30-question gate is completed, if that gate is mandatory.

The candidate receives no automatic release authorization. No push, publication, merge into `main`, new Update or operating rebuild was performed.

[Stage 80](STAGE-80-CITATION-IDENTITY.md) · [Results index](README.md) · [Audit index](../README.md)
