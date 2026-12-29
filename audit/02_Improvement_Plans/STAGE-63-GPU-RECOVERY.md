English | [Русский](STAGE-63-GPU-RECOVERY.ru.md)

# Stage 63 · Controlled GPU-failure recovery

29 December 2026. Base: `788a9cb` on `kimi/pipeline-rebuild-qualification`. Continues [stage 62](../05_Results/STAGE-62-REVIEW-DETERMINISM.md). The installed plugin version is confirmed as `0.1.0+local.20261229-190209`. The operating library and defaults remain unchanged.

## Cause

Stage 62 localized all 22 unstable pages to route switching. Debug logs contain memory, accelerator, runtime, transport and timeout failures, but isolated completion does not explain whether a frozen page fails again or recovery restores the same GPU text.

## Frozen experiment

Use six affected pages: four with recorded inference/unavailable failures and two orientation/fallback controls. Verify every source hash before OCR. Run the actual `ocr_page.exec_ocr(..., force_review=True)` route on isolated copies, 36 calls in total:

1. Three fresh-process repetitions of each page: 18 calls.
2. One same-process sequence per affected document: 6 calls.
3. Two four-process rounds with a shared CUDA lease: 12 calls.

Record selected engine, reason, output hashes, errors, retries, worker restarts, elapsed time and per-PID lease events. Keep raw texts and paths private. NVML is unavailable in this environment; do not substitute it with inferred memory measurements.

## Acceptance and limits

- Require bounded completion, preserved sources, readable outputs and balanced lease acquire/release events.
- Separate repeated page-linked failure from transient failure and CPU orientation/retry selection.
- Compare repeated GPU transcripts byte-for-byte; do not treat equality as visual correctness.
- Add a minimal product regression only for a reproduced defect. Preserve CPU fallback and `ocr_unverified`.
- Do not run a full rebuild, change defaults or claim independent live-answer acceptance from this OCR experiment.
