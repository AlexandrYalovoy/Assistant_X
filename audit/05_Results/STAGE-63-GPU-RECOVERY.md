English | [Русский](STAGE-63-GPU-RECOVERY.ru.md)

# Stage 63 · Controlled GPU-failure recovery

29 December 2026. Branch `kimi/pipeline-rebuild-qualification`; protocol `c9b69a0`. Continues [stage 62](STAGE-62-REVIEW-DETERMINISM.md). Product code and defaults are unchanged. The operating library was not rebuilt.

## Decision

**The frozen recovery matrix passed: 36/36 calls selected CUDA, all 36 transcripts are repeatable, and every transcript matches the preserved raw GPU cache for the same page. No product fix is justified by this experiment.**

The result is limited to six pages and controlled fresh, sequential and four-process calls. Earlier full-panel transient failures remain historical evidence; this matrix neither reproduces their whole-document cause nor lifts the visual or rebuild `no-go`.

## 1. Final matrix

The exact prepared PDF inputs and complete Tesseract environment were used. The parent held the same heavy-lock path and inherited token as real intake.

| Measure | Result |
| --- | ---: |
| Frozen pages | 6 |
| Fresh / sequential / stress calls | 18 / 6 / 12 |
| Completed calls | **36/36** |
| CUDA selections | **36** |
| Failed processes / timeouts | **0 / 0** |
| Lease acquire/release | **30/30** |
| Worker close start/end | **30/30** |
| GPU send start/end | **36/36** |
| Process start/exit | **30/30** |
| New debug errors | **0** |

All six pages have one GPU transcript hash across six calls. All 36 new GPU transcripts also match the earlier raw GPU cache observations: **6/6 page groups match**, with no substituted assembled or CPU text.

## 2. Diagnostic iterations and the busy result

Two early harnesses were rejected: one lacked `TESSDATA_PREFIX` before OCR; the next used direct rather than prepared PDF inputs and lacked the executable fallback variable. Their outputs are preserved and are not acceptance evidence.

The third exact-input matrix completed 36/36 calls but produced four `busy` fallbacks. Its outer and inner heavy locks had different paths and tokens, unlike real intake. The final matrix inherited one matching lock/token and produced zero `busy`; therefore those four results are a harness artifact, not a demonstrated product defect.

## 3. Boundaries

- Reproducibility is not visual correctness: stage 60 remains `no-go` for automatic acceptance of unverified GPU pages.
- No NVML telemetry was available; memory conclusions rely only on recorded exceptions, none of which occurred in the final matrix.
- Clean frozen reruns do not erase previous `MemoryError`, `AcceleratorError`, `RuntimeError`, `OSError` or timeout events on full panels.
- Focused routing and page-metadata tests passed: **36 tests**. Independent validators checked matrix completeness, source hashes, output hashes, event balances and previous-cache identity.
- No full rebuild, model/storage change, default change or live-answer acceptance was performed.

## 4. Next gate

The installed plugin version is confirmed. Run fresh independent Kimi Work questions and grade whether the assistant follows `next_action`, reads originals and avoids presenting unconfirmed values as verified. Keep this separate from OCR route measurements.

[Protocol](../02_Improvement_Plans/STAGE-63-GPU-RECOVERY.md) · [Stage 62](STAGE-62-REVIEW-DETERMINISM.md) · [Results index](README.md) · [Audit index](../README.md)
