English | [Русский](STAGE-67-FORMAL-RECORD-RETRIEVAL.ru.md)

# Stage 67 · Formal-record retrieval correction

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; protocol `3477c79`; implementation `fd41579` and `41e0400`. Continues [stage 66](STAGE-66-ORIGINAL-READING.md). The operating library, `main`, product defaults and installed plugin remain unchanged. No registration, publication or update was performed.

## Decision

**The retrieval correction passed direct acceptance and every preserved regression, but the stage is not admitted for update: the live answer again selected the wrong PDF citation page. The full 16-case targeted series was not run.**

Search now returns formal page 29 as the first candidate and first delivered page. The finished answer nevertheless cited narrative page 6. The ranking defect is corrected, but target-page selection during answer formation remains defective.

## 1. Implemented rule

For an explicit incident-date question, preference after model reranking is limited to pages with all of these independent cues:

1. An actual table caption at the start of a line, including a Markdown caption; a table reference in prose does not qualify.
2. The `Incident Date` field.
3. Every exact identifier extracted from the question, case-folded and bounded by strict token boundaries.

The pool is supplemented through existing pages and source filters. Formal candidates follow source position deterministically without changing model scores. Diagnostics are recorded in `formal_record`. The later `agreed_page` merge cannot undo this preference. No document, page, table number, identifier or answer is hardcoded.

## 2. Direct acceptance and regressions

| Check | Actual result |
| --- | ---: |
| Formal page for the original natural query | **PDF 29 — first candidate and first delivered page** |
| Focused rule and merge tests | 10 passed |
| Focused, ASCII and audit-storage repeat | 14 passed |
| Preserved panels, three passes | 240 records |
| Lost hit / first-hit / candidate coverage | 0 / 0 / 0 |
| Lost negative clearance | 0 |
| Rank changes against the baseline | 0 |
| 60-case Recall@1 / Recall@2 | 75.56% / 88.89% |
| 60-case candidate coverage / negative clear | 93.33% / 100% |
| Final-20 Recall@1 / Recall@2 / negative clear | 100% / 100% / 100% |
| Full fast control | **2,614 passed, 3 skipped, 11 deselected** |
| Ruff and formatting | Passed; 398 files already formatted |

Independent validation confirmed the arithmetic, active ANN and record-level identity of all 240 results with the preserved baseline. The first full control found two known Git-environment failures and Cyrillic literals in the new Python code. Neutral `GIT_CONFIG_COUNT=0` resolved the first two; the literals were converted to Unicode escapes without changing behavior, and the full control then passed.

## 3. Live pilot and rejection

One fresh Kimi Work answer and one independent grader conversation were created. The library was used, `deep` mode was confirmed and an original image was opened. The first retrieval actually contains PDF 29 as the first candidate and first delivered page.

The finished answer gives the correct date but cites **PDF 6 instead of PDF 29** and opens the original of PDF 6. The independent grader judged the answer complete and accepted PDF 6 as an alternative source of the same incident-date header. That does not override the frozen protocol: the deterministic check requires a citation to formal page 29, so the pilot fails.

Content quality and mandatory formal-record identity are therefore recorded separately. No same-version full series, maintainer Update or new 30-question series was performed.

## 4. Next gate

A separate answer-side target-selection contract is needed: the first confirmed formal record must not be replaced by an earlier narrative match after successful retrieval. No finished-answer correction is proven before a repeated live pilot. Any subsequent change must pass focused and no-loss regressions again; the installed plugin and operating library remain unchanged.

[Protocol](../02_Improvement_Plans/STAGE-67-FORMAL-RECORD-RETRIEVAL.md) · [Stage 66](STAGE-66-ORIGINAL-READING.md) · [Results index](README.md) · [Audit index](../README.md)
