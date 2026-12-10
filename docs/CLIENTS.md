English | [Русский](CLIENTS.ru.md)

# The apps of Assistant X

<!-- Made by assistant-x gen-docs from assistant_x/templates/docs/CLIENTS.md: edit that file. -->

Assistant X serves its library to any app that speaks MCP. `assistant-x connect APP|auto` writes the entry; every
entry starts the same stdio bridge, which talks to one library service of the workspace on 127.0.0.1.

```
app ──stdio──> assistant-x mcp (the bridge) ──HTTP, token──> assistant-x service ──> the library, the models (once)
app ──stdio──> assistant-x mcp ─────────────────────────────┘
```

- **The bridge** (`python -m assistant_x.server.bridge`): imports nothing heavy, answers the handshake at once, starts
  the service hidden when it is not running (and again when it is gone), reads the token of the machine folder itself:
  the settings of the apps hold no secret.
- **The service** (`assistant-x service`): one per workspace, the models loaded once (on the video card when there is
  one), every request with the bearer token, only the Host and Origin of 127.0.0.1 and localhost; it exits after 30
  minutes without a request, so a local model gets the video memory back.
- Use `--tools one_evidence` for reading and citation checks with export and library changes disabled.
- **The tool sets**: `one_reader` (one `library` schema, reading and export only, the short guide; the default of
  every cloud agent), `one_intake` (reader plus inbox intake), `one` (the same schema with every command, explicitly selected for library changes), `all`
  (every tool apart) or `reader` (`library_guide`, `search_library`, `search_library_data`, `answer_context`, `verify_answer`, `read_pages`, `book_map`, `page_image`, `verify_quote`, `document_info`, `list_documents`, `export_references`). `--compact`: one-sentence
  descriptions, up to 3 primary hits plus 3 additional standard hits, text blocks limited to 12000 characters before the truncation notice with a note how to get the rest.
- **The rules for the model**: the instructions of the server at the handshake, the skill where the app has a skills
  folder, and the tool `library_guide` for every app (an app that passes no instructions, a chat without skills):
  "connect to the library" or the key "AX:" makes the model call it first.

| App | `connect` name | Settings written | Tool set | Skill |
| --- | --- | --- | --- | --- |
| Claude Desktop | `claude_desktop` | `%APPDATA%\Claude\claude_desktop_config.json` (and the Microsoft Store folder), `mcpServers` | one_reader | a zip the user uploads (`assistant-x skill`) |
| Claude Code | `claude_code` | `claude mcp add-json -s user` (`~/.claude.json`) | one_reader | `~/.claude/skills/assistant-x` |
| Codex and the ChatGPT desktop app | `codex` | `~/.codex/config.toml` (`CODEX_HOME`), `[mcp_servers.assistant-x]`, `startup_timeout_sec = 60` | one_reader | `~/.agents/skills/assistant-x` |
| DeepSeek Harness | `dsh` | `~/.dsh/cordis.patch.yml` (`DSH_HOME`): an `insert` patch of `@deepseek-ai/dsh-mcp-client`, `serverName: assistant-x` | one_reader | `~/.dsh/skills/assistant-x` |
| LM Studio | `lmstudio` | `~/.lmstudio/mcp.json`, `mcpServers` | one, compact | the preset `~/.lmstudio/config-presets/Assistant X.preset.json` (the guide as the system prompt) |
| Gemini CLI | `gemini` | `~/.gemini/settings.json`, `mcpServers` (`timeout`); the rules in `~/.gemini/GEMINI.md` | one_reader | a block of the short rules in `~/.gemini/GEMINI.md` |
| Antigravity | `antigravity` | `~/.gemini/antigravity/mcp_config.json`, `mcpServers` | one_reader | none: `library_guide` |
| Cursor | `cursor` | `~/.cursor/mcp.json`, `mcpServers` | one_reader | none: `library_guide` |
| Cline (VS Code) | `cline` | `%APPDATA%\Code\User\globalStorage\saoudrizwan.claude-dev\settings\cline_mcp_settings.json`, `mcpServers` (`timeout`, `disabled`, `autoApprove`) | one_reader | none: `library_guide` |
| Kimi CLI / Kimi Code | `kimi` | `~/.kimi/mcp.json` and `~/.kimi-code/mcp.json` (`KIMI_CODE_HOME`), `mcpServers`; the rules in `AGENTS.md` | one_reader | a block of the short rules in `AGENTS.md` of the folder (whether the Kimi CLI reads the global one is not verified; the instructions of the server and `library_guide` carry the rules regardless) |

The legacy `--full` (every tool apart) and `--reader` (the reading tools apart) remain. An explicit
`assistant-x connect APP --tools one_reader|one_evidence|one_intake|one|reader|all` is kept by `assistant-x update`; without an explicit choice,
the current default applies. `--compact` gives short answers. A copy of a settings file is kept beside it before a change
(`<name>.backup-<date>`, the newest three), the entries and comments of others stay, a second `connect` changes nothing,
and a file that cannot be read is left alone: the command prints the entry to add by hand. `assistant-x disconnect APP`
takes the entry and the skill out (a skill edited by hand stays).

`assistant-x connect --list` shows the apps (found, connected, tool set); `assistant-x connect --check [APP]` starts
the entry of every connected app as the app does, makes the handshake, lists the tools and searches once.

## Where the text goes

The library and its search run on the PC. What the tools give a model goes to the maker of that model (Anthropic
for Claude, OpenAI for Codex and ChatGPT, DeepSeek for DeepSeek models, Google for Gemini CLI and Antigravity,
Moonshot AI for Kimi, the provider chosen in Cursor or Cline): the question, the search hits (fragments, quotes, codes
and titles), the pages it reads, cards, the list of documents, page images, and during the intake the drafts of the
cards with the start of the text of the new files. Nothing leaves the PC with a local model in LM Studio (or in
DeepSeek Harness and Codex pointed at LM Studio).

## Kimi Work

Kimi Work can install the program itself from a repository link: the agent follows
[`INSTALL_FOR_AI.md`](../INSTALL_FOR_AI.md), then creates or updates the personal-plugin source, validates it and
registers it through the official Kimi mechanism. The user opens **Personal** and clicks **＋**; no client restart is
needed. Updates edit only the source, bump its local version and register it again, after which the user clicks
**Update**. The installed copy is never edited directly. Personal paths and settings are never published.

The plugin uses one `library` tool: `one_reader` for ordinary reading, or full `one` in the plugin source for an
explicitly requested library change, with a plan and the user's confirmation. `assistant-x connect kimi` configures Kimi
CLI / Kimi Code; it does not install or update the Work plugin, which is a separate action.

On 25 November 2026, fast and deep answers in Kimi Work were live-tested on the real library. Kimi CLI / Kimi Code and
Kimi Chat have not been live-tested separately; they must not be called tested merely because Work works. When MCP is
unavailable but the agent can run a terminal command, one fallback `assistant-x context "question" --mode
fast|balanced|deep` is enough, without inspecting the source or writing a custom client. The modes and measurements:
[`COST.md`](COST.md).

## Codex and ChatGPT

The Codex CLI, its IDE extension and the ChatGPT desktop app read the same `~/.codex/config.toml`: `assistant-x connect
codex` serves all of them. On the Free plan of ChatGPT Codex runs in the desktop app only (the CLI and the IDE
extension need a paid plan), and its sign-in may ask for a phone number. Codex keeps the tools of a server behind its
search of tools: the instructions of the server and the skill tell the model to search for them. With a small local
model through LM Studio (`codex --oss`) Codex takes most of the context itself (16 000 tokens of a 16 384 context, 68 000
input tokens a turn at 32 768) and some chat templates refuse its system messages: Qwen3.5 in LM Studio answers
"System message must be at the beginning" (its template raises on a system message that is not the first one); in a
test with a 9B model, its template patched, Codex still never reached the library. The cloud models of the app do not
have these limits; LM Studio's own chat with the same model works (`assistant-x connect lmstudio`).

## When something does not work

`assistant-x doctor --json` and `assistant-x connect --check --json` name every known failure by a stable code with
the command that fixes it (the same table, core/problems.py):

| Code | What it means | Fix |
| --- | --- | --- |
| `workspace-missing` | The workspace of the library is not made yet. | assistant-x init "{workspace}" |
| `folder-missing` | A folder of the workspace is missing. | assistant-x init "{workspace}" |
| `base-missing` | The library has cards but no search base. | assistant-x build |
| `model-missing` | No embedding model: the search is by words only. | assistant-x download-models (about 4.5 GB: ask the user first) |
| `vectors-missing` | Fragments without meaning vectors are found by words only. | assistant-x embed |
| `older-folder` | An older folder of the PC (before 0.5.1, or the private copy of Claude Desktop from the Microsoft Store) may still be used by an app connected before. | assistant-x connect auto |
| `app-not-connected` | The app has no entry of Assistant X. | assistant-x connect {app} |
| `models-in-app-package` | The models of the PC lie in the folder of an app from the Microsoft Store: removing or resetting that app deletes them. | close the apps of the library for a minute (the library service then stops), then run any assistant-x command: it moves the models into the folder of the PC |
| `app-in-process` | The app starts a library server of its own (an entry made before 0.5): it holds the models and the video card apart from the shared service of the other apps. | assistant-x connect {app}, then restart the app |
| `app-check-failed` | The entry of the app does not answer the handshake, the tool list or a search. | assistant-x connect --check {app} --json; if it fails again: assistant-x debug-report |
| `search-words-only` | The search of the app answers by words only (no model or no vectors). | assistant-x doctor --json (it names the missing model or vectors) |
| `service-not-started` | The library service did not start. | read the end of the service log {log}; then assistant-x doctor --json |
| `service-light` | The library service searches on the processor without the reranker: another server of the library holds the video card, so the answers are less accurate. | close the apps of the library for a minute (the library service then stops) and open one again; if it stays: assistant-x doctor --json and assistant-x debug-report |
| `gpu-memory-low` | The video card has little free memory: the search models and a local language model slow each other down. | in assistant_x.toml under [search] set device = "cpu" (the library then leaves the video card to the local model), or load the local model with fewer parallel slots |
| `skill-outdated` | The skill uploaded to Claude Desktop is older than the program. | assistant-x skill; zip the folder {folder} and upload it in Claude (Settings, Capabilities, Skills) |
| `tools-hidden` | The app keeps the tools of the server behind its search of tools (Codex). | search the tools for "assistant-x library library_guide search_library"; the server has no resources |
| `sign-in-limits` | The plan or the sign-in of the app limits it: on the Free plan of ChatGPT, Codex runs in the desktop app only, and its sign-in may ask for a phone number. | use the ChatGPT desktop app, or connect another app: assistant-x connect auto |

## Not possible

Local Codex uses the bridge. Choose `assistant-x connect codex --tools one_intake` for reading and inbox intake.
The reading guide reports effective access. Set `project_country = "KZ"` under `[search]` in the workspace TOML to prioritize project standards. An explicit jurisdiction in the question takes precedence. Inspect the edition and jurisdiction basis before applying a requirement.
This profile excludes library removal, hierarchy changes and package administration. Use intake_list to preview formats and auto_apply.
Chat uploads require a separate transfer to the local inbox. Test the connection on a disposable workspace before real intake.

ChatGPT web requires a separate remote MCP connection (HTTPS or Secure MCP Tunnel) and workspace permissions.
Assistant X web reading, intake and confirmation are unverified. See [OpenAI connection guidance](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt).

| Connection | Reading | Inbox intake | Apply confirmation |
| --- | --- | --- | --- |
| Local Codex bridge, `one_reader` | MCP protocol tested | Disabled | Unavailable |
| Local Codex bridge, `one_intake` | MCP protocol tested | Supported for local files | Plan and token, subject to local `auto_apply` |
| ChatGPT web | Pilot required | Pilot required | Pilot required |

## The tools (0.8.1)

| Tool | What it does | Set | Changes the library |
| --- | --- | --- | --- |
| `library_guide` | Call this first when the user asks to work with the library (connect to the library or the knowledge base, the key "AX:"): the rules of the answers (search, read, cite the code and the page, check quotes) and the shelves of this library. | reader | no |
| `search_library_data` | Search fragments and return JSON data beside the text search: code, PDF and printed pages, citation, text, source quality and references. | reader | no |
| `answer_context` | Get ranked evidence, cited page bodies and quality warnings in one call. | reader | no |
| `verify_answer` | Check citations and verbatim quotes in a finished answer. | reader | no |
| `search_library` | Find fragments of the library for a question (words + meaning); every fact taken from them is cited as its "Cite:" line shows. | reader | no |
| `read_pages` | Text of pages of a document or of its part (code E-00006-02; PDF page numbers), at most 15 pages at a time: exactly as the text of the library has it, its "Cite:" references on top. | reader | no |
| `book_map` | Map of a document: the table of contents with PDF page ranges; with page — the part of the contents around that page and which tables, figures, formulas and appendices lie in its section. | reader | no |
| `page_image` | Image of a page of the original (PDF page number) to check figures, tables, formulas and charts, or to show the user the page of a reference. | reader | no |
| `export_references` | Copy the files of the documents cited into a folder of the user and make there one PDF of the pages cited, a page a sheet, each with its reference and title on top and its quote marked in yellow. | reader | no: writes copies into a folder the user names |
| `verify_quote` | Check a quote before citing it word for word, or a number taken from a table: is the text on that PDF page of the document (or the page before or after it)? | reader | no |
| `document_info` | The card of a document: designation, title, authors, year, type and shelf, scope, summary, topics, keywords, terms, tables, references, other versions, page numbering. | reader | no |
| `list_documents` | List of the documents of the library with filters; text searches the titles, designations and topics. | reader | no |
| `intake_list` | What lies in inbox (the user's own documents to sort) and whether an intake is running now. | all | no |
| `intake_run` | Start the intake of inbox in the background: unpacking, DOC/DOCX to PDF, OCR of scans, texts, card drafts. | all | writes its own work files |
| `intake_status` | Progress of the intake, of the transfer into the library and of the base recalculation, and the next step, in a short answer. | all | no |
| `intake_card` | Card drafts of the processed files (T0001…): pages, OCR score, section, designation, title; with tids — also the headings and the start of the text. | all | no |
| `intake_save_meta` | Save lines of the meta.jsonl of the batch (cards, parts, duplicates, rejected) and check them. | all | writes its own work files |
| `intake_apply` | Build the cards and move the documents into the library. | all | yes, after the user's yes to a plan |
| `library_hierarchy` | The hierarchy of the documents the answers follow (which kind rules over which; a higher level wins a conflict): without levels, the levels in force and where they come from. | all | writes its own work files |
| `library_remove` | Take documents out of the library (a document that got in by mistake): nothing is deleted, the originals, the cards and the texts go to inbox\_to_delete\removed_<code>_<date>, the codes stay reserved and the base by words is rebuilt. | all | yes, after the user's yes to a plan |
| `intake_reindex` | Finish the search base for new documents. | all | writes its own work files |
| `library` | Every command of the library in one tool: action is the name of a command as the guide names it (library_guide, search_library, read_pages, book_map, page_image, verify_quote, document_info, list_documents, export_references, library_hierarchy, the intake_* and base_* commands, library_remove), args its arguments by name, as in library(action="search_library", args={"query": "gas velocity in a field pipeline"}). | one | as the command it carries |
| `base_export` | The library as a base package file (out: a path ending in .axbase). | all | writes its own work files |
| `base_inspect` | What installing a base package (an .axbase file or its unpacked folder) would do: problems, warnings, who keeps the codes, the documents the library has already, and the questions for the user. | all | no |
| `base_install` | Install a base package. | all | yes, after the user's yes to a plan |
| `base_update` | A new version of an installed base package. | all | yes, after the user's yes to a plan |
| `base_remove` | An installed base package out of the library: its documents go to inbox\_to_delete (never deleted), the user's own stay. | all | yes, after the user's yes to a plan |
| `base_status` | How far the check and the install of a base package are, the questions of the check, the report of the install. | all | no |
| `base_list` | The base packages installed in this library (version, date, documents) and the user's own documents. | all | no |
