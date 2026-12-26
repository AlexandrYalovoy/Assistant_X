English | [Русский](STAGE-52-ANSWER-FIXES.ru.md)

# Stage 52 · Engineering answer corrections and regression results

December 25, 2026. Branch `codex/answer-quality-separation`, base `cd99b75`. Product changes: `c54114c`, `f58c00b`, `717b8e4`, `7321896`, `1309d3c`, `8785be4`.

## Decision

The planned retrieval, evidence-status and reader-contract corrections are implemented and regression-qualified on the frozen sets. The natural separation question no longer returns the technical-water page. The targeted route returns full pages `N-01074` PDF 51 and `N-00752` PDF 108 with every required coverage facet present. The RD validity notice is explicit in context and direct page reading.

No finished-answer improvement or general acceleration is claimed. Live independent chats and the maintainer's plugin update remain open. A patch version `0.9.1` is proposed for a later approved release; version files were not changed.

## Implemented corrections

- Key norms use question-specific evidence relevance, with hierarchy and topic fit as tiebreakers.
- Explicit quote-medium conflicts are rejected in key and ordinary hits, without filtering an explicitly named source. Water-phase evidence remains available in oil-treatment sources.
- Runtime topic rules apply to the existing index without rebuilding the operating library.
- Identical parent/part key quotes are deduplicated. Two strong direct methods can receive both balanced full-page slots before a generic key norm.
- `coverage` lists missing process-stage, density, viscosity, water-cut, temperature, source-status and applicability facets. It reports term presence, not a proof of answer correctness.
- `source_status` preserves a validity notice from the page header and is also shown by `read_pages`.
- The reader guide and plugin require facet-driven follow-up search and direct `read_pages` for match-only evidence. A snippet is not a fully read page.
- A false internal-code match inside an official designation no longer hides the verified named document.
- The established deep order was retained after A/B checks: two leading sources, their continuations, then other candidates. Restricting expansion to direct sources alone was rejected as harmful.

Additional fixes cover runtime rule loading, direct-hit medium bypass, water-phase false rejection, parent/part duplication, minimal client configurations without `catalog`, and the EPA designation-suffix defect.

## Targeted evidence results

- Natural balanced question: `N-01074` PDF 51 plus a relevant oil-treatment example, `L-00001` PDF 230. The technical-water page `N-00001` PDF 102 is excluded.
- Coverage-targeted balanced question: `N-01074` PDF 51 and `N-00752` PDF 108; `missing_facets=[]`.
- `N-00502` PDF 44–45 reports `not_in_force` with the source notice. Direct reading shows the same status.
- The EPA case returns `N-01997` PDF 28 and the requested table caption.

These are evidence-route checks, not independent finished answers.

## Frozen 60-case regression

| Metric | Before | After |
| --- | ---: | ---: |
| Recall@1 | 77.78% | 75.56% |
| Recall@2 | 86.67% | 88.89% |
| Negative clearance | 100% | 100% |
| Hit regressions | — | 0 |
| Median, seconds | 0.925 | 1.078 |
| P95, seconds | 1.355 | 1.581 |

One drawing case improved. No target-page hit was lost after the identifier correction. One same-document target moved from first to second place; this is retained as a warning rather than hidden. Latency increased and is not presented as an improvement.

## Final 20-case regression

Recall@1, Recall@2 and negative clearance all remained 100%, with no hit improvements or regressions. Median latency was 1.162 seconds against 0.933; P95 was 1.722 against 2.380 seconds. These measurements do not establish a general speed change.

## Same-library pair against the base commit

A separate `cd99b75` code copy was tested against the same operating library to avoid using outdated documentation metrics as the baseline.

| Mode and measure | Base | Candidate |
| --- | ---: | ---: |
| Balanced, expected pages read | 14/26 | 14/26 |
| Balanced, expected values | 7/12 | 7/12 |
| Deep, expected pages read | 15/26 | 15/26 |
| Deep, expected values | 8/12 | 8/12 |

The retained deep order therefore preserves the original engineering-set outcome while the targeted separation evidence improves.

## Verification and plugin state

- Full fast suite: **2,442 passed, 3 skipped, 11 deselected in 423.25 seconds**.
- Ruff and formatting passed for 397 tracked Python files.
- Plugin source validation: 0 errors and 0 warnings; registry read-back passed for `0.1.0+local.20261225-203527`.
- Registry state is `updatable`; the installed version remains `0.1.0+local.20261225-155852`. The installed copy was not edited and requires the maintainer's Update action.

## Remaining acceptance work

Run independent natural questions in fresh Kimi Work chats after the plugin update. Measure complete engineering answers, false assertions, source-status reporting, cold/warm latency and token use separately. Direct retrieval sets do not replace that acceptance. `main`, the operating library and the installed plugin copy were not changed.

[Audit index](../README.md)
