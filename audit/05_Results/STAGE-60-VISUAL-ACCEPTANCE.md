English | [Русский](STAGE-60-VISUAL-ACCEPTANCE.ru.md)

# Stage 60 · Visual acceptance of GPU pages

28 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 59](STAGE-59-PER-PID-TRACE.md). All images and assessments were isolated; the operating library, `main`, defaults and installed applications were unchanged.

## Decision

**The visual gate failed: only 2 of 24 frozen pages are `supported`, 6 are `minor` and 16 are `major`.**

`cuda-review` is not accepted as an automatic replacement for the main text. It can remain only an explicitly restricted retrieval/review channel with mandatory access to the original image. A full rebuild is not authorized.

## 1. Frozen sample

- Pool: 406 pages with `ocr_unverified`.
- Sample: 24 pages from 12 documents, frozen before visual reading.
- All four available target pages are included.
- Tables, formulas, drawings, garbled text, low OCR scores, rotations and ordinary pages are covered.
- Every image is below 0.35 MiB; image SHA-256 and source PDFs were verified.

The review separated isolated numbers, identifier accuracy, tables, formulas and layout. Matching the old field key alone did not count as a correct page.

## 2. Results

| Verdict | Pages | Share of sample |
| --- | ---: | ---: |
| Supported | 2 | 8.3 % |
| Minor | 6 | 25.0 % |
| Major | 16 | 66.7 % |
| **Total** | **24** | **100 %** |

This is a frozen stratified sample, not an error-rate estimate for the whole corpus.

## 3. Observed defects

- **Numbers and identifiers:** altered designations, a missing year digit and a lost decimal separator occur. These are `major` even when the surrounding text is readable.
- **Tables:** linearized cell lists do not preserve reliable row, column, heading and unit bindings. In several dense tables, critical plus marks are absent.
- **Drawings and spreads:** labels and numbers may remain, but subscripts, geometry, columns and relationships to diagram elements are lost.
- **Formulas:** flattened notation and damaged symbols cannot be repaired from the surrounding prose.
- **Mixed layers:** preserving the GPU transcript beside the rejected layer prevents source loss but adds damaged text; it does not make the page confirmed.

The target rotated table does contain all four previously lost values, but the complete page remains `major`: those values do not restore every table relationship. This directly limits the recovery conclusion of stage 56.

## 4. Pipeline consequences

1. `ocr_unverified` cannot be treated as a cosmetic note. Such pages must not automatically appear to be full evidence.
2. Field recall and target-page hits do not prove engineering-answer quality; visual review and citation support are required.
3. GPU text may help locate a page, but numbers, formulas, tables and drawings need the original and an explicit status.
4. CPU remains the default; enabling review is not a quality improvement on this panel.
5. A full rebuild and any replacement of the existing main text by review text remain `no-go`.

## 5. Next gate

Check and, if needed, strengthen the delivery contract: an `ocr_unverified` page must be explicitly restricted as an unconfirmed lead, with `next_action` directing the reader to the original. A separate independent live acceptance must then confirm that the assistant does not present such values as verified facts.

No product code changed in this stage. The independent validator confirmed all 24 assessments, sample coverage, image sizes and hashes. Full code control on `77a6419` previously passed 2,516 tests.

[Protocol](../02_Improvement_Plans/STAGE-60-VISUAL-ACCEPTANCE.md) · [Stage 59](STAGE-59-PER-PID-TRACE.md) · [Results index](README.md) · [Audit index](../README.md)
