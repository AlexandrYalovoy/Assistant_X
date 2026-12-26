English | [Русский](STAGE-53-COMPLETE-ANSWERS.ru.md)

# Stage 53 · Complete engineering evidence and answer review

December 26, 2026. Branch `kimi/answer-quality-separation`. Implementation: `b58ab1d`, `9419c20`, `3e9bb89`, `ea0d468`, `b9504d8`.

## Decision

The review of two actual answers exposed failures that the earlier retrieval-only acceptance had missed: the separation answer omitted the RD, the conceptual method and numerical water-cut corrections, while the pipeline answer did not call the library and omitted the numerical velocity limit. The new three-mode evidence route addresses both defects and includes methodological and reference sources instead of discarding them by hierarchy.

No independent post-update chat has run yet. Live finished-answer acceptance remains open, and no general acceleration is claimed.

## Three evidence modes

- `fast`: one best page and a direct fact, without adding other source families.
- `balanced`: up to 10 matches and 6 full pages, with up to two complementary searches in one warm process.
- `deep`: up to 18 matches and 12 full pages, leading sources and continuations, alternatives and contradictions.

`evidence_plan` records searches. `evidence_role` distinguishes standards, methodologies, reference books and examples. `coverage` lists missing engineering facets without treating term presence as proof of a complete answer. `source_status` exposes historical documents. `pages_available_with_leads` and `unconfirmed_pages` distinguish full evidence from unconfirmed OCR captions without discarding the rest of the bundle.

## Separation evidence

Balanced and deep now contain `N-01074` PDF 51–52, `N-00502` PDF 44–45, `N-00752` PDF 108 and the reference example `L-00001` PDF 230. The RD table is present as a full page. The conceptual method covers temperature, density, viscosity and water cut. The 30–60% water-content corrections and the RD historical status are explicit. `missing_facets=[]`.

The RD table caption remains OCR-unconfirmed, so the result is `pages_available_with_leads` and identifies the exact pages for image verification. It does not downgrade the other methods or hide this limitation.

## Pipeline evidence

Balanced now contains `N-00001` PDF 36 with clause 6.2.1.9 and table 1, including the **5–20 m/s** hydrocarbon-gas range; `N-00001` PDF 43 for hydraulic and thermal calculation; and `L-00340` PDF 288 for wet-gas accumulation and critical carryover velocities. `missing_facets=[]`. A numerical limit is therefore present alongside the diameter formula and multiphase constraints.

## Regression results

The complete route has no target-page hit regressions on the 60-case set. Recall@2 is 88.89% against 86.67%, negative clearance remains 100%, and one drawing case improves. Recall@1 is 75.56% against 77.78%; this remains visible as a warning. Median latency is 1.018 seconds against 0.925, and P95 is 1.968 against 1.355 seconds.

The final 20 retains 100% Recall@1, Recall@2 and negative clearance, with no hit changes. Median latency is 1.394 seconds against 0.933; P95 is 2.038 against 2.380 seconds. These results do not establish a general speed improvement.

## Finished-answer checks

Two complete answers were drafted and checked against the engineering contract: requirements, numerical limits, selection algorithms, alternatives, limitations and literature. Both returned `citation_checks_ok=true`, with all referenced documents and pages present and no mismatched quotations. `claim_status=needs_review` remains for numerical engineering claims and is not misreported as either an automatic failure or automatic proof of correctness.

These are reviewed authored answers, not independent chats after the plugin update.

## Additional corrections

- A broad question is no longer narrowed to the first document; complementary profile searches are included.
- Handbooks and historical methods remain available with explicit source roles instead of being discarded by hierarchy.
- AX remains active for subsequent engineering questions in the same conversation.
- Merged context enforces page and character limits using whole pages only.
- Stale weak-match warnings are removed after successful supplemental retrieval.
- Lightweight reader and CLI compatibility is preserved without eagerly initializing a database.
- Unconfirmed table captions are attached to specific pages instead of devaluing the entire package.

## Verification and plugin state

Full fast suite: **2,456 passed, 3 skipped, 11 deselected in 397.91 seconds**. Ruff and formatting passed for 397 tracked Python files. Documentation and audit-link checks passed 153 tests.

The plugin source is `0.1.0+local.20261226-011254`, with 0 validation errors and 0 warnings and verified registration. The installed version remains `0.1.0+local.20261225-203527`; the state is `updatable` and requires the maintainer's Update action. `main` and the operating library were not changed.

## Remaining work

After the plugin update, run fresh natural questions in Kimi Work and grade complete engineering answers, false assertions, numerical limits, source statuses, cold/warm latency and token use. Retrieval sets and authored answer checks do not replace that live acceptance.

[Audit index](../README.md)
