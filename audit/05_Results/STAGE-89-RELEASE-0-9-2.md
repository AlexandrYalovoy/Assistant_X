English | [Русский](STAGE-89-RELEASE-0-9-2.ru.md)

# Stage 89 · Preparing release 0.9.2

31 December 2026. Branch `kimi/release-0.9.2`. Continues [stage 88](STAGE-88-MAIN-COLLEAGUE-HANDOFF.md). No new model conversations, merge, tag, push, base export, PDF generation or database visualization were performed.

## Decision

**Version `0.9.2` is prepared as a bugfix and documentation release. Release preflight passes: 2,736 passed, 3 skipped, 11 deselected. Commit `c274263` is ready for explicit merge, tag and push approval.**

## 1. Release contents

- Package and CLI report **0.9.2**. Both changelogs, both `SECURITY` files, both READMEs, plugin manifests and generated documents agree.
- Intake apply verification accepts expected `other_versions` changes and rejects unexpected ones; regression coverage is in `tests/intake/test_apply_resume.py`.
- GitVerse is the primary source repository, with GitHub and GitFlic as mirrors. Release assets remain on GitHub until the GitVerse release channel is configured.
- The colleague handoff is limited to `.axbase` and bilingual `COLLEAGUES` instructions for AI-guided installation, program updates and base installation or update.
- Before release preparation, GitHub Actions for `dbd930e` completed successfully on Ubuntu and Windows.

## 2. Release preflight

The ordinary first check stopped on `hf-xet==1.7.0`: the package is installed, but an empty `platform.machine()` result excludes it through the architecture marker. The same check was rerun with `platform.machine=lambda: 'AMD64'` for that process only. System settings and code were not changed.

The completed preflight confirms:

- version agreement, generated files and dependency pins;
- Ruff and formatting of 398 files;
- **2,736 passed, 3 skipped, 11 deselected in 408.70 s**;
- **178 tracked Markdown files with zero broken local links** and 399 focused documentation and generated-file tests passed before the full run.

## 3. Approval package

`c274263 release: prepare 0.9.2` contains exactly 19 files: version, changelogs, security documents, READMEs and generated documents. No unrelated or untracked files are included.

After explicit maintainer approval: merge this branch and its audit record into `main`, date both `0.9.2` changelog sections, create annotated tag `v0.9.2` on the exact verified `main` commit, then push `main` and the tag separately to GitVerse `origin`, GitHub `github` and GitFlic `gitflic`, verifying every destination. A partial push is not complete.

The full 30-question gate was not run; the stage-60 visual no-go remains unchanged. No base package was assembled. The authenticated GitVerse web default-branch setting remains a separate hosting task.

[Stage 88](STAGE-88-MAIN-COLLEAGUE-HANDOFF.md) · [Results index](README.md) · [Audit index](../README.md)
