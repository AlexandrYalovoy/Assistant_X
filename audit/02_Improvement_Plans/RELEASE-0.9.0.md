English | [Русский](RELEASE-0.9.0.ru.md)

# Stabilization release plan 0.9.0

December 24, 2026. Review baseline: `d92ddf0`; current release and recovery point: `main`, `0ac6435`, `v0.8.1`.

## Decision

Prepare `0.9.0` as a major stabilization release rather than declare `1.0`. Do not merge the accumulated changes into `main` or rebuild the operating library until every gate below is satisfied.

The working branch contains 188 commits after `main`, 218 changed files and 26,311 added lines. This is no longer a narrow fix. Prove the current state first, simplify the routes second and add new capabilities only afterward.

The main risk is mistaking more tests and successful replays of known cases for generalization to new documents and different client applications. Live independent acceptance is performed only in Kimi Work. DeepSeek Harness, Codex and Claude Code receive local contract and connection checks now and a shared colleague-feedback kit later; they are not presented as answer-quality qualified without that feedback. The nearest verifiable step is stage 49: freeze an independent set and one answer contract before adding heuristics.

## Assessment of the evidence

Strengths of the earlier audits:

- frozen references, source hashes and isolated databases;
- separate retrieval, OCR and finished-answer measurements;
- negative cases, abstentions and disputed readings remain visible;
- CPU remains available and GPU agreement alone does not establish truth;
- private material is separated from public Git.

Limitations:

- the last independent answers belong to stage 42, not the current HEAD;
- known sets were reused for tuning and regression;
- expert grading was not fully blinded and samples were small and purposive;
- stages 43–47 did not measure finished answers of the current revision in the four target clients;
- the new selective retrieval techniques depend on OCR variables and fully apply only to one `balanced` parameter combination;
- a successful MCP connection proves transport, not semantic readiness, answer quality or a Kimi Work plugin update;
- CPU/GPU agreement, a correct number or a correct unit alone does not establish the complete engineering context.

## Order of work

### Stage 49 · Freeze and reproducible baseline

1. Create a separate release-hardening branch from the recorded stage 48 state; leave `main` unchanged.
2. Freeze new OCR and retrieval rules. Inventory the modes, variables, experimental paths and effective defaults.
3. Update the development package version, changelog and plugin metadata so that new builds are not presented as `0.8.1`.
4. Record the code, models, dependencies, configuration, index generation and test-copy checksums.
5. Separate the existing 120 regression questions from a new independent set. Exclude parent-document and SHA-256 overlap.
6. Record the baseline before changes: document and page Recall@1 and Recall@2, completeness, false claims, contradiction detection, latency, calls, images and tokens.

Acceptance: a clean checkout reproduces the baseline; inputs and references are frozen before tuning; known and independent results are never combined.

### Stage 50 · Stability and contracts

1. Make `answer_context` the common initial route for `fast`, `balanced` and `deep` when MCP is available. Remove instructions that repeat a search or page read already performed.
2. Return machine-readable `status`, `evidence_status`, `next_action`, `stop_reason`, `index_generation` and `capabilities`. Let the orchestrator give the executor one bounded operation instead of guessing from prose.
3. Separate transport, semantic search, reranker and OCR readiness. A cold start must not look like a fully ready search.
4. In `verify_answer`, separate an invalid citation, invalid quote, arithmetic error and the need for expert review. `needs_review` must not invite endless retries.
5. Retry safe reads only. For an operation with an unknown outcome, query its state first; never blindly repeat a write or export.
6. Test disconnection before and after request delivery, partial streams, timeouts, client and service restarts, concurrent trace writing, interruption recovery and rollback.

Acceptance: six readers survive three service losses with identical answers; a client change never mixes caches; no write is duplicated; every failure has a stable code and next step; the slow scenario is mandatory in release checks.

### Stage 51 · Evidence storage and OCR

Use the [database and card proposal](STORAGE-0.9.0.md) for the versioned evidence model and migration boundaries.

1. Introduce a versioned observation schema: source, page, region, raw reading, normalized form, engine, model, parameters, geometry, confidence, review status and hashes.
2. Store CPU and GPU observations separately. Never automatically select the best reading or replace an original identifier with a visually similar one.
3. Separate immutable observations and human review from the derived search index. Promote only permitted projections with explicit provenance into searchable quotations.
4. Bind the supplemental OCR index to the main database generation and content, not a previous absolute path. A broken or stale binding must be visible in every diagnostic.
5. Keep the five missed cells, signs, powers, spreads and conditions as regression cases without turning them into answer-specific rules.
6. During a full test rebuild, verify unchanged originals, resume, restoration from a consistent backup and rollback after a switch.

Acceptance: zero silently accepted conflicts; every value traces to its image and configuration; abstention, error and missing context are counted separately; the operating library does not change during trials.

### Stage 52 · Retrieval and cost per correct answer

1. Separate the common stages: candidate generation, source identity, page selection, contradiction checks and context packing. Replace narrow branches with general features and negative controls.
2. Apply proven improvements to every mode or explicitly document the difference. Remove hidden quality dependence on the experimental environment after the A/B comparison.
3. Rerank adaptively according to candidate quality without reducing coverage. Compare light and full routes with identical filters and limits.
4. Stop sending duplicate pages and images. Select a region together with its row, headers, units and conditions; safely reuse hash-bound results within a session.
5. Optimize cold and warm starts separately. Change the model, quantization and GPU route one at a time while retaining CPU fallback.
6. The main economic metric is the cost of a correct answer across all attempts. Also report uncached, cached and output context, calls and images.

Acceptance: on the independent set, achieve at least 17 first-pair hits out of 20, preserve completeness and produce no false claims; reduce median latency and uncached input by at least 10% without increasing P95. Preserve every previously correct first pair in the known 120 questions.

### Stage 53 · Kimi Work acceptance and colleague feedback

| Client | Required work | Acceptance evidence |
| --- | --- | --- |
| Kimi Work | Update the personal plugin and skill separately from `connect kimi`; remove the development-folder dependency of the fallback; test the `evidence` route while preserving the Technologist-AI role | Live `AX:`, `fast`, `balanced`, `deep`, `AX stop`, lookup without a key, fallback and plugin update |
| DeepSeek Harness | Verify the YAML patch, skill watching, tool names and timeouts locally; do not start live acceptance sessions | Local contract and connection evidence; later colleague feedback with the frozen kit |
| Codex | Verify hidden-tool discovery, `enabled_tools`, shared configuration and plugin metadata locally; do not start live acceptance sessions | Local contract and connection evidence; later colleague feedback with the frozen kit |
| Claude Code | Verify user scope, reading permissions and skill update through local tests; do not start live acceptance sessions | Local contract and connection evidence; later colleague feedback with the frozen kit |

Run live independent sessions only in Kimi Work. Start each question in a fresh session without hints about the library, skill, codes or expected answer. The grader does not know the variant. Keep every interrupted attempt in the denominator. For the other clients, give colleagues the same frozen questions, versions, mode definitions and result schema; do not infer their answer quality from local transport checks.

### Stage 54 · Rebuild, candidate and release

1. Run the complete test suite, including slow tests, on a clean checkout; require green Windows and Linux CI.
2. Verify plugin installation and update, the offline medium, a second computer and DirectML wherever claimed.
3. Rehearse the full rebuild only on an isolated copy. Check page coverage, vectors, OCR binding, control questions, citations, free space and interruption recovery.
4. Restore the backup in practice and roll back to the previous generation after a switch.
5. Complete the bilingual changelog, migration guide, known limitations and recovery instructions.
6. Give the maintainer the candidate results and risks. Merge, tag, publish and update the installed application only after separate approval.

## Independent test matrix

- Existing known questions are regression only. For direct retrieval, freeze at least 60 new questions on unused documents, including at least ten negative or conflicting and ten drawing cases.
- Run at least 30 new end-to-end sessions per candidate in Kimi Work, evenly covering `fast`, `balanced` and `deep`. The shorter 20/20 series remains only a smoke gate. Do not run live acceptance in the other clients; their later colleague trials reuse the same frozen kit.
- For OCR, retain the previous regression set and a separate new sample. Count strict field, number, unit, complete context, false acceptance and abstention separately.
- For timing, run at least three paired direct passes with alternating order. Record cold start, repetition and background load separately.
- Zero observed errors in a finite sample is not a zero error probability. Report sample size and confidence uncertainty.

## Release gates

- No unsupported claims, silently accepted conflicts or missed labeled contradictions in independent acceptance.
- Completeness and initial retrieval meet their thresholds on new data; known regressions do not worsen.
- Cost per correct answer and median latency fall while P95 does not rise; every failed attempt is included.
- Every mandatory test and Kimi Work scenario passes on the frozen commit. The other clients pass local contract checks and carry an explicit field-feedback limitation.
- Originals are unchanged, backup restoration is demonstrated and rollback is verified.
- Private questions, logs and answer keys stay out of Git; public reports are de-identified and bilingual.
- The documentation never claims automatic formula, topology or cell accuracy beyond the evidence.

## Immediate next step

Backup restoration and rollback are now demonstrated on isolated copies. The 30-question kit was frozen before retrieval and distributes `fast`, `balanced` and `deep` evenly. A separate fresh attempt exposed a critical `OldBase` incompatibility between the operating database and the candidate; before the live series, the maintainer must choose a separate compatible acceptance environment or approve migration. Then every question runs in a fresh Kimi Work session without hints and every interruption is retained. Until that series, continue latency, cost, OCR and storage measurements on copies only, without presenting them as live acceptance. Preserve the earlier holdout warning, remaining latency gap and CPU drawing difference in the candidate review. Do not update clients, rebuild the operating library or merge into `main` without separate maintainer approval.

[Audit index](../README.md)
