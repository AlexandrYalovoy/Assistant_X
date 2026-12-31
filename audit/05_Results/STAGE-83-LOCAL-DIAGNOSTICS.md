English | [Русский](STAGE-83-LOCAL-DIAGNOSTICS.ru.md)

# Stage 83 · Local diagnostics and one targeted text repair

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 82](STAGE-82-RELEASE-0-9-1.md). No new model conversations, full rebuild or push were performed.

## Decision

**A full rebuild is not justified. The active index has no structural errors or input drift. Only one clean missing text was applied and verified; the other candidates remain for targeted review.**

## 1. Diagnostics

- `check --all`: 4,688 cards, **0 errors, 56 warnings**; 24 documents have mostly blank pages and 32 contain lost symbols.
- `check --ocr-queue`: 7,671 documents and 370,936 pages; `stale=false`, `pending=false`, and 32 parts have no indexed pages. Broad queue flags are review candidates, not confirmed OCR defects.
- `build --plan`: no blockers or errors; active inputs and planned inputs agree, with zero added, changed, removed or shortened documents. The planned operation would rebuild identical content and switch only after embeddings.
- Temporary-file cleanup freed about 45 GB. A 56 KB remainder is protected by ACL and was left untouched.

## 2. Missing-page review and dry run

The 32 empty text references comprise 28 one-page `pdf_text` parts and four scans. A local `redo --fill --dry-run` changed nothing and produced seven candidates. Twenty-five pages yielded no words.

Content review accepted only `N-00649-85`, which contains the exact sheet designation. Six other candidates contain garbled technical labels and were not applied. This dry run is not evidence that all seven texts are fit for engineering answers.

## 3. Applied repair and verification

`N-00649-85` was applied from the reviewed dry-run result. Incremental build updated one text and one page, producing three fragments. Embedding computed one fragment and reused two from cache; the resulting index has 1,109,142 vectors. The card now points to the text, and a local search returns the correct PDF page 1. Doctor reports `ok=true` with no problems.

Next is targeted improvement of the six rejected readings and the remaining warnings, not a full rebuild.

[Stage 82](STAGE-82-RELEASE-0-9-1.md) · [Results index](README.md) · [Audit index](../README.md)
