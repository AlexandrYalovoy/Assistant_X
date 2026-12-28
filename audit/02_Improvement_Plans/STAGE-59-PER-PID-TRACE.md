English | [Русский](STAGE-59-PER-PID-TRACE.ru.md)

# Stage 59 · Per-PID tracing of the second stall

28 December 2026. Base: `8257281` on `kimi/pipeline-rebuild-qualification`; latest fix `77a6419`. Continues [stage 58](../05_Results/STAGE-58-REVIEW-STALL.md). The operating library and defaults remain unchanged.

## Plan

1. Write each process stack to a separate PID file with an initial command-line snapshot and recurring `faulthandler`.
2. Record OCR lease acquisition/release and GPU send/close boundaries through a private diagnostic wrapper, without changing the product.
3. Repeat a small set of known problematic documents, including the last one, with four workers. If it does not reproduce the stall, expand only with tracing already enabled.
4. Separate remaining OCR, `assemble_md`, metadata and shutdown. Change product code only for a demonstrated cause and with a regression test.
5. Preserve the one-worker workaround and the multi-worker review prohibition until acceptance.

## Boundary

All traces are private and remain outside Git. A full rebuild is not authorized. No stall in the small panel does not prove the full panel is fixed.
