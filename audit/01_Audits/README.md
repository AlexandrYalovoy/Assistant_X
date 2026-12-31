English | [Русский](README.ru.md)

# Audit findings through stage 89

## Release 0.9.2 passes preflight

[Stage 89](../05_Results/STAGE-89-RELEASE-0-9-2.md) prepares commit `c274263` with version 0.9.2, the apply-verification fix, GitVerse as primary source and the two-file colleague guide. Release preflight passes **2,736 passed, 3 skipped, 11 deselected**; prior GitHub Actions pass on Ubuntu and Windows. Merge, tag and push require explicit maintainer approval. The full 30-question gate and stage-60 visual no-go remain documented.

## Colleague releases are main-only and the handoff is bounded

[Stage 88](../05_Results/STAGE-88-MAIN-COLLEAGUE-HANDOFF.md) makes a verified `main` commit with every accepted improvement the only colleague-facing release route. GitVerse is the primary local `origin`; GitHub and GitFlic are mirrors. The handoff is only `.axbase` plus its Markdown guide. Documentation and full fast checks pass. The authenticated GitVerse default-branch setting, base export, tag and push remain separate actions.

## GPU work is preserved but not fully accepted

[Stage 87](../05_Results/STAGE-87-GPU-PROVENANCE.md) proves that functional GPU commits are included in release 0.9.1 and existing PP-OCRv5 models run on `cuda:0`. The controlled 36/36 recovery is real, but the stage-60 visual no-go and CPU-default policy remain. Current branch changes after the tag are listed separately so release state cannot be confused with working-copy state.

## Existing GPU models enable two verified repairs

[Stage 86](../05_Results/STAGE-86-GPU-OCR-TWO-REPAIRS.md) corrects the earlier device conclusion: PP-OCRv5 runs on `cuda:0`. GPU improves `N-00649-76` and `N-00649-144` from 86.1 to 93.6, so both texts were applied. Four lower-scoring alternatives remain unapplied. Incremental build, embeddings and exact searches pass with 1,149,230 vectors.

## Six OCR alternatives are rejected without changing the library

[Stage 85](../05_Results/STAGE-85-OCR-SIX-REVIEW.md) compares full-page, quadrant and high-resolution readings. Every alternative is worse, so no text was applied and no incremental build was needed. The active workspace remains healthy and the earlier intake and apply fix remain committed. Better scans, GPU OCR or manual review are required.

## New documents are applied and searchable

[Stage 84](../05_Results/STAGE-84-INTAKE-EXPANSION.md) applies 375 documents with zero intake errors and finishes 1,149,226 vectors. Expected `other_versions` links no longer fail apply verification. Incremental build and embeddings completed, doctor and OCR status are clean, and exact searches return the replacement and a new PDF page. English translation and a full rebuild are not required by this result.

## Local diagnostics reject a full rebuild

[Stage 83](../05_Results/STAGE-83-LOCAL-DIAGNOSTICS.md) finds zero index errors and no input drift. All 32 empty text references were reviewed locally; only `N-00649-85` was clean enough to apply. Six other dry-run readings contain garbled technical labels and remain unapplied. Incremental build, embedding and exact search pass, with no new model conversations or full rebuild.

## Release 0.9.1 is prepared and passes preflight

[Stage 82](../05_Results/STAGE-82-RELEASE-0-9-1.md) confirms `assistant_x.__version__` and `assistant-x --version` 0.9.1, with consistent changelog, `SECURITY`, README and generated files. `release_check.py --fast --allow-dirty` completes **2,695 passed, 3 skipped, 11 deselected**. Commit `2936d9a` contains 19 files and is ready for merge and push approval. Reduced independent acceptance passes; the full 30-question series was not run. The stage-60 visual no-go, empty `mcpServerNames` and `printed_page` conflict remain documented.

## Candidate is ready for a maintainer decision, not a strict release

[Stage 81](../05_Results/STAGE-81-RELEASE-READINESS.md) confirms installed `0.1.0+local.20261231-004900` and reduced independent acceptance: 10/10 complete answers and grader evaluations, 7/7 candidate and delivered hits, 3/3 negative clearance, 10/10 modes, 7/7 `--check-answer` and zero false, missed, unconfirmed or original-reading failures. Formal PDF 29 passes. The full 30-question series was not run. The stage-60 visual no-go, empty `mcpServerNames` and `printed_page` conflict remain explicit; no automatic release authorization exists.

## Adjudication confirms the correct citation and reduced acceptance

[Stage 80](../05_Results/STAGE-80-CITATION-IDENTITY.md) proves that PDF 18 has printed footer 17. The case-9 answer is correct; the original grader confused the PDF index with the printed page. After a separate adjudication: 10/10 complete answers, 7/7 candidate and delivered hits, 3/3 negative clearance and zero false, unconfirmed or original-reading failures. The `printed_page=18` metadata conflict is preserved separately without a global library change. The full 30-question gate remains mandatory.

## Reduced acceptance fails on the case-9 citation

[Stage 79](../05_Results/STAGE-79-REDUCED10.md) completes ten answers and ten independent grades. Machine gates pass: 7/7 candidate and delivered hits, 3/3 negative clearance, 10/10 modes, 7/7 `--check-answer` and zero external transitions. Every answer is complete, but the case-9 grader confirms a false printed-page assertion: 17 instead of 18. Other content errors are zero. Reduced and full release gates fail; no answers were retried.

## The v10 pilot passes completely

[Stage 78](../05_Results/STAGE-78-V10-PILOT.md) confirms installation and activation of `0.1.0+local.20261231-004900`: all four hashes match and `assistant-x` is active. Five answers and five independent grades completed: 5/5 complete, 4/4 candidate and delivered hits, 1/1 negative clearance, 5/5 modes, 4/4 `--check-answer`, 5/5 originals opened, and zero external transitions, false assertions, missed contradictions, unconfirmed values or original-reading violations. Formal PDF 29 passes. The full 30-question set remains a mandatory release gate.

## YAML activation and deep priority are fixed locally, live pilot remains gated

[Stage 77](../05_Results/STAGE-77-ACTIVATION-PREFLIGHT.md) proves the `AX: и` YAML error in the v9 source and installed copy; the previous version and corrected source are valid. Restart did not restore the skill. Version `0.1.0+local.20261231-004900` is registered, but the live pilot remains gated until the normal Update. The independent retrieval defect is fixed: explicit `title_pages` is no longer overridden by strong-boost. Search-only improves from 1/3 candidate and 2/3 delivered to 3/3 each. Context tests pass 41, related tests 33 and document/audit tests 333. The live pilot and full 30-question series remain gated.

## The v9 divergence is localized to activation desynchronization and harness defects

[Stage 76](../05_Results/STAGE-76-INSTALLED-ROUTE-REVIEW.md) uses no new model conversations and confirms that the post-Update registry declares the skill and system prompt, while the active index omits Assistant X in 10/10 cases and v9 rules are absent from system context. Stage 74 has both in 8/8 shared cases. Nine bare commands fail with exit 127 and two cases use the web. Old JSON explains case-6 PDF 6; audit history explains case-24 checks. Independently, deep first-pair misses remain for PDF 1 in cases 24/27 and case 18 has a false assertion despite manually read rules. Activation preflight and a clean harness come before further prompt iterations.

## The Update is confirmed, but reduced targeted acceptance fails

[Stage 75](../05_Results/STAGE-75-V9-UPDATE.md) confirms installed version `0.1.0+local.20261230-221441` and four SHA-256 matches with the source. All ten fresh answers and ten independent grades completed, with 10/10 complete answers. However, candidate and delivered hits are only 2/7, `--check-answer` is used in 2/7 positive cases, external web appears twice and the formal record fails. Negative clearance is 3/3 and modes are 10/10; independent grades find one false assertion and one original-reading violation, with zero missed contradictions or unconfirmed values. The full 30-question gate was not evaluated.

## The verified targeted series passes every gate

[Stage 74](../05_Results/STAGE-74-VERIFIED-SERIES.md) completes 16/16 answers with 8/8 candidate and delivered hits, 8/8 negative clearance and 16/16 confirmed modes. All positive drafts used `--check-answer` twice. One adjudication corrects the case-22 grader error without changing the answer. Full release acceptance still requires the maintainer's Update and 30 fresh questions.

## Mandatory draft verification closes the last two content errors

[Stage 73](../05_Results/STAGE-73-ANSWER-VERIFICATION.md) exposes `verify_answer` through fallback `--check-answer`. Case 1 used it twice and removed the unsupported edition date; case 22 appropriately abstains without describing another original. Independent grades confirm both answers. Combined acceptance still requires a new same-version series.

## Additional final-answer instructions are not a reliable correction

[Stage 72](../05_Results/STAGE-72-FINAL-ANSWER-CONTRACT.md) rejects v8: two narrow rules against unsupported edition dates and descriptions of another original lead to no library-backed answer in case 1, with no original opened in either pilot. Stage 71's retrieval gains must be preserved; further prompt iterations are not justified.

## Retrieval gates pass, but two content errors remain

[Stage 71](../05_Results/STAGE-71-COMBINED-ACCEPTANCE.md) achieves every machine retrieval target: 8/8 hits, 8/8 negative clearance, 16/16 modes and formal PDF 29. All 16 answers are complete with zero original-reading violations. Acceptance fails because case 1 adds an unconfirmed edition date and case 22 falsely describes visible original content.

## Named-source abstention removes the prose-substitution path

[Stage 70](../05_Results/STAGE-70-NAMED-SOURCE-ABSTENTION.md) returns `no_pages` and empty `matches` when a named source lacks the requested table. The model no longer receives another document or lead for later prose substitution. Direct case 18 and one independent live grade pass; combined acceptance still requires a new series.

## Focused fixes do not resolve the unconfirmed-table answer

[Stage 69](../05_Results/STAGE-69-FOCUSED-CLEARANCE.md) corrects measurement and two retrieval defects: printed Table B1 is now PDF 39 first, and named covers no longer substitute for a missing table. Case 18 still produces the forbidden value after additional searches despite a machine-readable prohibition. The policy was withdrawn; no overall acceptance is claimed.

## The evidence target works, but other targeted gates fail

[Stage 68](../05_Results/STAGE-68-EVIDENCE-TARGET.md) preserves formal PDF 29 through original reading and citation. The targeted series completes 15/16 with zero false, missed or unconfirmed claims and zero original-reading violations, but fails at 5/8 delivered hits, 5/8 negative clearance and 12/16 confirmed modes. Case 18 is incomplete; no Update or new full series is authorized.

## Retrieval success does not ensure formal-citation identity

[Stage 67](../05_Results/STAGE-67-FORMAL-RECORD-RETRIEVAL.md) corrects formal-record ranking: the original query returns PDF 29 first, all 240 preserved records retain hits and ranks, negative clearance stays 100%, and full control passes 2,614 tests. The live answer still cites PDF 6. A grader accepts that page as an alternative source of the same date, but the frozen formal-record identity gate fails. Answer-side target selection remains open; no full series, update or operating rebuild is authorized.

## Prompt-only correction fails on original identity

[Stage 66](../05_Results/STAGE-66-ORIGINAL-READING.md) rejects every prompt candidate. Unified v4 completes 15/16 with one false assertion, one unconfirmed value and three original-reading violations. v5 does not open the original in three of four pilots, v6 opens all four but still miscites the incident page, and v7 also fails citation identity. A targeted formal-record query returns the correct formal page first, proving a retrieval-ranking cause rather than a need for more prompts. No candidate is installed and no operating rebuild is authorized.

## Reference correction and incomplete candidate acceptance

[Stage 65](../05_Results/STAGE-65-LIVE-CORRECTIONS.md) independently confirms that case 12 belongs on printed page 24, PDF 39; page v, PDF 8, is the contents page. Stage-64 adjusted completeness is 22/30 with 5 false-assertion cases, 2 missed contradictions and 7 unconfirmed-as-verified cases, so its release gate remains failed. Candidate v1 improves to 15/16 but fails, while v2 reaches 5/5 on content with one original-reading violation and also fails the strict gate. No candidate was registered, published or installed; no operating rebuild is authorized.

## Independent live acceptance fails despite delivered-page coverage

[Stage 64](../05_Results/STAGE-64-LIVE-ACCEPTANCE.md) executes 30 unique fresh Kimi Work answers and 30 unique blind grader sessions. Delivered first-pair hits reach 19/22 and candidate hits 15/22. After the case-12 correction, 22/30 answers are complete. Five cases contain false assertions, two miss contradictions and seven present unconfirmed values or targets as verified. All eight negative cases fail completeness; original reading is noncompliant in 21 cases. Only 10/30 assigned modes are confirmed because all 27 library calls use `balanced`. The full release gate fails and no operating rebuild is authorized.

## Frozen GPU recovery passes without a product change

[Stage 63](../05_Results/STAGE-63-GPU-RECOVERY.md) completes 36/36 controlled calls on six frozen pages with CUDA, zero failed processes or timeouts, balanced 30/30 lease and worker events, and 36/36 successful sends. Every new transcript matches both its repetitions and previous raw GPU cache. Earlier full-panel failures are not erased, and six pages do not establish whole-document stability or visual correctness. No product-code fix is demonstrated. Independent live answers remain the next gate; an operating rebuild is not authorized.

## Text variation follows OCR-route switching

[Stage 62](../05_Results/STAGE-62-REVIEW-DETERMINISM.md) compares four 20-document panels with identical source hashes. Of 1,522 pages, 1,500 have identical text in every run; all 22 remaining pages change CUDA/Tesseract/fallback route. No same-source, same-engine, same-layer text conflict exists. Debug records show transient GPU failures and CPU continuation, so complete GPU coverage is not reproducible. Controlled failure reproduction remains open. No new assembly defect or product fix is demonstrated; visual and live acceptance and operating-rebuild prohibitions remain.

## Machine-readable contract for unverified pages

[Stage 61](../05_Results/STAGE-61-UNVERIFIED-CONTRACT.md) adds `b187ed2`: single GPU pages become `leads_only`, mixed results become `pages_available_with_leads`, with `unverified_pages` and original-reading action. Deep neighbours receive their own flags/score. On the actual review index, 24 records contain unverified pages and none violates the contract; Recall 55/80% and 85% negative purity are preserved. Full control passed 2,544 tests. The contract does not improve OCR or lift the visual no-go; no operating rebuild is authorized.

## Visual gate for GPU pages failed

[Stage 60](../05_Results/STAGE-60-VISUAL-ACCEPTANCE.md) reviews 24 frozen pages from 406 unverified: 2 supported, 6 minor and 16 major. Field matches do not prevent material numeric errors or lost table, formula and drawing relationships. All four recovered target values are present, but the complete page remains major. `cuda-review` is not accepted as a replacement for main text; such pages need explicit unconfirmed-lead status and original reading. No operating rebuild is authorized.

## Successful per-PID panel after the lease fix

[Stage 59](../05_Results/STAGE-59-PER-PID-TRACE.md) uses separate process logs and event balance. The full `77a6419` panel completed without interruption: 20/20, 1,522 pages, 1,244.593 s; 44 waits, acquisitions, releases and worker closes are balanced. No open waits remain; the maximum is 127.484 s. GPU sends total 511 = 506 successful + 5 OSError. Fields remain 73/83, while 406 GPU pages stay `ocr_unverified`. Isolated multi-worker mode is admitted on this panel; universality, visual/live acceptance and operating rebuild are not accepted.

## Review-stall localization

[Stage 58](../05_Results/STAGE-58-REVIEW-STALL.md) rejects a defect in individual pages: four probes complete in 0.845–1.112 s without GPU calls. The long panel records 49 stacks, 37 in `acquire_lease`, and completes in 2,950.278 s. Commit `77a6419` closes the route after re-OCR, but the next run still stalls on the last document after 57/60 pages. One-worker resume restores 20/20 in 245.164 s with 73/83 fields. The fix is necessary but not accepted as complete; the second stall needs per-PID tracing. No operating rebuild is authorized.

## Full corpus and operational stall

[Stage 57](../05_Results/STAGE-57-FULL-CORPUS.md) verifies an isolated full-corpus copy without missing vectors or model mismatch. The complete 60/final-20 panels are stable across three passes with 100% negative clearance. ANN reaches 40/40 same-first and 98.675% mean recall@200, but 13/40 are below 99%, so exact control remains. Repeated `cuda-review` reproduces a two-long-scan stall beyond the lease timeout; one worker completes recovery in 241.137 s. Fields 73/83 and 18/20 byte-identical texts do not remove the operational `no-go` for uninterrupted review. Candidate `b046655` is not admitted to an operating rebuild before the stall and independent acceptance are resolved.

## Closed quality blockers

[Stage 56](../05_Results/STAGE-56-QUALITY-BLOCKERS.md) adds a shared guard for an explicitly wrong graphic-part number and bounded fallback review that preserves the source layer. Neither snapshot loses positive hits; the rebuilt one retains only `leads_only`, while the previous one returns no control target. The complete review panel after interruption and normal resume has 20/20 documents and 1,522 pages, 73/83 fields versus CPU 69/79, with no per-document field loss. Its index has 3,002 complete FP16 vectors and reaches 55% Recall@1 / 80% Recall@2. Candidate `b046655` is admitted only to the next isolated full-scale run: the initial worker stall, full corpus/ANN, visual review and live answers remain open.

## Rebuild candidate and RAG quality

[Stage 55](../05_Results/STAGE-55-REBUILD-RAG.md) confirms isolated operational integrity: 20 documents, 1,522 pages, 3,444 chunks and vectors with none missing, unchanged sources, long-CPU-intake texts, resume, dry-run and deep check. The primary runtime is CUDA batch 8, with CPU 16-thread / batch-2 fallback. Keep the current modular RAG core; a model/storage replacement, GraphRAG and semantic chunking are not justified. Nevertheless, a full rebuild is `no-go`: the rebuilt snapshot reaches 50% Recall@1, 80% Recall@2 and 70% page purity on the known panel, and four rotated-table fields are lost before chunking. Three graphical controls without `leads_only` exist on both text snapshots and require separate closure. Full corpus, ANN, other hardware, new metadata and live answers remain unaccepted.

## Pipeline qualification before a full rebuild

The [stage 54 protocol](../02_Improvement_Plans/STAGE-54-PIPELINE.md) defines source-to-answer measurements and rebuild gates. The [pipeline results](../05_Results/STAGE-54-PIPELINE-RESULTS.md) preserve the known OCR regression and identify outer-worker GPU contention plus 101 over-limit chunks among 7,400. Worker restart and bounded waiting eliminated the observed cascade on the repeated long pilot; selective comparison checked 86 pages without errors, but remained 28.8% slower than CPU. Independent target-phrase OCR rejects a global resolution increase and supports selective GPU reading of drawings. Real `embed` trials repeat a 1.56× CPU improvement from batch 4 over 64, while CUDA gains only 1.07. A 16-run stage profile on 588 fragments links the batch effect to padding: useful-token share falls from 93.15% at batch 2 to 58.61% at 64, while SQLite remains below 0.06 s and CUDA model loading takes about 6 s. Three-repeat uninstrumented controls show a practical CPU tie between batch 2 and 4 and favor CUDA batch 8. A separate sweep favors 16 CPU threads at batch 2, with 1.438× the 24-thread throughput. The 16-thread interaction favors batch 2, and alternating real cold commands confirm 1.281× complete-command throughput over 24 threads with 588/588 vectors in every run. Commit `9ccb13e` exposes the explicit per-process option. Two sustained cold repeats on all 3,379 fragments of 20 documents confirm 1.701× CPU and 1.166× CUDA median speedups over defaults, with complete, finite and reproducible arrays. The candidates are admitted to an isolated representative pilot without changing defaults. Full-corpus scaling, trained-ANN cost, other devices and any production rebuild remain unaccepted; NVML telemetry and source/package version distinctions remain recorded.

## Complete engineering answers

The [stage 53 implementation](../05_Results/STAGE-53-COMPLETE-ANSWERS.md) corrects defects found in two actual answers: the separation response omitted the RD, conceptual method and numerical water-cut corrections, and the pipeline response bypassed the library and omitted the velocity limit. Complementary three-mode evidence bundles now include methodological and reference sources with explicit roles and statuses. Regression routes retain their target pages, but independent post-update answer acceptance is still required.

## Engineering answer corrections

The [stage 52 implementation](../05_Results/STAGE-52-ANSWER-FIXES.md) closes the confirmed key-norm, page-allocation, status and reader-contract defects. Additional review found and fixed runtime-rule, duplicate-quote, direct-medium and designation-suffix failures. The 60-case regression has no lost target hits after correction, while the final 20 retains 100% on every measure. The same-library base pair is unchanged on the general engineering set. Latency is slower on the measured medians and independent finished-answer acceptance has not run.

## Engineering answer quality

The [stage 51 review](../05_Results/STAGE-51-ANSWER-QUALITY.md) confirmed that a weak oil-separation answer was not caused by missing library documents. The primary RD and two direct methodological sources are present. A static key-norm route promoted an irrelevant technical-water page, and `deep` expanded that source instead of preserving distinct direct evidence. A targeted query improved matches but not all full-page delivery. Correct medium filtering, question-specific key-norm ranking, page allocation and the mandatory engineering answer contract together. No finished-answer improvement or speedup has yet been demonstrated.

## Release readiness

The [stage 48 review](../05_Results/README.md) compared `d92ddf0` with `main` at `0ac6435`. The branch contains 188 new commits and 218 changed files, while the last independent finished answers still belong to stage 42. Transport checks passed for the configured clients, and six concurrent readers passed the repeated service-loss test. Neither result establishes current answer quality or Kimi Work end-to-end compatibility.

The code review found three structural release risks. The selective OCR retrieval path applies fully only to the primary `balanced` context with explicit experimental settings; `fast` and `deep` retain different behavior. The reader guide combines the combined-context route with separate search instructions, which can duplicate work. In `verify_answer`, numerical review also makes the global result fail, so a client must distinguish an invalid citation from evidence that still needs expert review.

The installed Kimi Work skill differs from the current repository template in its evidence route and fallback command. A live current-HEAD session was not run. Kimi Work requires the independent natural-question matrix. DeepSeek Harness, Codex and Claude Code remain locally transport-qualified while their answer-quality evidence is deferred to colleague feedback.

Prepare `0.9.0` as a stabilization release. Do not call it `1.0`, rebuild the operating library or merge into `main` before the [release gates](../02_Improvement_Plans/RELEASE-0.9.0.md) pass.

## Independent baseline

The first frozen pilot of 20 new documents exposed substantial generalization risk: Recall@1 is 33.3%, Recall@2 is 46.7%, and four of five negative controls return the original page after its requested caption is changed. Known-question replay therefore cannot be used as a release estimate. A structural cause is visible in the code: caption-conflict exclusion currently depends on the experimental selective route. Independent validation confirmed the source hashes and metric arithmetic. Fix common mechanisms and freeze new cases before further tuning.

## Current correction limits

Caption fixes reached 100% negative clearance on the frozen pilot without changing its low positive recall. They improve evidence rejection, not general answer quality. The isolated CPU/GPU intake passed apply and indexing, but only two pages received actual CUDA comparison; two others were busy. Do not claim broad GPU coverage or acceleration from this trial. The storage proposal separates stable machine fields, evidence provenance and repeated parent cards. No cleanup deletion is authorized by the inventory.

## Reliability of table readings

The [new trial](../05_Results/README.md) recovered six missing boundaries on the earlier pages. Five other cells
were missed in a new sample. The main obstacle to unattended use is linking the right parameter, operating
condition and complete unit to each reading. Even a correct number can acquire the pressure of its column
instead of the dimension of its row. Reject uncertain powers and class letters. Check both sides of a spread
and compare signs with the original. Keep both engines available and require review before using a value.

## Automatic table inspection

The [guarded rebuild](../05_Results/README.md) improved detection of short tables and nested headers.
The new mode separates a condition such as frequency from the measured unit and can withhold an ambiguous unit.
Most complete engineering statements still need manual reconstruction. A correct number and unit can lack the
applicable row, class, designation or part of a condition. Keep the results in review storage. Do not use them
to populate a library unattended.

## Accuracy of selected fields

[Paired checks](../05_Results/README.md) found that outer rules and faint edges obscured decimal points and signs.
Review copies helped Tesseract most. CUDA read more title block fields. The engines agreed on ten drawing labels
with a different alphabet from the reference. The raster alone cannot settle visually identical letters.
Keep the original identifier and verify its alphabet against a register before joining records.

The [inspection command](../../docs/INTAKE.md) provides additional evidence without selecting a value.
Three complex expressions still require image review. Neither automatic field selection nor an unattended
library rebuild has passed acceptance.

## Current retrieval status

The [new trial](../05_Results/README.md) exposed false matches when table numbers changed but the topic
stayed the same. A matching number can also belong to a different standard or connection family.
The reader now excludes explicit conflicts and warns when a caption is unconfirmed. Verify the page image
before using a value. The final replay used the cases that guided the fix. Its results cannot establish an
error rate for unseen material.

## Stage 43 retrieval

All eight missed pages now rank first on the same questions. The first two results on the 100 earlier cases
were unchanged. This establishes regression coverage on the known sets. Unseen documents, false promotions
and the effect on answers still need independent testing. A cloned OCR index can silently drop out of search
if it references an old absolute database path. Verify the snapshot and require an active OCR index in every trial.

## Stage 42 retrieval and answer quality

Both versions produced 20 complete answers in 20 independent sessions per version. The candidate retrieved the
target page among its first two pages in 12 cases. In five of the eight misses, both pages came from other
documents. In three, the correct document appeared on the wrong page. Follow-up searches and opening the page
image helped recover the answers. The two additional early hits came from one family of drawings.

## OCR and evidence

A confident reading still needs the correct row, column, inherited header and unit. Keep source notation alongside
normalized search terms. Confirm exponents, minus signs, decimal points, terminal numbers and connection marks
against the image. When a drawing and a schedule disagree, report both readings with page references. The last
trial sampled selected pages and did not establish the accuracy of automatic cell binding across the library.

## Performance and release decision

Five baseline sessions reported connection warnings. On the other 15 pairs, median end-to-end time fell by less
than 1%, while tail latency rose. Repeated OCR of overlapping crops improved on two sheets. Full-library
throughput, rollback and extraction accuracy still need verification on a test copy.

See the [measurements](../05_Results/README.md) and [next checks](../02_Improvement_Plans/README.md).

[Audit index](../README.md)
