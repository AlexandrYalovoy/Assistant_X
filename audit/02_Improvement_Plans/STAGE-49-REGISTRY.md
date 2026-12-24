English | [Русский](STAGE-49-REGISTRY.ru.md)

# Stage 49 · Mode registry and baseline boundaries

December 24, 2026. Branch `codex/release-0.9.0-hardening`. This document describes existing behavior without new OCR rules or changes to the operating library.

## Purpose

Before optimization, record which modes, variables and client routes actually change an answer. The entries below describe the branch source; local paths, questions and secrets stay out of the public registry.

## User context modes

| Mode | Matches | Pages | Page characters | Existing behavior |
| --- | ---: | ---: | ---: | --- |
| `fast` | 3 | 1 | 12,000 | No neighboring-page expansion; no selective OCR route |
| `balanced` | 4 | 2 | 24,000 | The selective route requires both OCR settings and these exact parameters |
| `deep` | 8 | 5 | 40,000 | Adds neighboring pages of two leading documents; no selective OCR route |

`answer_context` exists in all three modes, but the guide also contains separate `search_library` and `read_pages` steps. Before stage 50, the existence of the combined tool does not prove a unified route.

## Reading routes

| Route | Activation | Boundary |
| --- | --- | --- |
| Full AX session | `AX:` or explicit library work | Rules depend on the tool set; management needs separate authorization |
| Evidence inside another skill | A source question with `detail="evidence"` | Preserves the calling role; read-only for one question |
| CLI fallback | `assistant-x context` when MCP is unavailable | Returns evidence context, not a finished engineering answer |
| Compact reference mode | LM Studio with `--compact` | Bounded quotations without library management |
| Stop | `AX stop` or an explicit user opt-out | No library lookup until renewed authorization |

## Tool sets

| Set | Presentation | Permissions |
| --- | --- | --- |
| `one_reader` | One `library` tool | Reading and reference export; cloud-agent default |
| `one_evidence` | One `library` tool | Evidence reading and checks only, without export |
| `one_intake` | One `library` tool | Reading, export and inbox intake, without package management |
| `one` | One `library` tool | Every command, including changes after plan confirmation |
| `reader` | Separate tools | Reading and export |
| `all` | Separate tools | Every command |

`--compact` additionally restricts presentation; it is not a separate access permission.

## Experimental and operating variables

| Variable | Initial state | Effect |
| --- | --- | --- |
| `AX_OCR_SEARCH` | Unset | Adds the optional OCR index; a missing or stale index leaves ordinary search available |
| `AX_OCR_RERANK` | Unset | `selective` permits skipping reranking only in the primary `balanced` context with an active OCR index |
| `AX_OCR_ENGINE` | `cpu` | `compare`, `cuda` and `cuda-review` enable experimental GPU routes with different limits |
| `AX_OCR_MODELS` | Unset | Local OCR model directory; no automatic download is allowed |
| `AX_OCR_COMPARE_SCOPE` | `full` | `selective` limits GPU checks to regions with specified triggers |
| `AX_SERVICE_PORT` | `8765` | Initial local port; a free port is selected when occupied |
| `AX_SERVICE_IDLE` | 30 minutes | Idle time before the service exits |
| `AX_LOG_LEVEL` | `WARNING` | `DEBUG` enables extended local traces |

Workspace, path, process and intake variables form a separate group. They must not be copied to another PC without verification; local values stay outside public Git.

## Transport and evidence boundaries

- The bridge supports protocols `2024-11-05`, `2025-03-26`, `2025-06-18` and `2025-11-25`; its default answer is `2025-06-18`.
- Service start is limited to 180 s and a bridge call to 900 s; the client handshake answers before heavy models load.
- Only reads and tool-list requests are retried. A timeout or partial answer with an unknown outcome never authorizes a blind write retry.
- The service accepts only local token-bearing connections. A code-generation change must be detected without mixing old and new answers.
- `page_image` is limited to 12 million pixels and 2 MiB per image. `read_pages` reads at most 15 pages per call.
- A review rebuild accepts 1–64 selected sheets; a PDF is limited to 64 MiB and a stored evidence payload to 8 MiB. Such observations never automatically become quotations or search text.
- `leads_only` means that the requested object is unconfirmed and pages are leads only; `next_action=verify_original_or_report_missing` is terminal, not a reason for identical retries. `named_title_mismatch` prohibits transferring values from another document family.

## Client acceptance boundaries

| Client | Now | After colleagues receive the kit |
| --- | --- | --- |
| Kimi Work | Local checks and the only live independent answer acceptance | Additional findings use the same frozen methodology |
| DeepSeek Harness | Contract, settings and connection; no live acceptance sessions | Answer quality comes from colleague results |
| Codex | Contract, settings and connection; no live acceptance sessions | Answer quality comes from colleague results |
| Claude Code | Contract, settings and connection; no live acceptance sessions | Answer quality comes from colleague results |

Record the candidate version, model, client, mode, question, attempt, completeness, errors, latency and reported cost for colleagues. Never transfer a result between clients as quality evidence.

## Open contract risks

1. Combined and separate reading routes can duplicate work.
2. Transport `ok` does not mean semantic search, reranker or OCR readiness.
3. `verify_answer` distinguishes `citation_checks_ok` from `claim_status`, but global `ok=false` also occurs with `needs_review`; clients need an unambiguous stop rule.
4. Selective OCR retrieval quality cannot be transferred to `fast`, `deep` or a disabled OCR index without measurement.
5. Moving the supplemental OCR index requires binding to database generation and content, not its previous absolute path.

## Independent baseline status

The existing 120 questions are regression. The independent 60-document set and complete isolated snapshot are frozen; the final route reached Recall@1 77.8%, Recall@2 86.7% and negative clearance 100%. A fresh final 20-document set reached 100% / 100%, but the earlier holdout remains a transferability warning. These are direct-retrieval results, not finished-answer grades.

Kimi Work now has 30 frozen end-to-end questions, 10 per mode, but the live sessions have not run. The other clients use only the shared feedback-kit principle without transferring quality claims. Environment, versions and test-index generation are recorded in the local stage log separately from public documents.

[Release plan](RELEASE-0.9.0.md) · [Test methodology](../04_Test_Methodology/README.md) · [Storage proposal](STORAGE-0.9.0.md)
