English | [Русский](STAGE-85-OCR-SIX-REVIEW.ru.md)

# Stage 85 · Review of six rejected OCR pages

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 84](STAGE-84-INTAKE-EXPANSION.md). No new model conversations, index mutations, full rebuild or push were performed.

## Decision

**No alternative OCR result was good enough to apply. The active library remains unchanged. The six pages need better scans, an available GPU OCR route or manual review, not automatic insertion of garbled text.**

## 1. Branch and data safety

The active workspace is outside Git and reports `ok=true` with no problems. Intake results are present independently of the current branch. Code changes remain committed in `51690eb` and `0f6d1d9`; switching branches cannot remove them unless those commits are discarded.

## 2. Local attempts

- Two full-page candidates completed, while four pages exceeded the full-page limit.
- All 24 quadrant attempts produced candidates; four required additional review.
- Vocabulary scoring rejected every quadrant result: scores fell from 86.1–91.5 to 58.7–66.9 and unknown-word share rose to 26.7–32.5 %.
- A high-resolution strip test on `N-00649-79` scored 48.2 versus 91.5 for the existing dry-run text and was rejected as worse.
- No CUDA-capable device is available, so the optional PP-OCR GPU route was not attempted and no models were downloaded.

## 3. Boundary

The six rejected files are not suitable for engineering answers in their current OCR form. No text, card, vector or base was changed and no incremental build was needed. Keep the previous state rather than inserting errors into search.

[Stage 84](STAGE-84-INTAKE-EXPANSION.md) · [Results index](README.md) · [Audit index](../README.md)
