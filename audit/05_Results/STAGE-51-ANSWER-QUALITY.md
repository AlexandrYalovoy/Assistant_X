English | [Русский](STAGE-51-ANSWER-QUALITY.ru.md)

# Stage 51 · Engineering answer completeness and latency

December 25, 2026. Base: `main` at `cd99b75`. This was an evidence and cause review without product-code, operating-library or connection-setting changes.

## Decision

The reviewed answer is not acceptable as an engineering parameter-selection answer. The library contains the missing direct evidence. The main causes are an imprecise key-norm filter, static hierarchy-first selection, an unsuitable deep-page expansion and an incomplete answer-coverage check. A wording-only correction is insufficient.

Increasing `deep` depth is not a remedy: on the natural baseline question it returned more adjacent pages from the irrelevant source. A targeted coverage query improved the match set, but one required method still remained only a short match rather than a full page. Retrieval, page allocation and the answer contract must be corrected together.

## Verified engineering evidence

- `N-00502` is the primary source for **RD 39-0004-90**, clause 4.4.3 and table 3, PDF 44–45. It directly links residence time to oil density and viscosity and includes water-content corrections. Its pages state that the document has not applied since May 1, 1995. It must therefore be identified as historical, not as a current mandatory norm.
- `N-01074`, **P4-06.01 M-0013**, version 1.00, PDF 48 and 50–51, distinguishes first-stage gas separation, preliminary dehydration and dehydration. Its tables use density and dynamic viscosity; its process selection also depends on initial water cut and phase inversion.
- `N-00752`, **M-01.13.01-16**, version 1.0, PDF 108, clauses 10.9.7.1–10.9.7.4 and table 24, covers temperature selection through viscosity–temperature relationships and saturated-vapour pressure, residence time by oil type, and explicit corrections for 30–60% water content.
- `L-00004`, PDF 308, remains useful as a preliminary handbook source in °API, but does not replace the direct methodological documents.

The RD and both methodological tables were checked against page images. These sources have different scopes and units; their values must not be merged into one universal table. Water cut was formally mentioned in the reviewed answer's list of missing inputs, but it did not affect the selection method. That is a substantive completeness defect.

## Reproduced retrieval behavior

| Route | Observed evidence | Assessment |
|---|---|---|
| Original natural question, `balanced` | `N-00001` PDF 102 and `L-00004` PDF 308 were the full pages | The technical-water page is irrelevant and displaces direct oil-treatment methods |
| Same question, `deep` | Three of five full pages were `N-00001` PDF 101–103 | Additional depth amplifies the wrong primary source |
| Coverage-targeted `balanced` | `N-01074` PDF 51 and `N-00752` PDF 108 appeared in matches; only the former became a full page alongside `N-00001` | Better query planning helps, but page allocation still blocks a complete evidence answer |
| Exact RD designation and clause | `N-00502` and PDF 44–45 were found | The primary source is present and retrievable |

The original chat used two fallback searches. Its final answer cited pages that had appeared only as short matches, not returned full pages. This violates the required evidence-reading discipline and can make a plausible answer weaker than the available library evidence.

## Structural causes in the current code

1. The static `separator-residence` list starts with `N-00001` PDF 102, followed by other normative pages; `N-01074` PDF 51 is fifth. The topic filter accepts generic time/apparatus wording without requiring the oil medium.
2. `entries_for()` truncates key-norm candidates before question-specific relevance ordering. `visible_hits()` then reserves part of the small public budget for those statically selected pages.
3. In `deep`, `build()` selects primary sources before expansion, including key norms, and places adjacent pages ahead of other direct candidates. The reproduction shows the resulting loss of useful diversity.
4. The second search in the original answer addressed temperature alone instead of closing all missing facets: process stage, density, viscosity, water cut, temperature criterion, source status and applicability.
5. There is no mandatory answer-coverage gate for these facets and no rule preventing a citation based only on a short match when full-page reading is required.

## Latency findings

Separate fallback CLI calls took about 20 seconds each in this investigation. These are cold-process measurements and are not equivalent to warm MCP latency. Stage 50 recorded 22.397 seconds for a cold MCP call and 0.497 seconds for a warm repeat. Repeated cold CLI searches therefore create a distinct delay, while irrelevant page expansion adds context without improving the answer.

The reviewed chat's user and assistant timestamps span 23.850 seconds. This single interval does not decompose model, search or rendering time and is not a performance baseline. No acceleration is claimed.

## Required answer contract

A parameter-selection answer must contain:

1. process stage and apparatus type;
2. the direct time table by density and viscosity with original units;
3. water-cut corrections and separate oil/water flow and working-volume checks;
4. temperature selection through viscosity, vapour pressure, separation quality and available research data;
5. document status, edition, scope and source category;
6. full document titles, exact page references and a separate literature list;
7. image verification for complex tables and explicit limits where evidence is insufficient.

## Correction plan

### P0 · Evidence precision

- Require medium and object compatibility in `separator-residence`; exclude technical-water pages from oil questions.
- Rerank key-norm candidates for the actual question, using hierarchy as a tiebreaker rather than an absolute priority.
- Preserve direct methodological candidates through public-result and full-page allocation.
- In `deep`, place direct pages from distinct relevant sources before adjacent expansions; do not automatically make a generic key norm the primary source.
- Surface document validity status explicitly.

### P1 · Query planning and speed

- Build the second query from uncovered facets rather than rephrasing one parameter.
- Add and test terminology such as water content and retention-time variants without conflating apparatus types or viscosity units.
- Prefer warm MCP `answer_context` plus direct page reading; avoid repeated cold CLI processes for pages already located.
- Keep `balanced` to at most two searches while allowing direct reading of discovered evidence without another global search.

## Acceptance program

Freeze this case as a regression, not independent evidence. Required full-page evidence is `N-00502` PDF 44–45, `N-01074` PDF 48 and 50–51, and `N-00752` PDF 108. Negative controls must reject the technical-water page, the unrelated special-treatment temperature, stage substitution, presentation of the RD as current, and viscosity-unit or density-unit substitution.

Run 20 new natural questions in fresh Kimi Work sessions without codes, page hints or expected answers. Require 20 complete answers, zero false claims and zero missed labeled source-status contradictions, at least 17 first-pair required-page hits, and at least 10% lower median latency and uncached input tokens without higher P95. Report cold and warm paths, all failures, calls, context size and answer completeness separately.

## Evidence limit

This stage establishes the presence of the sources and the failure mechanisms. It does not establish improved finished-answer quality or speed. Those claims require the corrections and independent sessions above.

[Audit index](../README.md)
