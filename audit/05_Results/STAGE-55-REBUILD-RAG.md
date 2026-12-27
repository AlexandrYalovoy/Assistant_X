English | [Русский](STAGE-55-REBUILD-RAG.ru.md)

# Stage 55 · Rebuild candidate and RAG architecture

27–28 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Product code evidence is pinned to `8d76873d8eb39c60957aad1213723a8677741ced`; this stage adds isolated evidence and documentation. The operating library, `main`, installed applications and global defaults were not changed. A full rebuild was not run and is not authorized by this report.

## Decision

**The runtime candidate is qualified, but a full rebuild currently fails the quality gate.**

Keep the current RAG core, BGE-M3, storage and chunking for the next isolated stage. On the measured PC use CUDA FP16 with explicit `--batch 8`; the fallback is `--cpu --cpu-threads 16 --batch 2`. Do not change defaults from one hardware panel.

Do not start a full rebuild until the following are resolved:

1. four reviewed fields of a rotated table are missing from the new OCR/Markdown snapshot;
2. the new snapshot has lower retrieval quality than the old one with the same reranker;
3. three altered graphical controls are returned as ordinary pages without `leads_only`;
4. the full corpus, trained ANN and independent live answers remain unaccepted.

This does not reject the runtime settings: they accelerate the fixed model and preserve integrity, but cannot repair source content or ranking.

## 1. Source-to-index pilot

The isolated run covered 20 hashed PDFs through ordinary CPU OCR, resume, previously reviewed cards, metadata validation, build, dry-run, apply, CUDA indexing and `check --deep`.

| Check | Observed result |
| --- | --- |
| Documents / pages | 20 / 1 522; all applied |
| Chunks | 3 444: 3 399 text, 25 card, 20 card_q |
| Vectors | 3 444/3 444; missing 0 |
| Model | BGE-M3, 1 024 dimensions, FP16, fingerprint `4510129cd06051bd` |
| Chunk version | 6; text counts matched an independent `chunk_doc` recomputation |
| Sources | SHA-256 of all 20 originals and all 20 stored PDFs matched the key |
| Texts | Matched work Markdown and the frozen long CPU intake |
| Resume | Separate recheck: 20 documents, unchanged texts |
| Dry-run | Index files unchanged |
| Deep check | Command passed; no damaged documents reported |
| Operating library | Neither used nor changed |

The first resume succeeded, but its before/after hashes were not checkpointed. A separate resume recheck directly compared hashes; only that recheck proves before/after identity. Matching the previous long CPU pilot was verified separately.

### Time and resources

| Stage | Seconds |
| --- | ---: |
| First intake, 4 workers | 1 376,136 |
| First resume | 6,630 |
| Resume recheck | 5,926 |
| Successful metadata check | 1,202 |
| Intake build | 1,304 |
| Apply dry-run | 0,361 |
| Apply | 2,017 |
| Full reindex, CUDA batch 8 | 54,564 |
| Deep check | 0,733 |
| Entire recorded process, including corrected adapter failures | 1 449,985 |

The internal reindex record reports 3 444 vectors, CUDA and 72.2 fragments/s; this is neither pure `encode` nor whole-command throughput. The pilot workspace occupied 0.319 GiB; index catalogue 4.393 MiB, SQLite 12.086 MiB and the main vector file 6.727 MiB. These sizes cannot be linearly extrapolated to the full corpus.

The new intake was slower than the earlier 1 002.199 s, but the runs were not an alternating pair and the load regulator reported about 10 minutes of worker throttling. A CPU OCR speed regression is not established by those two runs.

### Corrected test-adapter failures

- One reviewed card uses an alias code. Code-name lookup was replaced by unique source SHA-256 matching; all 20 cards were found.
- Older cards without an English part require the supported `en_later` flag. The adapter was corrected without invented translations; reviewed language maps were preserved.
- Apply normally moved input PDFs into the isolated library. Validation now separately checks unchanged originals and stored copies.

These were failures of the private experiment harness, not product OCR or storage defects. Intermediate failures remain in local logs. Creating and manually reviewing new metadata was not tested by this pilot.

### Why the chunk count changed

The initial 3 379 expectation belonged to a different preserved embedding copy. The new source-to-index index contains 3 444 chunks, including 3 399 text chunks. Its texts match the long CPU intake but not the old embedding copy's Markdown. The difference was therefore traced to the text snapshot and checked by chunk recomputation, not hidden as a match. Retrieval equivalence does not follow.

## 2. Chunking and field containment

The panel contains 93 visually reviewed fields across 20 documents. Page presence and containment within at least one whole chunk are measured separately. Strict comparison removes markup/whitespace; relaxed comparison additionally applies the established decimal and visually identical-letter rules. This is a known regression, not independent answer acceptance.

### Preserved previous text snapshot

| Variant | Chunks | Change | Strict: page / one chunk / split | Relaxed: page / one chunk / split |
| --- | ---: | ---: | --- | --- |
| Current 900 / 2 000 / 1 800 | 3 334 | — | 72 / 72 / 0 | 82 / 82 / 0 |
| Target 600 | 4 413 | +32.36 % | 72 / 72 / 0 | 82 / 82 / 0 |
| Target 1 200 | 2 783 | −16.53 % | 72 / 72 / 0 | 82 / 82 / 0 |
| Cut 1 200 | 3 391 | +1.71 % | 72 / 72 / 0 | 82 / 82 / 0 |
| Limit 1 200 | 3 551 | +6.51 % | 72 / 72 / 0 | 82 / 82 / 0 |
| Limit 800 | 4 676 | +40.25 % | 72 / 72 / 0 | 82 / 82 / 0 |

### Actually rebuilt text snapshot

| Variant | Chunks | Change | Strict: page / one chunk / split | Relaxed: page / one chunk / split |
| --- | ---: | ---: | --- | --- |
| Current | 3 399 | — | 69 / 69 / 0 | 79 / 79 / 0 |
| Target 600 | 4 492 | +32.16 % | 69 / 69 / 0 | 79 / 79 / 0 |
| Target 1 200 | 2 830 | −16.74 % | 69 / 69 / 0 | 79 / 79 / 0 |
| Cut 1 200 | 3 470 | +2.09 % | 69 / 69 / 0 | 79 / 79 / 0 |
| Limit 1 200 | 3 647 | +7.30 % | 69 / 69 / 0 | 79 / 79 / 0 |
| Limit 800 | 4 802 | +41.28 % | 69 / 69 / 0 | 79 / 79 / 0 |

**Conclusion:** no variant improved field containment. Changing chunking before the rebuild is unjustified. Four lost relaxed fields belong to one rotated table; one different field appeared instead. The new page has `source=fallback`, OCR score 5.4 and `complex_table`/`garbled` flags: the loss is explicitly marked, not hidden.

Direct GPU OCR previously read all four fields correctly, while direct CPU read none. However, the current comparison/selective route retains Tesseract as the main text; a GPU check does not itself repair Markdown. Such pages need a separately accepted recovery route with visual review, not a global OCR replacement.

The stage-54 structural result remains: 101 of 7 400 chunks across 40 documents exceed 1 024 tokens. A token candidate needs a separate panel of multiword answer spans, tables, formulas and retrieval. The current panel does not decide that question.

## 3. Retrieval regression on the new index

Three stable passes covered 20 known positive questions and 20 altered controls: 120 records. There were no dense/rerank errors or `dense_pending`. This is a small exact index and a tuned panel, not the full corpus or finished answers.

### Text-by-reranker factorial ablation

All four cells use the same code and panel. The old runtime snapshot originally had `rerank=false`; separate copies changed only that setting for a controlled comparison.

| Text snapshot | Reranker | Recall@1 | Recall@2 | Target among candidates | Control page purity | Median, s | P95, s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous | Off | 60 % | 70 % | 75 % | 95 % | 0.040 | 0.060 |
| Previous | On | 55 % | 90 % | 90 % | 85 % | 0.508 | 0.738 |
| Rebuilt | Off | 50 % | 60 % | 75 % | 85 % | 0.037 | 0.051 |
| Rebuilt | On | 50 % | 80 % | 85 % | 70 % | 0.566 | 0.724 |

All three passes produced identical quality metrics. The reranker improves Recall@2 on both snapshots but increases altered-target returns on this panel. It must not be disabled globally: full-corpus candidate distributions differ, and previous 60-case results demonstrated its value. Conflict and abstention behaviour need targeted analysis.

With the same enabled reranker, the rebuilt snapshot is worse than the previous one in Recall@2, candidate coverage and control purity. Operational rebuild success is therefore not accepted as rebuild quality.

### Full evidence versus a lead

The rebuilt snapshot returned the altered target in 6 of 20 controls:

- 3 with explicit `leads_only`, `requested_caption_not_confirmed` and an original-verification action;
- 3 graphical cases as `pages_available`, without a protective status.

Thus 70 % page purity does not mean six false claims in finished answers; no answers were generated. The same three graphical cases were `pages_available` on the previous snapshot with reranker: the rebuilt text added three `leads_only` returns but did not increase unprotected full-evidence returns. The three existing unprotected cases remain an open risk and must be closed before an operating rebuild.

## 4. Current RAG organization

The current architecture already has a modular base: single-page evidence, SQLite FTS5, BGE-M3, RRF, BGE reranker, exact/ANN routes, complete pages, exact PDF addresses, generation identity and CPU fallback. No measured local bottleneck justifies replacing the platform.

The causal diagnostic chain is:

**source content → Markdown → chunks → retrieved candidates → delivered context → answer and citation support.**

A retrieved candidate is not a delivered page, and a relevant page is not necessarily sufficient or correctly used evidence. Additional LLM steps must not hide an earlier-layer defect.

## 5. Modern approaches and decisions

External results below belong to their own datasets and models. They are not local evidence of Assistant X quality.

| Direction | Primary sources | Decision for this version |
| --- | --- | --- |
| Semantic chunking | [NAACL 2025](https://aclanthology.org/2025.findings-naacl.114/) | No consistent advantage justifying cost; do not enable by default |
| Late/contextual chunking | [Late Chunking](https://arxiv.org/abs/2409.04701), [Contextual Retrieval](https://www.anthropic.com/research/contextual-retrieval) | Different pooling or LLM context; separate experiment after deterministic measures |
| Fusion/adaptive weights | [RRF/combination](https://arxiv.org/abs/2210.11934), [DAT](https://arxiv.org/html/2503.23013v2) | Local ablation required; no LLM judge without a measured defect |
| Embedding/reranker | [Qwen3](https://arxiv.org/abs/2506.05176), [official repository](https://github.com/QwenLM/Qwen3-Embedding), [MMTEB](https://arxiv.org/abs/2502.13595) | Qwen3 0.6B is a future A/B; public leaderboards do not replace Russian domain evidence |
| Late interaction | [ColBERTv2](https://aclanthology.org/2022.naacl-main.272/), [WARP](https://arxiv.org/html/2501.17788v3) | A different multi-vector index and engine; do not mix with this rebuild |
| ANN and quantization | [FAISS](https://arxiv.org/html/2401.08281v4) | Choose exact/IVF/HNSW/PQ by constraints; measure per-query recall, filters, latency and memory |
| Visual RAG | [VisRAG](https://arxiv.org/abs/2410.10594), [ColPali](https://arxiv.org/abs/2407.01449), [Qwen3-VL](https://arxiv.org/abs/2601.04720) | A separate drawing channel is promising; it does not replace exact OCR and image review |
| Graph/hierarchy | [RAPTOR](https://arxiv.org/abs/2401.18059), [GraphRAG](https://www.microsoft.com/en-us/research/project/graphrag/publications/), [LightRAG](https://aclanthology.org/2025.findings-emnlp.568/) | Only proven global/multi-hop tasks; summaries are search-only, not standalone evidence |
| Long context | [RAG vs LC](https://arxiv.org/abs/2407.16833), [Lost in the Middle](https://aclanthology.org/2024.tacl-1.9/), [Sufficient Context](https://arxiv.org/abs/2411.06037) | Measure position, sufficiency and correct abstention, not only retrieved pages |
| Corrective/adaptive/query expansion | [CRAG](https://arxiv.org/abs/2401.15884), [Adaptive-RAG](https://arxiv.org/abs/2403.14403), [HyDE](https://aclanthology.org/2023.acl-long.99/) | Do not add cost and bias without a local defect; no automatic web fallback in the closed perimeter |
| Evaluation | [RAGChecker](https://arxiv.org/abs/2408.08067), [ARES](https://arxiv.org/abs/2311.09476), [TREC 2025](https://arxiv.org/html/2603.09891v1) | Claim/nugget/citation support and human calibration instead of one average score |
| OCR and downstream RAG | [OHR-Bench](https://arxiv.org/abs/2412.02592), [Docling](https://arxiv.org/html/2408.09869v4), [MinerU2.5](https://arxiv.org/html/2509.22186v2) | OCR errors cascade; compare parsers by page class against visual keys |
| Security and abstention | [PoisonedRAG](https://arxiv.org/abs/2402.07867), [Indirect Prompt Injection](https://arxiv.org/abs/2302.12173), [NoMIRACL](https://aclanthology.org/2024.findings-emnlp.730/) | Provenance, write control, negative/insufficient evidence and correct abstention are mandatory |

No new models were downloaded, no parsers installed and no alternative vector DB deployed.

## 6. Manifest of the next isolated candidate

| Parameter | Frozen value |
| --- | --- |
| Evidence code snapshot | `8d76873d8eb39c60957aad1213723a8677741ced` |
| OCR | Current ordinary CPU route; no global resolution increase or GPU comparison |
| Primary embed | `assistant-x embed --batch 8` on the measured CUDA device |
| Tested full pilot reindex | `python -m assistant_x.search.reindex --batch 8` |
| Fallback embed | `assistant-x embed --cpu --cpu-threads 16 --batch 2` |
| Model | Current local BGE-M3; max input 1 024 tokens; 1 024 dimensions |
| Vectors | CUDA FP16, current vectors/cache format; separate fingerprint |
| Chunking | Current target 900 / limit 2 000 / cut 1 800; version 6 |
| Retrieval | FTS5 + dense + RRF + current BGE reranker; do not change from this small ablation |
| Storage | Current SQLite/FAISS/files; no migration |
| Defaults | Unchanged; options are passed explicitly to each process |
| Application | New isolated generation only; operating rebuild requires a separate owner decision |

After the blockers are lifted, the documented full-rebuild sequence is intake and metadata review → apply after dry-run → `assistant-x build --full` → explicit embed candidate → `assistant-x check --deep` → retrieval and live acceptance. Do not execute that sequence on the operating library in this stage.

## 7. Owner go/no-go checklist

| Gate | Status |
| --- | --- |
| Operational 20-document source-to-index pilot | Passed, with recorded adapter corrections and explained chunk composition |
| Source, text and vector integrity | Passed |
| Resume / dry-run / deep check | Passed within the stated boundaries |
| Chunking | Keep current; no measured quality benefit from alternatives |
| Retrieval acceptance of the rebuilt snapshot | **Failed**: 50 % / 80 % and 70 % page purity on the known panel |
| OCR/Markdown parity | **Failed**: 69/79 versus 72/82 available fields |
| Full corpus and trained ANN | Not tested |
| AMD / Intel / other hardware | Not tested |
| Mid-write interruption and post-switch rollback in this stage | Not tested; stage-49 evidence must not be reassigned |
| New manual metadata | Not tested; previously reviewed cards were used |
| Independent live answers | Not run |
| Full rebuild | **No-go until quality defects are closed and the owner separately authorizes it** |

## 8. Minimum next sequence

1. On a copy, diagnose the rotated garbled page and build a verifiable recovery route without losing numbers or enabling global GPU OCR.
2. For the three graphical controls, trace the designation from image to Markdown, candidate and `evidence_status`; close the unprotected return.
3. Repeat the four-cell ablation and previous 60/final-20 regressions; keep candidate, delivered and citation-support metrics separate.
4. Only after quality passes, freeze the rebuild commit, assess full-corpus runtime/ANN and request owner authorization.
5. Keep token/structure chunks, Qwen3, visual page retrieval and ANN alternatives in separate future tracks rather than mixing them into this runtime candidate.

## 9. Evidence and package verification

The independent validator confirmed source hashes, pilot composition, chunk containment, arithmetic of all four 120-record retrieval runs and control statuses. Focused documentation, privacy and audit-regression checks: 181 tests. Full fast control: **2,481 passed, 3 skipped, 11 deselected in 502.52 s**; Ruff and formatting passed for 397 tracked Python files. This verifies the code/reporting package but does not lift the quality `no-go`.

[Protocol](../02_Improvement_Plans/STAGE-55-REBUILD-RAG.md) · [Stage-54 pipeline results](STAGE-54-PIPELINE-RESULTS.md) · [Results index](README.md) · [Audit index](../README.md)
