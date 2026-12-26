English | [Русский](README.ru.md)

# Development history

## Milestones

| Stage | Change | Evidence and decision |
| --- | --- | --- |
| Early audits | Release checks and engineering review | [Archive](../06_Archive/README.md) and local historical records |
| 01–27 | Question bank, CPU and GPU OCR, hybrid retrieval, units and initial search | Keep retrieval scores separate from answer grades |
| 28–35 | Cell review, test rebuilds, grids, stamps and semantic binding | Retain disputed readings for review |
| 36–41 | Connection recovery, ranking, equipment labels and repeated OCR | Keep reuse scoped to a live connection in `2950665` |
| 42 | Search changes in `217a7cc`, verified word reuse in `99ca4b5` and narrow-table readings in `8c857c6` | [Paired results](../05_Results/README.md) and [remaining work](../02_Improvement_Plans/README.md) |
| Audit migration | Private exclusion in `4e26391` and common audit index | Preserve the complete local history and use this directory for new work |
| 43 · 2026-12-23 | From `082ae28` to `e2dbaf0`, locate table rows and wiring sheets in one filtered source | [Direct retrieval](../05_Results/README.md) reached 120/120 in the first two pages on known sets. Verify false positives on fresh material before wider use. |
| 44 · 2026-12-23 | From `bfd75ba` to `13bd6b7`, verify captions, model identifiers and drawing variants | [Retrieval and controls](../05_Results/README.md) passed on the fixed set. Check timing and generalization separately. |
| 45 · 2026-12-23 | From `4e1f7e4` to `7c3e44e` for field review and `81862c9` for formula marks | [Paired OCR](../05_Results/README.md) supports manual review. Keep complex expressions and ambiguous codes out of automatic acceptance. |
| 46 · 2026-12-23 | From `27adac7` to `2543602`, add table and formula inspections to guarded test builds | [Rebuild trial](../05_Results/README.md) passed artifact checks. Retain human review for incomplete context and uncertain units. |
| 47 · 2026-12-23 | From `5ce4b49` to `b24f590` for tilted cells and `485e4fa` for unit scope | [Two samples](../05_Results/README.md) support review only. Resolve five missed cells, signs and incomplete conditions. |
| 48 · 2026-12-24 | Reviewed `d92ddf0`, the two relevant branches, audits, architecture and target-client contracts without product code changes | [Release readiness](../05_Results/README.md) is not established. Follow the [0.9.0 stabilization plan](../02_Improvement_Plans/RELEASE-0.9.0.md); keep `main` and the operating library unchanged. |
| 49 · measured candidate, 2026-12-24/25 | The hardening branch through `b933d9d` preserves named sources, exact objects, PDF addresses and title pages; bounds named reranking; rejects unconfirmed contents-page answers; isolates project checks from unrelated files; removes the redundant global pass for named sources; adds lead-only and source-identity conflicts; and places the exact longest designation ahead of its parent. Restoration and rollback passed on copies; a fresh 30-question live kit is frozen | [Results](../05_Results/README.md): 86.7% Recall@2 on the 60-case set and 100% on a fresh final 20, with 100% negative clearance. CPU reached 93.3% with one drawing difference and higher latency. Restoration retained content and control searches, and rollback selected the previous generation. The live series has not run and final release approval remains open; `main` and the operating library are unchanged. |

| 50 · separate V6 acceptance, 2026-12-25 | Prepared the separate `assistant-x-v6-acceptance` plugin with `one_evidence`; `f9ca9e5` prevents a cold word-only answer through model waiting and `semantic_pending`; `b919264` preserves ranked evidence, exact code/PDF addresses, marked images and clause ranges | [Acceptance environment](../05_Results/README.md): cold and warm MCP runs found the correct page. The initial installed configuration matched the source. The first real chat selected the old skill and hit OldBase again. Targeted V6 fallback checks now return the retention-time table and only the requested `N-00499` page with verified highlighting; the neutral full fast run passed 2,424 tests. The latest source awaits authorized Update. The operating library and original plugin are unchanged. |
| 51 · engineering answer quality, 2026-12-25 | Evidence and cause review from `cd99b75`, documented in `435e186` on `codex/answer-quality-separation`; no product-code or operating-library changes | [Stage 51](../05_Results/STAGE-51-ANSWER-QUALITY.md) verifies the direct RD and methodological sources and isolates key-norm filtering, page-allocation and answer-contract defects. `deep` alone is rejected as a fix. Correction and independent live acceptance remain open; no speedup is claimed. |
| 52 · answer-quality implementation, 2026-12-25 | `c54114c`, `f58c00b`, `717b8e4`, `7321896`, `1309d3c`, `8785be4`, documented in `2ee7b94` on `codex/answer-quality-separation` | [Stage 52](../05_Results/STAGE-52-ANSWER-FIXES.md) implements the corrections and additional defects found during review. No hit regressions remain on the 60-case set; final 20 is 100% on all measures and the full fast suite passes 2,442 tests. The general engineering pair is unchanged. Live answer acceptance and the maintainer's plugin Update remain open; latency is not improved. |
| 53 · complete engineering evidence, 2026-12-26 | `b58ab1d`, `9419c20`, `3e9bb89`, `ea0d468`, `b9504d8`, documented in `21e7616` on `kimi/answer-quality-separation` | [Stage 53](../05_Results/STAGE-53-COMPLETE-ANSWERS.md) adds complementary three-mode evidence bundles and corrects the actual separation and pipeline answer defects. No hit regressions remain on the 60-case set and final 20 stays at 100%. Two authored answers pass citation checks. Live post-update acceptance and the maintainer's plugin Update remain open. |
| 54 · pipeline qualification and long-load recovery, 2026-12-26/27 | From `07d0168`: protocol `0c01fb8`, measurements `5d5d638`; GPU changes `4ccb89a`, `5121e5c`, `3de4f1a`, `ad5c1a9`; reports through `6d3ce47` on `kimi/pipeline-rebuild-qualification` | The [pipeline results](../05_Results/STAGE-54-PIPELINE-RESULTS.md) record known and independent OCR panels, real `embed` sweeps and 20-document pilots. The final selective route preserves texts and checks 86 pages without worker errors, but is slower than CPU. Independent acceptance on other data, AMD/Intel and any operating-library rebuild remain open. |

## Recording a stage

Append the date, stage, base and candidate commits, change, acceptance decision, test report and open issues.
Put raw evidence and reproducible commands in the local log for that stage. Keep earlier decisions visible
when a later test changes the conclusion.

[Audit index](../README.md)
