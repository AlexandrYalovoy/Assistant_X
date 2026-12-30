English | [Русский](STAGE-72-FINAL-ANSWER-CONTRACT.ru.md)

# Stage 72 · Final-answer contract v8

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 71](STAGE-71-COMBINED-ACCEPTANCE.md). Product code, the operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**Candidate v8 is rejected. Narrow final-answer instructions did not produce an acceptable result: case 1 has no library-backed answer. Further prompt iterations are not justified.**

## Evidence before the candidate

In case 1, the page and clause 105 are confirmed, but the edition date is absent from both the document card and page. The model added it rather than retrieving it.

In case 22, the first retrieval correctly returned `no_pages`, after which the model guessed another document and misdescribed its original. This is not a retrieval defect.

## Pilot v8

Only two restrictions were added: never add an edition date outside returned evidence, and never describe another document's original when abstaining or guess a page code for another check. Only cases 1 and 22 were run.

- **Case 1:** the answer reports a fallback error and omits the confirmed clause 105. The library was called, but no original was opened; this is a regression from the successful stage-71 answer.
- **Case 22:** the answer is a formally appropriate abstention without a value or forbidden citation, but no original was opened either.

No independent grader sessions were run because the overall pilot already fails. The candidate was not registered, published or installed; no full series or Update was performed.

## Next gate

Preserve the stage-71 retrieval results: 16/16 complete answers, 8/8 hits, 8/8 negative clearance and 16/16 modes. The remaining errors need a reliable fallback and final-answer verification against evidence, not more instructions. Until then, no 30-question series, operating rebuild or merge into `main` is authorized.

[Stage 71](STAGE-71-COMBINED-ACCEPTANCE.md) · [Results index](README.md) · [Audit index](../README.md)
