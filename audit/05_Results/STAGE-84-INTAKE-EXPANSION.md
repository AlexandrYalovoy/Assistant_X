English | [Русский](STAGE-84-INTAKE-EXPANSION.ru.md)

# Stage 84 · Intake of new engineering documents

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 83](STAGE-83-LOCAL-DIAGNOSTICS.md). No new model conversations, full rebuild or push were performed.

## Decision

**The new archive was processed and applied: 375 documents were added or updated. The active base is current and the new documents are searchable. A transaction-verification defect found during apply was fixed and covered by a regression test.**

## 1. Intake and metadata

- One archive produced 497 files: 457 texts obtained, 37 duplicates, three spreadsheets set aside and zero processing errors.
- Conservative metadata resolution kept uncertain similar documents apart, excluded 82 duplicates and accepted 375 documents.
- Sixteen newer editions replace older ones; old originals, cards and texts were moved aside, not deleted. Fourteen other-version links were recorded.
- Non-English cards carry deferred English metadata rather than invented translations.
- Build updated 375 texts and 14,956 pages. Embeddings finished with **1,149,226 vectors**.

## 2. Apply interruption and fix

The first apply stopped on five cards whose only change was an expected `other_versions` link. Commit `51690eb fix(intake): accept linked versions in apply verification` teaches output verification to compare the staged card plus the expected link while rejecting every other change. The focused suite passes **8 tests**, including the new positive and negative checks. The subsequent full fast project check completes **2,711 passed, 3 skipped, 11 deselected**.

The resumed transaction completed: 513 moves and 375 cards. No staged file was moved again.

## 3. Verification and next work

- Doctor reports `ok=true` and no problems; OCR status has `stale=false` and `pending=false`.
- A search for the replacement `N-00646` returns its current card and pages.
- A search for the new `X-00432` returns the correct PDF page 1.
- The active index has 5,047 documents and 385,442 pages. One missing-text repair from stage 83 leaves 31 parts without indexed pages.

Next are the six rejected OCR readings and the remaining warnings. English metadata and a colleague release are separate later work; no full rebuild is authorized by these results.

[Stage 83](STAGE-83-LOCAL-DIAGNOSTICS.md) · [Results index](README.md) · [Audit index](../README.md)
