English | [Русский](STAGE-56-QUALITY-BLOCKERS.ru.md)

# Stage 56 · Closing rebuild quality blockers

28 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 55](STAGE-55-REBUILD-RAG.md). All data and processes were isolated; `main`, the operating library, defaults and installed applications were unchanged.

## Decision

**On the known 20-document panel, two targeted defects are closed: a wrong graphic-part variant is no longer returned as full evidence, and four fields of the rotated table are restored in Markdown.**

The candidate for the next full-scale isolated stage is code snapshot `b04665544e37d754997344429230bc086a6eeb0b`, with explicit experimental `cuda-review` for the quality check and CUDA `--batch 8` for embeddings. This is neither a new default nor authorization for an operating rebuild. Full corpus/ANN, the previous 60/final-20 and independent live answers remain mandatory.

## 1. Code changes

| Commit | Change | Focused verification |
| --- | --- | --- |
| `93e231c` | An explicitly different graphic-part number with the same part code is excluded from pages and matches; an unconfirmed requested variant becomes `leads_only` in every mode | 76 context/sheet-locator tests |
| `88df878` | Only explicit `cuda-review` adds pages whose layout conversion would fall back to the text layer to forced re-OCR; the assembly guard is shared | 43 intake/stability/text-format tests |
| `ffd551d` | Forced review ignores the already rejected text layer and permits a reading-order transcript with layout spans | 44 tests |
| `c3bb240` | If a numeric transcript fails the letter guard, Markdown preserves both transcript and rejected layer with `ocr_unverified` | 45 tests |
| `b046655` | Documentation describes guarded fallback review and preservation of both observations | 173 documentation/privacy tests |

Ordinary CPU, `compare` and `cuda` routes received no new trigger. Embedding model, chunking and storage were unchanged.

## 2. Graphic-part protection

The special locator correctly failed to select a wrong variant, but the general fallback returned it without a conflict. Explicitly different numbers are now excluded; without a confirmed variant, output receives `requested_object_status` and `stop_reason=requested_drawing_not_confirmed`.

| Text snapshot | Before: Recall@1 / Recall@2 / page purity | After: Recall@1 / Recall@2 / page purity | Lost positives |
| --- | --- | --- | ---: |
| Rebuilt CPU | 50 % / 80 % / 70 % | 50 % / 80 % / 85 % | 0 |
| Previous | 55 % / 90 % / 85 % | 55 % / 90 % / 100 % | 0 |

The rebuilt snapshot retains three table returns, all explicitly `leads_only`; unprotected full-evidence returns are 0. The previous snapshot returns no altered target. Page purity deliberately distinguishes any returned page from the safety of an explicit lead.

## 3. Why four one-document runs were needed

Every negative stage is preserved rather than presenting the chain as an immediate success.

| Run | Observed result | Fields in final Markdown | Seconds |
| --- | --- | --- | ---: |
| Original `cuda-review` | No GPU calls; text matched CPU | 0/4 | 173.629 |
| Fallback added to re-OCR | Seven pages assigned, but the early layer/spans guard prevented GPU calls | 0/4 | 215.656 |
| Forced review | CUDA selected on seven pages; target cache had 4/4, but assembly rejected the letter-sparse transcript | 0/4 | 190.707 |
| Preserve transcript + source layer | 4/4; source layer retained; `source=ocr`, `ocr_engine=cuda`, `ocr_unverified` | 4/4 | 181.782 |

The target GPU reading reports 90° rotation and 467 regions with the verified local model identity. Matching reviewed fields does not replace visual verification of numbers and table structure.

## 4. Complete 20-document review panel

The first long run did not finish two scanned documents after their main conversion and assignment of two fallback pages for re-reading. After bounded observation, the isolated process tree was stopped; no processes remained. The partial state was 18 documents / 1,025 pages / 85 fields, with relaxed coverage 71 → 75 and no field losses.

The normal `--resume` completed both remaining documents in 385.715 s. The final panel is complete:

| Measure | CPU source-to-index | `cuda-review` after resume |
| --- | ---: | ---: |
| Documents / pages | 20 / 1 522 | 20 / 1 522 |
| Strict fields | 69 | 73 |
| Relaxed fields | 79 | 83 |
| Per-document change | — | Only the target table: +4 strict and +4 relaxed; no losses |
| Changed texts | — | 13 of 20 |
| Accelerator traces | 0 | 501 |
| CUDA selected | 0 | 456 |
| Tesseract retained | 20 documents | 45 pages |
| Reasons | — | 21 `insufficient_evidence`, 24 `orientation_or_retry`; no busy/timeout/unavailable |

The observed stopped process plus resume took about 3,104 s in total, including interruption and diagnostic waiting. This is not a clean benchmark or proof of the cost of an uninterrupted run. The initial stall is not fixed as a code defect; recovery after interruption is demonstrated, full-corpus transfer is not.

## 5. Review-panel index

| Check | Result |
| --- | --- |
| Documents / pages | 20 / 1 522 |
| Chunks | 3 002: 2 957 text, 25 card, 20 card_q |
| Vectors | 3 002/3 002, missing 0 |
| Model | BGE-M3, 1 024 dims, FP16, unchanged fingerprint |
| Chunking | Version 6; text counts matched repeated `chunk_doc` |
| Dry-run / deep check | Passed |
| Sources and stored PDFs | All SHA-256 values matched |
| Whole post-processing | 61.153 s, including CUDA batch-8 reindex 54.923 s |

The review index has fewer text chunks than CPU source-to-index (2,957 versus 3,399) because GPU transcripts are more compact and have different layout structure. This is a verified text difference, not lost pages.

## 6. Retrieval after recovery

The comparison uses the same variant guard and three passes over 20 positive questions plus 20 altered controls.

| Metric | CPU + guard | Review + guard |
| --- | ---: | ---: |
| Recall@1 | 50 % | 55 % |
| Recall@2 | 80 % | 80 % |
| Target among candidates | 85 % | 85 % |
| Control page purity | 85 % | 85 % |
| Unprotected full controls | 0 | 0 |
| Returned controls | 3, all `leads_only` | 3, all `leads_only` |
| Median, s | 0.564 | 0.832 |
| P95, s | 0.724 | 1.116 |

No positive regression occurred. Recall@1 gained 5 points, other quality metrics were unchanged, and latency increased. The previous text snapshot with the same guard retains 90% Recall@2, so the new review route is not called universally optimal. No finished answers were generated.

## 7. Version decision and remaining gates

**For the next isolated full-scale run:** `b04665544e37d754997344429230bc086a6eeb0b`, current model/storage/chunking, explicit `cuda-review` on a separate copy, embeddings `--batch 8`; fallback embed `--cpu --cpu-threads 16 --batch 2`. CPU remains the default.

Before an operating rebuild:

1. investigate the initial two-worker stall and repeat the long run without manual interruption;
2. run the previous 60/final-20 on an available full copy and full-corpus/ANN per-query recall, filters and latency;
3. visually review representative GPU pages, not only the 93 known fields;
4. run independent live answers with citation support, negative/insufficient evidence and correct abstention;
5. obtain separate maintainer authorization for rebuilding the operating library.

AMD/Intel, other CUDA hardware, new manual metadata and post-switch rollback were not tested in this stage. The independent validator confirmed regression arithmetic, recovery, field coverage, index integrity and protective statuses.

## 8. Package verification

Focused retrieval, intake, documentation, privacy and audit-regression checks: **312 tests**. Full fast control: **2,496 passed, 3 skipped, 11 deselected in 446.12 s**; Ruff and formatting passed for 397 tracked Python files. The independent experiment validator also passed. This verifies the package but does not replace full-corpus and live acceptance.

[Protocol](../02_Improvement_Plans/STAGE-56-QUALITY-BLOCKERS.md) · [Stage 55](STAGE-55-REBUILD-RAG.md) · [Results index](README.md) · [Audit index](../README.md)
