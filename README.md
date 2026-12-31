English | [Русский](README.ru.md)

# Assistant X

**Ask your own library. Get answers with the document, the page and the exact quote.**

Assistant X turns a folder of your documents (from a few files to tens of thousands of books, standards, papers,
reports and scans) into a private library that your AI assistant understands by meaning, not just by words. Ask in
your own words, and it finds the right passage among thousands of files, reads the page and answers with an exact quote.
The library runs on your computer and works with Kimi Work, Claude, Codex, the ChatGPT desktop app, DeepSeek Harness,
LM Studio and any other MCP client. Fast and deep answers in Kimi Work are live-tested on the real library. It is made
for anyone who works from documents: engineers, researchers, students, doctors, lawyers, economists.

## At a glance

- **Answers you can check.** Every answer cites `[code, cl. N, table N, p. N, PDF N]`; a quote is verified word for word
  against the page, and the assistant can show you the image of the original page.
- **Takes in a whole library.** PDF and scans (OCR with a quality score per page), Word, PowerPoint, Excel, EPUB,
  FB2, DjVu, images, HTML, archives (ZIP, 7z, RAR) and e-mails with attachments. Duplicates and new editions are
  found, every document gets a card and a shelf, every step is journaled.
- **Search by words and by meaning**, with reranking, tables of contents of books and a warning when a scan is weak.
  A historical measurement of 1 November 2026 on the library as it then was: 7 208 documents (945 262 fragments), 25 questions: 0.63 s a question (median), 0.89 s
  for 95 % of them on a laptop NVIDIA RTX 5080; 2.1 s and 3.7 s on its processor (Intel Core Ultra 9 275HX). The first
  question after a start waits about 20 s for the models; meanwhile the search answers by words.
- **One library for all your AI apps.** A single local service loads the models once (an NVIDIA, AMD or Intel video
  card, or the processor) and serves every connected app at the same time.
- **Private by design.** Documents, texts and the search stay on your PC; a model in the cloud sees what the tools
  give it for a question (the search hits, the pages it reads, cards), and with a local model in LM Studio nothing
  leaves the PC.
- **Share a library.** Export it as a base package and install it in another workspace, merged with the documents
  already there.
- **English and Russian** documents out of the box; one card schema and one set of shelves for any field, with domain
  profiles for special vocabularies.
- **Three answer modes.** `AX: быстро` for a short fact, an unqualified `AX:` for the economical default, and
  `AX: глубоко` for a calculation or conflicting norms. Every mode keeps references and source checks.
- **Inbox intake in Codex.** `assistant-x connect codex --tools one_intake` enables intake and reading without package administration. Put documents in the local inbox; `intake_list` previews optional formats.
- **Reading and library changes.** Ordinary questions use cheap, read-only `one_reader`; base packages
  use the explicitly selected full `one`, with a plan and your confirmation. Qwen in LM Studio only reads.
- **Easy to install.** Ask your agent to install it, double-click [`Setup.bat`](Setup.bat), or use an offline medium;
  no administrator rights needed.

Version 0.9.1 (prototype) · Windows and Linux · GNU AGPL-3.0-or-later, the data folders also CC-BY-4.0 (see
[License](#license)) · Author: Alexandr Yalovoy.

## Features in detail

Skill authors can use Assistant X as a read-only source from the first question. [Client instructions and a minimal skill](docs/SKILL_CLIENT.md)

### Fast, ordinary and deep answers

| Request | Mode | What the model receives | When to use it |
| --- | --- | --- | --- |
| `AX: быстро <question>` | `fast` | 3 matches, 1 full page, up to 12 000 page characters | a simple fact and the deliberately shortest answer |
| `AX: <question>` | `balanced` | 4 matches, up to 2 full pages, up to 24 000 characters | the ordinary economical question |
| `AX: глубоко <question>` | `deep` | 8 matches, up to 5 pages, up to 40 000 characters | design, calculation, conflicting norms |

“Ordinary” is the user-facing name of `balanced`, the default. There is no separate `economical` mode: every mode
bounds search hits, full pages and repeated reasoning. Deep also reads neighbours of the two leading documents. For
example: "AX: быстро what is the maximum gas velocity in a flowline?", "AX: what are the pump-reserve requirements?",
"AX: глубоко select the gas-pipeline diameter for the given flows and velocity". The design, measurements and the
fallback command: [`COST.md`](docs/COST.md).

### Answers you can check

- Every answer names the document and the place: `[code, cl. N, table N, p. N, PDF N]` (clause, table, printed page; a part not known is left out), with a code such as `N-00012` that stays
  with the document for its whole life.
- A verbatim quote is checked against the text of its page (`verify_quote`); a quote that does not match is caught.
- The image of the original page (`page_image`): look at a table, a diagram or a formula with your own eyes; the
  page of a reference comes with its quote marked in yellow ("show [N-00001, PDF 36]"; "without the mark" when you
  want it clean).
- The references of an answer gathered into a folder (`export_references`): "copy the references to D:\Project" puts
  there the files of the documents cited and one PDF of the pages cited, a page a sheet, each with its reference on
  top and its quote marked. Only words the text layer of a page has are marked: on a scan the sheet says the quote is
  not marked, never a mark at a guessed place; the originals are never changed, a file there already is replaced
  only when you agree.
- The map of a book (`book_map`): its contents with page numbers, so the assistant reads the right section instead of
  guessing.
- A "Source quality" warning when an answer rests on a weak scan.

### Search

- By words: stemming for Russian and English, a dictionary of abbreviations and the synonyms of the profile.
- By meaning: the multilingual model bge-m3, so a question in Russian finds an English text and the other way round.
- Reranking of the best fragments (bge-reranker-v2-m3).
- Reading pages in a row (`read_pages`), the card of a document (`document_info`), the list of documents
  (`list_documents`).
- A query log: what the apps asked and what was found, to measure the quality.
- **Bounded answers:** `fast`, `balanced` and `deep`, selected by `AX: быстро`, ordinary `AX:` and `AX: глубоко`;
  a one-command JSON context is the fallback when MCP is unavailable. The modes, measurements and commands are in
  [`COST.md`](docs/COST.md).
- Structured search hits (`search_library_data`) and a finished-answer check (`verify_answer`) complement the text
  search and `verify_quote`; a simple fact does not need the full-answer check.

### Intake of documents

- Formats: PDF and scans; DOC, DOCX, RTF, ODT; PPT, PPTX, ODP; XLS, XLSX, ODS (every sheet as a table); EPUB, FB2,
  MOBI; TXT, Markdown, HTML; DjVu; JPG, PNG, TIFF; archives ZIP, 7z, RAR, TAR (unpacked); e-mails EML, MSG (their
  attachments taken out).
- OCR (Tesseract) with a quality score per page; long scans are split and recognized in parallel.
- Hidden text in documents is found, cut out of the search and reported.
- A broken font encoding is detected and the pages are read again by OCR.
- Duplicates by content and new editions by designation: "replace the old one" or "keep both".
- The program drafts the card (title, designation, type, topic, contents); the assistant checks it.
- The move into the library is a transaction: every step is journaled, an interrupted intake goes on with `--resume`.
- Files that are not documents (programs, CAD, video) are put aside, never lost.

### Library and cards

- One set of shelves for any field: N Standards, L Literature, P Projects and reports, E Equipment documents,
  R Regulations and law, J Journals and papers, X Other.
- The card of every document is JSON under an open schema: type, designation, year, publisher, the links "replaces",
  "other version", "adopts" (for standards), searchable texts in English and Russian.
- The catalog `CATALOG.md`, the journal `journal.md` and the OCR quality report are made from the cards.
- The texts are Markdown with page markers: you can read them without the program.
- A document can be taken out of the library, its code kept reserved.

### One service for all your apps

- One command connects them: `assistant-x connect auto` finds Claude Desktop, Claude Code, Codex, DeepSeek Harness,
  LM Studio, Gemini CLI, Antigravity, Cursor, Cline and Kimi and writes the library into each.
- One local service per PC: the models are loaded once and serve every app at the same time.
- An NVIDIA video card (CUDA), an AMD or Intel one (DirectML), or the processor.
- **Cheap reading and full library changes are separate.** Cloud agents default to `one_reader`: one `library` schema
  with reading and export only. Select the full `one` explicitly with `assistant-x connect APP --tools one` for the
  intake and base packages; switch back with `--tools one_reader`. Only local Qwen in LM Studio keeps the compact
  reference mode without library changes.
- Kimi CLI / Kimi Code are connected by `assistant-x connect kimi`; the same local bridge can be installed as a
  personal plugin in Kimi Work. Its command and workspace path are specific to that PC.
- MCP over HTTP for other clients, with an access token.
- The skill of every app is written by the program and refreshed with a new version.

### Base packages: share a library

- Export the library (cards, texts, base, without personal documents) as one package.
- Install, update or remove a package in another person's workspace, merged with their own documents.
- Every step can be resumed after a failure or rolled back.
- A package from someone else is checked as untrusted.

### Privacy and security

- Documents, texts, the base and the search stay on your PC; a model gets what the tools give it for a question.
- With a local model in LM Studio nothing leaves the computer.
- The library changes only through a plan and its confirmation token.
- Documents are treated as untrusted: hidden instructions in a text are found and marked.

### Installation and support

- Tell your agent (Kimi Work, Codex, Claude Code, DeepSeek Harness) "Install Assistant X for me" and it does the rest.
- [`Setup.bat`](Setup.bat) by double-click, without administrator rights; an offline medium for a PC without
  internet.
- Windows 10/11 and Linux; Python 3.11.
- `doctor` shows what is missing; `connect --check` checks every app; `debug-report` makes a report to pass on.
- Languages and fields are data: language packs (Russian, English) and profiles (`general`, `oil-gas-ru`) are added
  without changing the code.

## How it works

1. Put your documents into the `inbox` folder.
2. Tell your assistant "AX: sort my documents": texts, OCR, cards, shelves.
3. The library builds its search by words and by meaning.
4. Ask in any connected app, starting the message with "AX:".
5. Get an answer that cites the code and the page, and check the quote against the original page.

## Get the program

**The shortest way: ask your agent.** Tell Kimi Work, Codex, Claude Code or DeepSeek Harness: "Install Assistant X for
me: https://gitverse.ru/AlexandrYalovoy/Assistant_X" — the agent follows [`INSTALL_FOR_AI.md`](INSTALL_FOR_AI.md) (the
latest release, the connection of your apps, a check), and you confirm its commands. In Kimi Work, also install or update
the personal Assistant X plugin through Personal → ＋ or Update: updating the program does not update that plugin itself,
and no client restart is needed. Codex and
the ChatGPT desktop app also take the plugin of this repository: `codex plugin marketplace add
AlexandrYalovoy/Assistant_X`; Claude Code: `/plugin marketplace add AlexandrYalovoy/Assistant_X`.

- **The primary repository:** https://gitverse.ru/AlexandrYalovoy/Assistant_X (issues and pull requests there);
  mirrors on GitHub: https://github.com/AlexandrYalovoy/Assistant_X and GitFlic:
  https://gitflic.ru/project/alexandryalovoy/assistant_x. Clone the primary with
  `git clone https://gitverse.ru/AlexandrYalovoy/Assistant_X.git`, or download the ZIP of the code from the page.
- **A release:** https://github.com/AlexandrYalovoy/Assistant_X/releases — the source of the version, the wheel
  `assistant_x-<version>-py3-none-any.whl` and the notes of the version (CHANGELOG). Release assets remain on GitHub
  until the GitVerse release channel is configured.
- **For colleagues:** [`COLLEAGUES.md`](COLLEAGUES.md) gives their AI agent one universal route for installation,
  program updates and base-package installation. The handoff itself is only the `.axbase` and that guide.
- **An offline medium** (Windows, no internet needed on the PC): a folder made by `assistant-x prepare-media` on a PC
  with internet — [`Setup.bat`](Setup.bat), the program in `app\` (its complete source), the packages, the models and the programs
  of the intake. Copy it to the PC and double-click [`Setup.bat`](Setup.bat).

## What is in the repository

| Path | What it is |
| --- | --- |
| [`assistant_x/`](assistant_x) | the Python package: `core` (workspace, settings, language packs, locks, file formats, text and base helpers), `search` (base builder, embeddings, retrieval, reports), `intake` (the intake of new documents and its tools), `server` (the MCP server `assistant-x`), `setup` (installer, debug report, media), `cli` (the command `assistant-x`), `lang` (language packs: data), `profiles` (domain profiles: data), `templates` |
| [`pyproject.toml`](pyproject.toml) | the package `assistant-x`: dependencies and extras `dense`, `intake`, `dml`, `export`, `dev` |
| [`Setup.bat`](Setup.bat), [`intake.bat`](intake.bat), [`assistant-x.bat`](assistant-x.bat) | double-click: install; the intake of `inbox`; any command (`assistant-x.bat help`) |
| [`scripts/`](scripts) | thin .bat files: debug report, library report, query log, intake installation, media; `release_check.py` checks a release |
| [`assistant_x/templates/skill/`](assistant_x/templates/skill) | the skill `assistant-x` (switched on by "AX:") from one core: SKILL.md for Claude and for the agents (Codex, DeepSeek Harness), the short rules of the tool `library_guide`; `assistant-x skill` writes it for the profile of the workspace |
| [`assistant_x/clients/`](assistant_x/clients) | the apps `assistant-x connect` knows: where each keeps its MCP servers and skills |
| [`INSTALL_FOR_AI.md`](INSTALL_FOR_AI.md), [`AGENTS.md`](AGENTS.md), [`plugins/`](plugins) | the instructions for an agent that installs Assistant X, the notes for agents, the plugin of Codex and Claude Code (with [`.agents/plugins`](.agents/plugins) and [`.claude-plugin`](.claude-plugin)): made by `assistant-x gen-docs` from [`assistant_x/templates/docs/`](assistant_x/templates/docs) |
| [`assistant_x/schemas/`](assistant_x/schemas) | the JSON Schema of the document cards (`card-1.json`) |
| [`tests/`](tests) | the tests ([`tests/base`](tests/base), [`tests/search`](tests/search), [`tests/intake`](tests/intake), [`tests/corpus`](tests/corpus), and the top of `tests`: see Tests) |
| [`docs/`](docs) | the guides: the search ([`SEARCH.md`](docs/SEARCH.md)), the intake ([`INTAKE.md`](docs/INTAKE.md)), base packages ([`PACKAGES.md`](docs/PACKAGES.md)), the apps ([`CLIENTS.md`](docs/CLIENTS.md)), the library from a program of your own ([`API.md`](docs/API.md)), answer modes and cost ([`COST.md`](docs/COST.md)), the glossary ([`GLOSSARY.md`](docs/GLOSSARY.md)) |
| [`CHANGELOG.md`](CHANGELOG.md) | what changed in each version; suggestions for the future are accepted through Issues |
| [`LICENSE`](LICENSE), [`LICENSES/`](LICENSES), [`NOTICE`](NOTICE), [`CLA.md`](CLA.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) | the licenses, the notices of the author and of the third-party components, the contributor agreement, how to contribute, the code of conduct |
| [`SECURITY.md`](SECURITY.md) | how to report a vulnerability privately, and what the product guarantees about untrusted documents and packages |

## Profiles and languages

The code is English only; what it knows about documents is data. **Language packs** ([`assistant_x/lang/ru`](assistant_x/lang/ru),
[`assistant_x/lang/en`](assistant_x/lang/en)) hold the letters, stemmers, stop words and the words that match documents: headings, references
to tables and figures, designations of standards, title pages, personal papers, hidden instructions. Every pack is used
by default (`[documents] languages` in `assistant_x.toml`), so Russian and English documents are read the same way in
any workspace, and every card has its searchable texts in English and Russian. The shelves of the library (the
letters of the codes) are the same everywhere: N Standards, L Literature, P Projects and reports, E Equipment documents, R Regulations and law, J Journals and
papers, X Other ([`assistant_x/schemas/shelves.json`](assistant_x/schemas/shelves.json)). A **domain profile**
(`assistant_x/profiles/<name>`) adds only the knowledge of one field: `general` (the default) has none, `oil-gas-ru`
brings Russian oil-and-gas synonyms and the role of a process engineer in the skill (`assistant-x init --profile
oil-gas-ru`).

### Document hierarchy (default)

Answers list the requirements level by level, the highest first, and on a conflict the higher level wins; the search
lifts a higher level a little among close results. A document gets its level from its designation.

| Level | Documents |
|---|---|
| 1 | Constitution |
| 2 | Codes and laws, decrees, government resolutions |
| 3 | Technical regulations |
| 4 | International standards and register rules (ISO, IEC, DNV…) |
| 5 | National standards (GOST, API, ASME, ASTM…); then the company's own documents |
| 6 | Sets of rules and safety rules |
| 7 | Industry documents |
| 8 | Organization standards |
| 9 | Methodical documents |
| 10 | Handbooks, books and articles |

The levels and their designation patterns are data (`hierarchy.json` of the profile). To set your own, tell the
assistant "my hierarchy is: …": it shows the levels and, on your yes, writes `hierarchy.json` into the workspace
(the tool `library_hierarchy`), which is then used instead of the profile's.

### LM Studio: the reference mode

A local model in LM Studio answers as a reference desk: up to 15 verbatim quotes of the library, each with its
reference `[code, cl. N, table N, p. N, PDF N]`, grouped by the level of the documents, then the sources; no analysis of its own. The number
is a setting: `reference_quotes = 15` under `[search]` in `assistant_x.toml`. The model needs a context of 32768
tokens: the number under the field of the message reads `0/32768` (the installer sets it as the default of every
model; with `0/8192` the answers lose their quotes, see [docs/LMSTUDIO.md](docs/LMSTUDIO.md)).

Every reference, in every app and mode, has one form: the code, the clause, the table, the printed page and the PDF
page that are known, e.g. `[N-00001, cl. 6.2.1.9, table 1, PDF 36]` (in Russian `[N-00001, п. 6.2.1.9, табл. 1,
PDF 36]`); a part that is not known is left out, never made up. The full engineering answer (initial data,
requirements by level, calculation, checks) comes from Kimi Work, Claude or ChatGPT (Codex). Fast and deep answers in
Kimi Work are live-tested; Kimi CLI / Kimi Code and Kimi Chat have not been tested separately.

## Your workspace (not in the repository)

All your data lives in one folder, `Documents\Assistant X` by default (`assistant-x init [FOLDER]` makes it; another
one: `AX_WORKSPACE` or `--workspace`): `assistant_x.toml` (the settings), `inbox/` (new documents), `library/` (the
originals by shelves, `01_Standards … 99_Other`), `index/` (`cards/<code>.json` — the JSON cards,
the one source of truth about every document; `texts/<code>.md` with pages `=== page N ===`; `CATALOG.md` and
`sources_to_update.md` made from the cards; `intake_events.tsv` and the generated `journal.md`, `manifest.tsv`,
`ocr_quality.tsv`), `reports/`, and `.assistant_x/` (the base, the batches of the intake, the debug journals; the models are of
the PC, in `%USERPROFILE%\.assistant_x\models`). Keep your own copy of `library` and `index`: they are your data. The code folder is never written to.

## Requirements

- **System:** Windows 10 or 11 (x64), or Linux (x86_64; see "Linux and macOS" below).
- **Python 3.11** (the tested version; Setup.bat installs it on Windows when it is missing).
- **Disk:** about 6 GB for the models (≈ 4.5 GB) and the packages (≈ 1 GB), plus the room of your library.
- **Memory:** 8 GB of RAM recommended (the models and the intake of scans take several GB).
- **Video card:** optional. NVIDIA (CUDA), AMD or Intel with its own memory (DirectML) make the search by meaning
  faster; without one it runs on the processor.
- **An app with MCP:** Kimi Work with the Assistant X plugin; Claude Desktop or Claude Code; Codex (CLI, IDE) or the
  ChatGPT desktop app; DeepSeek Harness; LM Studio with a model that can call tools; or any MCP client (stdio, or
  streamable HTTP with `assistant-x serve --http`). The library also works from the command line alone ("Without an
  app" below).
- **Where your text goes:** the search runs on your PC, but what the tools give the model goes to the provider of
  that model (Anthropic, OpenAI, DeepSeek, Google, Moonshot AI for Kimi, the provider set in Cursor or Cline): your
  question, the search hits (fragments, quotes, codes and titles of documents), the pages it reads, cards and the
  list of documents, page images, and during "AX: sort my documents" the drafts of the cards with the headings and the
  start of the text of the new files and their names. For confidential documents use a local model in LM Studio.

## Getting started (Windows)

1. [`Setup.bat`](Setup.bat) — finds or installs Python, installs the packages and the program, makes the workspace
   `Documents\Assistant X` with the profile `general`, connects the library to every app it finds (Claude Desktop,
   Claude Code, Codex, DeepSeek Harness, LM Studio, Gemini CLI, Antigravity, Cursor, Cline, Kimi:
   `assistant-x connect auto`), writes the skills and runs a
   self-test. From a medium (`assistant-x prepare-media --out E:\` on a PC with internet:
   [`Setup.bat`](Setup.bat), `app\`, `packages\`, `models\` with `MODELS.json`, `programs\`) everything of the program goes to
   `%USERPROFILE%\.assistant_x` — `app\<version>`, the environment `venv`, the models (checked against `MODELS.json`),
   the programs of the intake — and the workspace holds your data only; a base package (a `.axbase` file) beside `Setup.bat`
   is offered at its end, else the window "Open a file" asks for one (Cancel goes on without a base);
   [`Install-Base.bat`](Install-Base.bat) installs one later and [`Update.bat`](Update.bat) takes the latest release,
   each with a double click ([docs/LMSTUDIO.md](docs/LMSTUDIO.md)); `Setup.bat --base E:\base\x.axbase` installs it
   with no question. Another folder or the oil-and-gas profile: `Setup.bat --workspace "D:\My library"
   --profile oil-gas-ru`. From a folder of the code (a development checkout) it uses `.venv` beside it; then
   `assistant-x.bat download-models` downloads the models (≈ 4.5 GB) into `%USERPROFILE%\.assistant_x\models`;
   without them the search is by words. The PC folder `%USERPROFILE%\.assistant_x` (program, models, programs of the
   intake, locks, tokens) can be moved: set `AX_MACHINE_DIR` to another folder before [`Setup.bat`](Setup.bat) and keep it set.
2. [`scripts\install_intake.bat`](scripts/install_intake.bat) (`assistant-x setup-intake`) — LibreOffice, Tesseract (the languages of the packs: rus+eng by default), 7-Zip and DjVuLibre for the
   intake, without administrator rights.
3. Claude Desktop only: zip the folder `skill` of the workspace (it holds `SKILL.md`) and upload it in Claude →
   Settings → Capabilities → Skills, then restart Claude Desktop (the icon by the clock → Quit, then open it again).
   Codex, Claude Code and DeepSeek Harness got their skill from `connect`; in LM Studio any model learns the rules from
   the tool `library_guide`. Questions before a tool call: none in the Code tab of Claude Desktop, in Claude Code and in
   LM Studio (`connect` allows the tools of the library there); the chat of Claude Desktop keeps its permissions to
   itself: at the first call of a tool press "Always allow", it does not ask again.
4. Put documents into `inbox` of the workspace and write to your assistant "AX: sort my documents" (or double-click
   [`intake.bat`](intake.bat) and let the assistant write the cards afterwards).
5. Ask, starting the message with "AX:" (or "connect to the library"). The answers cite `[code, cl. N, table N, p. N, PDF N]`.
   `assistant-x.bat doctor` shows where everything is and what is missing, `assistant-x connect --check` whether every
   app reaches the library.

## Commands at a glance

`assistant-x <command>` ([`assistant-x.bat`](assistant-x.bat) on Windows; `assistant-x help` lists them all; `--workspace DIR` anywhere
chooses another workspace):

| Command | What it does |
| --- | --- |
| `init [FOLDER]`, `doctor` | make a workspace; show where everything is and what is missing |
| `intake run`, `intake status`, `intake check-meta`, `intake build`, `intake apply [--dry-run]` | the intake of `inbox` ([docs/INTAKE.md](docs/INTAKE.md)) |
| `remove CODE [--why TEXT] [--dry-run]` | a document of the library taken aside (`inbox\_to_delete`), its code reserved ([docs/INTAKE.md](docs/INTAKE.md)) |
| `build [--full]`, `embed [--cpu]` | the search base from the cards and texts; the meaning vectors of the new fragments |
| `search "question"` | a query from the command line |
| `context "question" [--mode fast\|balanced\|deep]` | one bounded JSON answer context: search, best full pages, citations and source quality |
| `base export`, `base inspect`, `base install`, `base update`, `base remove` | base packages: a library passed between people ([docs/PACKAGES.md](docs/PACKAGES.md)) |
| `connect APP\|auto`, `connect --list`, `connect --check`, `disconnect APP` | connect the apps of this PC ([docs/CLIENTS.md](docs/CLIENTS.md)) |
| `update` | connect every connected app again (after a new version: its entry and its skill) |
| `install --yes --json` | the installation without questions, a JSON summary at the end (for an agent) |
| `mcp [--tools reader] [--compact]`, `service` | the stdio bridge every app starts; the library service it talks to (both started by themselves) |
| `serve [--http]` | the MCP server in the process of the app (the fallback), or over HTTP for other clients |
| `setup-intake`, `download-models`, `skill` | the programs of the intake; the models; the skill |
| `report`, `query-log`, `debug-report` | the state of the library; what the apps asked; a report to pass on when something fails |

### Without an app

The intake runs from the command line too: `assistant-x intake run` makes the texts and `meta_draft.jsonl` in
`.assistant_x\work\<date>`; write `meta.jsonl` there by hand from the draft (one JSON line per file: [docs/INTAKE.md](docs/INTAKE.md),
"Cards"), check it with `assistant-x intake check-meta`, then `assistant-x intake build`, `assistant-x intake apply
--dry-run`, `assistant-x intake apply`, `assistant-x build` and `assistant-x embed`.

## Troubleshooting

- **"Found by words only"** or "N of M fragments have no meaning vectors": the embeddings are missing or still
  loading. Wait 10–20 s after the start of the library; otherwise run `assistant-x embed` (or ask the assistant for
  `intake_reindex`), and `assistant-x doctor` names a missing model (`assistant-x download-models`).
- **A base install, update or removal was interrupted** (the PC switched off): `assistant-x base install PACKAGE
  --resume` goes on, `--rollback` undoes it (the same for `update` and `remove`); the assistant reports it in its
  status.
- **An app does not see the library**: `assistant-x connect --check` makes the handshake and a search through the
  entry of every app and says which part fails; `assistant-x connect APP` writes the entry again.
- **The intake apply was interrupted**: `assistant-x intake apply --resume`.
- **"the machine lock is busy"**: another heavy task runs (`assistant-x lock` says which); wait, or add `--wait`.
- **Setup.bat stops on the packages with SSL, CERTIFICATE_VERIFY_FAILED or a connection error**: an antivirus that
  scans HTTPS (Kaspersky and others) may hold pypi.org, files.pythonhosted.org and download.pytorch.org (and
  huggingface.co when the models are downloaded). When it asks about one of these sites ("the site may be shown
  incorrectly"), choose to allow it (Kaspersky: "Add to exclusions"), then run Setup.bat once more; or install from
  the medium, without internet.
- **Anything else**: `assistant-x debug-report` makes a file to pass on to whoever helps you (read it first: it
  names the folders and the last questions).

## Install with pip (any system)

Python 3.11 (the tested version; newer versions are not tested yet). In a folder of the code (a clone of the repository):

```
python -m venv .venv
.venv/bin/python -m pip install -c assistant_x/setup/constraints.txt -e ".[dense,intake]"
.venv/bin/assistant-x init
.venv/bin/assistant-x download-models
```

(on Windows `.venv\Scripts\…`). `constraints.txt` holds the versions of the release: the same packages as an
installation by Setup.bat. `[dense]` brings the search by meaning (torch; on Windows the torch of PyPI is CPU-only,
so for an NVIDIA card install the CUDA build from download.pytorch.org first — without it the card is not used and
`embed` asks about the processor), `[intake]` the intake of your own documents; without them the search goes by words.
`assistant-x init` makes the workspace (`--profile oil-gas-ru` for the oil and gas profile), `assistant-x doctor` shows
what is missing. Then `assistant-x connect auto` connects the apps (below).

### Linux and macOS

The program runs there too (the PC folder is `~/.cache/AssistantX`, or `AX_MACHINE_DIR`); Setup.bat
and the offline medium are for Windows only. The programs of the intake come from the system: `apt install
libreoffice tesseract-ocr tesseract-ocr-rus p7zip-full djvulibre-bin` (Debian, Ubuntu) or `brew install libreoffice
tesseract tesseract-lang p7zip djvulibre` (macOS); `assistant-x setup-intake --no-install` finds them and writes their
paths into `assistant_x.local.toml`. The tests (all but the slow ones) run in CI on Linux and Windows with Python 3.11
([`.github/workflows/tests.yml`](.github/workflows/tests.yml)); macOS and newer Python versions are not tested yet.

### Connect your apps

`assistant-x connect auto` (Setup.bat runs it) writes the entry of the library into every app it finds; `assistant-x
connect APP` one app (`claude_desktop`, `claude_code`, `codex`, `dsh`, `lmstudio`, `gemini`, `antigravity`, `cursor`, `cline`, `kimi`), `--full` gives an app every tool,
`assistant-x disconnect APP` takes it out. A copy of the settings file is kept beside it, the entries of others stay.
Every entry starts the same light bridge, `<python> -m assistant_x.server.bridge`, which talks to one library service
on 127.0.0.1: the models are loaded once for all the apps. By hand (any MCP client that starts a program):

```json
{
  "mcpServers": {
    "assistant-x": {
      "command": "C:\\Users\\you\\.assistant_x\\venv\\Scripts\\pythonw.exe",
      "args": ["-m", "assistant_x.server.bridge", "--tools", "reader"],
      "env": {"AX_WORKSPACE": "C:\\Users\\you\\Documents\\Assistant X", "PYTHONUTF8": "1", "HF_HUB_OFFLINE": "1"}
    }
  }
}
```

A local model in LM Studio step by step: [docs/LMSTUDIO.md](docs/LMSTUDIO.md).

**Add to LM Studio** without the command line: `assistant-x connect lmstudio --link` prints a link
(`lmstudio://add_mcp?...`, the entry of this PC); opened, LM Studio asks to add the server. The installer's summary
gives it too.

After a new version, `assistant-x update` writes the entries again; the skills of the apps are refreshed by the library
service at its first start (a skill edited by hand is kept), and Claude Desktop says once that its uploaded skill is
outdated. In Kimi Work, update the personal Assistant X plugin separately through Personal → Update; no restart is needed.

`--tools reader` gives the 11 reading tools (text and JSON search, pages, contents, page image, quote and answer checks,
card, list, the guide) and `export_references`, which writes copies of the references only into a folder the user names.
`--tools one` enables every command through one schema, `--tools all` every command apart; `--compact` shortens the
descriptions and the answers for small local models. The apps and their files: [docs/CLIENTS.md](docs/CLIENTS.md). Clients that speak MCP over HTTP only:
`assistant-x serve --http [--port 8765]` (every request needs the bearer token of `mcp_http_token.txt` in the PC folder:
[SECURITY.md](SECURITY.md)).

## Tests

No models and no real library are needed (a mini library is built on the fly in a temporary workspace):

```
.venv\Scripts\python.exe -m pytest -q tests
```

The folders: `tests\base` (base packages: export, inspect, install, update, hostile packages), `tests\search` (the
search, the index, the server, the installer), `tests\intake` (the intake), `tests\corpus` (the recognition of a
corpus against its baseline) and the tests at the top of `tests` (cards, language packs, profiles, the medium, an
English library). [`scripts\check.ps1`](scripts/check.ps1) runs ruff and every test (`-Fast`: without the slow ones). The slow tests (the
whole intake with LibreOffice and OCR, the corpus) carry `@pytest.mark.slow`: `pytest -m slow tests`.
[`hooks/pre-commit`](hooks/pre-commit) runs ruff and `pytest -m "not slow" tests` before a commit (copy it to `.git/hooks/`).
Before a release, `python scripts/release_check.py` also checks the version across documents, generated files and
dependency pins; `tests/golden/context_cost.py` measures the quality and size of balanced and deep contexts on the
real engineering questions.

## License

- **The code** is free software under the GNU AGPL-3.0-or-later ([`LICENSE`](LICENSE)). You may use it for yourself or inside
  your company, change it and pass it on. Whoever passes on copies, changed or not, gives the source code with them
  under the same license; whoever runs a changed version as a network service for other people offers those people
  its source code.
- **The data** in [`assistant_x/lang`](assistant_x/lang), [`assistant_x/profiles`](assistant_x/profiles) and [`assistant_x/schemas`](assistant_x/schemas) (language packs, domain
  profiles, the card schema and the shelves) is also available under CC-BY-4.0 ([`LICENSES/CC-BY-4.0.txt`](LICENSES/CC-BY-4.0.txt)): it may be
  used in any project, open or closed, with credit to "Assistant X by Alexandr Yalovoy" and a link to the license.
- **Your documents**, cards, texts and base are yours: the licenses of the program do not apply to them.
- **Third-party components** (PyMuPDF, Tesseract, LibreOffice, 7-Zip, the models) keep their own licenses: [`NOTICE`](NOTICE).
- **Contributions** are accepted under the Contributor License Agreement ([`CLA.md`](CLA.md), see [`CONTRIBUTING.md`](CONTRIBUTING.md)).

## Security

Report a vulnerability privately (GitHub → Security → Report a vulnerability), never with its details in a public issue
(without access to that form: an issue titled "private contact request", nothing more): [`SECURITY.md`](SECURITY.md) says how,
and what Assistant X guarantees about the documents and base packages it reads.

## Disclaimer

The author is not responsible for the documents and libraries that users load into the assistant. The rights to those
documents belong to their right holders; users are responsible for checking that they may load and use what they load.
This is in addition to the no-warranty clause of the GNU AGPL.

## Audits and improvement plans

Start with the [audit index](audit/README.md) for the current findings, plan, development history, test
methodology, results and archive. Contributors and AI agents should read the findings and plan before resuming
work. Record each step and its reviewed results there. Keep original documents, databases, images, model
files and raw logs in the ignored `audit/private/` directory. Its local entry point is `audit/private/README.md`.
Back up private material separately.

The [engineering audit](docs/AUDIT-0.7.2.md) records the release checks, dependency findings and remaining qualification work.

## AI-assisted development

Alexandr Yalovoy developed Assistant X with the following AI tools over three release periods.

| Versions | Development tool | Main contribution |
| --- | --- | --- |
| 0.1 through 0.6.1 | Claude Desktop and Claude Code (Claude Opus 5.5 and Claude Fable 5.1) | Document intake, local search, source citations, base packages and client connections. |
| 0.7.0 and 0.7.1 | Kimi Work (K3) | Structured search, answer verification, bounded reading modes and cost measurements. |
| 0.7.2 | OpenAI Codex | Single-call evidence retrieval, scoped inbox intake, citation and OCR fixes, project-country settings, and regression checks for answer cost and quality. |
