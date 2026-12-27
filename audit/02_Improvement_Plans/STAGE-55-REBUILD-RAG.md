English | [Русский](STAGE-55-REBUILD-RAG.ru.md)

# Stage 55 · Rebuild candidate and RAG architecture

December 27–28, 2026. Base: `7c2f759` on `kimi/pipeline-rebuild-qualification`. This stage links the measured pipeline candidate to a later decision about which version may rebuild the operating library. It does not authorize that rebuild, a merge, installation or a model/storage replacement.

**Outcome:** the [operational pilot and RAG comparison](../05_Results/STAGE-55-REBUILD-RAG.md) are complete. The runtime candidate is qualified, but a full rebuild remains `no-go`: the rebuilt text snapshot has lower known-panel retrieval and loses four reviewed fields of a rotated table. Three graphical controls without `leads_only` are an existing risk on both snapshots. The next stage must close content and protective-status defects before requesting maintainer authorization.

## Decision and main risk

Select a reproducible rebuild candidate and determine whether the current RAG organization remains adequate or needs a separate architecture change. The main risk is mixing independent improvements into an untraceable version: faster embeddings do not prove OCR correctness, and a modern RAG technique does not repair missing source text. Every direction retains its own evidence and acceptance gate.

## Frozen runtime candidate

- Ordinary CPU OCR and the existing Markdown route remain the baseline; selective GPU OCR is not the default because the measured long route was slower than CPU.
- Preferred embedding route on this PC: current BGE-M3, CUDA FP16, explicit `--batch 8`.
- CPU fallback: explicit `--cpu --cpu-threads 16 --batch 2`.
- Defaults and the operating library remain unchanged. The multi-document evidence covers 20 documents / 3,379 fragments, not the full corpus or other hardware.

## Workstreams

| Workstream | Required result | Hard boundary |
| --- | --- | --- |
| A · Source-to-index pilot | One isolated 20-document run from hashed sources through OCR, metadata, apply, build, CUDA-8 embeddings and deep index check | No production files; no missing page/vector; source and text hashes retained |
| B · Recovery and operations | Resume without duplicate/changed texts, dry-run without index changes, command timings, disk and failure records | An unobserved recovery path is reported open, not assumed |
| C · Current RAG audit | A component map of chunking, lexical/dense retrieval, fusion, reranking, ANN, exact page evidence and context delivery | Existing regression scores remain separate from independent quality |
| D · Modern research | Primary papers and official implementations for structure-aware chunking, hybrid retrieval, late interaction, reranking, ANN/quantization and context assembly | No selection from popularity or public benchmarks alone |
| E · Architecture comparison | Current/extended/alternative routes compared by local evidence, integration cost, offline operation, migration and rollback | A candidate receives only a small experimental role until local quality passes |
| F · Rebuild decision | Frozen version/commit, exact settings, estimated time/resources, unresolved risks and go/no-go gates for the maintainer | Full rebuild requires separate explicit approval after review |

## RAG research questions

1. Does single-page, character-targeted chunking lose answer spans, table rows, headings or formulas?
2. Is a token-budgeted, structure-aware variant needed before rebuilding vectors?
3. What should remain of the current BM25-like lexical route, BGE-M3 dense vectors, reciprocal-rank fusion and BGE reranker?
4. Are parent/child or search-only contextual leads justified by local evidence, without ambiguous page citations?
5. When do late interaction, query expansion, GraphRAG or a different embedding model offer a measurable benefit rather than complexity?
6. Is IVF-PQ a measured bottleneck or quality risk, and when should exact search, HNSW or another ANN route be compared?
7. Can improvements preserve offline operation, exact PDF pages, Russian/mixed engineering text, CPU fallback, generation identity and rollback?

## Acceptance and outputs

The pilot passes only with 20 completed documents, 1,522 pages, zero missing vectors, unchanged sources, byte-identical texts to the frozen CPU pilot, successful resume/dry-run/deep check and actual FP16 CUDA metadata. The initial 3,379-chunk expectation belonged to a different Markdown copy: the actual source-to-index index has 3,444 (3,399 text + 45 card/card_q), explained by text hashes and `chunk_doc` recomputation. Any difference is recorded and explained before acceptance. Operational acceptance does not override the separate retrieval and OCR/Markdown quality `no-go`.

Research outputs distinguish measured local facts, external claims and recommendations. The final comparison links every proposed change to a defect or measured cost and specifies the smallest validation panel. Deliverables are a bilingual result report, a de-identified architecture comparison, a candidate manifest and a maintainer go/no-go checklist. No component is called optimal from these panels alone.
