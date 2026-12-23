English | [Русский](README.ru.md)

# Test methodology

## Acceptance scope

Run live independent answer acceptance only in Kimi Work. For DeepSeek Harness, Codex and Claude Code, retain local contract and connection checks and provide the same frozen question kit to colleagues later. Never infer answer quality from transport alone. Record colleague results under the actual client, model, version, mode and attempt status without changing the frozen references.

## Table regression and independent sampling

Retest old geometry on the original rasters and saved OCR boxes. Exclude prior parent IDs and content hashes
from the new set. Freeze the page list, reference interiors, signs, values, conditions and units before OCR.
Compare the same full pages in both engines at both scales. Report the detail view separately. Preserve the
first pass. After tuning, verify image hashes, raw boxes, page text and cell ownership. Treat the second pass
as regression. An unlinked exact reading still counts as a missing relationship.

## Whole-page table inspection

Supply only the PDF identity, page and inspection mode. Keep reference boxes outside the rebuild input. Count
distinct ruled cells once. Require intersection over union of at least 0.70 with the reference interior. Separately
count each reading in a shared cell. Check the original OCR tokens, value, row, header and unit in the same view.
Count a missing or withheld unit separately from a wrong one. Matching the required words is a screen. Recheck
the full printed condition and ambiguous notation before crediting context. Record both counts and all exclusions.

## Paired OCR on selected regions

Record source and raster hashes. Check the boxes visually before scoring. A whole-page observation must have its
center and at least 60% of its area inside the target box. Compare the full ordered reading. Test the same upright
crops before and after changes, excluding native PDF text. Give no partial credit for an expression or a missing
sign. Ignore spaces, unify dash variants and decimal commas between digits. For technical identifiers also report
results with and without matching visually identical uppercase Latin and Cyrillic letters. Keep native strings,
disagreements and geometric evidence separate. Tuning and testing on the same set only establish a regression check.

## Freeze the inputs

Use a verified test copy. Record the code revisions, model, runtime, OCR engines, hardware and index fingerprints.
Check new documents against earlier identifiers and hashes. Freeze questions, expected pages, visual evidence,
units, tolerances and contradictions before the first run. Keep the key outside the model's workspace.

## Measure each step separately

- For retrieval, record the document and page ranks in keyword, vector, combined and reranked results, then the
  pages actually delivered in the first context. A hit requires the expected page.
- For answers, use one question per fresh session without naming a skill, product or search tool. Alternate
  version order. Record skill reading, search calls and image opening separately. Grade the actual answer
  against the key, including missing facts, assertions without evidence, units, contradictions and citations.
- For OCR, use the same rendered inputs and regions. Compare the current database, CPU and GPU-assisted paths
  with manually verified page images. Score identifiers, signs, powers, units, table coordinates, merged
  headers, stamps and diagram connections. Retain disputed readings and count CPU fallbacks separately.
- For reliability, log queue time, disconnections, retry counts and final failures. Verify resume and rollback
  on a copy. Compare source hashes and check for duplicate records.

## Report and retain

Report all attempts including failures, then show pairs without connection warnings separately. Split cold
and repeated calls. Report median and P95, input, cached input, output and total tokens. Uncached input equals
input minus cached input. Keep raw logs private. Verify cleanup of temporary chats and link the
[reviewed results](../05_Results/README.md) from the history.

[Audit index](../README.md)
