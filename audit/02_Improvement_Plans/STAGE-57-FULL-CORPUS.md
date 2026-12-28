English | [Русский](STAGE-57-FULL-CORPUS.ru.md)

# Stage 57 · Full-scale isolated acceptance

28 December 2026. Base: `fc579e1` on `kimi/pipeline-rebuild-qualification`; qualified code `b046655`. Continues [stage 56](../05_Results/STAGE-56-QUALITY-BLOCKERS.md). The operating library is read only to create a copy; `main`, defaults and installed applications remain unchanged.

## Decision and boundary

Qualify the candidate on the full existing corpus without conflating that with re-reading every source. A GPU review of hundreds of thousands of pages is not presented as a short task and does not block storage/retrieval measurements. A full source rebuild is not authorized.

## Workstreams

1. **Full-corpus snapshot.** Copy the library, index and active generation into private test storage. Transfer the active SQLite generation through online backup; verify 7,671 documents, 370,936 pages, 1,109,139 chunks, no missing vectors, model/fingerprint and deep check.
2. **Retrieval regressions.** Run the previous 60 and final-20 on the full index, separating candidate, delivered, negative purity and `leads_only`. Compare with preserved results without hiding snapshot differences.
3. **ANN versus exact.** On one frozen panel measure per-query recall against exact reference, latency and filters. Do not change FAISS or the model.
4. **Review load.** Repeat the separate 20-document `cuda-review` without manual interruption; record time, workers and resume. Do not launch full-corpus OCR as a side effect.
5. **Decision.** Form a full-rebuild go/no-go only after these gates and separate maintainer authorization.

## Acceptance

No regression is hidden by averaging. Any generation, model, ANN or protective-status mismatch stops the candidate. The public report is bilingual and de-identified; private evidence stays outside Git.
