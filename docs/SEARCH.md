English | [Русский](SEARCH.ru.md)

# Assistant X search

The local search through which Claude works with the library: by words with stemming and a dictionary of
abbreviations, by meaning (the model bge-m3) and with reranking of the best fragments (bge-reranker-v2-m3).
Claude connects to it as to an MCP server `assistant-x` and gets the commands `search_library`, `read_pages`,
`page_image`, `book_map`, `verify_quote`, `document_info`, `list_documents`, the base packages `base_*` and the intake commands `intake_*`
([`assistant_x/server/intake_tools.py`](../assistant_x/server/intake_tools.py)).

In short: after the intake has added documents, `assistant-x build` updates the base and `assistant-x embed` computes
the embeddings of the new fragments (the MCP command `intake_apply(confirm=True, token=…)` runs both).

## Where things are

```
<code folder>\              the program: assistant_x\ (the package), Setup.bat, intake.bat, assistant-x.bat (a
                            development checkout keeps .venv\ here)
<workspace>\                your data (Documents\Assistant X by default; assistant-x init makes it)
  assistant_x.toml          settings ([search], [intake], [paths]); assistant_x.local.toml: this PC only
  library\                  the originals (for page_image)
  index\                    cards\<code>.json, texts\, CATALOG.md and sources_to_update.md (made from the cards)
  questions.md              your own control questions for assistant-x eval (optional)
  .assistant_x\
    db\                     library.sqlite (catalog + fragments + word index), vectors.f16 (embeddings)
    db\vector_cache\        the embeddings by content: a fragment the model has read once is never computed again
    models\                 only in a workspace of before 2026-10-25 (or a link): its models
    debug\                  journals of failures and calls, debug reports, query reviews
%USERPROFILE%\.assistant_x\  per PC: app\<version> and venv\ (the program, from a medium), models\ (bge-m3,
                            bge-reranker-v2-m3, onnx\: everything works without internet), programs\ (of the
                            intake), the machine lock heavy.lock and its journal heavy.log, mcp_server.lock,
                            speed.json, model_fingerprints.json
```

Which workspace a command uses: `AX_WORKSPACE`, else the folder of `AX_CONFIG`, else the nearest folder with
`assistant_x.toml` from the current folder up, else `Documents\Assistant X` ([`assistant_x/core/workspace.py`](../assistant_x/core/workspace.py)). The
synonyms come from the domain profile ([`assistant_x/profiles/oil-gas-ru/synonyms.txt`](../assistant_x/profiles/oil-gas-ru/synonyms.txt)) unless `[search] synonyms`
names your own file. [`assistant_x/core/formats.py`](../assistant_x/core/formats.py) holds the formats of the project files (page markers, events, the
kinds of files by extension);
the cards are [`assistant_x/core/card.py`](../assistant_x/core/card.py) and the JSON Schema [`assistant_x/schemas/card-1.json`](../assistant_x/schemas/card-1.json) ([docs/INTAKE.md](INTAKE.md), "Cards").

## Build (once, then after every intake)

[`Setup.bat`](../Setup.bat) does steps 1 and 2 ([`docs/INTAKE.md`](INTAKE.md) for the intake itself); the apply of an intake offers the rest.

1. Python 3.11+ and the package with the search by meaning: `pip install -e ".[dense,intake]"` in the code folder.
   An RTX 50xx needs a PyTorch build with CUDA 13.0 (driver 580+), installed first:
   `pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cu130`. Without the extra `dense` the search works by
   words only.
2. `assistant-x download-models` — the models into `.assistant_x\models` of the workspace (≈ 4.5 GB, once).
3. `assistant-x build` — the base and the word index, and `CATALOG.md` and `sources_to_update.md` made again from the
   cards. Updates only the changed documents: in a text whose sha256 (with its `.pages.json`) changed only the pages
   whose text or fragments changed are chunked again — the fragments of the other pages keep their numbers and
   embeddings, so a page fixed by hand costs the embedding of that page only; a card whose sha256 changed
   (`docs.card_sha`) is read again; `--full` rebuilds everything. First it runs the index check (`assistant-x check`,
   see "Index check") and stops on errors in the cards. No cards give an empty base.
   If the program changed the format of the base (the last time: the pages and the exact index, base schema 3,
   October 2026), it asks for `--full` itself.
4. `assistant-x embed` — embeddings for the new fragments (on the video card, float16) and an update of the FAISS index.
   After replacing many documents: `assistant-x embed --compact`. After `assistant-x build --full` the embeddings come
   from the vector cache (below) and the model is not even loaded when every fragment is there. A full build writes a new file `.assistant_x\db\library-<time>.sqlite`, and the search keeps using
   the previous base to the end: the new one waits for its embeddings (its name in `library.next`), and `embed`, when it
   has computed them, switches the search to it (`library.current`); the old file is deleted once nobody holds it. The
   base is in WAL mode: the search reads while the build writes.
   For an explicitly selected processor run, `--cpu-threads N` sets a positive Torch intraop-thread budget, for example
   `assistant-x embed --cpu --cpu-threads 16 --batch 2`. It requires `--cpu`, affects only this embed process and leaves
   the default thread count unchanged. It does not change CUDA, the model, the vector format or the search server.
5. `assistant-x eval` — a check on your own control questions (`questions.md` in the workspace: a table
   `| question | code:pages; … |`, groups by `## headings`): a table of metrics by group (document and page in the top
   10, MRR, all places of the answer). `--fast` — by words only, without the model; `--check` compares with the saved
   run `eval_baseline.json` and exits with an error when worse, `--save` writes a new run.
   A row may carry a third cell: an exact phrase of the answer page in quotes,
   `| what is the allowable gas velocity? | L-00015:12 | "the allowable velocity of the gas" |`. The column "Quotes"
   shows the share of such questions whose phrase stands on an answer page among the top results (compared by the
   skeleton of `verify_quote`, below); `--check` and `--save` include it. Two groups
   are worth writing besides the questions of your topics:
   - `## Designations` — questions that name a document or a grade by its designation, in the spellings users type:
     `GOST 1510-84`, `GOST R 51858-2002` in either script, a steel grade with Latin look-alike letters, a code with a hyphen or a slash;
     the answer is the page where the designation stands.
   - `## Quotes` — questions with a phrase in the third cell, taken word for word from the answer page (a sentence of a
     clause, a row of a table): they show that the text of the page is found and read exactly, not only its topic.

Check the search by hand: `assistant-x search "glycol carry-over from the absorber"` (`--section N`, `--code L-00015`,
`--doc-type handbook`, `--lang ru`, `--rerank`).

## Preview a full rebuild

Clients with full management tools can request `library_guide(detail="rebuild")` for the procedure.
Ordinary searches do not load the checklist. Reader, intake-only and compact modes cannot request these instructions.

Run `assistant-x build --plan` in the target workspace before scheduling a full rebuild. It takes the machine lock
without waiting, checks the index and prints JSON. It leaves the library, catalog, models and database in place.
It reads existing cards, texts and page metadata. **No OCR runs.** See `assistant-x check --all` for local details
of the issue counts. Parts count as separate documents. Blank pages exclude short nonempty pages. Neither count
alone tells you whether a page is a scan, drawing or intentionally blank.

Compare `active` with `inputs` and review changes per code, warnings, the planned switch and available space.
An input error, empty source set, missing library or vector file, pending build, broken current pointer, coverage
loss or low disk space prevents a plan ID. A nonzero exit means stop. The disk floor covers at least the configured
build minimum or the current database, WAL and vectors, whichever is greater. Allow additional space for backups,
temporary files, the vector cache and ANN. The ID identifies the index inputs and active generation. It does not
certify the original files, approve a build or guarantee search quality.

### Cached quotations

The build checks cached key norms against their pages even if the card and text hashes still match. An outdated
quotation triggers another review of that document. Only complete, verifiable sentences or rows within the quote
budget qualify. If a formatted sentence needs its original markup to match, the stored quote keeps it. A missing
shortcut does not remove the source page from normal search. Read that page before relying on a value.

### Separate OCR review

`assistant-x check --ocr-queue` reads one **active** database snapshot and reports JSON counts. It does not run OCR.
Check the update marker, stale and pending flags first. Each selected page counts once in either `review_pages`
(blank, short, low recognition score or a quality flag) or `sample_pages` (table or formula flags alone).
Reasons can overlap. Documents or parts with no indexed pages are counted separately in `without_pages`.
`--all` adds private document codes, page numbers, indexed page hashes and reasons. Keep this output local.
A null page means inspect the original for its actual pages. Verify the row, header, signs, units and drawing title
block on the original before proposing any corrections. A short page or a table flag alone does not justify rewriting it.

### Guarded full build

First rehearse on a separate copy. Verify a consistent backup outside the workspace, including the cards, texts,
originals, settings, database and its active vectors. A plain copy of a live SQLite file can miss its WAL. Stop
writers and use a consistent snapshot. Compare page evidence and control queries before authorizing the live run.
The ordinary full build still switches automatically and can delete old files. A previous generation is not a backup.

After approval run `assistant-x build --full --expect-plan ID` with the exact ID for that workspace. This opt-in path
checks the plan again under the lock, verifies the candidate against source pages and fragment boundaries, and stops
on drift. Word-only libraries switch on success. When vectors are in use, run `assistant-x check --deep` on both
generations, then `assistant-x embed` to finish and recheck before switching. A guarded pending candidate blocks
another build. To abandon it with permission, use `assistant-x build --cancel-plan ID`. This only detaches the matching
pending pointer. It cannot undo a switch. Unreferenced files can be cleaned up on a later build. Run the deep check
again, compare control queries and regenerate any separate OCR review index for the new generation.

## Bounded context for an agent

`assistant-x context "question" [--mode fast|balanced|deep]` is the one-command fallback when an agent cannot call MCP. It
prints JSON only (model logs stay out of a successful answer): matches, the best full pages, citations, source quality
and notes, with no page text duplicated in the matches. Fast keeps 3 matches, 1 page and 12 000 characters for a direct fact.
Balanced allows 10 matches, 6 pages and 50 000 characters; deep allows 18, 12 and 90 000. For profile topics with complementary
requirements, `build_complete` runs up to two additional targeted searches in the same process. The base deep search keeps
its two leading documents and adjacent pages; supplemental searches use the focused balanced route. Explicit source filters
and `fast` do not add other document families. `evidence_plan` records the searches, and pages distinguish standards,
methodologies, reference books and examples. Two strong direct methods can take both initial full-page slots in balanced
before a generic key norm. `--code`, `--section`, `--k`, `--pages` and `--max-chars` narrow the request and select the
single-search route instead of `build_complete`.

Key-norm candidates are ordered by question-specific evidence, with hierarchy and topic fit as tiebreakers. Explicit quote-medium conflicts are rejected in both key and ordinary hits without filtering an explicitly named source. Runtime topic rules apply without an operating-index rebuild. For oil-separation parameter selection, `coverage` lists missing engineering facets without treating term presence as a complete-answer proof. `source_status` preserves a validity notice found in a page header; direct `read_pages` shows the same notice.

On the 19 real engineering design questions (`python tests/golden/context_cost.py --mode MODE`), balanced found 19/26
expected pages and 11/12 values at about 3 951 tokens a context; deep found 26/26 and 12/12 at about 8 912. Use deep
for a design or calculation, balanced for a simple fact. `tests/golden/context_cost.py OUT.json` saves the full report.

## Index check and the state of the library

- `assistant-x check` validates every card against the schema (the languages every text needs, the shelves, the
  limits) and compares the cards, texts and originals: a card that is no JSON or whose file name is not
  its code, no text of a document or of a part its card names, no original at its place in the library, one file for
  two documents, and the text format ([docs/INTAKE.md](INTAKE.md) "Text format"): page markers out of order or not one for every
  page of the original PDF. Errors stop `assistant-x build`; warnings (texts with lost symbols, empty pages, extra
  texts, other versions not in the library, CRLF line ends, invisible characters, a `.pages.json` missing or with
  other pages than its text) are only listed. `--all` — all cases, `--no-files` — without checking the originals.
- At the build the base remembers the language of a text and its quality (a scan, lost symbols, empty pages, the
  recognition score from `index\ocr_quality.tsv` — the column `docs.ocr_score`, below 70 it goes into the note), and
  the open issues of its card. Claude sees this next to a fragment and in `document_info` as the line
  "Source quality".
- `assistant-x report` ([`scripts\library_report.bat`](../scripts/library_report.bat)) once a month: a summary by section, the index errors, the text quality, texts worth recognizing again, open items to update, books
  without a table of contents in the map, editions before 1990 and the manifest of the originals. The report goes to
  `.assistant_x\debug`.
- `python -m assistant_x.intake.manifest` keeps `index\manifest.tsv`: the path, size, date and SHA-256 of every file of `library` with
  its code. Update it after new documents are applied; `--check` recomputes all hashes and shows damaged or missing
  files (e.g. after a restore from a backup).

## Connecting by hand

If the installer does not fit: Python 3.11+, `pip install -e ".[dense,intake]"` in the code folder (no video card
needed; the usual PyTorch is installed), `assistant-x init` and `assistant-x skill`. Reranking (`"rerank"` in `assistant_x.toml` `[search]`) is `"auto"` by default: every question on a video card
(CUDA or DirectML), when the model `bge-reranker-v2-m3` lies in `models`. It orders the candidates and the hybrid score
breaks its ties (`final = fused / max(fused) + rerank_weight · sigmoid(logit)`, `rerank_weight = 100`): on 80 control
questions of real documents the page came first 57 times instead of 45 with the weight 1 of 0.5.4 (MRR 0.705 → 0.801;
on a processor 44 → 54), on the questions of 87 cards the MRR of the document 0.484 → 0.512. A weight of 1 makes the
reranker refine the hybrid order instead (the stand of [`tests/search/quality.py`](../tests/search/quality.py) checks
the plumbing with fake models, not this choice). Without a video card it takes seconds per question and does not switch on;
`true` / `false` — always / never.

**Claude Desktop:** add to `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "assistant-x": {
      "command": "C:\\Assistant_X\\.venv\\Scripts\\python.exe",
      "args": ["-m", "assistant_x.server.mcp_server"],
      "env": { "HF_HUB_OFFLINE": "1", "AX_WORKSPACE": "C:\\Users\\you\\Documents\\Assistant X" }
    }
  }
}
```
**Claude Code:** `claude mcp add assistant-x --scope user -e HF_HUB_OFFLINE=1 -e "AX_WORKSPACE=<workspace>" -- "<code folder>\.venv\Scripts\python.exe" -m assistant_x.server.mcp_server`

After a restart of Claude the library commands appear in the list of tools.

The server loads the embedding model in the background (about 10 s, with a trial query to warm up the video card).
While it loads, `search_library` answers at once, by words only, with the note "the semantic search is still loading,
repeat the query in 10 s".

## Diagnostics and privacy

Run `assistant-x debug-report` or [the Windows shortcut](../scripts/debug_report.bat). Review the file in `.assistant_x/debug` before sharing it. This summary includes a pseudonymous PC id, platform and Python version, a read-only check that the base opens, missing component names, failure counts and timing statistics for known actions. The summary excludes tracebacks, raw arguments, settings, paths and query text even if older logs contain them. It does not test model loading.

Use `assistant-x debug-report --local-details` only for private diagnosis. This runs the detailed checks and writes a separate file ending in `_PRIVATE.md`. Add `--quick` to skip model loading. Legacy journals, system paths, settings and client logs can contain private data. Never forward the private report without reviewing and redacting it.

## Local query review

The MCP action journal records bounded technical fields and timings. Reading evidence through the router counts the inner action once. Search metrics cover `search_library`, `search_library_data` and `answer_context`. An action that completed successfully may still have found no evidence. Failure logs record code locations and omit exception messages. Previously recorded history remains subject to ordinary log rotation.

To include query text for a local review, explicitly set `AX_LOG_QUERIES=1` for the server process before starting it. Remove the variable and restart to stop collecting text. The journal can retain up to 300 characters of each query. Treat `assistant-x query-log` output as private, especially when reading older files. Without the opt-in, new questions are shown as private and omitted from lists of phrases to review. Local timing and weak-match statistics remain available.

"Low closeness" above the results of `search_library` says the library may not cover a question. Two tests: the
closeness of the best fragment by meaning below the threshold (and the reranker not sure either), or half the content
words of the question (stop words aside, stemmed as in the word index, a synonym counting as the word) in none of the
5 best results ("the library has nothing on «…»"). The threshold is `[search] weak` when it is set; else, once the
journal of this PC holds 30 answered questions, the 10th percentile of their closeness, within 0.35–0.6 (computed once
per server start); else 0.5.

## How it works

- The base (schema 3) holds the text of every page exactly as `index\texts\<code>.md` has it (the table `pages`,
  with the printed label, source, recognition score and flags of its `.pages.json`, [docs/INTAKE.md](INTAKE.md) "Text format").
  `read_pages` gives it back unchanged, and a found fragment shows the very text of its page. A hit and
  `read_pages` show the printed page from the page labels of the PDF (`p. 218 (PDF 222)`; without labels the
  page numbering of the card) and a line "Page:" for a page with a complex table or a poor recognition.
- The text of every page is cut into fragments of 1–2 paragraphs (a Markdown table stays whole); a fragment does not
  cross a page boundary, so a reference is always exact. A fragment is a range of characters of its page
  (`chunks.start`, `chunks.end`): the fragments of a page in order are the page itself. The text a fragment is
  searched and embedded by differs from its page text in three ways only: its section heading goes before it; a
  piece of a long table cut by rows is led by the header of the table, and a piece of a long text cut in two by the
  last sentence of the piece before it (`chunks.lead`: in the search text, never in the page or in the results); the
  embedding takes the text without the Markdown marks (`**`, `#`, backticks; `[search] table_rows = true` in
  assistant_x.toml also turns a table into a line per row "header: value; …"). A card and a unit have a text of
  their own (`chunks.own_text`).
- Every fragment remembers the section it stands in: the chain of numbered headings and the last plain one
  ("11.9. Estimate of actual losses / 11.9.2. Losses at outflow…"). The headings come from the Markdown markup;
  repeated running headers, tables of contents and empty headings like "Solution" are skipped. The section takes part
  in the search by words and by meaning and is shown to Claude in the results, so a paragraph deep in a chapter is
  found by its topic too.
- Search by words: SQLite FTS5 over word stems (Snowball, the stemmers of the language packs: Russian and English) +
  the groups of `synonyms.txt` of the profile. The word index has a second column, `exact`: the whole tokens of the
  text in lower case, a designation one token with its hyphen, dot or slash (`1510-84`, `51858-2002`, `5.3`), the
  letters of two scripts that look alike as one (`homoglyphs` of the language packs: a Latin X, H or T in a Cyrillic
  steel grade). The designations of the cards a question names, its phrases in quotes and its codes with digits
  (`GOST 5632-2014`, `12X18H10T`) are looked for there as phrases, beside the stems: `stem : (…) OR exact : (…)`.
- Too frequent words of a query (in more than 5 % of the fragments, e.g. "oil", "calculation") do not go into the
  search by words: they hardly affect the ranking but slow it down many times on a big base (`common_term_share` in
  assistant_x.toml).
- Search by meaning: cosine closeness to the vectors of the fragments (`vectors.f16`, float16). Below 200 thousand
  fragments it is an exact scan; above, `assistant-x embed` builds a FAISS index itself (`vectors.f16.ivfpq.faiss`, needs the
  package `faiss-cpu`): the candidates come from the index and are recomputed exactly. A filter (codes, sections,
  genres, languages, years) is applied before the search: up to 100 thousand fragments it lets through are compared
  exactly, more are searched inside the index among them only (FAISS `IDSelectorBatch`).
- The lists are mixed (Reciprocal Rank Fusion); the best max(50, 4k) are the pool: the second model reranks them, then
  one document gives at most 3 pages of the results, so that different sources are visible. A designation named in
  the question puts its card first after the reranking. The embedding model and the reranker read the same text of a
  fragment (`common.model_text`: the short title of the document, the section heading, the text without Markdown).
- The cards are fragments too (`chunks.kind`): the card of every document, a fragment per language of the card
  (`card`: its designation, title, keywords and terms in that language, the scope and the summary, page 0), one of its
  questions and topics (`card_q`, weight 1.0: `[search] card_q_weight`; together with the `card` ones a single result
  of kind `card`), and the units of a journal
  issue or proceedings (`unit`: the title, authors and summary of an article, at its first page). So an English
  question finds a Russian document by its card and the other way round; a card counts with the weight 0.7
  (`[search] card_weight`), since it cites no page, and is shown as `[code, card]`.
- A designation named in the question (`GOST 1510-84`, `ГОСТ 1510-84`, in any spacing or dash) puts the card of that
  document first; the terms of the cards (an abbreviation, its name in every language, its expansion) join the synonym
  groups; a fragment inside a chapter of the contents of its card (the table `toc`, with the last page of every entry)
  whose title shares half of the words of the question is raised by a quarter (`[search] toc_boost`).
- A known designation in the question restricts the primary search to that document and its parts; structured identifiers
  in a part title identify that part too, while plain years and short numbers do not. An explicit caller filter takes precedence. A table, figure, formula or appendix requested outside quotations is also looked up in the
  book map among the named or leading documents. A single explicit PDF page is a filtered address; quoted or multiple
  pages receive no arbitrary priority. Exact object pages keep their place ahead of generic topic norms.
  Ordinary filters still apply, and the answer context rejects a conflicting table caption. For a named source, a title-block
  or sheet-count question includes its first page unless another explicit address exists; it does not add every part.
  Named sources use a reranking pool of `max(8, 4k)` instead of the general minimum of 50, without changing candidate
  coverage elsewhere. Exact objects retain their order after jurisdiction supplements. An explicit contents or list-of-tables
  page cannot answer an unconfirmed table request, even when OCR lost the dot leaders. When word and dense search lead with the same text page, that page precedes
  generic topic norms without removing them. These cues locate a page; they do not verify its values or layout.
- Filters: section (the shelf, by its letter, its folder or its name in English or Russian, so "Datasheets" also finds
  "Datasheets and catalogs"), codes, genres (`doc_types`), languages of the documents (`langs`), years, jurisdictions
  (`jurisdictions`: `doc.jurisdiction` of the cards, `KZ`, `RU`, `US`, `EAEU`, `CIS`, `EU`, `INT`; a document without
  one is left out; `python -m assistant_x.core.jurisdiction <cards> --texts <texts>` counts what the rules would give
  the cards without one, `--write --backup <folder>` writes it).
  Whether a document is in force is not the matter of the search: the library holds the versions the user chose (a
  card names the other versions kept beside it).
- The designations a card refers to go into the table `links` with the code of the document of the library that has
  that designation (empty when the library has none).
- A document of several files (its card has `file.parts`): the file of the card and the text `<code>.md` are the
  document itself (file -01 of its folder), the other files are parts with their own code `<code>-NN`, their own text
  `<code>-NN.md` and their own PDF page numbering. In the results and references a part is named the same way:
  [E-00006-02, PDF 3]. A filter by the code of a document searches its parts too; `list_documents` shows only
  documents, `document_info` of a part shows the card of its document.
- `verify_quote(code, page, text)` checks a quote before Claude puts it in quotation marks (the skill asks for it
  before a verbatim quote and before a number taken from a table): the quote and the page are compared by their
  skeleton (`common.skeleton`: NFKC, lower case, the folding of the languages and of look-alike Latin and Cyrillic
  letters, every dash as "-" and every quote as a double quote from the tables `dashes` and `quotes` of the language
  packs, the soft hyphen and the Markdown marks dropped, white space collapsed), on the page, then on the one before
  and the one after it. Word for word: "found" (or "found_nearby" on a neighbouring page, which is then the one to
  cite); else the closest run of words of the three pages by `difflib.SequenceMatcher`: a similarity of 0.9 or more is
  found with small differences (the differences are listed, e.g. «450» → «400»), less is "not found" with the closest
  place, and the quote goes into the answer as a paraphrase. The answer also carries the printed page and a "Page:"
  line for a complex table or a poor recognition of that page.
- The reference of a hit is built by the search itself, in one form for every app and mode (`server/quotes.py`
  `cite`): `[code, cl. N, table N, p. N, PDF N]`, the labels in the language of the answer (`ref_labels` of the
  language packs: «п., табл., стр.» in Russian). The clause is the nearest number of a clause heading a line above the
  quote on its page (a number followed by a word of a capital or of four letters; never a date or a value); the table
  is the number of the nearest caption above a table row (a caption without a digit gives none); the printed page is
  the page label of the PDF, else the number in the header or the footer that keeps one offset to the PDF page over
  three pages in a row (`search/printed.py`; an offset of 0 adds nothing and is left out). A part not found is left
  out, never made up. Every hit carries a line "Cite: [...]" and read_pages its references on top.
- The reference mode of a small local model (LM Studio, `--compact`): `search_library` answers with lines ready to
  copy, «quote» — [reference], title, up to `reference_quotes` (15) of them over more documents; a key norm whose quote
  the page text does not hold shows a line of the page instead.
- `page_image(code, page, quote=…)` marks the quote in yellow on the image (`server/highlight.py`: the whole quote, else
  its cells and runs of six words, also when the spaces differ; a short part only as whole words; only the parts near
  the longest one); `highlight=false` shows the page clean. Only what the text layer of the page has is marked: a scan
  without one, or a turned page, is not, and the answer says so. `export_references(folder, lines)` copies the files of
  the documents cited into a folder of the user and makes there "References — <date>.pdf", a page a sheet with the
  reference on top and the quote marked; a network or device path and the folders of the library are refused, a file
  there already is replaced only with `overwrite=true` after the user's yes, the originals are never changed.
- The vector rows a filter lets through (the norms, the supplement of foreign norms) are read once per state of the
  base and kept for 8 filters, so a question with filters does not read the base again.
- `page_image` takes the page image from library (the PDF copy of a DOC/DOCX beside it), and if the document has not
  been moved yet, looks for a file with the same name in the whole library. A DOC/DOCX needs a PDF copy with the same
  name beside it.
- The book map (`bookmap.py`, since 2026-10-22; the outline is read from the text by `core/textmap.py`, which the
  intake uses for the contents of a card too): at the build every document remembers its table of contents (numbered
  sections and chapters with PDF page ranges) and where its tables, figures, formulas and appendices are (the caption
  "Table 4.2", the formula number "(12)" at the end of a line, the first place outside the table of contents). The
  captions and reference words come from the language packs (`lang/<code>/references.json`: "Table 4.14", "see
  table 4.14", "formula (9.8)", "see fig. 1.5", "cl. 5.3" and their Russian forms). When a
  found fragment refers to one, the results get a line "References: … → PDF N", and Claude reads the needed page too.
  The command `book_map` (and `python -m assistant_x.search.bookmap L-00015 --page 300`) shows the table of contents around a page and what
  lies in its section. The map is built from the base, without models, in minutes; scans with a poor recognition get a
  poorer table of contents.

## Performance (measured 2026-10-20 on a test library)

Then: 24 documents (0.76 GB of originals) = 9.2 thousand pages = 26 thousand fragments. 200 GB is roughly 2.4 million
pages and 7 million fragments (more when many PDFs have a text layer: they hold more text per megabyte).

| What | 26 thousand fragments | 1 million (measured) | 7 million (estimate) |
|---|---|---|---|
| Search by words | 0.01–0.04 s | 0.1–0.2 s (before the fix 0.6–1.5 s) | ~1 s |
| Search by meaning, exact scan | 0.04 s | 3 s | 20+ s — not usable |
| Search by meaning, FAISS | — | 3 ms | ~5–10 ms |
| Base library.sqlite | 53 MB | 2 GB | ~14 GB |
| Embeddings vectors.f16 | 54 MB | 2 GB | ~14 GB (+0.5 GB index) |
| Computing the embeddings on an RTX 5080 | 11 min fp32, 3.5 min fp16 (measured) | ~7 h fp32, ~2 h fp16 | ~2 days fp32, ~14 h fp16 |

Measured on a virtual machine with 4 cores; on a desktop PC the search by words was 2–3 times faster. fp16 on the PC: 3.4 times faster
than fp32 (61 against 18 fragments/s on the longest fragments), the vectors match fp32 (cosine ≥ 0.99997, more precise
than the float16 storage itself). On the PC (26 thousand fragments): the first query ~7.6 s (loading the model), then
0.06 s; by words only 0.002 s.

### The cost of a question (profiled 2026-10-26)

A synthetic library of 3000 documents of 9 pages (36 138 fragments), an RTX 5080 Laptop with CUDA (shared with
another server holding 7 GB of it), the reranker on, `k = 8`; 1000 random questions of 2–6 words after the warm-up
(17 s: both models), `Library.search` profiled with cProfile over the first 100:

| Measure | Value |
|---|---|
| Latency | p50 900 ms, p95 976 ms, max 1.9 s |
| The reranker (50 candidates, `POOL`) | 0.80 s of 0.885 s per question (90 %); most of it is waiting for the video card where the batches go to and come back from it |
| The search by meaning (query embedding + FAISS) | 0.07 s |
| The search by words and the scoring of the rows | 0.05 s |
| Memory of the process (RSS) | 2533 MB after the warm-up, 2564 MB after 100 questions, 2574 MB after 1000 |

The memory grows while the caches fill (the first ~100 questions) and then stays flat: no leak. The reranker is what a
question costs; `rerank = false` (or `rerank_cpu_top = 0` on a processor) answers in about 0.1 s at the price of the
order of the hits; `"auto"` on a processor reranks the best 8 candidates (about 2 s a question, 0.5.7: p50 2.06 s,
p95 3.65 s on 25 questions). The ranking was not changed for this measurement.

## AMD and Intel video cards: DirectML (`onnx_models.py`)

`assistant_x.toml` `[search]`: `backend` — `auto` (default: CUDA when present; otherwise DirectML on a non-NVIDIA video card with 2 GB of
its own memory or more; otherwise the processor), `torch` (torch only), `onnx-dml` (DirectML always, when the package
and the models are there); `dml_device` — the number of the DirectML adapter (`python -m assistant_x.search.onnx_models --adapters`;
numbered by performance: the discrete card first). The ONNX models (fp32, 2.1 GB each) are
`.assistant_x\models\onnx\<model>\model.onnx` + `.data`; build them with `python -m assistant_x.search.onnx_models --export` (under the
lock, ≈30 s; needs the extra `export`: onnx and onnxscript, offline from `.assistant_x\packages\wheels_dml`). The ONNX vectors match torch (cosine 1.0000 on 100
fragments, ≥ 0.9997 to the base), so the base is shared. The package `onnxruntime-directml` replaces `onnxruntime`
(`install.py` does it itself when it chose DirectML).
Measured on 2026-10-24 (100 fragments / a query / the reranker on 50 candidates): CUDA fp16 1.2 s / — / 0.34 s; DirectML on
an RTX 5080 6.8 s / 89 ms / 2.0 s; DirectML on an integrated Intel (Core Ultra 9 275HX) 121 s / 327 ms / 25 s; the processor
93 s / 62 ms / 28 s. The control questions through DirectML without CUDA — as on CUDA (97 % / 86 % / MRR 0.66).

## The vector cache (`vector_cache.py`)

When writing cache metadata, Assistant X retries a short-lived access denial on either the temporary file or the final replacement. Both operations share one bounded retry budget. If access remains blocked, the write fails and the previous metadata stays in place.

`.assistant_x\db\vector_cache\` keeps every vector `embed` has computed or found in the base, under the key
sha256(model fingerprint, kind of the fragment, the text the model reads of it — `common.model_text`). A fragment
whose text did not change takes its vector from there: after `build --full`, after documents got new codes (a base
package installed), in a new base of the same workspace. The vectors of a base embedded before the cache existed are
put into it by the first `embed` (once: `meta vector_cache_seeded`), or by `assistant-x embed --seed-cache` alone;
never under the key of another model (the name, or `meta embed_fingerprint`, differs). `embed --compact` also drops the
cached vectors no base uses any more.

The model fingerprint names the vectors a model gives: its name, the sha256 of its `config.json` and `tokenizer.json`,
the sha256 of its weights (the one HuggingFace wrote beside a download in `.cache\huggingface\download`, else hashed
once and kept per PC in `%USERPROFILE%\.assistant_x\model_fingerprints.json`; nothing is ever written into the model
folder) and `max_seq_length` (a text cut at another length gives another vector). A base remembers it
(`meta embed_fingerprint`); a base package carries it with its vectors.

## One base, one model; int8 on the processor (`models.py`)

A base is embedded by one model forever (`meta embed_model`, the name of the model folder, e.g. `bge-m3`): a library
you build and a library you install and extend mix their vectors, so `assistant-x embed` refuses to add vectors to a
base of another model ("The base was embedded with X, this workspace is set to Y; one base, one model."), and the
search reports it and answers by words. The speed-ups keep the vectors: float16 on a video card, DirectML, and on a
processor bge-m3 in int8 ONNX (`python -m assistant_x.search.onnx_models --int8` writes
`models\onnx\bge-m3\model.int8.onnx` and checks it at once: 200 fragments of the base, or the sample sentences of the
language packs, must keep a mean cosine of 0.99 to the float32 vectors and 0.97 each, or the file is deleted;
`[search] cpu_int8 = true` uses it; off by default since 0.2: its vectors are about 2 % apart from the full model's). `search/models.py` is the one place that loads the models, for `embed` and the
search alike. The estimates of the time (`embed` on the processor, `intake_reindex`) use the speeds measured on this PC
(`speed.json` in `%USERPROFILE%\.assistant_x`: every `embed` of 50 fragments or more, and `--check`). Measured on 2026-10-25 (200 fragments of a
library, 120 Russian and 80 English, Core Ultra 9 275HX): int8 accepted only when the mean cosine to the torch float32
vectors is 0.99 or more and every one 0.97 or more — one scale per tensor gave 0.980 (min 0.972), a scale per channel
0.983 (min 0.970), per channel with the first and the last layer in float32 0.984 (min 0.970): all refused, so the
processor keeps float32 (1.3 fragments/s in ONNX float32, 2.2 in int8).

## Recovering an interrupted build

The index commits the card, pages and search fragments together per document. A pending map update survives an interruption. Rerun the build after the cause has been fixed. Use `assistant-x check --storage` to check page counts and missing full-text rows in current and pending databases. Use `assistant-x check --deep` to compare stored page bodies, hashes and fragment boundaries with source texts as well. Both checks only read. Keep the regular card check. After reviewing the findings, `assistant-x build --repair` reconstructs affected documents in the normal build target (the pending database when present). Recheck and run the usual embedding step. A difference in the previous active database can remain until the pending one is published.

A quote match checks extracted text. `source_check=not_checked` and `structure_check=not_checked` leave the original and table layout unverified. Treat uncertain units, reduced resolution, truncated text and formula warnings as reasons to check the source. Ellipses can conceal a condition or negation.

## Optional OCR review search on a test copy

Point `AX_WORKSPACE` at a test copy of the search database. Build a separate FTS5 index from completed private OCR review folders (see [Intake](INTAKE.md)). Use a fresh output filename.

```console
python -m assistant_x.search.ocr_index --output D:/Checks/review.sqlite D:/Checks/run1
```

The index builder and review inspector share the checkpoint reader in `core.ocr_checkpoints`. Both check the catalog version, file names, page identities and checksums. Existing `ax-ocr-review-1` folders can be read without starting the OCR workers.

The builder compares every previous page body to the current SQLite page and rejects mismatched, duplicate or incomplete readings. Empty readings add nothing. The file is tied to the absolute database path and its update marker. It contains private OCR text. Keep it outside the original library. Rebuild it after a source or database change. No model is required to index completed readings.

Set the process variable `AX_OCR_SEARCH` to the absolute path of that file to include this optional channel. With the variable unset the normal search is unchanged. Up to 12 matching OCR pages join the candidate pool before reranking. Source restrictions apply to these pages. A missing, invalid or outdated file leaves normal search available.

The bounded context may include `ocr_review` with a GPU excerpt, up to two crop readings, pixel boxes and a PDF hash. Each alternative is marked unverified. The page body, printed page and quote checks remain tied to the primary text. These excerpts help locate evidence. Inspect the source image before relying on numbers, units, formulas or table structure. Only the original page can establish a conflict.

When the optional index returns candidates and a question names a numbered reference, a page, a quoted multiword title or a structured drawing identifier, up to two distinct ranked source pages precede the generic topic norms. Normal jurisdiction and scope restrictions still apply. This ordering does not verify that the page contains the requested reference.

### Finding a named source

The evidence guide asks clients to preserve the wording of a short document question on the first local search. Keep the source name, identifiers and units. Remove secrets and unrelated details. Verify the named document and its identity before expanding the search to fill a gap, resolve a conflict or compare sources. This advice does not force the client to copy the query or restrict which references it can check.

### Checking a paired search experiment

Run `python tests/golden/paired_search.py DIRECTORY` offline on a private trial directory. It checks the questions and slots in `plan.json`, final fingerprints in `after.json`, ephemeral client records in `runs/*.json` and server operations in `calls.jsonl`. Only the calibration slots `testA` and `testB` are excluded from the server log. Keep the directory outside the repository.

Each question needs one ordinary session (A) and one session with the OCR index enabled (B), using the same snapshot, model, reasoning effort and search settings. Each session must have one recorded answer context. Zero OCR matches in B is valid. The check compares recorded fingerprints and operations. Review the answers and original pages separately to assess correctness.

For a guide experiment, set `comparison` to `guide`. Both arms use the OCR index and selective reranking. Keep the client, tool descriptions and questions identical. Record exactly one initial `library_guide` operation with `detail="evidence"`. Set `covered=true` only after locating the control text in the original guide. Check the actual returned text and record `guided=false` for the control (A) or `guided=true` for the replacement (B). These flags establish delivery only. Compare the first query fingerprint with the question fingerprint to check whether the client used the original wording.

### Conflicting publication years

For books, textbooks and handbooks, a candidate imprint year on PDF 1 needs a matching title and a repeated year and imprint word near the start of PDF 2. A disagreement with the catalog adds a `publication` warning to search results and answer pages. Read both images and report the discrepancy. The check cannot establish a revision or an effective date. Missing warnings do not confirm the year. The catalog, year filters, edition and original text remain unchanged.

### Ranking pages with explicit references

With the optional review index, an extra bounded lookup can recover a quoted title or a printed page number. Within the allowed, checksum-matched pages, a matching caption, equation label, catalog size and pressure, or a dimension in the specified document can add weight before reranking. Adjacent pages must supply complementary terms. The catalog year can help locate a book but does not establish its publication date. Inspect `search.source_anchors` in the diagnostic context for the contributing cues. The pool still contributes at most 12 pages. A ranking cue never verifies a citation or table cell.

### Separating client skill access from library access

A successful library handshake and a search do not show whether the client read an engineering skill. In an isolated session, try a harmless output command and a read of the skill file independently. If both fail with `app runtime provisioning service is unavailable`, record a command startup failure. Check the skill file from the parent session before changing any configuration.

In the tested Codex CLI build, `codex features list` showed the experimental `host_skills_read` option. A one-session test using `codex exec --ephemeral -s read-only --enable host_skills_read` allowed the client to read a skill through `skills.read` while shell commands were unavailable. Check a short, previously undisclosed passage against the local file. Keep this prompted diagnostic separate from unprompted questions. A generic `exec` event, a visible skill name or a model's own assertion is insufficient evidence of an automatic read.

For an ephemeral Codex trial, calibrate the observer with a separate prompted read of the skill and a referenced file. When supported, enable the experimental API and raw events in that test session only. Observe only `custom_tool_call` for `exec` and its `custom_tool_call_output` under `rawResponseItem/completed`. Match a requested path and distinctive local content markers in memory. Keep `method`, `kind`, `name`, a hashed call `id`, request flags `skillPath` and `referencePath`, and output flags `skillContent` and `referenceContent` in `observed`. Discard raw payloads. Use `tests.golden.skill_reads.classify(control, run)` on separate sessions with matching `build`, `model` and `effort`. An incomplete trace is `unmeasured`. A valid trace without a matching skill read is `unobserved`. A confirmed read does not establish correct application of the method.

A long search can also produce a `function_call` named `wait` and a matching `function_call_output`. Track the pair by its own unique ID. It contributes no evidence of a read. Incomplete or unmatched pairs and traces containing only waits are unmeasurable.

### Folios, notes and continued tables

The optional OCR search can match a printed number at the end of a paragraph in a book when the second reading shows two consecutive folios on separate lines. Title words help break a tie. An explicit request for a double footnote needs a line starting with two asterisks and matching terms. An adjacent table page must belong to the same document, share header terms, supply different requested values and have no conflicting table caption. These cues guide retrieval only. Check the actual note, header, units and row on the original sheets.

### Keeping source pages through reranking

With the review index enabled, at most two distinct text pages can keep their place ahead of the model ranking. Each needs a structural cue and a place among the first two text pages in the fused results after quality adjustments. Check `search.retained_sources` when reranking runs. Named document cards, visibility filters, per-document limits and original model scores still apply. The answer budget does not grow.

Other cues include both endpoints of an ordered DN list, a pair of equation labels in parentheses on consecutive pages with shared terms, and an adjacent description that names the same figure and adds terms from the question. Confirm the reading visually before using it as evidence.

### Missing original

If the library cannot locate a document's PDF, neither page images nor layout inspection can verify any of its pages. For that document code, switch to `read_pages` and disclose the missing visual check. Keep checking available originals for other codes. A bad page number or crop is a separate, page-specific problem. A restored PDF is accessible on the next request.

When indexed text is available, `read_pages` places a short notice beside the citations if the PDF cannot be located. Read it before requesting a batch of images. The notice omits file paths and does not change the page body. A filesystem error during this preliminary check must not block the text.

### Comparing answers with reranking on and off

For a paired trial that varies only reranking, set `"comparison": "rerank"` in the private `plan.json`. Both arms must use dense search and the same OCR review index. Arm A skips reranking. Arm B uses it for every recorded search, including follow-up searches. The default comparison remains `ocr`. The verifier rejects logged web searches and reads of other chats. Report reformulations of the user question separately from the initial page coverage. A delivered image does not establish that the answer interpreted it correctly.

Within an explicitly quoted multiword title, two matching terms are still required for a title-only cue. An alphabetic stem of five or more letters may gain support from one extra trailing letter in the primary reading. For equal coverage, prefer more distinct terms repeated in the primary text. Repeated OCR alternatives cannot increase this tie-break score. A matched DN size list or DN and PN table can keep ranked source pages ahead of generic topic norms. A bare DN mention does not qualify.

### Dates of individual volumes

When the catalog title and a separate title-page line identify the same numbered volume, a year warning includes its `volume`. A volume may have an older copyright and a later one for revisions. With two dates, the warning requires the volume's year in parentheses in the catalog title, the same single title-page year, separate copyright notices in chronological order, and a matching imprint term in the later notice. Check the actual volume and both images. The set's catalog year stays unchanged.

### Time spent looking for a PDF

When reading indexed text, the server waits up to 50 ms for the preliminary PDF lookup after starting the worker. Scheduling and reading the text can take additional time. A slow lookup continues in the background. Other text readers skip the hint while the library is busy. An unknown result never produces a missing-PDF notice.

An explicit image request still verifies the actual file and its location inside the library. It can wait for the same directory scan. The name cache holds PDF paths only, is specific to the library root and index version, and rechecks a candidate before use. A missed name can trigger a new scan after 60 seconds.

### Optional selective reranking

For a controlled comparison on a test copy with `AX_OCR_SEARCH`, set `AX_OCR_RERANK=selective` in the server process. Only the primary balanced context (four hits, two pages) can skip a rerank. The default is unchanged. Direct search, supplementary searches, fast and deep contexts keep their existing behavior. The option neither enables a disabled model nor overrides explicit search arguments.

For a short English source named in a question in another language, selective search checks the title against eligible lexical hits. The oil and gas profile can match Russian concepts in a short English passage. A numbered sheet must show the requested number on its first page. Ambiguous titles or tied pages receive no promotion. For a numbered table row split across pages, verify the same column and read any formulas on the images. These checks do not change source text or rebuild the index.

For a single model, a question that specifies a type description or a passport narrows detail matching to titles of that kind. The model still has to match. The search can consider linked parts of one source and checks for competing evidence before selecting a page. A request for both kinds cannot use this shortcut.

The agent context retains only the trailing section headings visible as complete lines in the returned text. Index headings can carry over from earlier pages. Check the caption and row on the cited PDF page and omit unsupported section or table numbers. Preserve inequalities when repeating or converting units.

`verify_quote` keeps the pressure prefix case-sensitive even in column headers without numbers. A missing or conflicting prefix cannot count as a near match. If a neighboring page contains the requested unit, check its page number and column before citing it.

The fixed instruction in each answer context is limited to 350 characters. The fixture comparison checks the entire response across all three modes, including page text, citation details and search notes.

In selective mode, a uniquely matched product row, a comparison of multiple model identifiers or a slide matched to its presentation can keep a detail page ahead of general topic references. A possible OCR substitution in model suffixes requires image verification. When a short data sheet and its catalog agree on a year different from the question, check the cover before attributing any figures. The date may mark approval rather than publication.

When the context has filled its hit budget, it skips the extra search for foreign standards that would only be appended outside that budget. Explicit country requests still affect ranking. A short result can still receive supplements, and full library search keeps its usual supplements. Context warnings about missing terms use the visible hits.

The secondary server also checks primary page cues in this mode, even while its CPU model is warming up. It does not run the reranker. For a quoted title, a question about the year it came out and a single figure or table can retain the caption and title page together. Verify the year against that edition.

With both word and vector hits, skip when the first two text pages already carry linked source cues on consecutive pages of one document, or when both methods and the fused ranking lead with the same text page and its primary reading shares at least three substantial query terms. Conflicting named documents, flagged leading pages and an unavailable review index keep the normal path. Check `search.rerank_skipped` in the CLI output for `linked_pages` or `page_agreement`. A skip has no model confidence. Verify references, original images and multi-page coverage independently before drawing conclusions from timings.

### Measuring selective reranking and cache use

Use `comparison: "selective"` in a private paired plan for a fixed OCR index and dense search. A disables reranking. B reranks except for a documented skip on a balanced answer context. Record `skip` and any `err` for every search. The offline verifier rejects unexpected skips, failed reranks and differences in the reported client build, tool schema fingerprint or host skill setting.

For each turn retain the first input count, cached input count and subsequent per-request counters. `later_uncached_growth` measures uncached input beyond the preceding request's input length. `later_cache_gap` measures the remaining uncached input up to the shorter of the two lengths. The sum is exactly the later uncached input, including after a context shrinks. Lengths alone do not identify repeated content, the cause of a cache miss or a monetary charge.

In this experimental mode a source with no matching OCR cue can still provide primary evidence. For a quoted title and an explicit publication-year request, a matching caption in the book map and a title page with a single year can fill the two places together. For two parenthesized equation numbers, prefer a primary page containing both in the quoted book. For a named lecture, program, manual, protocol or handbook, require the genre and at least four title terms.

For the latter two cases, compare at most 200 word hits within at most four eligible documents. Require at least three terms beyond the matching title in the body. Break ties by repeated terms and decline unresolved ties. The CLI reports `primary_cue` when pages are promoted before topic norms. Page selection never certifies an edition, OCR reading or formula.

In selective mode a request for the location of a detail can use an unquoted source number, model or acronym with supporting title words. The source must occur among the first 200 filtered word hits. Check numeric tokens and any explicit document number against the title. Allow up to four matching records only when the catalog links them to the same eligible parent. Compare short sources of up to 12 pages directly. For longer sources use pages from word hits, with up to 48 additional word hits for a single explicitly numbered source. A title without an identifier requires all its significant words, at least five, with no digits in the title or query. The additional search uses the requested detail without the source name.

The leading page must match at least three terms outside the title for `source_detail` priority. Ordered three-word matches can resolve a tie. For ranking only, rejoin words split repeatedly by the same single struck-out letter. Preserve source text and verify the original. If exactly two pages of one source tie with the same two consecutive table rows, including signs and values, and match at least six requested terms in those rows, show both as `repeated_rows`. Other unresolved ties retain the prior ranking. Verify the original and its revision before using the value.

A compact alphanumeric model can identify a detail page even without the word “page”. Require at least four matching detail terms. For a passage that continues across a sheet boundary, the second page must add at least two requested terms near its start. In a numbered document an acronym absent from the title must occur as a whole token on the selected page. These are search cues only.

For a page request in a multipart document, the attachment title must match the requested variant numbers. Numbers shared by the family title are insufficient. Only explicitly linked attachments in the filtered word results qualify. For minimum or maximum data the search can try 48 additional hits within up to 12 eligible attachments, looking for at least two matching parameter labels. Check the original model and units for `part_detail`. With `part_choices`, two attachments have equally strong matches. Compare them separately and clarify the variant when necessary.

When a shorter title matches the genre and three terms, a site or equipment tag such as ZR-28 can identify a table missed by word search. This fallback requires all such tags in the title and a unique table page matching at least four additional terms in the primary text. It checks at most 12 pages with a second OCR reading in up to four documents already in the candidate pool. The `tagged_table` cue locates a page only. Check row labels, decimal points and units on the original image.

Two additional cues can protect project evidence in the selective context. A serial number must agree with the equipment title and an identification page in one eligible document. The reader gets the best matching table and the identification page (`serial_table`). For a compound drawing tag and two or more sizes, keep up to two matching schedule pages, including a repeated size (`schedule_sizes`). Verify every section before summing quantities. The cues inspect at most 12 reviewed candidate pages and decline ambiguous documents. For a named textbook, check parenthesized equation numbers against the primary page.

For a short equipment datasheet, `datasheet_table` keeps a table and its identification sheet together. It requires either a complete equipment tag and a capitalized site name or a matching product name and year on both the record and the opening page. Only a unique eligible source of up to 12 pages is checked, using up to 12,000 characters per page. A single table must repeat the marker and add at least three requested terms. This can override a pair of pages linked by a coincident year in a different book. An explicit page, caption or request for adjacent pages prevents this override. Check the tag, revision, headings and units against the PDF before using a number.

When the question specifies a serial number without an equipment tag, the title may contain that number alone. Require at least five digits including leading zeros, a matching site name, four matching title terms, the labeled serial on the first reviewed page and one leading table. A conflicting serial on a reviewed page blocks promotion. Check the passport number separately. A power such as 10³ may appear as 103 in the searchable text.

In selective balanced search, an equipment manual may use a family prefix in two headers and the numeric suffix in each model row. A single quoted name, the family and the title terms must identify one cover among filtered lexical matches. Both tables must list the same unique keys in order. A requested row in the continuation can then bring the header page and the next sheet together within the usual two-page limit. Additional numbers, a changed column count or an ambiguous source block this preference. Verify both images before using the measurements.

For short projects (up to 12 pages), selective search can match a drawing by its cover heading, a distinct sheet heading and an acronym on that sheet. For schedules, require a quoted project name with multiple identifiers on both the title and opening page, plus the requested dimensions in actual table rows. Only filtered text matches qualify. Missing or ambiguous evidence leaves the usual ranking intact. Read the original before counting repeated positions or assigning a dimension to an object.

A matching DN and PN in a catalog can be incidental. For a single specified revision and multiple size and pressure pairs, a uniquely identified short schedule can take priority. Its named section must run to the sheet boundary, with consecutive item positions continuing from the start of the next sheet. Match the item names as well as the sizes. A new section, inconsistent position numbers or ambiguous title prevents this preference. Check both original sheets before counting.

For short sources in selective search, a quoted full title repeated on the opening sheet can identify the page that addresses the remaining question terms. A dated proposal must match its full identifier and date. When a project and an equipment family are specified, check the labeled model against the title before selecting the conditions page. A conflicting revision or model gives a warning and puts the cover first. Use that evidence to explain a discrepancy. Never apply limits to another model or revision.

When the question gives a complete title in quotes and a passage, selective search can prefer a page with five consecutive matching tokens outside the quoted title. If the same sequence occurs on two pages, show both. Distinct matches on separate pages or matches on three or more pages keep the usual ranking. A designation still keeps its card first. A passage from a different document cannot override it. This is a location hint, including for OCR text. Verify spelling and values against the original before quoting.

The primary word index and optional OCR index can search for both `mg/dm3` and `mg/dm³`, including ratios with a squared or cubed numerator. Up to eight exact phrases cover supported unit variants within the existing OCR term budget. No index rebuild is required. Use the page spelling to verify a quote. A search hit cannot settle the dimension or exponent.

For manuals and data sheets the catalog year may come from a standard reference. On PDF 1, a different standalone year after a matching title can raise `year_conflict`. At least four title terms and 60% of the significant title words must appear before it. Ignore ISO reference dates when counting candidate years. `standard_year_match` indicates whether one matches the catalog. Report both years and check the cover image before citing a revision. No catalog entry changes.

### Trial rebuild with sheet evidence

Use an isolated workspace. Run `assistant-x build --plan` there first. Prepare a local JSON manifest with the reviewed plan ID and original PDF digests. Keep it outside version control.

```json
{"plan_id":"<ID>","engine":"cpu","sheets":[
  {"code":"N-00001","page":1,"sha256":"<64 lowercase hex digits>"},
  {"code":"E-00001-02","page":2,"sha256":"<64 lowercase hex digits>","region":[0.1,0.15,0.9,0.8],"turn":0}
]}
```

Run `assistant-x build --full --expect-plan ID --review-sheets selections.json`. The opt-in step reads 1–64 distinct indexed PDF pages of up to 64 MiB per file. Page numbers start at one. Omit the region for automatic title frame selection. See [sheet review](INTAKE.md#drawing-and-table-review) for displayed coordinates and manual rotation. Set the manifest engine to `compare` only with a configured full CUDA comparison. An unavailable requested engine stops the build. A completed but unreadable area remains marked `unread`.

For a test rebuild, add `"inspect":"table"` to a sheet entry. Omitting `region` in this mode inspects the full displayed page.
The program finds ruled cells without a list of positions. Read `spans` for their bounds and `links` for same-scale
word references, including row keys, enclosing column levels, conditions and unit evidence. The auxiliary
`inspection.checks` list rereads up to four compact fields per page. A conflict or missing reading requires review.
In comparison mode both engines must inspect identical grids and crop hashes.
When a grid is missing, the program tries small tilts up to about three degrees. For tilted cells, `slope` records
the correction, `region` is a crop inside the original borders and `word_region` bounds the word cores.
A list with a shared heading needs one aligned item per reading to carry its continuation. Check `conditions`
and `condition_units` separately from `units`. A frequency range can qualify a power reading, for example.
The program checks numeric subheadings against their siblings and matches stacked setpoints by order and spacing.
A distant caption, a possible class letter or an unconfirmed power can leave an entry in `unscoped_units`.
Keep these candidates out of the measured value. These links are candidates for review only. Check incomplete labels, units and symbols against the page.

Use `"inspect":"formula"` with an explicit `region` for one printed expression. Its marks are stored in
`inspection.formula`. Both inspections require zero manual rotation. Omit `inspect` for the standard sheet workflow.
The cell positions below refer to separate grids. Use the checked record for span and formula evidence.

`build --plan` describes the base rebuild only. The extra step depends on the supplied manifest. Local observations go to the candidate's separate `sheet_evidence` table. Neither page text, quotations nor searchable chunks receive these readings. A vector rebuild waits for `assistant-x embed` as before. Before switching, the verifier checks the bound PDFs, page and card hashes, row count and payload digests. In a local diagnostic job use `rebuild_sheets.lookup(cfg, code, page)` for a checked record. Treat all readings as review material. Another full rebuild without a manifest does not carry them forward.

Inspect one position with `python -m assistant_x.search.sheet_context --config COPY/assistant_x.toml --code N-00001 --page 1 --row 3 --column 4`. The default grid uses the expanded region. Supply `--grid detail` for the original detail grid. Each grid has its own one-based numbering. A missing cell returns `unmapped`. Each engine lists the target and available neighbors to the left and above, up to the first three and the nearest on each axis. The neighbors are geometric clues. Verify labels, units and signs on the original sheet.

For a sheet rebuilt with layout links, replace the grid arguments with `--at 0.40 0.25` to inspect a point 40% from the displayed left edge and 25% from the top. Each view shows its source text, related boxes, possible units and sign checks. An overlap returns `ambiguous`. Missing links or a point between words return `unmapped`. The command never chooses the nearest number.

### Recovering a library connection

The stdio bridge reconnects once if the service disappears or a session expires. After a request might have arrived, only a reader action or a tool listing can be replayed on an interrupted connection. A timeout or a partially delivered stream ends the call with an error. Check an uncertain export or library change before starting it again. A direct stdio server has no independent bridge to recover its process.

Selective balanced lookups can rank a short attachment by its title, date, printed tag and requested appendix. The search rechecks the active filters and limits expansion to 36 short documents and 18 candidate pages. A shared drawing number requires distinctive page evidence. A literal long drawing title can come before generic recommendations for a standard mentioned in it. Check both variants against the original before using a quantity.

For a focused short project match the agent receives both selected pages unchanged. Unrelated excerpts may be marked `preview_omitted`. Read that page before citing it. This reduction is disabled for truncated or suspect pages, publication warnings and OCR alternatives.

When a date in the question matches the catalog title but is absent from the returned pages of a particular attachment, `date_check` requests an image check on its first page. A parent or sibling date cannot clear this reminder. Missing text alone does not prove a discrepancy.

For a VAT question, `totals_check` flags paired net and gross labels on the same page. Verify amounts on the image and compare like-for-like totals using only the printed rate. Preserve the printed answer and report differences separately. For exactly one adjacent pair of Russian net and gross rows with explicit matching rates and ruble amounts, the reader checks the extracted arithmetic to the nearest kopeck. A difference is a reason to verify the original, never a replacement for it. Ambiguous rows retain the general reminder.

Language folding reuses the ordered substitution rules for the active profile. Only chapter ranges containing a candidate page need title matching. Both optimizations preserve the scoring formula and require no index rebuild.

Run `python -m pytest -s tests/search/test_service.py::test_concurrent_reader_recovery_under_load` for a recovery drill. Six reader clients use a temporary miniature library and an isolated service. The test terminates only that service three times between bursts, compares the page contents and checks that a replacement client can join the surviving service.

In selective OCR search a short project file leading word search can retain a page when its title is unique among the candidates, a number or acronym supports it, and at least three additional terms identify a single best page. An exact designation with an explicit appendix can also recover a missing sheet. Date, scope, ambiguity and visibility checks still apply.

For selected sheets during a guarded rebuild, CPU review opens no GPU session. Comparison shares one session across the batch and closes it even if a sheet fails validation. The search index still checks each CPU and GPU image hash before accepting the review record.

With `AX_LOG_LEVEL=DEBUG`, bridges serialize writes to their shared trace. If the trace lock stays busy for 200 ms, the bridge skips that entry. Match reconnects to completed calls by process and request ID. Check the returned content separately.

The agent context includes an `identity_check` when a number shared by the question and catalog is missing on the returned sheet, or when a supplier field or article title needs verification. Check the relevant original before attributing a number, company or title. Missing OCR text alone does not establish a conflict.

With two or more equipment tags, a short project sheet matching one tag exactly and another approximately can be a lead if the digits, independent title and page evidence agree. Competing variants, changed digits and suffixes do not qualify. Check both spellings on the original. The lead does not establish that two assets are identical.

For a uniquely identified long document, selective search checks up to 16 distinct pages from filtered word results in one batch. Only a strong match containing a numerical bound triggers a check of up to 32 further candidate pages. It favors stronger topic matches, retaining word order on ties. Equally strong pages with numerical limits may refer to different conditions. Verify each on the original. A transposition in a quoted company name can suggest a manual among several documents only when independent title words distinguish it. Competing editions remain unresolved.

The read-only `one_evidence` mode limits secondary search previews and lists up to 24 catalog entries at a time. Use `list_documents` with the same filters and the suggested `offset` for the next page. Full page reading and the other toolsets retain their original budgets.

### Matching a sheet in selective OCR search

For one filtered volume of 7 to 320 pages, a table number and topic terms, a set of row coordinates or two alarm limits on one row can locate the sheet. A printed page needs a unique footer with consecutive numbering on a neighbor. A drawing needs a matching project and graphic part, the section code and all requested instrument tags on the same sheet. The locator folds visually similar Latin and Cyrillic letters without changing digits. Ties do not promote a sheet. A shortened manufacturer name on a leading catalog hit is only a lead. Verify the company and date on the original. None of these signals validates a value or replaces image review.

In selective OCR search, a damaged caption can still lead to a page when complete row identifiers and topic words agree. A manual needs the matching cover identifier and fractional size. A catalog needs the maker, year, product family, type and dimensions. For a comparison of documentation levels, the detailed clause can appear alongside the introduction. Check Roman column labels, inherited values and ambiguous model characters on the page image.

An undotted cable pair must match separate first cells in the same schedule. Dotted labels remain distinct. A connection search can use two single-digit equipment tags on one sheet with the specified project, part and section. Verify both endpoints and the notes before reporting a connection.

For a single numbered table, balanced selective search checks the whole caption, including decimal suffixes. A matching number in a different designated source or a heading naming another connection type conflicts with the request. Conflicting pages are excluded from the answer context. When the caption cannot be confirmed, inspect the original before citing a row. A continuation, an OCR alternative or a table with a damaged label may still be a useful lead.

A title shared by several parts of a passport needs a unique matching caption. A zero read as a letter in a row identifier is a lead only when a second identifier matches exactly. For cable schedules, check the project section, graphic part or variant and individual row labels together.

The evidence reader uses its own read-only instructions if a follow-up opens a fresh session. It shortens search previews after the third hit. Focused sheet and volume matches keep the selected pages intact and may omit unrelated previews. Named sources, supplements and OCR conflicts retain their previews. Verify publication dates separately from file and catalog metadata.

For one eligible manual in selective search, an explicit list of family and size pairs must agree with the title. A hyphenated variant must occur in full on the page, even when only the family appears in the title. Keep signs and units when matching requested temperatures. A named English section needs both its heading and independent topic matches in the body. Tied pages keep the regular ranking. Check the actual model, revision, exception and operating limits on the original.

A drawing can use compact or hyphenated tags. In a tagged project, keep the project number separate and use topic words to distinguish repeated pairs. For an unnumbered graphic part, a quoted project, section code, specification and matching count of node headings can locate a schedule. Check the node labels on the image even when the OCR drops them. An unmarked page or crop renders directly from the locked PDF snapshot. Highlights use an isolated copy.

### Table continuations and instrument leads

A spaced table label can match its printed number. For an unnumbered request, a continuation needs a matching caption, consecutive row numbers across adjacent pages, the same column count and at least two matching row labels. Check both images for the header, precision and units.

For block schedules, match the block and well count together. A unique wiring register entry tied to a printed drawing ID or an incomplete signal family can locate a possible sheet. These leads require image verification. Never fill in an unread instrument number from neighboring rows.

### Repeating a scan

In a small crop without a detected grid, up to four instrument-like words get a separate single-line reading. Inspect both readings on the image when they differ. A match alone does not verify the tag.

For up to 60 seconds a live MCP session can reuse its last eligible scan after a fresh source and revision check under the usual locks. The source, page, region, header depth, sheet mode and OCR settings must match. Reuse follows the client connection across request proxies. A new connection starts empty. A hit reports `ocr_reused` and zero new OCR time. Review flags and per-grid retry limits remain in force. Missing hashes, sessionless calls and failed engine checks bypass reuse. Changing the contents of a model directory in place requires a fresh session.

### Locating a specific source and sheet

Selective search checks full letter-only model variants against the manual and page. For competing books it can use an institution and publication type. An embedded specification needs its full identifier and repeated sizes in the same block. A table heading takes priority over a passing reference. A possible OCR substitution in an appendix number requires a matching appendix, preceding table and quantitative evidence. Short reports, letters and standards need both leading document evidence and a unique passage.

A cable label keeps its decimal point. Check both endpoints, the project, section and part. A damaged short tag or signal can suggest a sheet but never proves a connection. Compare the drawing and cable journal, report any differences and check specification notes separately.

For up to 60 seconds, one live connection may reuse the last successful whole-sheet word boxes across different `check_sheet` crops. The reader rechecks access, PDF identity, OCR settings and the full raster hash. It reads each changed crop and remaps words onto its new grid. `sheet_check.cached` describes the sheet alone. A disputed cell still needs review.

For isolated instrument or cable marks and aligned single-column crops of up to six rows, `instrument_checks` can include up to four word boxes. `visual_key` folds look-alike letters for comparison only. `retry_text` preserves a differing raw reading, including a gap in place of a dot. Never transfer an alternate to a table cell or infer a cable number from a gap.
