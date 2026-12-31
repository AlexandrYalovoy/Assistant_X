English | [Русский](README.ru.md)

# Improvement plan after stage 89

## Obtain approval for release 0.9.2

[Stage 89](../05_Results/STAGE-89-RELEASE-0-9-2.md) records successful release preflight for `c274263`. With explicit maintainer approval, merge the release and audit commits into `main`, date the changelog, create annotated tag `v0.9.2` on the verified `main` commit, and push `main` and the tag separately to GitVerse `origin`, GitHub `github` and GitFlic `gitflic`. Verify every destination and the resulting release workflow. Do not build the base or create PDFs and visualizations.

## Merge the verified branch, then recheck main

[Stage 88](../05_Results/STAGE-88-MAIN-COLLEAGUE-HANDOFF.md) admits the current branch for the maintainer-approved merge. Merge every post-release commit into `main`, then rerun documentation and consistency checks there. Do not build the base, create PDFs or visualizations, tag or push. Later, set GitVerse's web default branch to `main` in an authenticated session and configure its release channel if desired.

## Preserve provenance and test the post-release apply fix

[Stage 87](../05_Results/STAGE-87-GPU-PROVENANCE.md) records the preserved GPU work and its limits. Do not repeat the pipeline merely to rediscover it. Before colleague release, test `51690eb`, distinguish tag `v0.9.1` from the working branch and keep the stage-60 visual no-go explicit. Continue the remaining four pages only with further evidence or better sources.

## Review the remaining four pages and prepare colleague materials

[Stage 86](../05_Results/STAGE-86-GPU-OCR-TWO-REPAIRS.md) applies two verified GPU repairs with 1,149,230 vectors. Next, reassess `N-00649-79`, `N-00649-86`, `N-00649-147` and `N-00649-154` with further GPU review or better sources; do not apply lower-scoring texts automatically. Continue colleague documentation and release testing of `51690eb` separately.

## Use better sources or GPU OCR for six pages

[Stage 85](../05_Results/STAGE-85-OCR-SIX-REVIEW.md) rejects every alternative reading and leaves the active base unchanged. Do not insert the six garbled texts automatically. Seek better scans, an available GPU OCR route or manual verification before any new apply. Continue colleague documentation separately; no full rebuild is required.

## Resume targeted OCR and prepare colleague materials

[Stage 84](../05_Results/STAGE-84-INTAKE-EXPANSION.md) completes intake of 375 documents and verifies search. Next, improve the six rejected readings from stage 83 and review the remaining warnings without a full rebuild. Later prepare English metadata and colleague release documentation. The apply-verification fix `51690eb` needs release testing before any publication.

## Review six rejected readings and remaining warnings

[Stage 83](../05_Results/STAGE-83-LOCAL-DIAGNOSTICS.md) rules out a full rebuild for the current index. Continue with targeted original review and better recognition of `N-00649-76`, `N-00649-79`, `N-00649-86`, `N-00649-144`, `N-00649-147` and `N-00649-154`, then reassess the other 55 warnings. Do not apply garbled dry-run text automatically. `N-00649-85` is applied and verified.

## Obtain merge and push approval for release 0.9.1

[Stage 82](../05_Results/STAGE-82-RELEASE-0-9-1.md) records release `0.9.1` and successful preflight: 2,695 passed, 3 skipped, 11 deselected. Commit `2936d9a` is ready for review. With explicit maintainer approval, merge into `main`, create annotated tag `v0.9.1`, then push separately to GitHub `origin`, GitFlic `gitflic` and GitVerse `gitverse`, verifying each result. A partial push is not complete. The full 30-question series and stage-60 visual no-go remain release limitations.

## Decide on a release based on reduced evidence

[Stage 81](../05_Results/STAGE-81-RELEASE-READINESS.md) confirms candidate v10 is ready for the maintainer's decision: reduced ten-case acceptance passes with zero content errors. Choose either a limited release explicitly marked “ten-case acceptance passed, full 30-question series not run” or defer the strict release until the full gate. Preserve the stage-60 visual no-go, empty `mcpServerNames` and `printed_page` conflict in the decision. No push, publication, merge into `main`, new Update or operating rebuild is authorized.

## Move to the full release gate after correcting the evaluation

[Stage 80](../05_Results/STAGE-80-CITATION-IDENTITY.md) removes the false no-go: PDF 18 has printed footer 17 and the citation is correct. Reduced acceptance passes without answer retries. Preserve the original grade and separate adjudication; do not use the metadata conflict as a reason for a global library change. The next mandatory gate is a full series of 30 fresh answers and 30 independent grades, resumable from saved records and stopped on any defect, by maintainer decision. No push, publication or operating rebuild is authorized.

## Close the citation-content defect before a release decision

[Stage 79](../05_Results/STAGE-79-REDUCED10.md) confirms machine acceptance for ten cases, but reduced acceptance fails on the case-9 printed-page assertion of 17 instead of 18. First address printed-page identity and finished-answer verification; do not start the full 30-question series merely to prove the already established no-go. Retry case 9 or launch new model series only by maintainer decision. No push, publication or operating rebuild is authorized.

## Decide on the full 30-question series after the successful pilot

[Stage 78](../05_Results/STAGE-78-V10-PILOT.md) passes the complete v10 pilot: 5/5 complete answers, 4/4 hits, 1/1 negative clearance, 5/5 modes, 4/4 `--check-answer` and zero content errors. The next mandatory gate is a full series of 30 fresh answers and 30 independent grades, resumable from saved records and stopped on any defect. Start it only by a separate maintainer decision with the remaining quota in mind; the successful pilot is not a release substitute. No push, publication or operating rebuild is authorized.

## Register the fixes and run a frugal live pilot

[Stage 77](../05_Results/STAGE-77-ACTIVATION-PREFLIGHT.md) corrects the source YAML and deep `title_pages` priority, producing 3/3 search-only hits. Version `0.1.0+local.20261231-004900` is registered with read-back confirmation. The maintainer should perform the normal Update, then verify the active index and system rules without sending a question. If successful, run `6, 7, 18, 24, 27` sequentially in clean workspaces and stop on the first machine failure. Grader conversations start only after all five answers pass machine checks. The full 30-question series remains a separate release gate; no push, publication or operating rebuild is authorized.

## Activation preflight first, then a clean small pilot

[Stage 76](../05_Results/STAGE-76-INSTALLED-ROUTE-REVIEW.md) confirms registry-to-active-skill-index desynchronization after Update. Through a maintainer-supported reload/restart, verify `assistant-x:assistant-x` in the active index and v9 rules in system context before sending a blind question. Review the empty `mcpServerNames` separately. Run every case in a clean workspace without old JSON or audit history, injecting only the assigned mode. Before the live pilot, use search-only controls for PDF 29 and PDF 1 in cases 24/27. With maintainer approval, then run cases `6, 7, 18, 24, 27` with independent grades and zero content errors; the full 30-question series is the next separate gate. Do not change product code or the operating library before a reproduced defect.

## Diagnose the installed-v9 divergence before another series

[Stage 75](../05_Results/STAGE-75-V9-UPDATE.md) confirms the Update but rejects the ten-case targeted gate: 2/7 candidate and delivered hits, 2/7 mandatory checks, two external transitions, one false assertion and one original-reading violation. First use saved records to establish why this route diverges from stage 74 without creating new model conversations. Then propose a focused correction and repeat targeted acceptance; the full 30-question series remains required after a separate maintainer decision. No operating rebuild or merge into `main` is authorized.

## Perform the authorized Update, then a fresh full acceptance

[Stage 74](../05_Results/STAGE-74-VERIFIED-SERIES.md) passes every targeted gate with 16/16 answers, 8/8 hits, 8/8 negative clearance and zero false, unconfirmed or original-reading failures. Next request explicit maintainer authorization for the normal v9 Update, then run a new full 30-question series without reusing answers. Do not register, publish or install before that authorization; no operating rebuild or merge into `main` is authorized.

## Make original-image invocation reliable before any update

[Stage 65](../05_Results/STAGE-65-LIVE-CORRECTIONS.md) corrects the reference error but does not admit a candidate. Candidate v1 fails at 15/16 after adjustment; candidate v2 has 5/5 complete answers after adjustment but one original-reading violation. Next make original-image invocation and target identity reliable and rerun a same-version targeted series. Do not install, register or publish a candidate before that gate. Afterwards require the maintainer's normal Update and a new full 30-question series. Preserve the case-12 correction and do not rebuild the operating library or merge into `main`.

## Correct the failed live-answer behaviours

[Stage 64](../05_Results/STAGE-64-LIVE-ACCEPTANCE.md) completes 30 fresh answers and 30 blind grades. It passes delivered first-pair coverage at 19/22 but fails answer acceptance after the case-12 adjustment: 22/30 complete, 5 false-assertion cases, 2 missed-contradiction cases and 7 unconfirmed-as-verified cases. All eight negative cases fail; original reading is noncompliant in 21 cases, and only 10/30 assigned modes are confirmed. Next address mandatory library use, explicit `fast`/`deep` selection, negative abstention, original reading and false or unconfirmed claims. Require a new full fresh series after any correction. Do not change defaults, rebuild the operating library or merge into `main`; the visual `no-go` remains.

## Independent live acceptance with the installed update

[Stage 63](../05_Results/STAGE-63-GPU-RECOVERY.md) passes frozen GPU recovery without a product change, and the installed plugin version is confirmed. Run fresh independent Kimi Work questions without internal codes or expected answers. Grade whether the assistant follows `next_action`, reads originals, reports source status and avoids presenting unconfirmed values as verified. Record positive and insufficient-evidence cases, citations, cold/warm latency and tokens separately. Do not substitute direct CLI retrieval for finished answers, change defaults or rebuild the operating library. The stage-60 visual no-go remains.

## Reproduce transient GPU fallback

[Stage 62](../05_Results/STAGE-62-REVIEW-DETERMINISM.md) localizes every changed page to an OCR-route switch and finds zero same-route text conflicts. Freeze the affected pages and inputs, repeat the failing requests in an isolated worker, and record error class, retry, worker restart and final selected engine. Measure whether recovery restores identical GPU text without increasing failure latency or bypassing `ocr_unverified`. Keep CPU fallback, current defaults and the visual no-go; do not rebuild the operating library. Independently install the registered plugin Update before live answer acceptance.

## Independent live acceptance after Update

[Stage 61](../05_Results/STAGE-61-UNVERIFIED-CONTRACT.md) implements the safe machine-readable unverified-page contract in `b187ed2`. The next gate requires the maintainer's normal Update and fresh independent questions: verify that the assistant follows `next_action`, reads originals and does not present values as confirmed. Score positive, negative/insufficient evidence, citations, latency and tokens separately. Do not change defaults or rebuild the operating base without authorization. The stage-60 visual `no-go` remains.

## Safe delivery of unconfirmed GPU pages

[Stage 60](../05_Results/STAGE-60-VISUAL-ACCEPTANCE.md) rejects `cuda-review` as a main-text replacement: 16/24 pages are major. The next stage must ensure `ocr_unverified` produces an explicit unconfirmed status with original reading, rather than a cosmetic note. Add negative tests for numbers, tables, formulas and drawings, then run independent live answers. Do not change model, storage or defaults. A full rebuild is not authorized.

## Visual and live candidate acceptance

[Stage 59](../05_Results/STAGE-59-PER-PID-TRACE.md) accepts the full isolated multi-worker panel after `77a6419`: lease and worker closes are balanced, with no open waits. The next stage should visually review a stratified sample of the 406 unverified GPU pages, especially tables, formulas and drawings, then run independent live answers with citation support and abstention. Do not change model, storage or defaults. A full rebuild requires separate authorization after these gates.

## Second stall after the lease fix

[Stage 58](../05_Results/STAGE-58-REVIEW-STALL.md) confirms lease waiting and the need for `77a6419`, but not complete removal of the delay. The next stage must write separate per-PID stacks and events for the last document: remaining OCR, `assemble_md`, metadata and worker shutdown. Until a proven fix, use one outer worker or CPU; do not expand multi-worker review. Preserve full-corpus retrieval results. A full rebuild requires separate authorization after independent acceptance.

## Remove the review-worker stall

[Stage 57](../05_Results/STAGE-57-FULL-CORPUS.md) accepts full-corpus retrieval but reproduces a two-scan stall in multi-process `cuda-review`. The next stage must capture step-level traces for those pages, separating GPU request, lease, CPU fallback and assembly, then verify a fix without manual interruption. Until then, run review with one outer worker as the tested workaround. Preserve the full corpus/ANN results and do not change model, storage or defaults. A full rebuild still requires separate authorization after independent acceptance.

## Full-scale candidate acceptance

[Stage 56](../05_Results/STAGE-56-QUALITY-BLOCKERS.md) closes the known fallback defects on the small panel. The next isolated run uses `b046655`, explicit `cuda-review` and CUDA batch 8 while retaining the CPU default. First repeat the long review load without manual interruption and diagnose the initial two-worker stall; then run the previous 60/final-20, full-corpus/ANN, visual GPU-page review and independent live answers. Only afterwards request authorization to rebuild the operating library. Do not mix this acceptance with a model, storage or chunking change.

## Gates before a full rebuild

The [stage 55 result](../05_Results/STAGE-55-REBUILD-RAG.md) admits the runtime candidate to further isolated checks, not an operating rebuild. First recover and visually verify four fields of the rotated garbled table on a copy, then close three existing graphical controls returned as `pages_available` without a protective status. Repeat the text-by-reranker four-cell ablation and previous 60/final-20 regressions, measuring candidate, delivered and citation support separately. Only after quality passes, freeze the commit, test full-corpus/ANN behaviour and request maintainer authorization. Keep the current model, storage, chunking and defaults; pass CUDA batch 8 and CPU 16-thread / batch-2 explicitly.

## Pipeline qualification before a full rebuild

The [stage 54 pipeline protocol](STAGE-54-PIPELINE.md) defines the source-to-answer baseline, independent OCR and retrieval panels, hardware/backend experiments, resource measurements and rebuild gates. Run it on isolated copies before the full source rebuild; no current component is declared optimal without the local comparison.

## Live answer acceptance

Apply the registered plugin update through the maintainer's normal Update action, then run fresh Kimi Work questions without codes or expected answers. Grade complete engineering answers, numerical limits, source-status reporting and false assertions separately from direct retrieval. Record cold and warm latency, calls and tokens; the stage 53 medians are slower and no speedup is established. Propose `0.9.1` only after the live gate and the normal release procedure, without changing `main` or the operating library prematurely.

## Live answer acceptance

Apply the registered plugin update through the maintainer's normal Update action, then run fresh Kimi Work questions without codes or expected answers. Grade complete engineering answers, source-status reporting and false assertions separately from direct retrieval. Record cold and warm latency, calls and tokens; the stage 52 medians are slower and no speedup is established. Propose `0.9.1` only after the live gate and the normal release procedure, without changing `main` or the operating library prematurely.

## Engineering answer-quality corrections

Implement the [stage 51 correction plan](../05_Results/STAGE-51-ANSWER-QUALITY.md) on a separate branch. First require medium compatibility and question-specific key-norm ranking, then preserve distinct direct pages before adjacent expansion. Add the engineering coverage gate and explicit document-status presentation. Use the frozen separation case only as a regression. Run 20 new natural Kimi Work questions after focused retrieval tests; require zero false claims and missed source-status contradictions, at least 17 first-pair required-page hits and the existing latency/token targets without higher P95. Do not claim improvement from direct CLI evidence alone.

## Major release plan

The [0.9.0 stabilization plan](RELEASE-0.9.0.md) defines the decision, work order, client qualification and independent release gates. The [stage 49 registry](STAGE-49-REGISTRY.md) records modes, variables, transport limits and acceptance boundaries. The [storage proposal](STORAGE-0.9.0.md) defines card and database improvements. Freeze new heuristics, establish the current baseline and unify the answer contract before any production rebuild or merge into `main`.

## Previous plan after stage 47

Start from the [two samples](../05_Results/README.md). Recover the five missed cells on three pages. Test faint
rules, short tables and separate panels of a spread. Keep all 65 earlier matches and all open controls. Check
plus versus plus-or-minus, lost powers, split units and the exact device, row and numeric subheading. Measure
each engine before and after each change. Report wrong links, abstentions and complete contexts separately.
Keep this sample for regression. Freeze different pages before the next independent trial. Use disposable
indexes only. Keep the CPU path, original readings and manual review. Do not start assistant chats.

## Previous plan after stage 46

Start with the [automatic table results](../05_Results/README.md). Recover wrapped conditions, individual subheadings
and row units in shared cells. Detect slight skew before sampling borders, then map boxes back to the original.
Keep neighboring rows, wider headers, compound units and printed signs as negative controls. Check missing units
and incorrect units separately. Preserve the CPU path, original readings and abstentions. Freeze an independent
set before retesting. Verify the active index stays readable after an interrupted comparison. Keep new assistant
sessions off for direct OCR work.

## Previous plan after stage 45

Start from the [field trial](../05_Results/README.md). Preserve the CPU path and raw readings. Measure recovery of
missing separators, signs and identifiers against a second sample with known alphabets and ambiguous lookalikes.
Include vertically adjacent values and merged headers. Verify automatic assignment to the correct row, column,
indicator and unit separately from reading a supplied box. Require zero silently accepted conflicting values.

Test complete fractions, multi-character subscripts and exponents on an independent sample. Count exact expressions,
incorrect readings and abstentions separately. Include controls with subtraction, line rules and no displaced digits.
Do not infer connections from cable schedules. Verify topology against actual circuit drawings before claiming support.
Prioritize accuracy over the stage 44 timing change. Keep model sessions off for direct OCR tests.

## Previous plan after stage 44

Repeat paired timing tests in alternating order at least three times. Separate index lookup, reranking and
caption scans. Confirm that legitimate continuations, repeated headers and tables split across columns
remain accessible. Test new source families and check the exact requested row as well as the page.
Keep model sessions out of direct retrieval trials.

## Prior plan after stage 43

The eight misses in the [replay](../05_Results/README.md) are closed on known questions. Freeze this version
before sampling new material. Verify that a stale OCR index is reported and excluded. Test conflicting headings,
same-year catalogs, mixed cable labels and misleading OCR of Roman numerals. Measure false promotions, then
run the paired timing protocol. Keep answer testing separate until independent sessions are authorized.

## Original task prompt after stage 42

Work on a test copy. Read the [open findings](../01_Audits/README.md) and [baseline](../05_Results/README.md).
On the local machine, use `audit/private/README.md` to locate the detailed prompt, frozen answer key, rankings
and original page images. If local evidence is unavailable, record the missing inputs before interpreting results.

1. Reproduce the eight misses. For the five missing documents, trace identifiers, fractional model sizes,
   spelling variants and document families through lexical and vector retrieval. For the three wrong pages,
   inspect inherited headers, formula indices, adjacent rows and context selection. Record each rank change.
2. Keep dotted and undotted tags distinct. Test misleading section numbers, crossed wires without a junction,
   missing conductors and a conflicting schedule. Preserve the printed quantity, its unit and any recalculation
   separately. Avoid rules tied to a particular file, page or answer.
3. Measure cold and repeated OCR separately with CPU Tesseract and optional GPU verification. Reduce image size
   only if headers, units, nearby labels and contradictory sheets remain available. Trace queue time and retries.
4. Replay six prior sets without the model. Alternate order for at least three paired timing runs. Use 20 unseen
   multipage documents for the next independent trial under the [test protocol](../04_Test_Methodology/README.md).
   Include different drawing families and questions with insufficient evidence.

## Acceptance targets

Require 20 complete answers, zero false claims, no missed labeled contradictions and at least 17 first-pair hits.
Aim for at least 10% lower median latency and uncached input tokens, with no increase in P95. Review both the full
set and pairs without connection warnings. Verify interruption recovery, source integrity and rollback on a copy
before requesting approval for any full rebuild.

[Audit index](../README.md)
