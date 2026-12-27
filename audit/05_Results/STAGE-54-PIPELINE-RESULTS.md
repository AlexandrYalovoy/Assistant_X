English | [Русский](STAGE-54-PIPELINE-RESULTS.ru.md)

# Stage 54 · Pipeline baseline measurements

December 26, 2026. Branch `kimi/pipeline-rebuild-qualification`. Product code and the operating library were unchanged during these baseline trials. The [experiment protocol](../02_Improvement_Plans/STAGE-54-PIPELINE.md) defines the wider route; this report covers only source preparation, OCR, Markdown-related inputs, chunk geometry and the currently installed embedding model. It does not evaluate a new RAG model, vector storage or retrieval algorithm.

## Evidence boundaries

The OCR panel is the preserved, visually reviewed set of 20 documents and 93 fields used in earlier tuning. It is a regression set, not an independent accuracy estimate. The intake panel contains four raster PDFs, eight pages and 28 resulting fragments. Chunk measurements use 40 preserved real documents with 2,996 pages. The fixed-model embedding benchmark uses 64 real fragments stratified by token length.

No production rebuild, model download, AMD/Intel DirectML trial or live answer session was performed. No private question, source excerpt or local path is included here.

## OCR quality

The current source reproduced the primary historical regression exactly. The relaxed comparison preserves the earlier normalization of spaces, decimal commas, dashes and explicitly permitted visually identical identifier letters.

| Reading route | CPU exact fields | CUDA exact fields | Correct in at least one engine | CPU/CUDA disagreements |
| --- | ---: | ---: | ---: | ---: |
| Whole pages | 61/93 | 86/93 | 88/93 | 34/93 |
| Explicit crops | 82/93 | 88/93 | 90/93 | 13/93 |

| Field class | Whole CPU | Whole CUDA | Crop CPU | Crop CUDA |
| --- | ---: | ---: | ---: | ---: |
| Tables, 64 | 52 | 62 | 60 | 62 |
| Cable schedules and drawings, 16 | 9 | 16 | 16 | 16 |
| Title blocks, 8 | 0 | 8 | 4 | 8 |
| Formulas, 5 | 0 | 0 | 2 | 2 |

Explicit crops improve both engines and reduce disagreements, but require correct region selection and complete context. Agreement was not wrong in this tuned set; this does not justify automatic acceptance on new documents. The formula route remains unresolved.

## Direct OCR timing

These are direct engine calls on identical rasters. They exclude rendering, Markdown assembly, indexing and answer generation.

| Measure | CPU | CUDA |
| --- | ---: | ---: |
| Whole-page median, s | 1.0418 | 0.1387 |
| Whole-page P95, s | 1.8587 | 0.7804 |
| Sum over 20 pages, s | 24.0807 | 9.3641 |
| First CUDA call, s | — | 6.1686 |
| Median of the following 19 CUDA calls, s | — | 0.1369 |

CUDA is faster on these calls, but the first-call cost and the different quality by page class must remain visible. The crop series took 13.9292 s over 20 documents for the combined review route; it is not directly comparable with a single whole-page engine call.

## Raster-resolution experiment

The test renderer varied its long side while keeping the fields and engines fixed. This is not a direct comparison with the intake hardcoded 300 dpi and weak-page 400 dpi retry. It supports an adaptive-resolution experiment, not an immediate global setting change.

| Long side | CPU correct | CUDA correct | CPU time, s | CUDA warm median, s | Paired interpretation against 2,400 px |
| --- | ---: | ---: | ---: | ---: | --- |
| 1,600 | 56 | 81 | 19.9657 | 0.1341 | CPU: 2 improvements / 7 regressions; CUDA: 0 / 5 |
| 2,400 | 61 | 86 | 24.0807 | 0.1369 | Baseline |
| 3,200 | 72 | 86 | 27.1642 | 0.1422 | CPU: 11 improvements / 0 regressions; CUDA: no correct-field change |
| 4,000 | 72 | 86 | 30.8856 | 0.1464 | No net quality gain over 2,400; higher cost and changed individual predictions |

On this regression set, 3,200 px is the better CPU quality–time point; 4,000 px reaches a plateau. CUDA shows no net quality gain above 2,400 px. Independent documents and the actual intake renderer must confirm this before any configuration change.

## Complete small intake

Three alternating CPU/CUDA-comparison pairs completed successfully. Every run produced four documents, eight pages, 28 fragments and zero missing vectors. All texts were byte-identical within each pair and to the preserved previous run.

| Median over three runs | CPU | CUDA comparison |
| --- | ---: | ---: |
| Intake, s | 43.3421 | 48.4043 |
| Reindex with the fixed embedding model, s | 40.7335 | 12.4758 |
| Metadata and apply, s | 1.0311 | 1.0447 |
| Complete cycle, s | 84.6669 | 61.1859 |
| Pages/min, including process starts and indexing | 5.6693 | 7.8449 |

The complete-cycle reduction from the median CPU to CUDA run is 27.7%. It is mostly an embedding/runtime effect, not an OCR-quality improvement. Intake itself was 11.7% slower in comparison mode, and every final text remained Tesseract.

With two outer workers, two of four eligible pages were checked by CUDA and two returned `busy`. With one worker, CUDA checked all four, but intake took 76.4341 s in the measured run instead of the two-worker comparison median of 48.4043 s. This isolates a coordination defect: parallel outer workers contend for the single per-process GPU worker lease. Reducing concurrency removes the skipped checks but sacrifices too much throughput. A shared coordinator or an explicitly tested bounded-wait route is required.

## Chunk geometry and truncation

No coverage, overlap or page-content errors were found. The current character target does not control every token-dense table or formula block.

| Variant | Chunks | Chunks/page | Median tokens | P95 tokens | Over 1,024 tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current target 900 / limit 2,000 / cut 1,800 | 7,400 | 2.470 | 270 | 681 | 101 (1.365%) |
| Target 600, other current limits | 9,732 | 3.248 | 200 | 600 | 101 |
| Target 1,200, other current limits | 6,213 | 2.074 | 332 | 732 | 101 |
| Cut 1,200, current target/limit | 7,709 | 2.573 | 268 | 643 | 48 |
| Limit 1,200 / cut 1,100 | 8,142 | 2.718 | 265 | 569 | 2 |
| Limit 800 / cut 750 / target 700 | 10,873 | 3.629 | 212 | 419 | 1 |

Changing only the target does not split the long blocks responsible for truncation. Lowering the block limit reduces the excess, but the remaining cases include token-dense table rows that must not be cut arbitrarily. The next candidate needs a token-aware budget with structural exceptions, explicit truncation flags and answer-span checks. Retrieval quality was not measured in this report.

## Fixed BGE-M3 runtime benchmark

The current model remained BGE-M3 with 1,024 dimensions and a 1,024-token input limit. CPU used FP32 and 24 Torch threads; CUDA used FP16 and the pipeline's two feeding threads. Each batch ran three times on the same 64 fragments.

| Batch | CPU median fragments/s | CUDA median fragments/s | CUDA peak allocated memory, GiB |
| --- | ---: | ---: | ---: |
| 8 | 2.134 | 143.954 | 1.269 |
| 16 | 1.643 | 119.103 | 1.449 |
| 32 | 1.156 | 88.002 | 1.808 |
| 64, current default | 0.836 | 60.391 | 2.527 |
| 128 | 0.835 | 60.131 | 2.527 |

Batch 8 was the fastest tested point on the first 64-fragment sample: 2.55 times the CPU throughput and 2.38 times the CUDA throughput of batch 64. CPU/CUDA vectors retained a minimum cosine of 0.9999726 across the comparisons. This is a numerical diagnostic, not a retrieval-equivalence claim.

A separate 128-fragment series tested batches 4, 8, 16 and 64. Batch 4 gave 2.371 fragments/s on CPU and 130.869 on CUDA, while batch 64 gave 1.214 and 77.231 respectively. The best point therefore moved from 8 to 4: batch 4 was 1.95 times faster on CPU and 1.69 times faster on CUDA. This confirms the small-batch direction but not a universal fixed optimum.

The actual cold `embed` command was then run on fresh copies of a current 20-document / 1,522-page database, with 160 selected fragments. Batch 4 took 70.683 s on CPU and 11.960 s on CUDA, against 110.685 and 12.652 s for batch 64. The corresponding speedups are 1.57 and 1.06. The stage profile below tests the respective roles of startup, model execution and database work instead of inferring them from total time.

A second real-command series used 588 fragments from another document in the same current base. Batch 4 took 161.790 s on CPU and 12.440 s on CUDA, against 252.284 and 13.292 s for batch 64. This repeats a 1.56× CPU and 1.07× CUDA improvement. For a pilot on this PC, `--batch 4` is justified as an explicit setting. The global default remains unchanged because other devices and a full-corpus run have not been tested.

### Stage-level profile on the same 588 fragments

Two additional cold real-command repeats per device and batch used fresh database copies and private wrappers around the unchanged product path. The wrappers measured preprocessing, host-to-device transfer, forward, SQLite, vector-cache writes and ANN update separately; CUDA synchronization makes these timings a distinct instrumented series, not a direct replacement for the uninstrumented timings above. All 16 runs completed, used the requested device and stored 588/588 vectors.

| Device | Batch | Complete command, median s | Forward, s | Model load, s | Useful / padded tokens | CUDA peak, GiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CPU | 2 | 181.325 | 172.154 | 6.343 | 93.15% | — |
| CPU | 4 | 185.703 | 177.209 | 6.394 | 86.76% | — |
| CPU | 8 | 196.673 | 188.093 | 6.197 | 80.61% | — |
| CPU | 64 | 270.758 | 262.696 | 5.994 | 58.61% | — |
| CUDA | 2 | 14.069 | 4.345 | 6.136 | 93.15% | 1.134 |
| CUDA | 4 | 12.969 | 3.815 | 5.659 | 86.76% | 1.179 |
| CUDA | 8 | 12.893 | 3.785 | 5.793 | 80.61% | 1.278 |
| CUDA | 64 | 14.138 | 5.036 | 5.837 | 58.61% | 2.527 |

The same 151,305 actual tokens produced 162,432 / 174,392 / 187,704 / 258,136 padded tokens at batch 2 / 4 / 8 / 64. CPU forward consumed 1.002–1.060 s per 1,000 padded tokens across the four batches, so its near-total forward dominance and reduced padding explain the small-batch result. CUDA became more efficient per padded token as batch grew (0.02675 s at 2 versus 0.01951 s at 64), but the increasing padded volume outweighed that unit efficiency beyond batch 4–8.

Model loading accounted for 41.3–45.0% of complete CUDA wall time. SQLite totaled only 0.010–0.059 s; cache writes and the small-base ANN update were also below 0.03 s. The earlier database-cost hypothesis is therefore rejected for this selection, without extending that conclusion to a full corpus with a trained ANN. CUDA batches 4 and 8 differed by only 0.076 s in median complete time and are practically indistinguishable at two repeats. CPU batch 2 was fastest in this instrumented series, but by only 2.4% over batch 4. The minimum vector cosine to the first same-device run was 0.9998681. All 16 arrays had shape 588×1,024 and finite values; norms ranged from 0.9997560 to 1.0004802, and the minimum matched-batch CPU/CUDA cosine was 0.9998839. This remains integrity and numerical diagnostics, not retrieval-quality evidence.

A separate uninstrumented control then ran three warm `encode` repeats of every batch on one loaded model per device. CPU medians were 175.764 / 176.793 / 191.195 / 270.538 s for batch 2 / 4 / 8 / 64: batch 2 gained only 0.58% over 4, while both were about 1.53–1.54 times faster than 64. CUDA medians were 3.805 / 3.070 / 2.959 / 3.894 s: batch 8 was 3.6% faster than 4 and 1.316 times faster than 64. Every same-batch CPU repeat produced byte-identical vector hashes. The local pilot candidate is therefore explicit `--batch 4` on CPU and `--batch 8` on CUDA; batch 2 remains an equivalent CPU choice without a demonstrated practical gain. Defaults remain unchanged pending broader hardware/data coverage.

The CPU-thread control at batch 2 measured 8 / 12 / 16 / 20 / 24 Torch intraop threads. Median direct-encode times were 205.009 / 149.586 / 122.254 / 126.840 / 175.765 s, respectively. Sixteen threads were fastest: 1.438 times the 24-thread throughput. Same-setting repeats retained byte-identical hashes. Cross-setting hashes differed, but the minimum cosine to the 24-thread vectors was 0.99999988 and the largest absolute component difference was 4.73×10⁻⁶. This supports an explicit 16-thread CPU option, not a global-default change.

The three-repeat interaction at 16 threads measured 143.759 / 138.749 / 145.345 s for batch 1 / 2 / 4, making batch 2 the local candidate. Absolute batch-2 time exceeded the earlier 16-thread sweep result of 122.254 s despite identical inputs and vector hashes, demonstrating cross-series drift. The 1.438× figure therefore belongs to the original sweep only; an alternating real-command pair at 16 and 24 threads must establish the practical gain.

Commit `9ccb13e` adds the explicit `--cpu-threads N` option without changing defaults. Two alternating cold real-command repeats at batch 2 gave 190.852 / 199.304 s with 24 threads and 154.747 / 149.913 s with 16. Median complete time fell from 195.078 to 152.330 s: 1.281× throughput and 21.9% less time. Every run stored 588/588 vectors; same-setting hashes were byte-identical, and the minimum cosine to the previous real CPU batch-4 output was 0.99999988. The measured local pilot command is therefore `embed --cpu --cpu-threads 16 --batch 2`; the CUDA candidate is `--batch 8`. These are explicit per-run choices on this PC, not new defaults, full-corpus acceptance or retrieval-quality evidence.

### Twenty-document sustained validation

The final runtime comparison covered all 3,379 fragments of all 20 documents in the frozen base, with no preexisting vectors. Two fresh cold commands per configuration alternated default/candidate order between repeats. All eight runs completed with 3,379/3,379 vectors, 20 document codes and finite 3,379×1,024 arrays; same-setting repeats were byte-identical.

| Device | Default | Candidate | Default repeats, s | Candidate repeats, s | Median speedup | Time reduction |
| --- | --- | --- | --- | --- | ---: | ---: |
| CPU | batch 64, default 24 threads | 16 threads, batch 2 | 1,924.646 / 1,840.550 | 1,116.857 / 1,097.299 | 1.701× | 41.2% |
| CUDA | batch 64 | batch 8 | 38.919 / 38.509 | 32.863 / 33.566 | 1.166× | 14.2% |

Median complete time was 1,882.598 versus 1,107.078 s on CPU and 38.714 versus 33.214 s on CUDA. Every paired repeat retained the candidate win: CPU speedups were 1.723 / 1.677, CUDA 1.184 / 1.147. Relative two-run ranges were 4.47% and 1.77% for CPU default/candidate, and 1.06% / 2.11% for CUDA.

Minimum candidate cosine to the first same-device default was 0.99999988 on CPU and 0.99970436 on CUDA. Matched CPU/CUDA arrays retained mean cosine 0.99999791, minimum 0.99970496 and maximum absolute component difference 0.00341797. These are integrity and numerical diagnostics, not retrieval-quality evidence. This validates the explicit candidates on a sustained 20-document workload and admits them to an isolated representative rebuild pilot. It does not establish full-corpus throughput, trained-ANN cost, other-hardware performance or a new global default.

## Independent OCR panel

A separate 45-document panel had been visually reviewed for retrieval but not used for OCR tuning. It measures target-phrase availability after whole-page recognition, not exact cell/unit binding.

| Long side | CPU phrases | CUDA phrases | CPU mean token coverage | CUDA mean token coverage |
| --- | ---: | ---: | ---: | ---: |
| 2,400 px | 25/45 | 35/45 | 0.8974 | 0.9670 |
| 3,200 px | 23/45 | 32/45 | 0.8898 | 0.9658 |

At 3,200 px there were no improvements and two CPU / three CUDA regressions. The regression-set gain therefore did not transfer. A secondary compact comparison that ignores whitespace and punctuation found 27 CPU / 37 CUDA targets at 2,400 and 25 / 35 at 3,200; the direction did not change. On 33 ordinary documents the 2,400-pixel route found 23 phrases on CPU and 24 on CUDA; on 12 drawings it found 2 on CPU and 11 on CUDA. This supports selective GPU reading of drawings and rejects a global resolution increase.

## Current Markdown route

The same 45 target pages were processed through the current PDF-to-Markdown route with the verified Tesseract hook. The direct CPU-only OCR panel found 25 target phrases; the full 300-dpi route found 36. Thirteen targets were recovered through the complete route, while two direct CPU matches were lost. Native text and different OCR routing contribute to this difference, so it is not a pure layout-ablation measurement.

The 400-dpi variant also found 36 phrases, with no improvements or regressions against 300 dpi. A secondary compact normalization found 40/40 at both settings and showed that two apparent losses included whitespace/soft-hyphen differences rather than missing content. Total time was 383.399 s at 300 and 388.255 s at 400. Ordinary pages took 29.349 / 30.132 s, while drawings took 354.050 / 358.122 s. There is no evidence for a global 400-dpi setting; the drawing/layout path dominates this selected panel.

## Working form of the conveyor

The evidence supports a routed conveyor rather than one engine for every page:

1. Preserve valid native text without unnecessary OCR.
2. Keep the ordinary CPU OCR path and measure its actual rendering/retry settings.
3. Use page- and region-level second-engine reading for difficult tables, drawings, stamps and faint scans; retain both observations.
4. Keep formulas and ambiguous identifiers in explicit review when exact structure is not established.
5. Coordinate GPU work across outer workers so that parallel intake cannot silently skip accelerator checks.
6. Measure model tokens during chunking, preserve table-row integrity and flag every actual truncation.
7. Tune the fixed embedding runtime only after a larger paired benchmark; model and storage selection remain a separate future work package.

## Bounded-wait candidate

Commit `4ccb89a` replaces immediate `busy` on the shared OCR lease with a 90-second bounded wait; `07938fa` adds failure logging and `27d3f54` covers it with a test. Six candidate runs retained byte-identical texts and had no `busy` outcome. Five checked all four eligible pages; one earlier run had two `unavailable_or_invalid` results before the additional logging was present. The three later diagnostic runs all checked 4/4.

Across all six candidates, median intake was 52.194 s and the complete cycle was 66.020 s, compared with the previous 48.404 and 61.186 s. The measured overhead is therefore about 7.8% for intake and 7.9% for the complete cycle, while accelerator coverage improved. The transient failure remains unresolved and the candidate is not yet accepted for long runs.

## Long-load result and recovery candidate

The full 20-document / 1,522-page pilot completed on both routes with identical texts. CPU took 1,002.199 s (91.12 pages/min). The initial bounded-wait CUDA comparison took 1,344.322 s (67.93 pages/min), 34.1% slower. Of 477 eligible pages, CUDA checked 292; 169 returned `unavailable_or_invalid` and five timed out. A logged `MemoryError` was followed by repeated worker `OSError` and lease failures. The 90-second candidate therefore failed the reliability gate despite preserving final text.

Commit `5121e5c` adds one worker restart, a bounded 900-second lease wait and a lower-detection retry after a memory failure. Focused synthetic tests passed 48 checks. Three subsequent small intake runs all checked 4/4 pages, retained texts and had no `busy`; their median complete cycle was 54.121 s, compared with 61.186 s for the original comparison route. Acceptance still requires another full pilot; no production use is authorized by these tests.

## Full recovery and selective comparison

The complete recovery candidate then checked 477/477 eligible pages with no `unavailable_or_invalid` or `timeout`, retaining identical texts. It took 1,937.708 s, or 1.93 times the CPU baseline. Reliability improved, but full comparison is not a throughput optimization.

Commit `ad5c1a9` adds selective whole-page comparison: strong CPU pages are not sent to the second engine. The selective full pilot checked 86 pages and skipped 391, with no worker errors and identical texts. It took 1,290.718 s: 33.4% faster than full recovery, but still 28.8% slower than CPU. This supports the selective mechanism, not a claim of superiority over the ordinary route. A persistent shared GPU service is the next architectural candidate to reduce repeated model loading and process coordination.

## Verification

The final fast project check passed 2,476 tests, skipped 3 and deselected 11 in 465.36 s. Ruff and formatting passed for 397 tracked Python files. This verifies the candidate code package, not independent content quality, other hardware or a production rebuild.

## Open gates

- Freeze a new independent OCR panel and verify Markdown assembly, not only direct engine output.
- Test the GPU coordination correction on the repeated raster intake and on longer documents.
- Use the explicit CPU 16-thread / batch-2 and CUDA batch-8 candidates in an isolated representative source-to-index pilot; full-corpus scaling, trained-ANN cost, other hardware and any default change remain separate gates.
- Test the actual adaptive-resolution route inside intake, including 300/400 dpi retries and Markdown losses.
- Evaluate chunk candidates against answer spans and, in the separate future RAG work, retrieval and storage quality.
- Run a representative source-to-index pilot before requesting approval for a full rebuild.

[Protocol](../02_Improvement_Plans/STAGE-54-PIPELINE.md) · [Results index](README.md) · [Audit index](../README.md)
