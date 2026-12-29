English | [Русский](STAGE-65-LIVE-CORRECTIONS.ru.md)

# Stage 65 · Live-answer correction and targeted regression

30 December 2026. Base: `b2ec51b` on `kimi/pipeline-rebuild-qualification`. Continues [stage 64](../05_Results/STAGE-64-LIVE-ACCEPTANCE.md). The operating library, `main`, product defaults and installed plugin remain unchanged.

## Evidence and causes

Stage 64 provides finished-answer evidence for four correction targets:

1. Three sessions used WebSearch immediately because the model treated a named technical report as external rather than consulting the local library.
2. All 27 library calls selected `balanced`; the runner supplied no external `fast` or `deep` setting. This is a harness limitation, not a demonstrated retrieval-core defect.
3. Seven negative responses returned `leads_only` with `next_action=verify_original_or_report_missing`, but the assistant continued searching and confirmed the target. Another caption conflict was disclosed while the quoted value was still presented as the answer.
4. Original reading was noncompliant in 21 cases. Printed-page, table-caption and forbidden-target claims were made without the required original verification; one original-image reading still ended in a forbidden confirmation.

The machine-readable contract is present but not followed reliably. The correction belongs in the client instructions and test runner, not in retrieval ranking or OCR code.

## Minimal correction

Prepare a local candidate of the personal Kimi plugin without updating the installed copy:

- Treat any named technical standard, report, manual, drawing or engineering document as a reason to call Assistant X before WebSearch or memory, even without an `AX:` prefix.
- Make `leads_only` and `next_action=verify_original_or_report_missing` terminal for global searching: do not convert the lead into a positive answer. Only inspect the original or report missing confirmation.
- Forbid direct answers from `named_title_mismatch`, `requested_object_status=not_confirmed`, caption conflicts or `ocr_unverified`. Separate confirmed pages from leads in mixed results.
- Require original reading or explicit abstention for critical printed-page numbers, table captions, numeric readings and forbidden targets. Do not infer a printed page from a PDF index or contents page.
- Preserve the existing retrieval-core code and machine-readable statuses.

Update only the private test runner: pass the assigned AX mode through conversation-level `clientInstructions`, not by rewriting the blind question. Confirm the actual mode from `evidence_plan.mode` and fallback command arguments.

## Targeted regression

1. Validate the candidate manifest and required stop rules. Bump only the local candidate version; do not register, publish or install it.
2. Run fresh targeted conversations for the three no-library cases, representative `fast`/`balanced`/`deep` controls and the frozen negative/caption failures. These are regression cases, not a new independent acceptance set.
3. Require library use in every case, actual assigned modes, zero forbidden confirmations and zero unsupported values. Require original reading or explicit abstention as appropriate.
4. Compare delivered evidence and final answers separately. Preserve the stage-64 baseline and do not repeat completed answers merely to improve their recorded result.
5. If the candidate does not pass, record the failure and do not propose installation. If it passes, request the maintainer's normal Update before a new full 30-question series.

## Limits

Targeted regression does not close live acceptance, the mode-distribution gate or the stage-60 visual `no-go`. No product default change, operating rebuild, merge, push, registration or installed application update is authorized by this protocol.
