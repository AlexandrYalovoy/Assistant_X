English | [Русский](STAGE-82-RELEASE-0-9-1.ru.md)

# Stage 82 · Preparing release 0.9.1

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 81](STAGE-81-RELEASE-READINESS.md). No new model conversations, merge, tag or push were performed.

## Decision

**Version `0.9.1` is prepared as a bugfix release for the limited release accepted by the maintainer. Release preflight passes: 2,695 passed, 3 skipped, 11 deselected. Commit `2936d9a` is ready for merge and push approval. The full 30-question gate was not run.**

## 1. Release contents

- Package and CLI report **0.9.1**; installed candidate build `0.1.0+local.20261231-004900` matches the source hashes and active skill.
- Both changelogs, both `SECURITY` files, both READMEs and generated documents agree; `gen-docs --check` passes.
- Explicit `title_pages` retains priority ahead of strong-boost for deep sheet-count questions.
- Fallback answer verification through `--check-answer` and valid Kimi Work skill YAML.
- Independent reduced acceptance covers cases **1, 6, 7, 9, 12, 18, 22, 23, 24, 27**: 7/7 candidate and delivered hits, 3/3 negative clearance, 10/10 modes, 7/7 `--check-answer`, zero content errors and a passed formal PDF 29.
- The full 30-question series was not run. The stage-60 visual no-go, empty `mcpServerNames` and `printed_page` conflict remain documented in release notes.

## 2. Release preflight

`release_check.py --fast --allow-dirty` confirmed:

- version agreement and generated files;
- `hf-xet==1.7.0` and all other dependency pins;
- Ruff and formatting of 398 files;
- **2,695 passed, 3 skipped, 11 deselected in 408.33 s**.

The first check stopped on `hf-xet`: the package was already installed, but `platform.machine()` returns an empty string, causing dependency closure to reject it through the architecture marker. A rerun with `platform.machine=lambda: 'AMD64'` for this process only confirmed the pins. System settings and code were not changed.

## 3. Approval package

`2936d9a release: prepare 0.9.1` contains 19 files: version, changelog, `SECURITY`, README and generated documents. No unrelated or untracked files are included.

Explicit maintainer approval is required before merge and push. The subsequent sequence is merge into `main`, annotated tag `v0.9.1`, then separate pushes to GitHub `origin`, GitFlic `gitflic` and GitVerse `gitverse`, verifying each result. A partial push is not considered complete.

[Stage 81](STAGE-81-RELEASE-READINESS.md) · [Results index](README.md) · [Audit index](../README.md)
