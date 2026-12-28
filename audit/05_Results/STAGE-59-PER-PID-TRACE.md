English | [Русский](STAGE-59-PER-PID-TRACE.ru.md)

# Stage 59 · Per-PID tracing of the second stall

28 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 58](STAGE-58-REVIEW-STALL.md). Tested code `77a6419` includes GPU lease closure after re-OCR. The operating library, `main`, defaults and installed applications were unchanged.

## Decision

**The lease fix passed a new full instrumented panel without manual interruption. Isolated multi-worker review is admitted on this panel; universal and operating acceptance are not claimed.**

The next isolated candidate is `77a6419`. CPU remains the default. A full rebuild requires separate authorization, visual review of GPU pages and independent live answers.

## 1. Diagnostic method

A private `sitecustomize` creates a separate PID log and records:

- process start/exit and recurring 60-second `faulthandler` stacks;
- lease wait start/end;
- lease acquisition and actual release;
- every GPU send start, success or error;
- GPU-worker close start/end.

No product file was changed by this instrumentation. Events contain only technical identifiers and remain outside Git.

## 2. Selected panels

The first selection mistakenly mixed case numbers with TIDs and was unsuitable for the long documents. It is preserved as a selection error, not negative evidence.

The correct four-long-document panel contains 611 pages and completed in 678.870 s without interruption. Its fields were preserved. It did not reproduce the final stall, so a full panel with tracing already enabled was required.

## 3. Full panel after the fix

| Measure | Result |
| --- | ---: |
| Documents / pages | 20/20 / 1 522 |
| Time without manual interruption | 1 244.593 s |
| Strict / relaxed fields | 73 / 83 |
| Change from CPU | +4 / +4 only on the target table; no losses |
| CUDA / Tesseract | 456 / 45 |
| Unverified GPU pages | 406 |
| Reasons | 21 insufficient_evidence, 24 orientation_or_retry |
| Texts matching the previous traced panel | 18/20; every document's field results matched |

### Per-PID events

| Check | Result |
| --- | ---: |
| Processes with complete start/exit traces | 5/5 |
| Lease waits | 44 |
| Lease acquisitions / releases | 44 / 44 |
| Open waits | 0 |
| Maximum wait | 127.484 s |
| Waits above 900 s | 0 |
| GPU-worker closes | 44/44 |
| GPU sends | 511 = 506 successful + 5 OSError |
| Recurring diagnostic stacks | 100, without stopping the process |

All five OSError events are included in the GPU-call balance; successful completion does not mean no errors occurred. Recurring stacks show waits longer than 60 s but are not defects by themselves.

## 4. Timing comparison

The previous traced run before the fix took 2,950.278 s, versus 1,244.593 s now. Observed time is 57.8% lower, but this is not an alternating pair under identical background load. No universal speedup is claimed. The important result is completion without interruption and balanced lease/worker events.

## 5. Final gates

| Gate | Status |
| --- | --- |
| Per-PID localization | Complete |
| Lease closure after re-OCR | `77a6419`, focused tests passed |
| Full multi-worker panel after the fix | Passed once without interruption |
| Fields and sources | 73/83, no losses, sources unchanged |
| Visual acceptance of 406 unverified GPU pages | Not performed |
| Independent live answers | Not run |
| Full corpus/ANN | Stage-57 result preserved |
| Operating-library full rebuild | **Not authorized** |

The next stage should verify a representative visual panel of GPU pages and independent answers. Production review still requires an explicit mode choice; nothing becomes default automatically.

The independent validator confirmed coverage, fields, lease/GPU/worker event balance and no open waits. Full control after `77a6419`: **2,516 tests, 3 skipped, 11 deselected in 397.64 s**. No product code changed in this stage.

[Protocol](../02_Improvement_Plans/STAGE-59-PER-PID-TRACE.md) · [Stage 58](STAGE-58-REVIEW-STALL.md) · [Results index](README.md) · [Audit index](../README.md)
