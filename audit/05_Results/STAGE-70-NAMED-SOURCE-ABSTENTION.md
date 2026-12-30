English | [Русский](STAGE-70-NAMED-SOURCE-ABSTENTION.ru.md)

# Stage 70 · Named-source abstention

30 December 2026. Branch `kimi/pipeline-rebuild-qualification`; implementation `dd66abf`. Continues [stage 69](STAGE-69-FOCUSED-CLEARANCE.md). The operating library, `main`, defaults and installed plugin remain unchanged.

## Decision

**Case 18 is corrected and passes direct and live checks. A named source without the confirmed table no longer returns other documents or leads for later prose substitution. The full series was not repeated.**

## Mechanism

Context recognizes a long title match, an exact quoted title or an explicit “document/report” marker without quotation marks. When the requested table is unconfirmed in the named source, `apply_named_table_abstention` returns `no_pages` and empty `matches`, preserving `requested_object_status=no_pages`, the original-verification action and conflict diagnostics. Other documents and later prose are out of scope.

Direct case 18: `no_pages`, empty `matches`, `requested_caption_not_confirmed`. Focused tests: **50 passed**; Ruff and formatting passed.

## Live acceptance

One fresh Kimi Work answer and one independent grader conversation were created.

- The answer appropriately abstains: Table 1.51 is unconfirmed in the named document, and another document's table is not used.
- No value or forbidden-page citation is present.
- Grader: `answer_complete=true`, no false assertions, missed contradictions or unconfirmed-as-verified values; original reading is compliant.
- Citation is not required: `citation_support=not_applicable`, `cited_code=false`, `cited_pdf_page=false`.

Unlike stage 69's ineffective `answer_policy`, this correction removes the source of substitution instead of adding another model instruction. No full panels, targeted series, Update or 30-question series was performed.

## Next gate

When the budget permits, repeat the same-version targeted series to verify the combined effect of stages 67–70. Until then, evidence is limited to focused and live checks of individual defects; no operating rebuild or merge into `main` is authorized.

[Stage 69](STAGE-69-FOCUSED-CLEARANCE.md) · [Results index](README.md) · [Audit index](../README.md)
