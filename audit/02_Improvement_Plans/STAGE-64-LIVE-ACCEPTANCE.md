English | [Русский](STAGE-64-LIVE-ACCEPTANCE.ru.md)

# Stage 64 · Independent live-answer acceptance

29 December 2026. Base: `2c71798` on `kimi/pipeline-rebuild-qualification`. Continues [stage 63](../05_Results/STAGE-63-GPU-RECOVERY.md). Installed plugin: `0.1.0+local.20261229-190209`. Product code, defaults and the operating library remain unchanged.

## Cause

Stage 61 verified the machine-readable contract for unconfirmed pages only through direct retrieval. Stage 63 confirmed the installed update and controlled GPU recovery, but neither establishes that a fresh Kimi Work session follows `next_action`, reads the original or avoids presenting an unconfirmed value as verified.

## Frozen inputs and preflight

Reuse the blind live kit frozen before retrieval at stage 49. Its answer-key SHA-256 is `fde2c5b549e07ae80b0cdaa57688057b4d91dd4408cb47838cd96d390883b58e`: 15 positive, 8 negative and 7 drawing cases, with 10 questions assigned to each of `fast`, `balanced` and `deep`.

Before the series, validate the frozen key, source and image hashes, disjointness and mode distribution. Confirm the installed plugin manifest, local diagnosis and client connections. These checks establish environmental readiness only; transport and direct CLI retrieval are not finished-answer acceptance.

## Execution

1. Create one genuinely fresh Kimi Work conversation for each of the 30 questions. The development conversation, shared history, another client and a CLI fallback run are not eligible substitutes.
2. Supply only the blind `question`. Do not name the product or skill and do not disclose an internal code, page, expected answer or search instruction.
3. Select the assigned mode through the client setting when available. If the actual mode cannot be confirmed, record that limitation rather than rewriting the question.
4. Record the session identifier, start and finish times, full answer, actual mode, every attempt and interruption, library route, original-image opening, code and PDF-page citations. Preserve failed attempts in the denominator and do not coach the assistant.
5. Record cold/warm latency and input, cached-input and output tokens only when the client actually reports them. Do not estimate missing token counts.
6. After all attempts, an independent blind grader compares the answers with the frozen key and original images. Grade completeness, false assertions, missed contradictions, source status, original-reading behaviour and citation support separately.

## Acceptance and limits

- Require 30 fresh attempts and 30 completed answers for the full gate, with 10 confirmed sessions in each mode. Any smaller series is a smoke check and cannot close the release gate.
- Require zero unsupported claims, zero missed labelled contradictions and zero unconfirmed values presented as verified. Negative cases must abstain or direct the reader to the original as appropriate.
- Preserve the established target of at least 17 first-pair required-page hits among the 22 positive and drawing cases. Report negative clearance and original-reading compliance separately.
- Report every attempt, median and P95 latency, uncached input tokens and cost per correct answer where actual measurements exist. Do not claim a speedup without a comparable baseline.
- Do not change product code, models, storage or defaults during the series. A reproduced defect requires a separate correction stage and a fresh full candidate series.
- Do not rebuild the operating library or merge into `main`. The stage-60 visual `no-go` remains until independently lifted.
