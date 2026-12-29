English | [Русский](STAGE-62-REVIEW-DETERMINISM.ru.md)

# Stage 62 · Review-text reproducibility

29 December 2026. Branch `kimi/pipeline-rebuild-qualification`; protocol `e514daa`. Continues [stage 61](STAGE-61-UNVERIFIED-CONTRACT.md). Product code and defaults are unchanged. The operating library was not rebuilt.

## Decision

**All observed text differences coincide with a change of OCR route. Repeated pages with the same source, selected engine and layer are byte-identical. No new assembly defect or product fix is demonstrated.**

This qualifies reproducibility only on four preserved 20-document panels. It does not establish OCR correctness, remove the stage-60 visual `no-go`, or authorize a full rebuild.

## 1. Frozen comparison

All four panels contain the same 20 source hashes, 20 completed documents and 1,522 pages. Sources remain unchanged.

| Adjacent panels | Documents with changed text | Changed pages | Pages with changed numeric tokens |
| --- | ---: | ---: | ---: |
| First → second | 2 | 18 | 11 |
| Second → traced | 4 | 22 | 14 |
| Traced → full fixed | 2 | 4 | 3 |

Across all four panels, **1,500 pages have identical text** and **22 changed somewhere**. Grouping every page observation by source, selected engine and layer gives **0 same-route text conflicts**. Numeric-token counts describe instability, not which reading is correct.

## 2. Cause and limits

Changed pages switch between CUDA, Tesseract and fallback. Their cache and debug records contain `inference_failed`, `unavailable_or_invalid` and `orientation_or_retry`, supported by `MemoryError`, `AcceleratorError`, `RuntimeError`, `OSError`, `TimeoutError` and `ValueError` events. After repeated worker failure, the affected process disables its GPU route and continues on CPU; therefore full GPU coverage is not reproducible even when final documents complete.

The association is sufficient to localize route switching, not to assign every failure to one root cause. The next experiment must reproduce transient failures on frozen problem pages and measure recovery without weakening fallback safety.

Some page metadata differs only by `dpi_reduced`, with identical text, source, engine, score and layer. The existing parser marks this flag approximately when parallel log lines interleave. No text effect or new product defect was demonstrated.

## 3. Candidate update

Commit `e514daa` was pushed and read back identically on GitHub, GitFlic and GitVerse. The local candidate was reconnected without downloading or substituting a release: `doctor` reports no problems and all eight configured client connections passed handshake, tool-list and search checks.

The personal plugin source `0.1.0+local.20261229-190209` passed validation and official registration with read-back. Its registered status is `updatable`; the installed copy remains the earlier version until the maintainer clicks **Update**. Transport checks are not independent finished-answer acceptance.

## 4. Verification and gates

The independent evidence validator passed: source hashes, page sets, all adjacent-pair counts, 1,500 stable pages, 22 route-changed pages, zero same-route conflicts and metadata-only `dpi_reduced` differences were asserted. Raw comparisons, excerpts and reproducible scripts remain in the private stage-62 log.

| Gate | Status |
| --- | --- |
| Same-route text reproducibility | Passed on the preserved panels |
| Transient GPU-failure recovery | Open; controlled reproduction required |
| Visual correctness of GPU pages | Stage-60 `no-go` remains |
| Independent live answers after installed Update | Not run |
| Full operating rebuild | **Not authorized** |

[Protocol](../02_Improvement_Plans/STAGE-62-REVIEW-DETERMINISM.md) · [Stage 61](STAGE-61-UNVERIFIED-CONTRACT.md) · [Results index](README.md) · [Audit index](../README.md)
