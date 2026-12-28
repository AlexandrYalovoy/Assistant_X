English | [Русский](STAGE-57-FULL-CORPUS.ru.md)

# Stage 57 · Full-scale isolated acceptance

28 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Candidate code `b04665544e37d754997344429230bc086a6eeb0b`. Continues [stage 56](STAGE-56-QUALITY-BLOCKERS.md). The operating library was read only to create a copy; `main`, defaults and installed applications were unchanged.

## Decision

**Full-corpus retrieval and storage passed isolated acceptance. Multi-process `cuda-review` failed the operational gate: the same two scanned documents stalled again.**

`b046655` remains the candidate for the next stage. Use one outer review worker as the tested workaround or fix coordination first. This does not authorize a full source rebuild: uninterrupted review, independent live answers and visual GPU-page acceptance remain open.

## 1. Full isolated snapshot

| Check | Result |
| --- | --- |
| Documents / pages / chunks | 7 671 / 370 936 / 1 109 139 |
| Files / copy size | 37 761 / 42.731 GiB |
| Missing vectors | 0 |
| SQLite | Online backup of the active generation; quick_check `ok` |
| Deep check | 0 damaged documents |
| Model | BGE-M3, 1 024 dims, FP16, fingerprint `4510129cd06051bd` |
| Model mismatch | None |
| Generation | chunk_version 6 |

The first copy run completed files and online backup but stopped at path validation: the default system model directory had been inherited. The copy now explicitly uses the already verified private models; no repeated copy was needed. The initial failure is preserved. No writes were made to the source library.

## 2. Full retrieval regressions

Each panel ran three times in alternating order. All 240 records used dense and rerank, without `dense_pending`.

| Panel | Previous Recall@1 | Current Recall@1 | Previous Recall@2 | Current Recall@2 | Candidate coverage | Negative clear |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 cases | 77.78 % | 75.56 % | 86.67 % | 88.89 % | 93.33 % | 100 % |
| Final 20 | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % |

The 60-case changes represent one case in each metric and are not hidden by averaging. There are no unprotected negative returns; `negative_returned=0` on both panels. These are preserved known/final keys on the full corpus, not new independent live answers.

| Time across all passes | 60 cases | Final 20 |
| --- | ---: | ---: |
| Median, s | 0.851 | 0.828 |
| P95, s | 1.270 | 1.168 |
| Warmup of both models, s | 34.072 | 34.072 |

Timing differences from other snapshots are not claimed as acceleration.

## 3. ANN versus exact

Twenty stratified queries ran in global and section-filtered direct dense search: 40 pairs. Exact ran in memory without file changes; lexical fusion and reranking were excluded from this ablation.

| Measure | Result |
| --- | ---: |
| Same first dense candidate | 40/40 |
| Mean recall@200 against exact | 98.675 % |
| Minimum per-query recall@200 | 91.5 % |
| Pairs with recall below 99 % | 13/40 |
| ANN calls | 26; exact control 0 |
| Median ANN | 0.097 s |
| Median exact | 1.387 s |

| Scope | Mean / minimum recall@200 | Same first | Median ANN / exact, s |
| --- | --- | ---: | --- |
| Global | 97.875 % / 91.5 % | 20/20 | 0.078 / 1.661 |
| Section filter | 99.475 % / 94.0 % | 20/20 | 0.141 / 0.200 |

Fourteen small filters deliberately used exact, so ANN calls are fewer than pairs. ANN provides a substantial speed benefit but no byte-equivalent candidate pool. Exact reference and per-query recall remain mandatory. No FAISS or vector-DB change is justified by these data.

The initial harness reported `ann_present=false` because it checked generic `cfg.vectors`. Independent validation through generation-specific `vectors_path` found the existing 97 716 748-byte FAISS file. The harness error and correction are preserved; retrieval used the actual active generation.

## 4. Repeated review and reproduced stall

The new run started without planned interruptions. It reached 18/20 documents, after which the same two long scans failed to finish fallback re-reading. The GPU worker existed for over 20 minutes, beyond the 900-second lease timeout. The isolated process tree was stopped; no processes remained.

Resume with **one outer worker** completed both documents in 241.137 s. Final panel:

| Measure | Repeated review after workaround |
| --- | ---: |
| Documents / pages | 20/20 / 1 522 |
| Strict / relaxed fields | 73 / 83 |
| Change from CPU | +4 / +4; no losses |
| Texts identical to the first complete review panel | 18/20 |
| Same per-document field results | 20/20 |
| Accelerator traces | 501 |
| CUDA / Tesseract | 440 / 61 |
| Reasons | 21 insufficient_evidence, 23 orientation_or_retry, 1 inference_failed, 16 unavailable_or_invalid |

The errors and two changed texts belong to the accumulated stopped/resumed history. They cannot be presented as a clean uninterrupted run. The tested workaround does not prove that the multi-process stall cause is fixed. Uninterrupted review remains `no-go`.

## 5. Final go/no-go

| Gate | Status |
| --- | --- |
| Full-corpus integrity, model and active generation | Passed |
| 60-case and final-20 | Passed within stated boundaries; one 60-case Recall@1 difference recorded |
| ANN against exact | Measured; 40/40 same first, recall and filters documented |
| Review field coverage | Passed after recovery, 73/83 without losses |
| Uninterrupted multi-process review | **Failed; stall reproduced twice** |
| One-worker review | Works as a workaround, 241.137 s for recovery |
| Independent live answers / citation support | Not run |
| Operating-library full rebuild | **Not authorized** |

The next stage must localize the stall to specific pages and verify a fix or explicitly constrain review to one worker. Do not mix that work with a new model, storage or chunking.

The independent validator confirmed the snapshot, arithmetic of 240 records, generation-specific ANN, 40 ANN/exact pairs, recovery and repeated field results. The full fast code control before this stage passed 2,496 tests; no product code changed afterwards. Final documentation passes separate pair and privacy checks.

[Protocol](../02_Improvement_Plans/STAGE-57-FULL-CORPUS.md) · [Stage 56](STAGE-56-QUALITY-BLOCKERS.md) · [Results index](README.md) · [Audit index](../README.md)
