English | [Русский](STAGE-66-ORIGINAL-READING.ru.md)

# Stage 66 · Original reading and unified regression

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; protocol `bc2c5bf`. Continues [stage 65](STAGE-65-LIVE-CORRECTIONS.md). The operating library, `main`, product defaults and installed plugin are unchanged. No candidate was registered, published or installed.

## Decision

**No prompt candidate is admitted. Candidate v4 fails its unified 16-case regression, and v5–v7 pilots still select the wrong citation page. Further prompt-only iterations are not justified.**

The correct formal incident page exists and is returned first by a targeted formal-record query. The remaining defect therefore requires a separate retrieval-ranking correction, not another instruction candidate.

## 1. Unified candidate v4

All 16 answers and all 16 independent grades completed and are unique. Every case used the library, and all assigned modes were confirmed: 5 `fast`, 5 `balanced`, 6 `deep`.

| Measure | Result |
| --- | ---: |
| Complete answers | **15/16** |
| False-assertion cases | 1 |
| Unconfirmed-as-verified cases | 1 |
| Original-reading compliant / noncompliant | 12 / 3 |
| Candidate / delivered first-pair hits | 6/8 / 6/8 |
| Negative clearance | 7/8 |
| Original images opened | 10 |

The remaining failures are an unsupported edition date, incorrect PDF-page citations and a forbidden-target citation despite formal abstention. The strict targeted gate fails.

## 2. Pilot v5 and v6

Candidate v5 did not proceed to a full series: only one of four pilot cases opened the original, and the incident-date citation again used the wrong PDF page.

Candidate v6 opened the original in all four cases and confirmed all four assigned modes. All four answers are complete, but one citation is still wrong: the answer cites an earlier narrative page rather than the formal incident-record page. It also did not proceed to a full series.

## 3. Candidate v7 and the retrieval cause

Candidate v7 added a formal-record instruction, but returned the incident date with another incorrect PDF-page citation. Prompt-only correction is therefore ineffective for this defect.

Direct comparison shows the cause:

| Query | First formal result |
| --- | --- |
| Original natural question | Narrative page 6; formal page 29 is not in the first candidate pair |
| Formal-record query with the exact identifier and table cue | **Formal page 29, first candidate and first delivered page** |

The formal page contains both the exact incident identifier and the table caption. A minimal generic ranking rule can be tested: for an incident-date question, prefer a page that contains the formal table, the incident-date field and the exact identifier, without file- or answer-specific rules.

## 4. Next gate

A separate retrieval stage must implement and test that generic preference with unit and regression tests, including the previous retrieval panels and no-loss controls. Only afterwards may a same-version live regression resume. The case-12 reference correction is preserved. No candidate update, operating rebuild or merge into `main` is authorized.

[Protocol](../02_Improvement_Plans/STAGE-66-ORIGINAL-READING.md) · [Stage 65](STAGE-65-LIVE-CORRECTIONS.md) · [Results index](README.md) · [Audit index](../README.md)
