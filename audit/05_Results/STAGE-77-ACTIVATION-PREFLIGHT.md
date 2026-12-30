English | [Русский](STAGE-77-ACTIVATION-PREFLIGHT.ru.md)

# Stage 77 · Activation preflight and focused fixes

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 76](STAGE-76-INSTALLED-ROUTE-REVIEW.md). No model answers were requested. The operating library, `main`, defaults and installed plugin copy remain unchanged.

## Decision

**The release is not ready, but both principal blockers now have verified local fixes. Restart did not activate Assistant X: a YAML error in SKILL.md was confirmed and corrected in the source. The independent deep first-pair defect was corrected in the search context, producing 3/3 search-only hits. The live pilot remains gated on a registered normal Update and another activation preflight.**

The full 30-question series remains a mandatory release gate. With limited quota, free checks come first, followed by at most five answers with an immediate stop on the first machine failure; graders start only after all five answers pass machine checks.

## 1. Why the skill was absent

After restart, the normal `skill list` still omits `assistant-x`. An empty preflight conversation was created without sending a question or requesting a model turn. The kernel initializes only with the first message, so no answer or quota was required.

A real YAML parser confirmed the distinction:

| SKILL.md | Result |
| --- | --- |
| Previous version | Valid |
| v9 source | `mapping values are not allowed here` |
| Installed v9 | Same `description` error |
| Corrected source | **Valid** |

The cause is unquoted `AX: и` in `description`. The source line was quoted without changing any other text. The installed copy kept its previous SHA-256 and was not edited; no hidden Update occurred. The registry sees the file, but the loader rejects its invalid YAML.

## 2. Deep-priority correction

Before the correction, search-only scored **1/3 candidate and 2/3 delivered**. PDF 29 passed, case 24 missed PDF 1 in both first pairs and case 27 missed it among candidates. PDF 1 was present and had the correct `title_pages` in `Library.search`, but `visible_hits` promoted a second strong result above it.

The change in `assistant_x/search/context.py` skips strong-boost when `title_pages` is explicit and passes stats from `build`. Sorting for other questions is unchanged. A regression test covers the original strong-boost, candidate order and delivered-page order.

Afterward, **3/3 candidate and 3/3 delivered** include PDF 29 and both PDF 1 targets in the first pairs. Context tests: **41 passed**; related search tests: **33 passed**; document-pair and audit-storage tests: **333 passed**. Full fast control: **2,675 passed, 3 skipped, 11 deselected in 416.01 s; Ruff and formatting of 398 files passed**.

## 3. Frugal next gate

1. Version `0.1.0+local.20261231-004900` is registered with read-back confirmation of `status=updatable`; the maintainer now needs to click the normal Update.
2. Repeat activation preflight without sending a question. Stop without quota use if the skill or v9 rules are absent.
3. After successful preflight, run cases `6, 7, 18, 24, 27` sequentially. On the first machine failure, do not create remaining answers or graders.
4. Only after all five answers pass machine checks, create five independent grader conversations. The full 30-question series remains a separate maintainer decision.
5. The empty `mcpServerNames` is reviewed separately and does not replace the documented fallback.

## 4. Status

The context correction is recorded in `efb823d`. The YAML correction remains in the private plugin source and is not tracked by Git. Stage documentation is committed after the full control.

The new version is registered with maintainer approval; the installed copy remains unchanged until the normal Update. No push, publication or operating rebuild was performed. The maintainer's `AGENTS.md` edit and untracked files are preserved.

[Stage 76](STAGE-76-INSTALLED-ROUTE-REVIEW.md) · [Results index](README.md) · [Audit index](../README.md)
