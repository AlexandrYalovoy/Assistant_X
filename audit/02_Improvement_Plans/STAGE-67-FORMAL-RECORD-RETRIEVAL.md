English | [Русский](STAGE-67-FORMAL-RECORD-RETRIEVAL.ru.md)

# Stage 67 · Formal-record retrieval correction

30 December 2026. Base: `5d3a0ae` on `kimi/pipeline-rebuild-qualification`. Continues [stage 66](../05_Results/STAGE-66-ORIGINAL-READING.md). The operating library, `main`, product defaults and installed plugin remain unchanged.

## Evidence

The natural incident-date question places narrative page 6 first and omits formal page 29 from the first candidate pair. A targeted formal-record query returns page 29 first and delivered first. That page contains the table caption, the incident-date field and the exact well identifier. Prompt-only candidates v5–v7 do not fix citation identity.

## Minimal generic rule

For a query that explicitly asks for an incident date, prefer a candidate page only when all of these independent conditions hold:

1. The page contains a formal table caption.
2. It contains an incident-date field.
3. It contains every exact identifier phrase extracted from the query, using the existing exact-token matching.

Apply the preference after model reranking without changing model scores, source filters, scopes or other page ordering. Record a small `formal_record` diagnostic count. Do not hardcode a document, page, table number, identifier or answer. A query without the incident-date cue must keep the previous ordering exactly.

## Required tests

- Unit tests cover a valid formal record, missing table caption, missing incident-date field, missing exact identifier, an unrelated query and empty text.
- The original natural query returns formal page 29 as the first candidate and first delivered page, with no change to unrelated query behavior.
- Previous retrieval regression panels preserve target-page hits and negative clearance. Report any rank change explicitly rather than claiming improvement from the single new case.
- Focused and full control suites pass. No operating rebuild or installed update is performed.

## Live regression and limits

After direct acceptance, repeat the incident-date live case with the same candidate instructions. Require the formal page and a correct answer with original reading. If that passes, resume a same-version targeted series before considering a maintainer Update and a new full 30-question series. No merge, push, registration or installed application update is authorized by this protocol.
