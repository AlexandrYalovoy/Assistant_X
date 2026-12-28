English | [Русский](STAGE-60-VISUAL-ACCEPTANCE.ru.md)

# Stage 60 · Visual acceptance of GPU pages

28 December 2026. Base: `f21c4e5` on `kimi/pipeline-rebuild-qualification`; candidate `77a6419`. Continues [stage 59](../05_Results/STAGE-59-PER-PID-TRACE.md). The operating library and defaults remain unchanged.

## Plan

1. Freeze a stratified sample of the 406 `ocr_unverified` pages: all four target pages, systematic documents, tables, formulas, garbled text, rotations and low scores.
2. Preserve the actual GPU/final Markdown for each page, source/image hashes, rotation, flags and OCR score.
3. Grade exact numbers/identifiers separately from meaning, tables and layout against the image: `supported`, `minor`, `major`, `unreadable`. Do not infer correctness merely from matching the old key.
4. Record omissions and false values separately from harmless formatting differences. Do not generalize the sample to the whole GPU corpus without stating its limits.
5. Do not change product code before analysing observed defects. A full rebuild is not authorized; independent live answers are the next gate.

## Acceptance

Freeze the sample before visual reading. Images stay below 3 MB and sources are never overwritten. The public report is bilingual and contains no private names, paths, raw questions or source excerpts.
