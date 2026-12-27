English | [Русский](STAGE-54-PIPELINE.ru.md)

# Stage 54 · Pipeline qualification before a full rebuild

December 26, 2026. Baseline: `07d0168`. This protocol supports the [rebuild and release gate](RELEASE-0.9.0.md). It does not authorize changes to the operating library, a production rebuild, installation of new components or a release.

## Decision and main risk

Build a reproducible baseline of the complete route before selecting new OCR, embedding or hardware components:

`source → preparation → text layer / OCR → Markdown → cards and texts → chunks → lexical and vector indexes → retrieval / reranking → answer`.

The main risk is optimizing one stage while silently damaging another. A faster OCR engine can lose signs or units; a different chunk boundary can improve vector similarity but lose the required page; a different numerical backend can change ranking even when embedding cosine similarity looks acceptable. Every candidate therefore needs stage-level measurements and an end-to-end check on the same frozen inputs.

## Evidence already available

- Earlier work separated OCR, direct retrieval and finished answers. That separation remains mandatory; none of these measurements substitutes for another.
- The stage 45 crop trial retained 82/93 exact CPU fields and 88/93 exact GPU fields under its normalization rules. The same documents informed tuning, so these are regression results, not an independent error estimate.
- The stage 49 guarded chunk-6 rebuild covered 7,671 document records, 370,936 pages and 1,109,139 fragments. It reused 1,107,782 cached vectors and computed 1,357. This proves a guarded rebuild route, not full source re-recognition.
- The current candidate reached Recall@1 77.8% and Recall@2 86.7% on the 60-case regression set, with 100% negative clearance. A separate final 20-case set reached 100%, but an earlier confirmation set retained a transferability warning.
- The local CUDA release check passed embedding and reranking. The small CPU/GPU intake comparison produced identical texts, but CUDA checked only two pages and two others were busy. Broad OCR acceleration or parity is not established.
- Full source-to-index throughput, peak resources, operator review effort and performance on AMD or Intel GPUs remain unmeasured.

See the [reviewed results](../05_Results/README.md), [findings](../01_Audits/README.md) and [test methodology](../04_Test_Methodology/README.md).

## Non-negotiable invariants

1. Originals, cards and the operating index remain unchanged during trials. Use isolated copies and separate output folders.
2. Every derived text, fragment and vector retains its source, PDF page, configuration, model and generation identity.
3. A fragment keeps an exact page address. Cross-page context may be added as a searchable lead or a separate mapped object, never as an ambiguous citation.
4. Raw and normalized readings remain separate. Conflicts, abstentions and missing context are not converted into a confident value.
5. CPU, CUDA and other backends are compared on identical rasters and texts. No silent device fallback is accepted as a valid trial.
6. Existing tuned sets are regression only. Final selection uses newly frozen documents, questions and visual references without document or source-hash overlap.
7. No candidate is called optimal from a public leaderboard. Selection requires a local quality–throughput–resource Pareto comparison.

## Test panels

| Panel | Contents | Purpose |
| --- | --- | --- |
| OCR regression | Previous fields, tables, drawings, formulas, signs, units and negative controls from stages 45–47 | Prevent loss of previously corrected readings |
| OCR independent | At least 40 unused documents and 200 visually reviewed pages, stratified by ordinary scans, complex tables, formulas, drawings, mixed text layers, rotation, skew and faint images | Estimate transferability; freeze references before the first candidate run |
| Retrieval regression | Existing 120-question set, the 60-case set and both confirmation sets | Preserve known hits and expose earlier transfer failures |
| Retrieval independent | At least 60 unused documents with positive, negative, drawing and insufficient-evidence cases | Select a candidate without tuning on the final key |
| Throughput screening | A size- and type-stratified panel of at least 1,000 pages | Find bottlenecks and reject weak candidates cheaply |
| Throughput validation | At least 20,000 representative pages or a documented equivalent document panel | Estimate complete rebuild time, tail latency and resource limits |
| Reliability | Synthetic damaged inputs plus interrupted disposable builds | Test resume, rollback, stale caches and partial outputs without touching real sources |

The numbers above are minimum experimental targets, not measured coverage. Documents with ambiguous visual references remain excluded with a recorded reason and are replaced before freezing.

## Measurements by stage

| Stage | Quality measures | Performance and resource measures |
| --- | --- | --- |
| Source preparation | File and page coverage, unsupported inputs, duplicate and edition decisions | Wall time, queue time, disk reads and writes, failures and retries |
| Native text extraction | Character coverage, garbled text, reading order, headings, table rows, formulas and hidden-text handling | Pages/s, CPU time, peak RAM, renderer and layout time |
| OCR | CER and WER; exact critical-field rate; numeric, sign, exponent and identifier exactness; table-cell and unit binding; formula exactness; false text and abstention | Cold and warm pages/min, detection and recognition time, retry rate, peak RAM/VRAM, CPU/GPU utilization |
| Markdown assembly | Recognized-token retention, block order, heading and caption preservation, table/header continuity, cross-page continuation | Assembly time, output size, fallback and plain-text rates |
| Chunking | Answer-span containment, boundary quality, orphan headings, split formulas and rows, repeated headers, page-address integrity | Chunks/page, characters and tokens/chunk, truncation rate, build time, index size |
| Embeddings | Retrieval quality on the frozen keys; cross-backend vector cosines only as a diagnostic | Fragments/s, tokenization and inference time, batch efficiency, cold start, cache hit rate, RAM/VRAM |
| ANN | Recall against exact search and final target-page recall, including filtered queries | P50/P95/P99 latency, QPS, training/build time, index size and memory |
| Retrieval and answers | Document/page Recall@1/@2/@k, MRR, negative clearance, delivered-page coverage, answer completeness, false claims and contradiction handling | Cold/warm latency, reranker time, calls, context characters and tokens, images, actual reported cost |
| Operations | Source integrity, resume idempotence, rollback, orphan and missing-vector checks | Total rebuild time, temporary disk, review minutes/100 pages, failed and repeated work |

CER is `(substitutions + deletions + insertions) / reference characters`. It is reported separately from exact critical fields: a low CER can still hide a wrong sign, exponent, unit or equipment identifier.

## Experiment program

### 54.0 · Instrumentation and frozen baseline

1. Record the commit, dependency versions, effective configuration, model revisions and hashes, hardware, drivers, source/raster hashes and index generation.
2. Add structured private run records with run ID, stage, pseudonymous document ID, page, attempt, device, timestamps, queue time, input/output counts, cache status, fallback, error code and resource samples.
3. Measure the unchanged pipeline first. Separate cold model load, first inference, warm repeated work, queueing, regulator pauses and cleanup.
4. Run at least three paired warm passes in alternating order. Use repeated fresh processes for cold-start measurements. Retain all failed attempts.
5. Report medians and P95 with sample sizes; use paired differences and uncertainty intervals instead of declaring a winner from one run.

### 54.1 · Native extraction and OCR routing

1. Compare born-digital text-layer extraction, OCR of scans and mixed pages separately.
2. Trace losses across `PDF text → OCR words → layout result → final Markdown`. Do not attribute a Markdown loss to OCR without this trace.
3. Test 200/300/400 dpi only where page classes justify them; measure faint lines, small exponents, decimal points, skew, rotation and large drawings.
4. Measure whether the current weak-page score routes the truly defective pages. Report missed defects, false retries and review coverage.
5. Test selective second-engine reading against always-on comparison. Keep both observations and evaluate false acceptance, not only recovered text.

### 54.2 · OCR and document-parser candidates

Retain Tesseract CPU and the current PP-OCRv5 CUDA route as baselines. Screen candidates by Russian and mixed-language support, engineering tables and formulas, coordinates, offline operation, Windows/Linux feasibility, license, deterministic logging and integration cost.

Priority candidates for small local trials:

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR): compare the existing custom PP-OCRv5 pair with maintained PP-Structure and PaddleOCR-VL routes. PP-OCRv6 and PaddleOCR-VL-1.8 are current candidates, but exact Cyrillic coverage, output fidelity and hardware support must be verified for the selected model rather than inferred from a generic language count.
- [Surya](https://github.com/datalab-to/surya): evaluate current Surya OCR/layout/table output on difficult pages. Its backend, model-weight license and server lifecycle require a separate review before integration.
- A structured parser such as Docling or MinerU may be screened only if the baseline shows that layout/Markdown assembly, rather than OCR itself, is the dominant defect. No broad parser replacement is justified before that localization.

Run detection, recognition and complete document parsing as separate comparisons where the candidate permits it. VLM output requires explicit false-text and unsupported-content checks; fluent Markdown is not evidence of visual correctness.

### 54.3 · Chunking and model input

Current text chunks target 900 characters, split large blocks around 1,800 characters, limit blocks at 2,000 characters and never cross a page boundary. Tables can repeat their header in the searchable lead; titles and section headings are prepended to model input. The configured model limit is 1,024 tokens.

Test one factor at a time:

1. Target sizes around the current value, with token-based limits alongside character-based limits.
2. Last-sentence overlap, no overlap and bounded token overlap.
3. Table rows as `header: value` lines, repeated multirow headers and continuation pages.
4. Title, heading and card-question prefixes independently; measure both benefit and false promotion.
5. Orphan headings, short captions, formulas, footnotes and running headers.
6. Search-only cross-page context with exact page mapping, only if single-page chunks demonstrably lose required evidence.

For every variant record token-length percentiles, truncation, answer-span containment, chunk count, vector storage, retrieval ranks and delivered pages. A smaller average chunk is not inherently better.

### 54.4 · Embedding and reranking models

Keep BGE-M3 and BGE-reranker-v2-m3 as the reference. A new embedding model always requires a separate full vector set; identical dimension does not make models interchangeable.

Screen [Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B](https://github.com/QwenLM/Qwen3-Embedding) as same-size-class multilingual candidates. Their query instructions, pooling, truncation and precision must follow the selected model contract. Other candidates enter only after a documented reason based on local errors.

Compare lexical-only, dense-only, hybrid and reranked routes. Measure candidate generation separately from reranking so that a better reranker cannot hide a missing candidate. Evaluate the cost of a correct answer, not model benchmark scores alone.

### 54.5 · CPU and GPU backends

| Route | Required experiments |
| --- | --- |
| NVIDIA CUDA | Current PyTorch FP16 baseline; batch and sequence-length sweep; FP32/BF16 controls where supported; tokenizer and host-transfer time; ONNX CUDA or TensorRT only after profiling; OOM and concurrent-service tests |
| AMD | Existing DirectML route on Windows; supported ROCm route on Linux when available; provider fallback, memory and numerical/retrieval equivalence |
| Intel | DirectML compatibility baseline; OpenVINO or PyTorch XPU screening on supported hardware; integrated and discrete GPUs reported separately |
| CPU | Current FP32 and optional ONNX INT8; thread count, batch size, P-core/E-core affinity, sustained load, throttling and retrieval equivalence |

The local PC has an Intel Core Ultra 9 275HX, NVIDIA RTX 5080 Laptop and integrated Intel Graphics. CUDA is available through PyTorch; DirectML is not installed in the project environment. An `nvidia-smi` NVML error coexists with working CUDA, so free-VRAM guarding and telemetry need an explicit fallback check before long runs.

DirectML remains a compatibility candidate, but its [current ONNX Runtime documentation](https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html) places it in sustained engineering and directs new Windows deployments toward WinML. Intel routes may also use [OpenVINO](https://docs.openvino.ai/) or supported PyTorch XPU. These are research options, not decisions to rewrite the current backend.

### 54.6 · Index, cache and concurrency

1. Use exact vector search as the correctness reference. Sweep the current IVF-PQ `nprobe` and exact rescoring, then compare IVF-Flat or HNSW only if ANN is a measured bottleneck or quality loss.
2. Measure ANN recall against exact neighbors and final engineering-page recall separately; include selective filters and newly appended vectors.
3. Measure vector-cache hit rate, warm/cold rebuild time and correctness after title, chunk, model or configuration changes.
4. Test one and multiple readers during embedding/OCR, model reload, service restart and GPU memory pressure. Record `busy`, fallback and stale-generation outcomes.
5. Keep the existing load regulator enabled in an additional realistic run; compare it with a controlled fixed-worker benchmark rather than mixing their timings.

### 54.7 · Reliability and rebuild rehearsal

1. Inject damaged files, missing models, full-disk guards, worker timeout, OOM and interruption at every persistence boundary on disposable data.
2. Repeat resume and prove that completed work is neither duplicated nor silently replaced.
3. Verify source hashes, page/chunk/vector counts, orphan records, exact page addresses and active OCR-index generation before and after a candidate switch.
4. Restore a consistent backup and rehearse rollback after a switch.
5. Estimate complete rebuild duration from the stratified validation panel, including indexing, ANN, retries, pauses and manual review. Do not extrapolate from selected OCR crops alone.

## Selection and rebuild gates

A candidate advances only when all applicable gates pass:

1. **Integrity:** no unexplained source change, lost page, ambiguous page address, missing vector or stale generation.
2. **Critical OCR:** no silently accepted wrong sign, value, exponent, unit or identifier in the independent labeled sample; every conflict remains visible. Zero observed errors is not a claim of zero population risk.
3. **Retrieval:** no regression on known first-pair hits; the final independent target remains at least 17/20 first-pair hits, with negative and insufficient-evidence cases reported separately.
4. **Answers:** independent Kimi Work acceptance retains complete answers, zero false claims and no missed labeled contradictions. Direct CLI retrieval is not a substitute.
5. **Performance:** report cold/warm medians and P95 for every stage. Prefer at least 20% higher complete-pipeline throughput for a component replacement unless a measured quality gain justifies the added complexity.
6. **Equivalence:** backend or precision changes pass both vector diagnostics and final retrieval checks. Cosine similarity alone is insufficient.
7. **Reproducibility:** repeated runs are identical or every difference is explained and accepted; failed attempts remain in the denominator.
8. **Recovery:** backup restoration, resume and rollback pass on isolated copies.
9. **Authorization:** the maintainer separately approves the actual full rebuild after reviewing the frozen candidate, evidence, disk/time estimate and unresolved risks.

Use Pareto fronts for quality, throughput, memory, disk and review effort. Do not collapse them into one score before the hard gates are satisfied.

## Execution order and outputs

1. Freeze the panels and run manifests; implement only the missing measurements.
2. Capture the unchanged baseline and publish de-identified stage-level results.
3. Localize the largest quality loss and the largest time cost; they may belong to different stages.
4. Test OCR/routing first, chunking second, embedding/reranking third and backend/ANN changes afterward. Add interaction experiments only for factors with demonstrated effects.
5. Run a representative pilot rebuild from sources on a disposable workspace.
6. Freeze the winning candidate and run untouched independent panels, complete reliability checks and the live answer gate.
7. Deliver a run manifest, raw private JSONL records, metric tables, per-class error catalog, Pareto comparison, rebuild estimate and a go/no-go decision.

## Current status

The protocol, local hardware inspection and [pipeline measurements](../05_Results/STAGE-54-PIPELINE-RESULTS.md) cover known and independent OCR panels, Markdown routes, repeated intake, chunk geometry, fixed-model runtime and a 20-document long pilot. Stage-level embedding profiles and alternating cold commands support explicit local CPU 16-thread / batch-2 and CUDA batch-8 candidates; `9ccb13e` adds the per-process CPU option without changing defaults. A representative source rebuild, sustained-load and other-document runtime validation, AMD and discrete Intel measurements remain open; integrated Intel results must not be presented as discrete-GPU evidence. No model download, DirectML installation, production change or full rebuild has been performed.

[Release plan](RELEASE-0.9.0.md) · [Test methodology](../04_Test_Methodology/README.md) · [Audit index](../README.md)
