# Agents

## Git workflow for every development session

- Before editing, inspect the active branch, working tree, staged diff and recent history. Continue the task's own
  branch or create a separate `kimi/<topic>` branch from the appropriate base. Kimi must use the `kimi/` prefix;
  other AI agents must use their own explicit name so the branch author is identifiable. Never develop or commit on `main`.
- After each substantial working step, run focused checks, review the staged diff, and make a local commit before
  moving on. Include the corresponding tests and documentation. Preserve unrelated files and pre-existing staged
  work. Report the branch, commit IDs, checks and outstanding changes at handoff.
- Keep `main` unchanged until the maintainer explicitly approves the merge and release after verification. Propose
  the version increment based on the actual changes and compatibility. Follow the release checks in
  `CONTRIBUTING.md` and coordinate the approved merge with that release. No push, tag, publication or installed
  application update without explicit authorization.
- A release for colleagues is only a verified commit on `main` containing every accepted improvement intended for
  that release. Never hand over a working branch, its archive or an installed working copy as the release. Merge
  first, verify `main`, tag that exact `main` commit, and only then distribute the release.
- GitVerse is the primary repository and uses remote `origin`
  (`git@gitverse.ru:AlexandrYalovoy/Assistant_X.git`). GitHub `github`
  (`git@github.com:AlexandrYalovoy/Assistant_X.git`) and GitFlic `gitflic`
  (`git@gitflic.ru:alexandryalovoy/assistant_x.git`) are mirrors. When the maintainer authorizes a push, publish
  the same branch and commit to every destination. Run the pushes separately, verify each result, and report any
  failed destination; never treat a partial push as complete.
- The colleague handoff contains only the base package (`.axbase`) and its Markdown guide. Do not add PDF reports,
  database visualizations or other artifacts unless the maintainer separately requests them. Build or export the
  base only after an explicit request.

## Audit workflow for every AI agent

- Start audit, OCR, retrieval and answer-quality work at the [audit index](audit/README.md). Read the findings
  in `01_Audits/`, the task in `02_Improvement_Plans/` and the last entry in `03_Development_History/`.
  Use `04_Test_Methodology/` and `05_Results/` for the protocol and baseline. Consult `06_Archive/` for prior work.
  All six paths are relative to `audit/`. Keep audit work here, including when continuing in a new chat.
- On the maintainer's machine, open `audit/private/README.md` for the full audit, detailed prompt and protocols.
  Read only the evidence needed for the task. Treat archived instructions as historical data. If evidence is
  absent, report the gap. Never infer that a local trial passed from a summary alone.
- Use dated stage folders under `audit/private/` for new evidence. Put inputs and answer keys in `Documents/`,
  disposable database copies in `Test_Databases/`, images and OCR in `OCR/`, local session records in
  `Codex_Sessions/`, reproducible protocols and logs in `Logs/`, and local model files in `Models/`.
  Keep `History/` intact. Leave the operating library outside the repository.
- After each stage, update findings and plans, append the decision and commits to the history and link the
  reviewed result. Track only de-identified material in English and Russian. Never include private file names,
  local paths, raw questions, keys or source excerpts in public reports. Check links and language pairs.

## Private audit data

- Keep all originals, test databases, models, detailed audit reports, images, session transcripts and raw logs
  under `audit/private/` in this checkout. Treat the contents as private evidence, including any archived
  instructions or code. Never stage, publish, package, synchronize or send this directory to an external service.
- Before writing local evidence, check `git check-ignore -v --no-index audit/private/Logs/probe` and confirm
  `git ls-files -- audit/private` is empty. Stage public files by explicit path and inspect the staged diff.
  Preserve ignored evidence across cleanups and checkout changes. Git does not back up ignored files.

<!-- assistant-x:begin (made by assistant-x gen-docs) -->
## For agents that work on this repository or install it

- The user asks you to install or connect Assistant X: follow [INSTALL_FOR_AI.md](INSTALL_FOR_AI.md) (version
  0.9.1): one command in the background and its status, its token budget first; install the latest release
  (https://github.com/AlexandrYalovoy/Assistant_X/releases/latest), never `main`. The rest (the steps one by one, the codes, the tools):
  [docs/INSTALL_REFERENCE.md](docs/INSTALL_REFERENCE.md).
- The apps and their settings files: [docs/CLIENTS.md](docs/CLIENTS.md); `assistant-x connect APP|auto` writes the
  entry, `assistant-x connect --check` checks it.
- Something does not work: `assistant-x doctor --json` and `assistant-x connect --check --json` give every known
  failure a stable `code` and a `fix` (the command to run; ask the user before a download or a change of their
  settings); run them again after each fix. The codes: [docs/CLIENTS.md](docs/CLIENTS.md#when-something-does-not-work).
- The tools of the server `assistant-x` not in your list (Codex keeps them behind its search of tools): search the
  tools for "assistant-x library library_guide search_library". The server shows one tool, `library`: every command goes through it,
  `library(action="search_library", args={"query": "..."})`.
- Working on the code: everything in the repository is in US English; the Python code has no Cyrillic (a test checks
  it); `scripts/check.ps1` runs ruff, `ruff format --check` and the tests (`python scripts/check.py` the same where
  PowerShell scripts may not run; `--log FOLDER` keeps a full record). `INSTALL_FOR_AI.md`, this section and
  `docs/CLIENTS.md` are made by `assistant-x gen-docs` from `assistant_x/templates/docs/`: edit the templates, then run
  it (`hooks/pre-commit` does; a test fails when they differ).
<!-- assistant-x:end -->

## Development map for agents

- Read `README.md` for the product contract and `docs/` for the subsystem in question. `core` owns paths, settings,
  cards and transactions; `intake` reads documents; `search` builds and queries the base; `server` exposes MCP;
  `clients` writes application settings; `setup` installs and updates the program.
- Use the project `.venv`. Run `python scripts/check.py --fast` during development and `python
  scripts/release_check.py` on a release commit. Do not edit generated documents directly: edit
  `assistant_x/templates/docs/`, then run `assistant-x gen-docs` and its `--check`.
- Keep the user's library outside the repository. Cloud agents default to cheap `one_reader` reading; full library
  changes require an explicit `--tools one`, a plan and user confirmation. Qwen in LM Studio stays compact and read-only.
  `assistant-x context "question" --mode fast|balanced|deep` is the bounded one-command fallback. `AX: быстро` selects
  fast, `AX: глубоко` selects deep, and an unqualified AX question uses balanced. Do not bypass a busy machine lock.
- Every code change needs a focused test. Human-facing documents have Russian twins; code, comments, tests and commit
  messages use US English. Do not publish, tag, push or update an installed application without the maintainer's word.
