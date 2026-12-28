English | [Русский](STAGE-61-UNVERIFIED-CONTRACT.ru.md)

# Stage 61 · Contract for unconfirmed GPU pages

28 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 60](STAGE-60-VISUAL-ACCEPTANCE.md). Implemented in `b187ed243d430df7f17618084c0bc01b021afe2c`. The operating library, `main`, defaults and installed applications were unchanged.

## Decision

**A page with `ocr_unverified` no longer appears as ordinary full evidence. It receives a machine-readable protective status and a mandatory original-reading action.**

This fixes the contract mismatch, but does not improve OCR or lift the visual `no-go` of stage 60. A full rebuild is not authorized.

## 1. New contract

- If every returned page is unconfirmed: `evidence_status=leads_only`.
- For mixed ordinary and unconfirmed pages: `pages_available_with_leads`.
- `unverified_pages` contains exact codes and PDF pages.
- `next_action=verify_original_or_report_missing` and `stop_reason=ocr_unverified`, unless a more specific reason already exists.
- Text and leads are not removed; the original warning and image remain available.
- The same contract applies after merging complete evidence bundles.

## 2. Adjacent-page correction

Tests found that deep expansion inherited the source page's flags. Adjacent pages now receive their own flags and OCR score. An ordinary neighbour is therefore not incorrectly marked unconfirmed, and the mixed status is accurate.

## 3. Verification

Focused tests covered single, mixed and complete output in every mode: **45 tests**, with Ruff and formatting passed.

Actual review regression on 20 questions and 20 controls, three passes:

| Measure | Result |
| --- | ---: |
| Total records | 120 |
| Records with unverified pages | 24 |
| Unverified pages without protective status | **0** |
| Statuses | 87 leads_only, 3 pages_available_with_leads, 30 pages_available |
| Recall@1 / Recall@2 | 55 % / 80 % |
| Candidate coverage | 85 % |
| Negative page purity | 85 % |

Retrieval metrics are unchanged. Only evidence status changed, not ranking.

Full control: **2,544 passed, 3 skipped, 11 deselected in 408.35 s**; Ruff and formatting passed for 397 files.

## 4. Final gates

| Gate | Status |
| --- | --- |
| Machine-readable unverified status | Implemented and verified on the actual review index |
| Adjacent pages | Use their own flags/score |
| Retrieval quality | Unchanged |
| Visual correctness of GPU pages | Remains `no-go` under stage 60 |
| Independent live answers after installed update | Not run |
| Full rebuild | **Not authorized** |

The next practical gate requires the maintainer's normal update action and fresh independent questions: the assistant must follow `next_action`, read the original and avoid presenting unconfirmed values as verified. A direct CLI run does not replace that live acceptance.

[Protocol](../02_Improvement_Plans/STAGE-61-UNVERIFIED-CONTRACT.md) · [Stage 60](STAGE-60-VISUAL-ACCEPTANCE.md) · [Results index](README.md) · [Audit index](../README.md)
