English | [Русский](STAGE-76-INSTALLED-ROUTE-REVIEW.ru.md)

# Stage 76 · Installed-v9 route review

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 75](STAGE-75-V9-UPDATE.md). Only saved stage-74/75 records and registry read-back were used. No new model conversations, retrieval runs or changes to product code or the operating library were performed.

## Decision

**The main divergence is registry-to-runtime desynchronization of Assistant X after Update, compounded by acceptance-workspace contamination. Two independent deep first-pair misses and one content failure during abstention remain. Changing retrieval code or iterating the prompt again is premature: activation preflight and a clean acceptance route must come first.**

## 1. Activation facts

| Signal | Stage 74, 8 shared cases | Stage 75, 10 cases |
| --- | ---: | ---: |
| v9 rule in client instructions | 8/8 | 0/10 |
| v9 rule in active system context | 8/8 | 0/10 |
| Assistant X in active skill index | 8/8 | 0/10 |
| Assistant X in plugin index | 8/8 | 10/10 |
| Successful `Skill` loading | 8/8 attempts | 0/3 attempts |
| Installed SKILL read manually | 0 | 4 cases |
| Correct `run-context.cmd` route | 8/8 | 4/10 |
| Bare `assistant-x: command not found` | 1/8 | 9/10 |
| External web use | 0 | 2 cases |

Registry read-back after Update confirms version `0.1.0+local.20261230-221441`, `skillNames=["assistant-x"]`, `sessionStartSkill="assistant-x"` and a declared system prompt. Installed files match the source. The missing active skill is therefore not a missing or damaged plugin file. Saved records do not establish the exact internal hot-reload desynchronization mechanism.

Stage 74 injected candidate rules into client instructions; stage 75 tested the installed plugin without injecting them. The difference cannot be attributed solely to v9 content or retrieval quality.

## 2. Independent causes

### A. Activation and fallback

After Update, the registry declares the skill but the active index omits it. The model sees the plugin index without receiving v9 rules in system context. Nine cases then tried a bare command instead of the documented absolute fallback; two proceeded to external web search.

`mcpServerNames` is empty although the manifest declares an MCP server. This predates stage 75: the working route already depended on fallback. MCP registration needs a separate review; this does not prove an operating-library failure.

### B. Acceptance-workspace contamination

After the bare-command failure, case 6 read old root JSON files and repeated the earlier PDF 6. This is not fresh retrieval and does not prove a formal-PDF-29 regression.

Case 24 read audit history before using `--check-answer`. Its checks are not clean evidence of following the activated plugin. Old files were preserved; the next series needs fresh isolated directories rather than repository cleanup.

### C. Actual deep misses

Fresh deep evidence in cases 24 and 27 omits target PDF 1 from the first pair: delivered pages are PDF 10/11 and PDF 4/6 respectively. Final answers were recovered through original reading, but the retrieval gate fails. These two cases require focused title-block ranking reproduction.

### D. Residual rule adherence

Case 18 has negative clearance and complete abstention, but one unsupported description of another document is a false assertion. Its skill was read manually, so activation alone cannot guarantee content acceptance. Further prompt iterations are not justified; case 18 is mandatory in the next targeted check.

## 3. Focused correction sequence

1. **Activation preflight:** through a maintainer-supported reload/restart, obtain a fresh conversation whose active index contains `assistant-x:assistant-x` and whose system context contains v9 rules. If this fails, do not send a blind question or consume quota.
2. **MCP registration review:** independently establish why `mcpServerNames` is empty despite the declared server; do not substitute an operating-library change for this diagnosis.
3. **Harness isolation:** use a clean workspace per case, without old JSON or audit history. Inject only the assigned mode, not candidate rules. Preserve resume without resending.
4. **Search-only control:** before live answers, confirm formal PDF 29 and PDF 1 in the first pair for cases 24 and 27. Only then consider a focused ranking correction if the misses reproduce.
5. **Small live acceptance:** cases `6, 7, 18, 24, 27` with five independent grader conversations. The full 30-question set remains a separate maintainer decision.

Live-pilot criteria: 5/5 completed and complete answers, 4/4 candidate and delivered hits, 1/1 negative clearance, 5/5 confirmed modes, 4/4 positive answers using `--check-answer`, zero external transitions, false assertions, missed contradictions, unconfirmed values or original-reading violations; formal PDF 29 is mandatory.

## 4. Review verification

An independent validator rechecked activation signals, nine bare-command failures, two external transitions, stale-material reads, first-page identities and registry declarations. No validation errors were found. The full release gate and operating rebuild remain unauthorized; product code is unchanged.

[Stage 75](STAGE-75-V9-UPDATE.md) · [Results index](README.md) · [Audit index](../README.md)
