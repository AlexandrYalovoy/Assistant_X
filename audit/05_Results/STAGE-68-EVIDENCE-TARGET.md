English | [Русский](STAGE-68-EVIDENCE-TARGET.ru.md)

# Stage 68 · Formal-record evidence target

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; implementation `04225a2`. Continues [stage 67](STAGE-67-FORMAL-RECORD-RETRIEVAL.md). The operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**The single live pilot passes. The machine-readable `evidence_target` prevents substitution of the formal page during original reading and citation. This is neither full-series acceptance nor a reason for an immediate Update.**

## Change and checks

After reranking, retrieval preserves the exact `formal_record_target`. Context turns it into `evidence_target` with `code`, `pdf_page`, citation and mandatory `original_required` and `citation_required`. Its instruction prohibits substituting a repeated header, narrative page or another page with the same value. The field survives agent and merged context without changing the remaining ranking.

- Focused formal-record and context tests: **48 passed**; Ruff and formatting passed.
- Direct JSON: the first page and `evidence_target` are **PDF 29**.
- One fresh Kimi Work answer and one independent grader conversation; `deep` mode confirmed.
- Live: PDF 29 is the first candidate, first delivered page, opened original and answer citation.
- Grader: complete answer, no false assertions or missed contradictions, supported citation and original reading.
- Deterministic target-citation check: **passed=true**.

Full retrieval panels were not repeated: this change adds a contract to the ranking already accepted in stage 67. No 16-case series, new 30-question series, registration, publication or Update was performed.

## Next gate

When the budget permits, repeat the same-version targeted series with mandatory `evidence_target` and target-citation checks. Until then, the result is limited to one successful pilot; no operating rebuild or merge into `main` is authorized.

[Stage 67](STAGE-67-FORMAL-RECORD-RETRIEVAL.md) · [Results index](README.md) · [Audit index](../README.md)
