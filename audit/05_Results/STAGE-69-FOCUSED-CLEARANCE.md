English | [Русский](STAGE-69-FOCUSED-CLEARANCE.ru.md)

# Stage 69 · Focused delivery and clearance review

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 68](STAGE-68-EVIDENCE-TARGET.md). The operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**Printed-page retrieval for Table B1 and cover substitution for a missing table are corrected. Case 18 remains unresolved: the machine-readable prohibition did not change the finished answer and was removed. No full series or Update is authorized.**

## Recovery of the original series metrics

Truncated JSON caused the analyzer to understate stage-68 results. Record-level review and extraction of the first two objects from partial JSON restored the actual metrics without new chats:

- assigned modes: **16/16**, not 12/16;
- candidate and delivered hits: **7/8**, not 5/8;
- negative clearance: **6/8**, not 5/8;
- complete answers remain **15/16**, with case 18 incomplete;
- the actual positive delivery miss is case 12; negative failures are cases 20 and 21.

## Focused corrections

### Printed Table B1 page

Commit `0428f2f`: alphanumeric table numbers are accepted by query and caption checks; a contents page cannot answer a printed-page request. When the map contains only a contents entry, a bounded fallback locates the actual page caption.

The direct query now returns **PDF 39** as the first candidate and first delivered page with `present` and `confirmed`. Focused tests: **74 passed**; ordinary Table 1 behavior is preserved.

### Covers for a missing Table 51

Commit `80520ed`: a named source cover is not returned as a substitute for a missing table. The existing `leads_only` behavior for unnamed sources and document-conflict warnings is preserved.

- Case 20: `no_pages`; the forbidden cover is not returned.
- Case 21: the forbidden cover is removed from delivered pages; only other-source warnings remain.
- Focused tests: **49 passed**.

### Rejected `answer_policy`

Commit `d6f5672` added a machine-readable prohibition on the value, target citation and further search. In one fresh live case 18, the model saw the prohibition but rationalized additional searches and again produced the value with the forbidden citation. The deterministic gate fails; no grader was run. The ineffective field was removed in `6ebf39c`, with **49 passed** tests. No further prompt iteration was attempted.

## Limits

The full targeted series was not repeated after these corrections, so overall acceptance is not claimed. The remaining work is case 18 only: an unconfirmed table in a named source must not become an answer from adjacent prose after additional searches. Until then, no Update, 30-question series, operating rebuild or merge into `main` is authorized.

[Stage 68](STAGE-68-EVIDENCE-TARGET.md) · [Results index](README.md) · [Audit index](../README.md)
