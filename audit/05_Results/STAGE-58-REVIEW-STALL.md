English | [Русский](STAGE-58-REVIEW-STALL.ru.md)

# Stage 58 · Localizing the review-worker stall

28 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 57](STAGE-57-FULL-CORPUS.md). All probes and panels were isolated; the operating library, `main`, defaults and installed applications were unchanged.

## Decision

**The main wait is localized to the GPU lease rather than individual page content. Missing route closure after re-OCR is fixed, but not every delay is eliminated: the next run stalled again on its last document. Multi-process `cuda-review` remains `no-go`; one-worker recovery works.**

For further diagnosis, `77a6419` contains the tested lease closure. For practical review, use one outer worker or disable review. A full rebuild is not authorized.

## 1. Page probes

Four selected cases — two empty pages, conversion fallback and unseen scan/empty — ran in separate processes with a new machine lock and `faulthandler`.

| Measure | Result |
| --- | ---: |
| Completed | 4/4 |
| Timeouts | 0 |
| Time range | 0.845–1.112 s |
| GPU calls in these probes | None recorded |
| Source-copy changes | None |

The images and source-page types alone do not explain the stall. The defect is in coordination/lifecycle of long-lived workers.

## 2. Traced long run

A separate `sitecustomize` with `faulthandler` was added only to the isolated process. No product code was changed by tracing.

The run completed **without manual interruption** in 2,950.278 s, with 20/20 documents and 1,522 pages. It recorded 49 diagnostic stacks, 37 containing `acquire_lease`. A clean path for one delayed case is:

`reocr_empty.run → cuda_route.request → Worker.__init__ → acquire_lease`.

This demonstrates waiting for the GPU lease. Long route ownership and repeated waits create a queue even when the process eventually completes. More retries or repeated image reading are not the solution.

| Traced-run measure | Result |
| --- | ---: |
| Strict / relaxed fields | 73 / 83 |
| CUDA / Tesseract | 422 / 79 |
| Unverified pages | 402 |
| Reasons | 18 insufficient_evidence, 1 timeout, 31 unavailable_or_invalid, 29 orientation_or_retry |

The 93-field result is preserved, but hundreds of unverified GPU pages need separate visual acceptance. Almost 49 minutes is not an optimal pipeline.

## 3. Lease-closure fix

`convert_md` closed the route, while `reocr_empty` did not. Commit `77a6419` adds `cuda_route.close()` in `finally` after re-OCR and a test proving release on both calls. Focused checks: 45 tests, with Ruff and formatting passed.

This removes a concrete lifecycle leak but is not proven to fix the entire queue.

## 4. Repeat after the fix

The new panel reached 19/20 documents / 1,462 pages without manual interruption. The last document reached 57/60 pages and then failed to finish. No GPU worker existed at that point, leaving a second, not yet localized end-of-processing area.

After bounded observation, the isolated tree was stopped. One-worker `--resume` completed 20/20 in 245.164 s. Final fields remained 73/83 and sources were unchanged.

| Comparison | Result |
| --- | --- |
| Texts matching the traced run | 17/20 |
| Same fields for every document | 20/20 |
| Final reasons after recovery | 21 insufficient_evidence, 23 orientation_or_retry; no timeout/unavailable in the final summary |
| Uninterrupted multi-worker mode | **Not accepted** |
| One-worker recovery | **Passed** |

Text changes between repeats without field changes do not prove determinism. They must be considered for a full rebuild and checked on a visual panel.

## 5. Final gates

| Gate | Status |
| --- | --- |
| Lease localization | Confirmed by stacks |
| Route closure after re-OCR | Fixed and tested |
| Complete panel after recovery | 20/20, 1,522 pages, 73/83 fields |
| Uninterrupted multi-worker review | **No-go: a second stall remains after the fix** |
| One outer worker | Tested workaround |
| Full retrieval corpus | Accepted at stage 57 and unaffected by this diagnosis |
| Independent live answers | Not run |
| Full rebuild | **Not authorized** |

The next stage must capture per-PID stacks for the last document and separate remaining OCR, `assemble_md`, metadata and worker shutdown. Until then, do not expand the GPU mode or rebuild the operating base.

The independent validator confirmed page probes, stacks, recovery, field coverage and output boundaries.

## 6. Package verification

Focused fix checks: 45 tests; documentation/privacy/audit regressions: 211 tests. The first full run had 2,510 passes and one fresh-checkout failure because the new report was not yet tracked. After committing the documents, the repeated full control passed **2,516 tests, 3 skipped, 11 deselected in 397.64 s**; Ruff and formatting passed for 397 files. The initial failure is preserved locally and is not presented as a product defect.

[Protocol](../02_Improvement_Plans/STAGE-58-REVIEW-STALL.md) · [Stage 57](STAGE-57-FULL-CORPUS.md) · [Results index](README.md) · [Audit index](../README.md)
