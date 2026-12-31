English | [Русский](STAGE-88-MAIN-COLLEAGUE-HANDOFF.ru.md)

# Stage 88 · Main-only colleague handoff and GitVerse primary repository

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 87](STAGE-87-GPU-PROVENANCE.md). No model conversations, base export, PDF generation, database visualization, push or tag were performed.

## Decision

**A colleague-facing release must be a verified commit on `main` containing every accepted improvement intended for that release. A working branch, its archive or an installed working copy is not a release.** GitVerse is now the primary local `origin`; GitHub and GitFlic remain mirrors. The colleague handoff is limited to one `.axbase` and its Markdown guide.

## Changes

Commit `19f31ef` records the release rule in `AGENTS.md` and `CONTRIBUTING`, makes GitVerse primary in the README and package metadata, and adds bilingual `COLLEAGUES` instructions. The guide gives an arbitrary local AI agent separate prompts for first installation with a base, program update, later base installation or update, and final verification. It requires a stable tagged release rather than a branch and preserves explicit confirmation before library changes.

The release assets remain on GitHub until a GitVerse release channel is configured. This does not make GitHub the primary source repository.

## Verification

- Focused documentation, generated-document and update tests: **405 passed**.
- All tracked Markdown outside source templates: **176 files, zero broken local links**. Generated copies cover the template links.
- Full fast control: **2,731 passed, 3 skipped, 11 deselected**; ruff and formatting passed.
- `gen-docs --check` and `git diff --check` passed.
- All other local branches are ancestors of `main`; only the current branch has post-release commits to merge.

## Remaining limits

- GitVerse's web default branch still points to the previously published working branch. Changing it requires an authenticated hosting session; the local primary remote and local `origin/HEAD` already point to GitVerse `main`.
- The base package was not assembled. PDF reports and database visualizations were not created.
- No push, tag or installed-application update is authorized by this stage.
- Reduced ten-case acceptance and the stage-60 visual no-go remain unchanged; this documentation stage does not certify the full GPU pipeline.

[Stage 87](STAGE-87-GPU-PROVENANCE.md) · [Results index](README.md) · [Audit index](../README.md)
