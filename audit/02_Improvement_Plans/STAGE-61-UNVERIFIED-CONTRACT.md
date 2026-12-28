English | [Русский](STAGE-61-UNVERIFIED-CONTRACT.ru.md)

# Stage 61 · Contract for unconfirmed GPU pages

28 December 2026. Base: `6188f18` on `kimi/pipeline-rebuild-qualification`; lease fix `77a6419`. Continues [stage 60](../05_Results/STAGE-60-VISUAL-ACCEPTANCE.md). The operating library and defaults remain unchanged.

## Cause and plan

The visual panel produced 16/24 `major` verdicts, so `page_note` warnings are insufficient when the overall status remains `pages_available`.

1. Detect `ocr_unverified` in every returned page's risks.
2. Use `leads_only` when every page is unconfirmed and `pages_available_with_leads` for a mixed result.
3. Add machine-readable `unverified_pages`, an original-reading `next_action` and explicit `stop_reason`; do not remove leads or hide their text.
4. Test single, mixed and ordinary output in every mode. Do not change model, storage, chunking or defaults.
5. Repeat focused and full tests and the review-panel statuses. A full rebuild remains unauthorized until independent live acceptance.
