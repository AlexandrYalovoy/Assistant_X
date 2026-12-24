English | [Русский](STORAGE-0.9.0.ru.md)

# Database and card improvements for release 0.9.0

December 24, 2026. This proposal follows an isolated analysis of 4,688 main cards and 2,983 document parts. It does not authorize changes to the operating library.

## Preserve the foundations

- The JSON card remains the source of truth; the catalog, search database and vectors are derived.
- Originals stay unchanged, page texts remain readable without the database and the index can be rebuilt.
- Parts have their own pages and sources while inheriting the main semantic card.
- Missing optional `questions`, `tables` or `toc` is not an error.
- An external reference absent from the library is not a broken internal link.

## Observed evidence

- All 4,688 cards passed the schema and profile; before the caption change, the unchanged source index passed its deep storage check.
- Every fragment has a vector; there are no orphan pages or chunks.
- `docs.format` has 1,225 values because it combines a display phrase and page count. This is a presentation, not a stable machine code.
- `docs.card` occupies about 209.6 MB, while the main cards occupy about 21.5 MB. Repeating a parent card in every part adds about 188 MB.
- There are 33 repeated-designation groups and 8 repeated text-hash groups. Review them, never merge automatically.
- Table cards contain only `label` and `pdf_page`; they lack provenance, raw captions and the role of the page.
- Plain caption lists sometimes supplied contents entries as actual table locations. The extraction fix requires a new fragment version and a full rebuild.

## Card schema 2

Introduce a new schema version rather than stretching `card-1` around incompatible fields.

### Evidence and provenance

For every derived card assertion, retain:

- raw text and normalized form separately;
- source: text layer, OCR, contents, image or human review;
- page, region and coordinates when known;
- extractor version, model, parameters and source SHA-256;
- `draft`, `verified`, `disputed` or `not_checked` status;
- reviewer and time when a review actually occurred.

Never treat OCR confidence as visual verification.

### Tables and drawings

Give every entry a stable internal identifier and these fields:

- `caption_raw`, `normalized_label`, `title`;
- `pdf_page`, `printed_page`, `region`;
- `role`: `actual`, `contents_entry`, `continuation`, `reference`;
- `continuation_of`, `header_rows`, `source`, `review_status`.

A page number in a list of tables never identifies the actual table. Preserve both variants on conflict.

### Card questions

Questions remain optional. When used for retrieval, link them to evidence pages and review status. A question alone must not look like a ready answer.

### Versions and links

Distinguish `other_version`, `replaces`, `amends`, `adopts`, `references` and `mentions`. Record external or ambiguous status instead of treating an absent target as an error.

## Base schema 4

1. Add `format_kind` as a stable enum from the existing `file.format.kind`; generate display wording only for presentation. Do not create a second independent format vocabulary: the card schema already contains the canonical enum.
2. Store the main card under a `card_id`; part rows reference it instead of repeating the full JSON.
3. Keep pages and fragment ranges as verifiable links, with foreign keys where compatible with rebuilding.
4. Add uniqueness and duplicate prevention for derived records without restricting valid external references.
5. Separate raw page text, normalized search text and supplemental OCR observations.
6. Record schema, fragment, extractor and index-generation versions in an explicit manifest.
7. Keep unresolved external links separate from internal integrity errors.

The expected reduction in stored card JSON is about 188 MB on the current snapshot. This is not a promise for the complete new schema; measure it on a new copy.

## Migration and acceptance

1. Support reading `card-1` and writing `card-2` on synthetic examples first. Never rewrite old cards automatically.
2. Build a new index on an isolated copy and verify every source hash.
3. Compare documents, pages, links, fragments, vectors and control questions on the same set.
4. Test interruption, resume and rollback after switching.
5. Reject the candidate on page loss, unconfirmed source changes or new unsupported links.
6. Update base packages only after migration and reading compatibility pass.

## Priorities and project cleanup

1. **Evidence first:** separate raw CPU/GPU readings, provenance, geometry, review status and table roles. This reduces wrong-answer risk rather than merely saving space.
2. **Machine contracts next:** add stable `format_kind`, explicit index generations and content-based binding of supplemental OCR to the base.
3. **Size afterwards:** repeated parent cards account for about 188 MB, only roughly 0.4% of the complete 45.75 GB snapshot. This normalization is useful but is neither the main disk-space reserve nor a promised final saving.
4. **Cleanup requires explicit approval:** no large tracked junk was found. The local environment, caches, test databases, models and private history serve different purposes; none is deleted automatically. Preserve the three unrelated user objects.
5. Before future cleanup, give the maintainer concrete paths, sizes, reasons, recoverability and reproducibility impact. Do not offer the current candidate's complete evidence as disposable.

## Limits

- Identifier normalization must never merge editions or visually similar alphabets without review.
- Deduplication must not remove document parts or external links.
- Database size matters, but accuracy and provenance take priority.
- A new schema does not prove content correctness; it makes verification reproducible.

[Release plan](RELEASE-0.9.0.md) · [Stage 49 registry](STAGE-49-REGISTRY.md)
