English | [Русский](STAGE-58-REVIEW-STALL.ru.md)

# Stage 58 · Localizing the review-worker stall

28 December 2026. Base: `8131c27` on `kimi/pipeline-rebuild-qualification`; candidate `b046655`. Continues [stage 57](../05_Results/STAGE-57-FULL-CORPUS.md). Only new isolated probes; the operating library and defaults remain unchanged.

## Plan

1. Identify empty, unseen-scan, conversion-fallback and combined pages.
2. Run each in a separate process with a new machine lock and automatic `faulthandler` after the limit. Preserve stdout/stderr, timing, return code and stack.
3. Separate lease waiting, GPU request, CPU retry and layout/assembly. Do not change code before factual localization.
4. If the cause is found, add a minimal regression test and repeat the problematic pair without manual interruption. Otherwise preserve the one-worker workaround and the multi-process review `no-go`.

## Boundary

Probe pages do not modify source work copies or indexes. A full rebuild is not authorized. Public reports contain no private names, paths, raw questions or source excerpts.
