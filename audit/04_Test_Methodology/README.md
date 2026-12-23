English | [Русский](README.ru.md)

# Test methodology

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
