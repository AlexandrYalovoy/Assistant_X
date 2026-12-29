English | [Русский](STAGE-62-REVIEW-DETERMINISM.ru.md)

# Stage 62 · Review-text reproducibility

28 December 2026. Base: `28a51a3` on `kimi/pipeline-rebuild-qualification`; current code `b187ed2`. Continues [stage 61](../05_Results/STAGE-61-UNVERIFIED-CONTRACT.md). The installed application is not updated; the operating library and defaults remain unchanged.

## Cause

Although the 93 fields are stable, individual texts differ between runs. A full rebuild needs to know whether the difference comes from GPU inference, CPU retry, fallback, the text layer or assembly.

## Plan

1. Compare four preserved panels by identical source hashes, page by page, without overwriting previous files.
2. Link every difference to source/flags, selected engine, rotation, error and retry; do not infer causality from association alone.
3. Separate harmless normalization from added/lost numbers and structure. Keep private examples outside Git.
4. Add a minimal regression test only for a demonstrated defect; otherwise preserve the determinism limit and the prohibition on automatic acceptance of unverified text.
5. Do not run a full rebuild or substitute direct text comparisons for independent live acceptance.
