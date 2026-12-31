English | [Русский](README.ru.md)

# Retrieval, OCR and answer results

## Stage 89 · Preparing release 0.9.2

The [stage 89 report](STAGE-89-RELEASE-0-9-2.md) prepares commit `c274263` with version 0.9.2, the apply-verification fix, GitVerse as primary source and the bilingual colleague guide. Release preflight passes **2,736 passed, 3 skipped, 11 deselected**. Previous GitHub Actions succeed on Ubuntu and Windows. Merge, tag and push await explicit approval; no base export was performed.

## Stage 88 · Main-only colleague handoff

The [stage 88 report](STAGE-88-MAIN-COLLEAGUE-HANDOFF.md) defines releases for colleagues as verified `main` commits with every accepted improvement, makes GitVerse the primary local `origin` and limits the handoff to `.axbase` plus Markdown. Focused checks pass 405 tests, all 176 tracked Markdown files have valid local links, and full fast control passes 2,731 tests. No base export, PDF, visualization, tag or push was performed.

## Stage 87 · GPU provenance

The [stage 87 report](STAGE-87-GPU-PROVENANCE.md) proves that functional GPU code is included in release 0.9.1 and existing models run on `cuda:0`. It also preserves the visual no-go and deliberate CPU default. Current post-release changes are listed separately; full pipeline acceptance is not claimed.

## Stage 86 · Verified GPU OCR repairs

The [stage 86 report](STAGE-86-GPU-OCR-TWO-REPAIRS.md) verifies existing PP-OCRv5 models on `cuda:0` and applies two improved texts. Four lower-scoring alternatives remain unapplied. Incremental build and embeddings reach 1,149,230 vectors; exact searches and doctor pass. No model downloads or full rebuild were needed.

## Stage 85 · Six OCR alternatives rejected

The [stage 85 report](STAGE-85-OCR-SIX-REVIEW.md) rejects every alternative reading as worse and leaves the active base unchanged. No text was applied and no build was needed. The earlier intake and apply fix remain committed; better scans, GPU OCR or manual review are required for the six pages.

## Stage 84 · Intake expansion

The [stage 84 report](STAGE-84-INTAKE-EXPANSION.md) applies 375 documents with zero intake errors. Embeddings reach 1,149,226 vectors, the base is current and exact searches pass. `51690eb` fixes apply verification for expected `other_versions` links; eight focused tests pass. Full rebuild and English translation are not prerequisites for this result.

## Stage 83 · Local diagnostics and targeted repair

The [stage 83 report](STAGE-83-LOCAL-DIAGNOSTICS.md) finds zero index errors and no input drift, so a full rebuild is not justified. Only `N-00649-85` passed content review among seven dry-run candidates. Its incremental build and embeddings completed, and exact search returns PDF 1. Six garbled readings and the remaining warnings stay targeted work.

## Stage 82 · Preparing release 0.9.1

The [stage 82 report](STAGE-82-RELEASE-0-9-1.md) confirms release `0.9.1`: preflight completes 2,695 passed, 3 skipped, 11 deselected. Commit `2936d9a` contains 19 files and is ready for merge and push approval. Reduced acceptance of ten cases passes; the full 30-question series was not run. The stage-60 visual no-go, empty `mcpServerNames` and `printed_page` conflict remain documented.

## Stage 81 · Release readiness after reduced acceptance

The [stage 81 report](STAGE-81-RELEASE-READINESS.md) records candidate v10 as ready for the maintainer's decision: 10/10 complete answers and independent grades, 7/7 hits, 3/3 negative clearance, 10/10 modes and zero content errors. The full 30-question series was not run, so no strict release is authorized. The stage-60 visual no-go, empty `mcpServerNames` and `printed_page` conflict remain explicit.

## Stage 80 · Citation identity and case-9 adjudication

The [stage 80 report](STAGE-80-CITATION-IDENTITY.md) proves that PDF 18 has printed footer 17. The case-9 answer is correct; the earlier no-go was a grader error, not a product defect. Reduced acceptance passes after a separate adjudication: 10/10 complete answers, 7/7 hits, 3/3 negative clearance and zero false, unconfirmed or original-reading failures. The full 30-question gate remains mandatory.

## Stage 79 · Reduced ten-case acceptance

The [stage 79 report](STAGE-79-REDUCED10.md) completes ten answers and ten independent grades. Machine gates pass: 7/7 candidate and delivered hits, 3/3 negative clearance, 10/10 modes and 7/7 `--check-answer`. Every answer is complete, but the case-9 grader confirms printed page 17 instead of 18. Reduced acceptance fails; the full 30-question gate was not evaluated.

## Stage 78 · Successful v10 pilot

The [stage 78 report](STAGE-78-V10-PILOT.md) confirms the complete pilot: 5/5 complete answers and independent grades, 4/4 candidate and delivered hits, 1/1 negative clearance, 5/5 modes, 4/4 `--check-answer`, and zero external transitions or content errors. Installed `0.1.0+local.20261231-004900` is confirmed. The full 30-question release gate remains a separate maintainer decision.

## Stage 77 · Activation preflight and focused fixes

The [stage 77 report](STAGE-77-ACTIVATION-PREFLIGHT.md) confirms the `AX: и` YAML error in SKILL.md and corrects the source without changing the installed copy. Preserving explicit `title_pages` ahead of strong-boost fixes the deep misses: search-only reaches 3/3 candidate and 3/3 delivered. Context tests pass 41, related tests 33 and document/audit tests 333. Version `0.1.0+local.20261231-004900` is registered; no live pilot ran before the normal Update.

## Stage 76 · Installed-v9 route review

The [stage 76 report](STAGE-76-INSTALLED-ROUTE-REVIEW.md) localizes registry-to-active-skill-index desynchronization without new model conversations: v9 rules are absent from system context in 10/10 cases. It independently confirms nine bare-command failures, two external transitions, workspace contamination, deep PDF-1 misses in cases 24/27 and the residual case-18 false assertion. Next are activation preflight and a clean small pilot; the independent review validation passes.

## Stage 75 · v9 Update and reduced targeted acceptance

The [stage 75 report](STAGE-75-V9-UPDATE.md) confirms the installed version and four hashes but rejects the ten-case targeted gate: 10/10 complete answers, 2/7 candidate and delivered hits, 3/3 negative clearance, 10/10 modes, 2/7 `--check-answer` coverage, one false assertion and one original-reading violation. Independent validation passes without errors. The full 30-question series was skipped to conserve quota.

## Stage 74 · Verified targeted series v9

The [stage 74 report](STAGE-74-VERIFIED-SERIES.md) passes the complete targeted series: 16/16 answers, 8/8 candidate and delivered hits, 8/8 negative clearance and 16/16 modes, with zero false, unconfirmed or original-reading failures. All eight positive answers used `--check-answer` twice. One case-22 grading correction is documented separately. The next gates are the maintainer's Update and a new 30-question series.

## Stage 73 · Mandatory final-answer verification

The [stage 73 report](STAGE-73-ANSWER-VERIFICATION.md) adds `--check-answer` to the existing fallback and passes 73 focused tests plus both remaining live cases. Case 1 used verification twice and has no unsupported edition date; case 22 appropriately abstains. Both independent grades are complete with zero false or unconfirmed claims. No full series or Update is authorized.

## Stage 72 · Final-answer contract v8

The [stage 72 report](STAGE-72-FINAL-ANSWER-CONTRACT.md) rejects v8 after only two pilots: case 1 loses the confirmed answer, and neither case opens an original. No grader was needed because the pilot already fails. Stage 71 remains the best retrieval result; further prompt iterations are stopped and no Update is authorized.

## Stage 71 · Combined targeted acceptance

The [stage 71 report](STAGE-71-COMBINED-ACCEPTANCE.md) achieves 16/16 complete answers, 8/8 candidate and delivered hits, 8/8 negative clearance and 16/16 confirmed modes. The formal PDF 29 case passes and original-reading violations are zero. Acceptance fails only on the case-1 unconfirmed edition date and case-22 false description of the original. No Update or new full series is authorized.

## Stage 70 · Named-source abstention

The [stage 70 report](STAGE-70-NAMED-SOURCE-ABSTENTION.md) resolves case 18: an unconfirmed table in a named source now yields `no_pages` and empty `matches`, preventing prose substitution. Direct checks pass 50 tests, and the live answer plus independent grader confirm complete abstention without a forbidden citation. No full series or Update is authorized.

## Stage 69 · Focused delivery and clearance review

The [stage 69 report](STAGE-69-FOCUSED-CLEARANCE.md) corrects the series measurement to 16/16 modes, 7/8 delivered hits and 6/8 negative clearance. It also fixes printed Table B1 retrieval and named-cover substitution with 74 and 49 focused tests. Case 18 fails again; the ineffective answer policy was removed. No full series or Update is authorized.

## Stage 68 · Formal-record evidence target

The [stage 68 report](STAGE-68-EVIDENCE-TARGET.md) adds `evidence_target` and passes the formal pilot, but the targeted series fails: 15/16 complete, 5/8 delivered hits, 5/8 negative clearance and 12/16 confirmed modes. False, missed and unconfirmed claims are zero; original-reading compliance is 16/16. No Update, new 30-question series or operating rebuild is authorized.

## Stage 67 · Formal-record retrieval correction

The [stage 67 report](STAGE-67-FORMAL-RECORD-RETRIEVAL.md) admits the retrieval correction only at the direct-search barrier: formal PDF 29 is first, all 240 preserved records have zero hit or rank losses, and full control passes 2,614 tests. The live pilot still cites PDF 6 instead of the required formal PDF 29, so the 16-case series and Update were not run. No candidate was registered, published or installed; no operating rebuild is authorized.

## Stage 66 · Original reading and unified regression

The [stage 66 report](STAGE-66-ORIGINAL-READING.md) rejects all prompt candidates. Unified v4 completes 15/16 with three original-reading violations, while v5–v7 still select the wrong citation page. A targeted formal-record query finds the correct page first, proving a retrieval-ranking cause. No candidate was registered, published or installed; no operating rebuild is authorized.

## Stage 65 · Live-answer corrections and reference adjudication

The [stage 65 report](STAGE-65-LIVE-CORRECTIONS.md) independently confirms that case 12 is on printed page 24, PDF 39, not page v. Stage-64 adjusted completeness is 22/30. Candidate v1 reaches 15/16 after correction but fails; candidate v2 reaches 5/5 on content with one original-reading violation and also fails. No candidate was registered, published or installed; no operating rebuild is authorized.

## Stage 64 · Independent live-answer acceptance

The [stage 64 report](STAGE-64-LIVE-ACCEPTANCE.md) completes 30 unique fresh answers and 30 unique blind grades. Delivered first-pair hits reach 19/22. After the case-12 correction, 22/30 answers are complete; 5 cases contain false assertions, 2 miss contradictions and 7 present unconfirmed values or targets as verified. All eight negative cases fail, original reading is noncompliant in 21 cases and only 10/30 assigned modes are confirmed. Live acceptance fails; no operating rebuild is authorized.

## Stage 63 · Controlled GPU-failure recovery

The [stage 63 report](STAGE-63-GPU-RECOVERY.md) accepts the final frozen matrix: 36/36 calls selected CUDA, all transcripts repeat and match previous raw GPU cache, with 30/30 lease and worker-close balances and no debug errors. Four earlier busy results were a harness lock-token artifact. No product fix is justified; full-panel, visual and live-answer gates remain.

## Stage 62 · Review-text reproducibility

The [stage 62 report](STAGE-62-REVIEW-DETERMINISM.md) compares four preserved panels with identical source hashes. Across 1,522 pages, 1,500 are identical everywhere; all 22 remaining pages switch OCR route, with zero same-route text conflicts. Debug logs record transient GPU failures and CPU fallback. No product-code fix is justified; the visual no-go and prohibition on an operating rebuild remain.

## Stage 61 · Contract for unconfirmed GPU pages

The [stage 61 report](STAGE-61-UNVERIFIED-CONTRACT.md) implements `b187ed2`: unverified pages receive leads-only or mixed protective status and mandatory original reading. On the actual review index, 24 records are affected and none violates the contract; retrieval metrics are preserved. Full control passed 2,544 tests. The visual no-go remains, and no operating rebuild is authorized.

## Stage 60 · Visual acceptance of GPU pages

The [stage 60 report](STAGE-60-VISUAL-ACCEPTANCE.md) records 24 frozen pages from 12 documents: 2 supported, 6 minor and 16 major. Material numeric errors and lost table, formula and drawing structure are present. `cuda-review` is not accepted as a main-text replacement; unverified pages must remain unconfirmed leads with access to originals. No operating rebuild is authorized.

## Stage 59 · Per-PID tracing of the second stall

The [stage 59 report](STAGE-59-PER-PID-TRACE.md) confirms the full multi-worker panel after `77a6419`: 20/20 without interruption in 1,244.593 s, 44/44 lease acquire/release, 127.484 s maximum and zero open waits. Fields remain 73/83; five OSError events are included. The isolated mode is accepted on this panel; 406 GPU pages await visual review and no operating rebuild is authorized.

## Stage 58 · Review-worker stall localization

The [stage 58 report](STAGE-58-REVIEW-STALL.md) records four successful page probes, 49 long-run stacks and 37 `acquire_lease` matches. Commit `77a6419` closes the route after re-OCR, but the next run stalls again on the last document. One-worker resume completes 20/20 in 245.164 s with 73/83 fields. Multi-worker review remains `no-go`; no operating rebuild is authorized.

## Stage 57 · Full-scale isolated acceptance

The [stage 57 report](STAGE-57-FULL-CORPUS.md) records a full 7,671-document snapshot with 1,109,139 complete vectors, full 60/final-20 and 40 ANN/exact pairs. The 60-case panel reaches 75.56% / 88.89%, final-20 100%, negative clearance 100%. ANN same-first is 40/40 with 98.675% mean recall@200. Multi-process review stalls again; one worker recovers 20/20 and 73/83 fields. `b046655` remains a candidate; no operating rebuild is authorized.

## Stage 56 · Closing quality blockers

The [stage 56 report](STAGE-56-QUALITY-BLOCKERS.md) records four code commits, wrong-graphic-part protection and guarded fallback review. The complete panel after resume has 20/20 documents, 1,522 pages, 73/83 fields versus CPU 69/79 and 3,002 vectors with none missing. Review retrieval reaches 55% Recall@1 / 80% Recall@2, with zero unprotected controls and higher latency. Candidate `b046655` is for the next isolated full-scale run; no operating rebuild is authorized.

## Stage 55 · Rebuild candidate and RAG architecture

The [stage 55 report](STAGE-55-REBUILD-RAG.md) contains the operationally successful source-to-index pilot, two 93-field chunk-containment snapshots, four 120-record text/reranker cells and 14 primary-research RAG directions. CUDA batch 8 and CPU 16-thread / batch-2 runtimes are qualified; chunking, model and storage remain unchanged. A full rebuild is `no-go`: the rebuilt snapshot has 50% Recall@1 / 80% Recall@2 and 70% page purity, with 69/79 versus 72/82 available fields. Three unprotected graphical controls exist on both snapshots; no live answers were generated.

## Stage 54 · Pipeline baseline measurements

The [pipeline baseline](STAGE-54-PIPELINE-RESULTS.md) reproduces the known 93-field OCR regression, measures direct CPU/CUDA timing, three complete small intake pairs, raster-resolution variants, chunk truncation and fixed BGE-M3 batch throughput. It identifies GPU worker contention and 101 over-limit chunks. All quality panels remain known regression data; no independent accuracy, production rebuild or RAG/storage comparison is claimed.

## Stage 53 · Complete engineering evidence and answer review

The [stage 53 review](STAGE-53-COMPLETE-ANSWERS.md) adds complementary three-mode evidence bundles. The separation package includes the RD, conceptual method, company method and reference example with water-cut percentages and source status; the pipeline package includes the numerical velocity limit, hydraulic and multiphase constraints. The complete route has no hit regressions on the 60-case set and retains 100% on the final 20. Two authored engineering answers pass citation checks. Independent post-update chats remain open.

## Stage 52 · Engineering answer corrections and regression results

The [stage 52 corrections](STAGE-52-ANSWER-FIXES.md) implement relevant key-norm ranking, medium filtering, direct-method page priority, evidence coverage, source status and direct-page reading rules. The targeted separation route returns `N-01074` and `N-00752`; the technical-water page is excluded and the RD status is explicit. The 60-case set has no hit regressions after the identifier fix and reaches 88.89% Recall@2 with 100% negative clearance; the final 20 retains 100% on all three measures. Full fast checks passed 2,442 tests. Latency and live finished-answer acceptance remain open; the plugin awaits the maintainer's Update.

## Stage 51 · Engineering answer completeness and latency

The [stage 51 review](STAGE-51-ANSWER-QUALITY.md) found the direct RD and methodological evidence missing from a reviewed oil-separation answer. The natural `deep` query amplified an irrelevant technical-water key norm, while a coverage-targeted query found the right methods without returning every required full page. The causes are static key-norm priority, insufficient medium filtering, direct-page displacement by adjacent expansion and missing answer-coverage gates. Separate cold CLI calls took about 20 seconds; no acceleration or improved live answer is claimed. Correction and independent acceptance remain open.

## Stage 50 · Separate V6 acceptance environment, in progress

After `4226ee8`, a separate personal plugin `assistant-x-v6-acceptance` was prepared. It has its own plugin ID, skill and MCP name, points strictly to the isolated V6 workspace and uses `one_evidence`: reading and verification only, without export or changes. Its fallback CMD is also pinned to V6. The local plugin structure passed validation with no findings; the operating library and original plugin were not modified.

The first MCP run exposed a cold-answer instability: while the semantic model was loading, pages from another document were returned with a `Found by words only` note. A warm repeat returned the correct page, and a fresh cold run reproduced the problem. Commit `f9ca9e5` makes `answer_context` wait up to 60 s for the model and returns an explicit `degraded` / `semantic_pending` with a bounded retry if the wait expires. After the correction, a cold run found the correct page in 22.4 s and a repeat on the same service took 0.497 s; both returned the same pages. All 87 focused tests passed. Test services were stopped.

The plugin is registered in Personal with registry read-back and has now been installed by the maintainer. The installed copy has `enabled=true`; its configuration is byte-identical to the verified source by SHA-256 and retains V6 and `one_evidence`. The full suite on `f9ca9e5` completed with **2,430 passed and 4 skipped in 571.61 s**. This confirms technical readiness of the separate environment, but is not yet a series of independent answers in fresh conversations.

The first real question in a fresh chat selected the old `assistant-x:assistant-x` skill and therefore hit `OldBase` in the operating database again. The installed new skill and CMD were themselves correct. The plugin source was updated to `0.1.0+local.20261225-105148`: only the full ID `assistant-x-v6-acceptance:assistant-x-v6` is now allowed, and the old ID is explicitly forbidden. Validation and registration passed again; until the maintainer clicks **Update**, the state is `updatable`, not a corrected live answer. The fallback CMD separately passed a native Windows invocation in 26.8 s with `returncode=0`.

Two reported answer defects were then checked through the local V6 fallback without new database copies. The separation question returns `L-00004`, PDF 308, including table 5-1 for retention time by oil density. The exact `N-00499` request initially returned PDF pages 6 and 56 and a generic low-closeness warning. The correction limits an explicit internal-code/PDF address to the requested page and suppresses generic relevance warnings only when every requested page is present. The repeat returns only `N-00499`, PDF 6; visual review confirms highlighting of clauses 4.1.3–4.1.4 without clause 4.1.5. All 58 focused tests passed. Two preliminary full fast runs without neutral Git configuration each recorded 2,422 passes and two audit-storage failures; their logs show a missing `GIT_CONFIG_VALUE_0`. The three audit-storage tests passed separately with `GIT_CONFIG_COUNT=0`. The final full fast run with that neutral configuration passed **2,424 tests, skipped 3 and deselected 11 in 399.62 s**; Ruff and formatting passed for 397 tracked Python files. The failed runs are retained in the local evidence. The source plugin is now `0.1.0+local.20261225-120923`, while the installed copy remains `0.1.0+local.20261225-105148`; no corrected live Kimi Work answer is claimed before an authorized update and a fresh acceptance run.

## Stage 49 · Baseline environment, in progress

The release-hardening branch started from `13ac115`. A local manifest recorded Python 3.11.9, Windows, available CUDA, the oil-and-gas profile, BGE-M3 and BGE-reranker-v2-m3, FP16 vectors and the active index generation. The capture process had no OCR engine, model, comparison, reranking or search overrides. The library service was not running at capture time.

The active index reports 7,671 documents, 370,936 pages and 1,109,139 fragments, with base schema 3 and chunk version 5. These are inventory measurements, not a frozen trial snapshot. No live SQLite hash is presented as a test reference. The independent documents, questions, references and baseline retrieval measurements remain pending. Live answer acceptance is limited to Kimi Work; the other clients retain local contract evidence and later colleague feedback.

After commits `79765c3` and `71cf051`, Ruff and formatting passed for 415 checked paths. The final fast suite passed 2,392 tests, skipped 3 and deselected 11 in 395.19 s. A focused documentation, privacy and release set passed 135 checks. This closes the first hardening package, not the independent baseline of stage 49.

A subsequent visually reviewed pilot froze 20 new documents: 10 table questions, 5 drawing questions and 5 negative controls. Three direct passes produced 60 records with no search errors. Recall@1 was 33.3% and Recall@2 46.7% on the 15 positive cases. Only 20% of negative controls excluded the forbidden original page. Median latency was 2.270 s and P95 2.489 s; warm-up was 18.918 s. Mean response size was 8,712 characters. Independent validation confirmed all source hashes, exclusions and metric arithmetic. The final 60-question set remains pending.

Caption fixes raised negative clearance from 20% to 100% on the same frozen pilot, with Recall@1 and Recall@2 unchanged at 33.3% and 46.7%. Median latency was 2.271 s and P95 2.554 s after the final correction; this is not an acceleration claim. Mean response size fell from 8,712 to 7,869 characters. The fixes cover all context modes, strong captions without PDF table rules and table references outside quoted source text.

The isolated raster intake passed the full apply-and-index cycle in both modes. CPU produced 4 documents, 8 pages and 28 chunks; comparison mode produced the same counts. Every chunk had a vector and all four final texts were byte-identical. CUDA checked 2 pages and flagged 2 conflicts; 2 further pages reported `busy`. Tesseract remained selected in every case. The low text-layer similarity of faint drawings remains a quality warning, not a numerical proof of correctness.

Storage analysis checked 4,688 main cards and 2,983 parts. Schema errors and source-hash duplicate groups were zero. All fragments had vectors; page and chunk orphans were absent. The 67,105 unresolved link targets are predominantly external references and are not counted as internal corruption. The format display has 1,225 variants, and parent-card repetition accounts for about 188 MB. The [storage proposal](../02_Improvement_Plans/STORAGE-0.9.0.md) records the migration path. A separate title check resolved all apparent mismatches as language, designation-prefix or truncation effects.

Project inventory found 556 tracked files occupying about 8.5 MB and no tracked media, archives, logs or backup files. Three untracked user objects were preserved. The local environment and private evidence dominate disk usage; no files were deleted or moved. Ignored caches and private evidence are not automatic cleanup candidates.

The final committed package passed Ruff and formatting on 415 checked paths. Its full fast suite passed 2,401 tests, skipped 3 and deselected 11 in 400.54 s. The final documentation, privacy and release set passed 140 checks. This verifies the recorded package, not the unfinished 60-question independent set.

A visually reviewed 60-document key was then frozen before retrieval: 33 ordinary positive, 15 negative and 12 drawing cases. A separate 20-document confirmation key was frozen without overlap by document or source hash. A complete isolated workspace preserved 7,671 documents, 370,936 pages and 1,109,139 fragments. The guarded chunk-6 rebuild took 42.4 minutes, reused 1,107,782 cached vectors, computed 1,357 and ended with zero missing vectors and zero deep-check errors. The ANN build itself took 102 seconds. Neither the operating library nor `main` changed.

On the 60-case set, the v6 baseline produced 180 records with Recall@1 33.3%, Recall@2 40.0%, negative clearance 100%, median 0.694 s and P95 1.622 s. Ablations showed that generic key norms displaced named or exact evidence, while disabling reranking caused six regressions. Commit `bac874b` scopes named-source retrieval and preserves exact book-map objects. Its 180 records reached Recall@1 48.9% and Recall@2 64.4%, with 11 improvements and no regressions; median latency rose to 0.874 s and P95 to 2.583 s. Mean response size fell to 8,312 characters. The focused package passed 202 tests, Ruff and formatting.

On the disjoint 20-case confirmation set, the candidate produced 60 records with Recall@1 60.0%, Recall@2 66.7% and negative clearance 100%. This is 10 of 15 positive cases in the first pair, below the release target. Median latency was 1.424 s and P95 2.631 s. Independent validators checked every metric and key hash. The candidate is therefore a measured improvement, not a release-quality or live-answer acceptance claim. Work is paused at a recorded checkpoint; no background task remains.

Subsequent measured packages through `8aeac76` retained named sources, exact objects, explicit PDF addresses and title pages, bounded named reranking and rejected unconfirmed tables on contents pages. On the 60-case set the final route preserved Recall@1 77.8%, Recall@2 86.7% and negative clearance 100% over 180 records, with no observed regressions against the preceding candidate. Median latency was 0.889 s and P95 2.759 s; it remains slower than the original baseline. Mean response size was 7,962 characters.

A fresh, disjoint final 20-document set then reached 100% positive Recall@1/@2 and 100% negative clearance over 60 records after the contents-page correction. Median latency was 0.933 s and P95 2.380 s. The earlier confirmation result of 10/15 positive pages remains visible as a warning about transferability; a different final set does not erase it. No live finished-answer acceptance was performed.

The same final set with both models explicitly assigned to CPU reached 93.3% Recall@1/@2 and 100% negative clearance. One drawing differed from the GPU result. CPU median latency was 4.641 s and P95 14.349 s. This confirms a functional but costly fallback, not parity with GPU. Independent validators checked all run arithmetic and frozen-key hashes.

A storage review measured about 76.1 GB under `audit`, including 58.9 GB of test databases and 4.59 GB of copied models. The complete v6 snapshot occupies about 45.75 GB; free space was about 138.7 GB at measurement time. No files were deleted or moved. Test evidence is not automatically classified as disposable, and the unrelated user material was left unchanged. Both Python and PowerShell check runners now inspect only tracked Python files.

After the final code change, the full fast suite passed 2,413 tests, skipped 3 and deselected 11 in 414.54 s. Ruff and formatting passed for 397 tracked Python files, and the bilingual documentation, privacy and release checks passed 142 tests. Earlier failures remain recorded in the private evidence. This verifies the measured code package; it does not replace live Kimi Work answer acceptance or maintainer approval.

Backup restoration and rollback were exercised on isolated copies. The restored database passed `integrity_check`, retained 7,671 documents, 370,936 pages, 1,109,139 fragments and the signatures of the three principal tables; no vectors were missing. Three control searches matched the original snapshot. Rollback selected the previous generation, preserved the other generation and repeated the same three matches; a truncated copy was detected. The original SQLite and vector SHA-256 values remained unchanged, and the operating library was not modified. The exercise took 229.48 s.

A new live-acceptance kit was frozen before any retrieval: 30 documents with 15 positive, 8 negative and 7 drawing cases, and 10 questions for each mode. The key SHA-256 is `fde2c5b549e07ae80b0cdaa57688057b4d91dd4408cb47838cd96d390883b58e`. One negative case with an effectively blank image was excluded with a recorded reason and replaced by a visually confirmed document; the original evidence was preserved. An independent validator checked uniqueness, source and image hashes, modes, answers, forbidden targets, and disjointness from previous sets and exclusions.

The live answer series itself has not run. The current session provides no mechanism to create 30 independent fresh Kimi Work conversations; direct CLI retrieval is not a substitute for finished answers. The live acceptance gate therefore remains open even though the frozen kit is ready.

One separate attempt in a fresh Kimi Work conversation ended without an answer because of `OldBase`: the operating database belongs to another version and returned no text. The attempt remains in the denominator; no false assertion was observed. This is an environment and index-generation compatibility failure, not a measured ranking miss. It is a critical blocker for live candidate use; the operating database was not rebuilt.

Commit `4b6c3ab` removes the second global search and reranking pass over supplemental jurisdictions for a question with an explicitly named document. Quality on the 60-case regression set remained unchanged at 77.8% / 86.7% with 100% negative clearance. Across all 180 records, P95 fell from 2.342 to 1.513 s (−35.4%) and mean context size fell by 2.9%; median rose from 0.844 to 0.936 s (+0.092 s). On the final 20, quality remained 100% / 100%, P95 across 60 records fell from 2.578 to 1.394 s (−45.9%), and median changed from 0.923 to 0.948 s. Independent validators passed. The change is retained for tail latency and exclusion of unrelated supplements; further micro-optimization of the small median difference is paused. The formal target of at least a 10% median reduction is not met, and cost per correct live answer remains unmeasured without sessions and actual token usage.

After this change, the full fast suite passed **2,414 tests, skipped 3 and deselected 11 in 425.15 s**; Ruff and formatting passed for 397 tracked Python files. Fresh isolated runs then repeated the complete raster-intake cycle on CPU and in GPU comparison mode: each produced 4 documents, 8 pages, 28 fragments and zero missing vectors. Texts were byte-identical within the pair and against the previous run. GPU checked 2 pages and flagged 2 conflicts; 2 further pages reported `busy`, and Tesseract remained selected in all 4 cases. This demonstrates repeatability on a known regression, not visual OCR correctness or transferability to new documents.

All 30 fresh questions then ran through the fallback CLI in one existing development session. This is a nonblind shared-context series, not independent acceptance. The target page was returned in 21 of 22 positive/drawing cases; in the remaining case the correct date was present on another page of the named report. Negative page-clearance was 6/8. Conservative answers were complete for 29 of 30, including 21 of 22 positive/drawing cases and 8 appropriate abstentions; every citation points to an actually returned page. No false assertion was observed in this nonblind record, but that is not an independent error-rate estimate. The 18.1 s CLI median includes a fresh process and model startup and is not comparable with warm direct retrieval.

Commit `57ae987` adds `leads_only`, `requested_object_status`, a terminal next action and `named_title_mismatch`. Two negative cases whose forbidden page is returned now remain explicitly lead-only; a same-number table in another document can no longer confirm the request. Repeated page selection was unchanged. A fresh visually reviewed disjoint 17-document smoke set initially returned 11/12 target pages and exposed a designation-prefix collision. Commit `0332ddc` places the longest exact designation ahead of its parent before and after reranking; the repeat reached 12/12. Negative page-clearance remained 2/5, but all five were `leads_only`. This proves the specific correction on a new family, not general release readiness.

After both commits, the previous 60-question regression retained Recall@1 77.8%, Recall@2 86.7% and negative clearance 100% across 180 records. Median latency was 0.848 s and P95 1.294 s; the independent validator passed. Earlier speed figures therefore do not substitute for the final result.

The package's full fast suite passed 2,417 tests, skipped 3 and deselected 11 in 398.58 s. Commit `b933d9d` then preserved explicit multi-source comparisons and taught the client guide the `leads_only` and `named_title_mismatch` states; 74 focused checks passed. A fresh CPU run of the final 20 retained 93.3% Recall@1/@2 and 100% negative clearance over 60 records. CPU median was 4.491 s and P95 7.829 s, down from the earlier 14.349 s P95. The known CPU drawing miss remains; this is not GPU parity. The independent validator passed.

The complete suite including slow tests on `b933d9d` passed **2,428 tests and skipped 4 in 567.57 s**. Six readers survived three service losses and a client replacement with identical answers. Skips were no 7-Zip, no named external Codex CLI and a POSIX-only scenario. The CUDA release test first required an explicit model path, then separately passed embedding and reranking on GPU in 16.69 s. This is local acceptance, not a substitute for Windows/Linux CI.

The final inventory measured about 106.3 GB under `audit` and 102.5 GB free. Growth is dominated by complete test and restore copies. One auxiliary inventory waiter expired before the full suite finished; this was not a product-test failure, and the post-test rerun passed.

The maintainer then explicitly approved deleting the two completed restore copies. Exactly 28.73 GB were deleted, leaving 124.0 GB free. Logs and final JSON evidence were preserved; V6, models, code and the operating library were untouched. No other deletions occurred.

## Stage 48 · Branch review and release readiness

On December 24, 2026, we reviewed `d92ddf0` against `main` at `0ac6435` without live model sessions, a production rebuild or client-setting changes.

| Check | Observed result | Evidence limit |
| --- | --- | --- |
| Branch | 188 commits ahead, 218 changed files, 26,311 insertions and 473 deletions | This measures accumulated change, not release quality |
| Local diagnosis | No reported errors; one remark about previously linked machine folders | No settings were changed |
| MCP connections | Handshake, one-tool listing and a search passed for every configured connection, including Codex, DeepSeek Harness, Claude Code and Kimi CLI / Kimi Code | Kimi Work is outside this command; semantic readiness and answer correctness are not established |
| Fast suite | 2,387 passed, 3 skipped, 11 deselected in 402.11 s with a neutral Git command configuration | Slow tests are excluded except for the recovery scenario below |
| Recovery | Six concurrent readers passed three service losses and one client replacement; 1 test passed in 29.98 s | The test uses a temporary mini-library, not the production corpus |
| Documentation and privacy | 128 focused checks passed; Ruff and formatting passed on the changed test files | These checks overlap the full suite and are not additional unique tests |

The first broad run produced 2,380 passes and two Git-environment failures; the privacy tests passed separately. A workbook assertion also searched for a forbidden value inside a SHA-256 string. Its scope was corrected to the cells, and eight consecutive repetitions passed. The engineering-reader module separately passed 35 tests. The whole-root formatter also encountered unrelated untracked material, so release acceptance still requires a clean checkout.

No independent finished answers were generated for the current HEAD. The last such answers remain at stage 42. The current state therefore supports transport and recovery confidence, not a release claim. Follow the [0.9.0 stabilization plan](../02_Improvement_Plans/RELEASE-0.9.0.md).

## Stage 47 · Table borders, conditions and units

On December 23, 2026, we replayed the previous 20 pages using the saved OCR boxes. With the same overlap
threshold of 0.70, we found all 65 distinct borders, up from 59. All 11 open controls remained clear.
Correct readings inside matched cells rose from 52 to 57 on CPU and from 61 to 66 on GPU out of 69.
Of 47 context targets, correct units rose from 18 to 20 and from 23 to 27 respectively. After manual checks,
6 CPU and 13 GPU readings retained enough context for review, up from 2 and 10.

We then rebuilt a disposable text index of 20 other PDFs with 1,474 pages. Each pass inspected one whole page
per document with Tesseract and CUDA. We froze two reference fields per page before OCR. Only the first pass
was independent of tuning on this set. The [method](../04_Test_Methodology/README.md) keeps the scales separate.

| Detail view | CPU first | CPU repeat | GPU first | GPU repeat |
| --- | ---: | ---: | ---: | ---: |
| Strict field matches out of 40 | 32 | 32 | 38 | 38 |
| Correct readings inside matched cells out of 34 | 20 | 20 | 28 | 28 |
| Exact reading with correct unit out of 40 | 9 | 11 | 13 | 17 |
| Exact reading with wrong unit out of 40 | 5 | 0 | 5 | 0 |
| Value, unit and required words out of 40 | 0 | 3 | 2 | 7 |
| Enough context after manual checks out of 40 | 0 | 3 | 1 | 5 |

Both passes matched 28 of 33 distinct closed cells. Six open controls stayed clear. Five cells on three pages
remain unresolved. CPU lost four plus-or-minus signs. GPU read both remaining numeric parts correctly but
changed their inline unit lettering. Manual review excluded two GPU matches because one condition had a damaged
unit and one reading lacked the equipment identity. Of ten initial wrong unit assignments across both engines,
one became correct and nine were withheld. Overall, 29 CPU and 23 GPU units remain unresolved.

Both builds passed integrity checks. The page text matched the source snapshot despite 20 missing page metadata
sidecars. Raw boxes and image hashes matched between passes. The two combined runs took 118.1 and 101.6 seconds.
These times include rebuilding the index and cannot establish individual engine speeds. No values were approved,
no production data changed and no new assistant sessions ran.

## Stage 46 · Test rebuild with automatic cell detection

On December 23, 2026, we rebuilt a disposable text index of 20 PDFs and 1,522 pages. We inspected the same
20 whole pages as in stage 45 without giving the detector any target positions. This was a non-vector rebuild
from existing page text. The 20 missing page metadata sidecars produced warnings. Integrity and page text
checks passed. CPU-only readings and links matched the CPU part of the comparison. No new assistant sessions ran.

| Metric on the detail view | CPU before | CPU after | GPU before | GPU after |
| --- | ---: | ---: | ---: | ---: |
| Matched distinct cell boundaries out of 65 | 41 | 59 | 41 | 59 |
| Correct readings inside matched cells out of 69 | 37 | 52 | 44 | 61 |
| Correct unit with an exact value token out of 47 | 2 | 18 | 6 | 23 |
| Wrong unit with an exact value token out of 47 | 2 | 0 | 8 | 0 |
| Value, unit and required words out of 47 | 0 | 8 | 0 | 15 |

The [method](../04_Test_Methodology/README.md) counts shared cells once for geometry. Eleven further fields without
individual closed borders served as controls. None of their centers fell in a detected cell. Four missed cells
were skewed and two had overly narrow interiors. CPU left 29 units unresolved and GPU left 24. Missing links,
conflicting alternatives and missed numbers count as unresolved. Zero wrong units applies only to these targets.

After reviewing complete conditions, signs and identifiers, 2 CPU and 10 GPU matches retained enough context for
review. No value was accepted automatically. The same set informed tuning. Three additional formula checks used
explicit crops. They do not measure automatic formula detection. See the [rebuild options](../../docs/SEARCH.md).

## Stage 45 · Field OCR on the stage 44 documents

On December 23, 2026, we checked the same target page in each of 20 PDFs. The paired columns use 93 manually
located fields rendered at 300 dpi without PDF text. CPU used Tesseract and GPU used local PP-OCRv5 on CUDA.
The whole-page test used a separate resolution and includes localization errors.

| Field | Count | CPU before | CPU after | GPU before | GPU after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Table entries | 64 | 32 | 60 | 61 | 62 |
| Cable schedule fields | 16 | 9 | 16 | 16 | 16 |
| Title block fields | 8 | 3 | 4 | 8 | 8 |
| Expressions | 5 | 2 | 2 | 2 | 2 |
| **Total** | **93** | **46** | **82** | **87** | **88** |

The [scoring rules](../04_Test_Methodology/README.md) allow visual letter equivalents in codes. With that rule,
whole pages yielded 61/93 on CPU and 86/93 on GPU. No previously correct crop regressed. Requiring the reference
alphabet reduced the final crop scores to 72/93 and 77/93. Ten of 76 exact engine agreements differed from the
reference alphabet. Another 15 readings differed between engines and two GPU crops lacked a single usable line.

The inspection found a decimal mark in four sheet numbers, including three missed by CPU. Both engines read two
arithmetic expressions. A fraction bar, a negative power and five raised or lowered digits helped review three
other expressions. These cues earned no credit for a complete transcription. No automatic selection, connection
tracing, new model chats or full-library changes were involved. The same set informed tuning and verification.

## Stage 44 · New documents and changed references

On December 23, 2026, we checked the target page images and froze one question per PDF before searching.
The 20 new documents contained 1,522 pages in total. Each question had a control with a different table number
or drawing part. The control checks whether the original page still appears in the first two results.
A different valid document can answer the changed request.

| Metric | Baseline | Updated |
| --- | ---: | ---: |
| Target first | 13/20 | 20/20 |
| Target in first two | 14/20 | 20/20 |
| Original page retained after reference change | 8/20 | 0/20 |
| Earlier questions, target first | 112/120 | 113/120 |
| Earlier questions, target in first two | 120/120 | 120/120 |
| Median on 20 positive queries, seconds | 0.499 | 0.560 |

All four drawing controls retrieved the requested alternative part first. Of the 16 table controls,
15 returned leads with an unconfirmed-caption warning and one returned no page. The control measures
specific false matches. It does not certify every alternative page. Only the baseline was blind to this set.
Single sequential runs cannot establish a lasting speed change. No chat sessions or answers were generated.

## Stage 43 · Direct retrieval on December 23, 2026

The same six sets of 20 questions ran against a separate, hash-checked database copy with selective OCR.
An initial diagnostic run with a stale index path was excluded. The comparison required the OCR index to be
available for every request. No new chat sessions or answer generation were used.

| Target page | Baseline | Updated |
| --- | ---: | ---: |
| Most recent set, first | 10/20 | 18/20 |
| Most recent set, first two | 12/20 | 20/20 |
| Five earlier sets, first two | 100/100 | 100/100 |
| All sets, first | 104/120 | 112/120 |
| All sets, first two | 112/120 | 120/120 |

All eight corrected pages moved to first place. On the other 112 questions, the same two pages appeared
in the same order. Median retrieval time was 0.529 and 0.531 seconds in single sequential runs. This does
not establish a speed change. The known cases guided the fixes. Answer accuracy, token costs and performance
on unseen material remain unmeasured for this revision.

## Stage 42 results

### Independent answers on December 23, 2026

The paired trial used 20 new PDFs totaling 1,622 pages, with one question per document and two independent
sessions per question. Review covered selected pages. The library was the only connected source. Skill reading,
library use and opening the target image were each confirmed in all 40 sessions.

| Metric | Baseline `2950665` | Candidate `8c857c6` |
| --- | ---: | ---: |
| Complete answers | 20/20 | 20/20 |
| Target page in first two | 10/20 | 12/20 |
| Target page first | 8/20 | 10/20 |
| Drawings with target in first two | 0/4 | 2/4 |
| Median answer time, s | 68.750 | 50.160 |
| P95 answer time, s | 78.640 | 80.020 |
| Median without warning pairs, s | 50.530 | 50.060 |
| P95 without warning pairs, s | 78.640 | 88.660 |
| Uncached input tokens | 694,797 | 686,470 |
| Total tokens | 6,249,230 | 5,867,058 |

Five baseline sessions had connection warnings, leaving 15 pairs for the separate comparison. The first-pair,
uncached input and P95 targets remain open. The reduced median on all pairs cannot be attributed to code alone.

### Separate retrieval and OCR checks

Direct retrieval on five earlier sets improved from 87/100 to 100/100 first-pair hits. This replay used
known questions without answer generation. In a separate two-sheet test of overlapping crops, four repeats
per mode gave median CPU times of 2.430 and 0.976 seconds before and after word reuse. With GPU verification
the corresponding times were 7.901 and 5.678 seconds. All 12 paired outputs matched after excluding timing
and cache flags. Manual review remained required.

See the [method](../04_Test_Methodology/README.md) and [assessment](../01_Audits/README.md).

[Audit index](../README.md)
