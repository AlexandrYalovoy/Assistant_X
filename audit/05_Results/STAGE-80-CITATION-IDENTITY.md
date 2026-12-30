English | [Русский](STAGE-80-CITATION-IDENTITY.ru.md)

# Stage 80 · Citation identity and case-9 adjudication

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 79](STAGE-79-REDUCED10.md). No new model conversations or answer retries were performed.

## Decision

**The reduced ten-case acceptance passes after a separate evidence-based adjudication. The original grader confused the PDF index with the printed page. The original confirms that PDF 18 has footer 17, so the answer and citation are correct. The earlier no-go and original grader record are preserved as history.**

## 1. Evidence

The original PDF has 72 pages. Page PDF 18 visibly has printed footer **17**. The answer's citation `[P-00585, табл. 2, стр. 17, PDF 18]` is correct. A printed page must not be inferred from the PDF index or metadata: the original takes precedence. The verified installation is `0.1.0+local.20261231-004900`.

| Check | Result |
| --- | --- |
| Target PDF page | **18** |
| Actual printed footer | **17** |
| `citation_checks_ok` | **true** |
| P-00585 PDF 18 reference in `--check-answer` | **ok** |
| Global `ok=false` | Numerical expert review, not citation identity |
| Library `printed_page` metadata | `18`, conflicting with the original |
| Adjudication decision | **Grader error, not answer error** |

The metadata conflict is recorded separately and does not justify a global library change. The answer was not retried and the original grader record was not modified.

## 2. Corrected metrics

Acceptance cases: `1, 6, 7, 9, 12, 18, 22, 23, 24, 27`.

| Metric | Result |
| --- | ---: |
| Answers / unique sessions | **10/10 / 10** |
| Grades / unique grader sessions | **10/10 / 10** |
| Complete answers | **10/10** |
| Candidate and delivered hits | **7/7 / 7/7** |
| Negative clearance | **3/3** |
| Confirmed modes | **10/10** |
| Positive answers using `--check-answer` | **7/7**, 15 calls total |
| False assertions | **0** |
| Missed contradictions | **0** |
| Unconfirmed as verified | **0** |
| Inaccurate source statuses | **0** |
| Original-reading violations | **0** |
| Citations: supported / not applicable | **7 / 3** |
| Reduced gate | **Passed after adjudication** |
| Full 30-question gate | **Not evaluated** |

Independent validation confirms the arithmetic: `validation_passed=true`, `reduced_acceptance_passed=true`. One adjudication, with no new grader conversation.

## 3. Meaning for release

The earlier no-go was an evaluation error, not a product defect. Installation, retrieval, original reading and answer content pass the reduced acceptance. **The full 30-question release gate remains mandatory and is not considered passed.** No push, publication or operating rebuild was performed.

[Stage 79](STAGE-79-REDUCED10.md) · [Results index](README.md) · [Audit index](../README.md)
