English | [Русский](STAGE-56-QUALITY-BLOCKERS.ru.md)

# Stage 56 · Closing rebuild quality blockers

28 December 2026. Base: `3ccea8f` on `kimi/pipeline-rebuild-qualification`. Continues [stage 55](../05_Results/STAGE-55-REBUILD-RAG.md). All trials are isolated; `main`, the operating library, defaults and installed applications remain unchanged.

## Tasks and acceptance

1. **Graphic-part variant.** The shared answer context must reject a page whose title has the same part code but an explicitly different graphic-part number. An unconfirmed requested variant becomes `leads_only`; the correct variant remains available. Check fast/balanced/deep, zero unprotected graphical controls and no lost positive hits.
2. **Rotated table.** Run one document through the existing `cuda-review`, compare four reviewed fields against the preserved CPU intake and direct GPU reading. Require 4/4 relaxed fields, explicit `ocr_unverified` and an unchanged source. One document does not prove generalization.
3. **Selectivity.** Only if `cuda-review` recovers the fields, assess a weak-only route on copies. Do not enable it globally or change the default without the complete panel.
4. **Repeated acceptance.** Repeat the four-cell regression and focused/full tests. Keep operational, retrieval, OCR and live-answer gates separate.

## Decision boundary

Fixing one fallback defect and recovering one page do not authorize a full rebuild. The previous 60/final-20, full corpus/ANN and separate maintainer approval remain required after review.
