English | [Русский](INTAKE.ru.md)

# The intake of new documents

For standards, record `edition`, `jurisdiction` and optional `applicability_source` in the document metadata. Supply the approval reference, date and clause when known. A country inferred from a title is a search hint. Check the basis for applying that edition to the particular project. Omit the source when it is unknown.

Documents from `inbox` become originals in `library` (under codes), JSON cards and texts in `index`.
The intake runs on this PC with the pipeline `assistant_x.intake.pipeline` (`assistant-x intake …`).
How Claude works with it is in the skill (`assistant-x skill`), the section "How to sort new documents".

## Installation

`assistant-x setup-intake [--dry-run] [--no-install]` (or [`scripts\install_intake.bat`](../scripts/install_intake.bat)). On Linux and macOS it installs
nothing: it finds LibreOffice, Tesseract, 7-Zip and DjVuLibre on PATH and prints the command of the package manager
for what is missing (`sudo apt-get install …`, `sudo dnf install …`, `brew install …`, the Tesseract languages of the
packs included). On Windows:

- the Python packages of the extra `intake` of [`pyproject.toml`](../pyproject.toml) (pymupdf4llm, pymupdf_layout, psutil) into the
  environment `.venv`;
- LibreOffice (DOC/DOCX/PPTX → PDF): winget in user mode, otherwise the winget installer is unpacked with
  `msiexec /a` into `%LOCALAPPDATA%\Programs\LibreOffice` — no administrator rights needed;
- Tesseract (UB-Mannheim) with the languages of the language packs in use (`tesseract` of the packs: rus and eng by
  default): winget in user mode, otherwise the installer is unpacked with 7-Zip into
  `%LOCALAPPDATA%\Programs\Tesseract-OCR`; missing `<language>.traineddata` are downloaded from github.com/tesseract-ocr;
- 7-Zip (for .7z and .rar; zip and tar are unpacked without it);
- DjVuLibre (`ddjvu`, DjVu → PDF): winget in user mode, otherwise its installer (`DjVuLibre.DjView`, the hash checked
  by winget) is unpacked with 7-Zip into `%LOCALAPPDATA%\Programs\DjVuLibre`;
- the paths found are written to `assistant_x.local.toml` (the settings of this PC, not in Git; `assistant_x.toml` `[intake]` is the same on
  every PC).

For an offline media: `python -m assistant_x.setup.collect_programs` copies the Tesseract installed here (rus, eng, osd;
193 MB), LibreOffice (without help, dictionaries ru and en, the Visual C++ runtime beside soffice; ≈1.1 GB), 7-Zip and
DjVuLibre (the command-line tools without the viewer; the official installer with a pinned SHA-256 when it is not
installed here)
into `%USERPROFILE%\.assistant_x\programs` (`AX_PROGRAMS` names another folder; `VERSIONS.txt` says what is inside).
From there the programs run without installation and are found first. Without that folder the installed programs are
used.

Without LibreOffice the pipeline works: DOC/DOCX/PPTX and spreadsheets get the status "skipped" with the reason;
without DjVuLibre (`ddjvu`, found like the other programs: `[intake] ddjvu`, `AX_DDJVU`, the bundled programs folder
`DjVuLibre`, `Program Files\DjVuLibre`, PATH) a DjVu file is skipped with a note that names the program. Without Tesseract scans
are converted without OCR, such pages are counted in `no_ocr_pages`, and the quality report gives the document the
priority "high".

## Settings: `assistant_x.toml` `[intake]`

| Key | What | Default |
|------|-----|--------------|
| `[paths]` `inbox`, `library`, `index` | the folders, relative to the workspace | `inbox`, `library`, `index` |
| `[paths]` `work` | the work folders of batches `work\<DATE>` | `.assistant_x\work` |
| `[paths]` `reports` | the reports of the hidden text check | `reports` |
| `soffice`, `tesseract`, `tessdata`, `sevenzip` | programs; empty — look for them: the bundled programs folder `%USERPROFILE%\.assistant_x\programs` (portable copies of an offline media: `Tesseract-OCR`, `LibreOffice\program`, `7-Zip`; the folder — `AX_PROGRAMS`), the path of the settings, `%LOCALAPPDATA%\Programs`, `Program Files`, PATH; `-` — do not use. A path in the settings that is not there (another PC) does not stop the search. The paths of this PC are written to `assistant_x.local.toml` beside it (not in Git) and are read only from there: a program path in the shared `assistant_x.toml` is ignored, so a copied or received settings file never chooses which program runs | |
| `stage_mode` | `inproc` — long-lived worker processes (`pool.py`), `subprocess` — the former mode: a python process per tool | `inproc` |
| `workers` | at most this many worker processes (0 — everything in the main process, for debugging); how many really — `balance.py` decides by the PC | 16 |
| `profile` | `auto` — by the measurements; `day` — always "at the computer"; `weak` — a weak PC (1–2 workers, 1 thread, always "at the computer"); `night` — always "free" | `auto` |
| `priority` | `below_normal` — below the user's programs (always, in both states), `idle`, `normal` | `below_normal` |
| `affinity` | `auto` — all CPUs while the PC is free, E-cores (when there are enough of them) while someone works at it; `all`, `ecores`, a list `[2, 3]` — by hand | `auto` |
| `idle_minutes`, `cpu_share_idle`, `cpu_share_active` | the PC is "free" after this many minutes without input; the CPU share in the states "free" and "at the computer" | 7, 0.8, 0.5 |
| `temp_max_c`, `temp_cool_c` | above — remove workers one by one; add them again only below the second threshold | 85, 75 |
| `heavy_mb` | before their preparation (the pages are not known yet) bigger files go after the small ones and take a heavy slot | 40 |
| `ocr_shards` | `auto` — the OCR of a long scan (60 scanned pages and more) is cut into page ranges that every worker reads, the text is assembled when all are back; `off` — a document in one task, as in 0.1 | `auto` |
| `ocr_threads` | `subprocess` — processes of `convert_md.py` / `reocr_empty.py` per document | 2 |
| `worker_memory_mb` | the memory cap of a worker process and of every program it starts (with all its children); `workers` × the cap no more than the RAM | 3072 |
| `spreadsheets` | `reject` — spreadsheets (xls xlsx xlsm xlsb ods, loose or out of an archive or a letter) are set aside: not read, moved to `inbox\_rejected\spreadsheets` when the batch is applied, "set aside" in `ledger.csv`, listed in `summary.md` and in `intake_status` as taken on request; `skip` — they stay in inbox untouched ("held"); `include` — they are read (below). One batch: `intake run --spreadsheets include` | `reject` |
| `pictures` | `reject` — loose pictures and photos (jpg jpeg png tif tiff bmp gif) are set aside to `inbox\_rejected\pictures` like the spreadsheets; a folder of page scans is joined into one PDF before (prepare) and read; `include` — every picture is read (OCR). One batch: `intake run --pictures include` | `reject` |
| `web_pages` | `reject` — web pages (htm html xhtml, a saved site too) are set aside to `inbox\_rejected\web pages`; `include` — they are read. One batch: `intake run --web-pages include` | `reject` |
| `order` | `cost` — the batches of a big inbox by what its files cost: a run takes the fast files (a PDF with a text layer, office files, text), the next one the medium ones (a scan of up to 100 pages, a help file .chm, pictures read on request), then the slow ones (DjVu, a longer scan) `slow_batch` at a time, the smallest first; the other files stay in inbox untouched and `summary.md` counts them; a folder of page scans is joined into one PDF before, so it is never split. `all` — everything at once. One batch: `intake run --order all` | `cost` |
| `admin_filter` | `true` — a file of administrative pages only (a title page, an approval or familiarization sheet, an implementation plan, an order putting a document into force, a cover letter, a service memo, the explanatory note to a draft norm, a transfer act, in any combination) is set aside to `inbox\_rejected\admin` after its text is read, a document of its own or a part of a set alike (below); `false` — off | `true` |
| `admin_accept` | names or folders of such files taken in anyway: `["Plan 2024.docx", "Kits/"]` | `[]` |
| `slow_batch` | the slow files a run takes at most with `order = "cost"` | `12` |
| `timeouts` | seconds: `soffice`, `hidden`, `convert` (the whole document), `unpack` | 900, 1800, 14400, 1800 |
| `unpack` | `max_total_gb` (the total unpacked), `max_depth` (nested archives), `max_files` (the files of an archive with its nested ones) | 5, 3, 20000 |
| `auto_apply` | `true` — `intake_apply()` applies a batch whose `check-meta` finds no error at once, without the plan and its token, unless the plan needs the user (below); read **only** from `assistant_x.local.toml` | `false` |
| `disk` | free space before a run: `factor` × the input files and at least `min_free_gb` | 3, 10 |
| `to_delete_ext` | the files the intake cannot read and that are no documents: preparing moves them (never deletes) to `inbox\_to_delete\<folder>\` with their folders, loose or out of an archive, each with its SHA-256 in the journal; a table `[intake.to_delete_ext]` of extension = folder extends the default, `""` keeps an extension, a list replaces the whole table | `programs`: exe dll msi lnk; `cad`: dwg dwt dwl bak cdw spw; `gsfx`; `logs`: log; `video`: mp4 mov avi mkv wmv mpg flv; `site`: js css gif ico (a gif or an ico only when smaller than a page scan, a bak or a dwl only beside a drawing of the same name) |

A damaged file (a cut PDF or Office file, an archive that cannot be read, an office file LibreOffice can only read as raw bytes: its error ends with "(get it again)") is moved after the batch to `inbox\_to_delete\damaged\`, keeping its folders, with its SHA-256 in the journal; the ledger says `damaged`, `summary.md` lists them.

A file of administrative pages only stays out of the library (intake/admin_filter.py, the author 2026-11-03): the page kinds come from the language packs (`admin_pages` of `lang/<code>/intake.json`), a page whose head names one starts an administrative section, and the next pages of a plan, a letter or the minutes stay in it until real content starts. Only a file whose every page is administrative is set aside, to `inbox\_rejected\admin\` with a row of `manifest.tsv` there (file, page kinds, reason, rule) and a line of `summary.md`; the same pages bound with a real document in one file go in with it. A set keeps its substantive parts and loses only its administrative ones; a set of administrative parts only goes aside whole. A power of attorney, a business trip paper (an order, a certificate, a task, an expense report) and a contract without a scope of work, technical requirements, a specification or prices are administrative too. Never set aside: commercial proposals and the prices of materials, equipment and works (`admin_costs`: a price next to an amount, an invoice, an estimate, a price list; the author 2026-11-04: technical data), catalogs, reviews, the results, acts and conclusions of pilot tests, methods, commercial proposals, notices of change and amendments, an order that approves rules, the explanatory note of a design, a file with much engineering content, and a text too short to judge (a scan without its text). A plan-schedule of revision, inspection, repair or maintenance with no results is administrative too (the author, 2026-11-03: it holds no results of a repair), however many pressures and temperatures its table carries; an act, a record, a report or a defect list of a revision with its results is kept. The minutes of a meeting or a work schedule alone and other doubts are taken in with a warning. `assistant-x check` warns of the documents and parts of the library an older intake let in.

Environment variables override the file:
`AX_CONFIG` (another settings file), `AX_INBOX`,
`AX_LIBRARY`, `AX_INDEX`, `AX_WORK`, `AX_REPORTS`, `AX_SOFFICE`, `AX_TESSERACT`, `AX_TESSDATA`, `AX_SEVENZIP`,
`AX_WORKERS`, `AX_OCR_THREADS`, `AX_WORKER_MEMORY_MB`, `AX_STAGE_MODE`; `AX_ONNX_THREADS` — ONNX threads by hand (0 — as
onnxruntime intends, only for measurements). All the scripts take their paths only from here (`intake/config.py`).
The defaults of the table are in one place, `core/config.INTAKE` (`intake/config.py`, `balance.py`, `tools/unpack.py`
and `core/common.DISK` read them); no module reads the workspace when it is imported: its paths are resolved when
they are used (`dupcheck.texts_dir()`, `ocr_score.vocab_file()`, `manifest.main(--root)`, `debuglog.log_dir()`,
`onnx_models.onnx_dir()`, `intake_tools.P`, `install.P`; a test checks it).

## The pipeline

```
intake.bat  =  assistant-x intake run [--dry-run] [--workers N] [--resume]
   (no pause with AX_NOPAUSE, the exit code is that of the intake)
   preparing inbox (prepare.py): personal papers by the name of a file or folder (land register extracts,
                           insurance numbers, tax statements, mortgages, passports…: personal_papers of the
                           language packs, [intake] personal_words) → _to_delete without opening them, archives too;
                           archives → unpacked beside them (tools\unpack.py), the archive → _to_delete; with a
                           password → _to_delete ("an archive with a password", not an error of the batch);
                           letters (.eml .msg .oft) → their attachments into a folder of the letter's name
                           beside it (tools\letters.py; a forwarded letter is taken apart in turn), the letter →
                           _to_delete; macOS service files (__MACOSX\…, ._*) → _to_delete; what each extension is:
                           the one table core/formats.EXTENSIONS ("Formats" below)
   SHA-256: a duplicate by manifest.tsv, intake_events.tsv, the files of the batch (the journal hashes are read once)
   process pool (process.py → pool.py → work.py; only the main process writes the state):
     prep     → PDF (LibreOffice, images), hidden text (tools\hidden.py), a fingerprint of the text layer,
                the scanned pages, a broken font encoding (below)
     duplicates by content (dupcheck.THRESHOLDS: 8 % partial, 30 % a suspect, 60 % a duplicate at once only
                when it is the same edition, below)
     convert  → Markdown (tools\convert_md.py, reocr_empty.py, assemble_md.py); more than 100 lost symbols (U+FFFD)
                after it → prep again with OCR of the page images (the second guard of a broken encoding)
   quality report (quality_report.py), metadata draft (metadraft.py), summary (review.py)
Claude: meta.jsonl from meta_draft.jsonl (schema: meta_schema.py, assistant-x intake check-meta)
assistant-x intake build      → work\<DATE>\out (build.py; codes in codes.json)
   program files without a meta line (.exe .dll .msi, intake_cfg.PROGRAM_EXT, and those of the programs of the field
   of the profile: program_ext of profiles/<name>/documents.json; assistant_x.toml program_ext replaces the list)
   → _rejected\programs; a new version of a document of the library (versions.py, below):
   "replaces" takes its code, "other_version" keeps both
assistant-x intake apply [--dry-run | --resume]  (apply.py)
   moves into library / _duplicates / _rejected, a PDF beside a DOC, cards and texts into index,
   CATALOG.md and sources_to_update.md made again from all the cards, events, manifest.tsv, journal.md,
   empty folders of inbox; the base is marked behind the library (index_stale in its meta table, or
   index\index_stale.txt without a base): search_library says so first and `assistant-x check` warns, until
   `assistant-x build` reads the new documents (then `assistant-x embed`).
   The pipeline deletes nothing:
   it only moves into _to_delete, _duplicates, _rejected (the user deletes them).
   A transaction: the checks first, then out\apply.journal.json notes every move and step; an interrupted apply
   (the PC switched off) is refused until --resume, which goes on and adds no row twice. Missing folders of index
   are made first
```
Other commands of `assistant-x intake`: `status`, `todo [--by-folder]`, `brief [T0001 …]` (a line per file: pages, OCR score,
section, designation and title from the draft, path — instead of `digest` on big batches), `digest [T0001 …]`,
`groups [--write]`, `pack <folder> [--main T0001] [--write]` (all processed files of a folder are one document: the main
one and its parts), `requeue T0001 …`, `draft`, `quality`, `journal [--check]`; all of them take `--work DIR` (default:
the latest batch, for `run` today's). The parts of the code: `prepare.py` (inbox), `process.py` (the batch and the
pool), `work.py` (the stages of a file; what they pass to each other: `results.py`), `review.py` (what Claude reads),
`build.py`, `apply.py`; `pipeline.py` holds the commands. What the intake shares with the search is in `core`: the
structure of a text (`core/textmap.py`: headings, contents, captions), the journal (`core/journal.py`), the formats.

The work folder of a batch `.assistant_x\work\<DATE>`: `state.sqlite` (the state: tid, path, status, reason, data in JSON;
`state.py`), `src` (hard links to the originals), `pdf`, `txt`, `cache`, `md`, `log`, `fp`, `meta_draft.jsonl`,
`meta.jsonl`, `codes.json`, `quality.json`, `summary.md`, `intake_quality.md`, `out`. The fingerprints of the library
texts for the duplicate check are cached in `.assistant_x\fingerprints` (one cache of the workspace: `<code>.fp`, valid only for the text
whose sha256 it holds).

### What the intake must not lose

- **Duplicates by content and editions** (`process.Batch.dup_verdict`). A file with 60 % and more of its phrases in a
  library text (or in a file of the batch) is a duplicate by itself only when it is the same edition: 90 % of the
  phrases and more (`THRESHOLDS["same"]`), page counts within 10 % of each other (`"pages_apart"`) and no other
  designation of the same document (the designation of the first pages without its year, `versions.key`: GOST R
  51858-2002 there, GOST R 51858-2020 here). Otherwise — and from 30 % — it stays a suspect: the state keeps
  `suspect` and `suspect_why`, `intake brief` shows "like N-00005?", and the draft asks Claude the question "the same
  document or another edition" (`{"dupof": …}`, or keep it: `replaces` / `other_version` for a library document). A
  SHA-256 match is a duplicate always. A DOC/DOCX beside an earlier scan of the same text keeps both (`rival`).
- **Scanned pages** (`work.scanned`). A page goes to OCR when raster images cover 70 % of its area and more (their
  boxes joined, clipped to the page) and its text layer is sparse (fewer than 1 character per cm²; a page of text has 4
  and more): a scan with a stamp, a header or a watermark in its text layer is recognised all the same. A page whose
  images give no boxes, and every page of a PDF made of an office file, is a scan by the former rule (fewer than 80
  characters and a picture). The scanned pages go to convert (`jobs.json` `"ocr_pages"`); `reocr_empty.py` reads by
  OCR the ones the conversion did not. The text layer of such a page stays after its OCR text when OCR did not read
  most of its words (`assemble_md.py`; the page source is `ocr`).
- **Broken font encoding** (`work.broken_encoding`), seen in prep before the conversion on the first 5 text pages (200
  letters at least): 30 % of the letters of no language of the active packs ("Íàñòîÿùèé": a Cyrillic code table read
  as Latin-1), 10 % lost symbols, or 80 % of the words unknown to the library vocabulary (when it has 1000 forms and
  more; it is not built in prep). Such a file is recognised from its page images at once (`imgocr`, the reason in the
  state); more than 100 U+FFFD after the conversion is the second guard.

**The card against the text** (`meta_schema.text_checks`, run by `check-meta` and `build`): a designation must be
on the first 3 pages of the text of its file or in the file name (its digits are enough after OCR), and the title must
share a word with the first pages of a text of 2 pages and more — else an error (a line written for another tid);
a year that does not occur in the text and fewer than half of the keywords of the document languages found in it
are warnings.

**The digest** (`intake digest`, the MCP `intake_card` with tids) shows a text by the genre of its draft (`review.DIGEST`,
one table of the parts and their sizes): a standard its title page and scope, an article or a thesis its title page
and abstract, a journal issue, proceedings or a book its title page and contents, a datasheet or a manual its
characteristics; any other the start of its text. The headings of the parts are words of the language packs
(`digest_heads`).

meta.jsonl: a line per file — a document `{tid, sec, doc_type, en, au, …the doc fields of the card…}`, a part
`{tid, part, what}`, an attachment `{tid, attach, what}` (a workbook of the appendices or a calculation of a document
of the batch: the file goes beside the document as `<code>_attachment-N_<what>`, is neither read nor searched, and the
card names it in `file.attachments`; remove, base export and install and `assistant-x check` take it with the
document), a duplicate `{tid, dupof, why}`, rejected `{tid, drop}` (`meta_schema.py`). A document line is
checked as its card will be (`core/card.validate`: the schema, the card languages, the shelves, the limits). Whether a
document is in force is the user's matter: a card has no validity status.
A document in another language than English may get its card in its own language first (`"en_later": true`:
no `en`, no English texts; the file name is the title transliterated and the card carries an issue to find it for
its English part later); an English document never does: it gets its bilingual card at once.

## Formats

What the intake does with a file is the kind of its extension (`core/formats.EXTENSIONS`). A file that is no PDF gets
a PDF of its own (`work\<DATE>\pdf\<tid>.pdf`), which goes beside the original into the library (`file.pdf_copy` of
the card): the pages of a citation are the pages of that PDF, so they stay the same.

| Kind | Extensions | How |
|------|------------|-----|
| pdf | pdf | as it is; scanned pages by OCR |
| office | doc docx docm rtf odt ppt pptx pps ppsx odp | LibreOffice → PDF |
| spreadsheet | xls xlsx xlsm xlsb ods | set aside by default (`spreadsheets = "reject"`); with `include`: LibreOffice → PDF for the pages; every sheet a Markdown table `## Sheet: <name>` at the end of the page that shows its first cells (`tools\sheets.py`; XLS, XLSB, ODS made XLSX by LibreOffice first; 2000 rows and 60 columns of a sheet at most, a note says so) |
| ebook | epub fb2 mobi xps oxps | PyMuPDF lays it out on A4 pages, its table of contents kept as bookmarks (MOBI as far as PyMuPDF opens it) |
| text | txt md markdown html htm xhtml | PyMuPDF lays it out on A4 pages; a TXT or Markdown file is read as UTF-8, else in the legacy code page of a language pack that gives the most stop words (`encodings` of the packs: cp1251, koi8-r, cp866, cp1252); Markdown is laid out as it is written |
| djvu | djvu djv | DjVuLibre (`ddjvu -format=pdf`) → PDF of page images, then OCR; skipped without it |
| image | jpg jpeg png tif tiff bmp | PyMuPDF → PDF, then OCR |
| archive | zip 7z rar tar tgz tar.gz tar.bz2 tar.xz gz | unpacked beside it, the archive to `_to_delete` |
| letter | eml msg oft | the attachments taken out beside it (`.eml` by the standard library, `.msg`/`.oft` from the Outlook compound file; an embedded item that is no file is named in the event), the letter to `_to_delete` |

Any other extension is "skipped: decide by hand". The kind of a card (`file.format.kind`) is `ebook`, `text` or
`spreadsheet` for those kinds; a DjVu file is a scan (`pdf_scan`).

**The outline of a file** (`tools\outline.py`): the bookmarks of the PDF (with their pages) or, for a DOCX without
them, its heading styles (Heading 1…9 or an outline level; the page of each is found by its text) are the first source
of the outline: they go into `<code>.pages.json` (`"outline"`), the draft takes the contents of the card from them,
and the base keeps them (`given_outline`) for the book map. The headings guessed from the text are the fallback
(`core/textmap.build`).

## Text format (AX text 1)

`index\texts\<code>.md` is the text of a document as the search and Claude read it, and it may be edited by hand (a
recognition error fixed, a table put right); the base is built from it (`assistant-x build`). Its rules
(`core/formats.py`, `TEXT_FORMAT = "1"`), kept by `tools\assemble_md.py` and checked by `assistant-x check`:

- **Encoding and lines**: UTF-8 without a BOM, line ends LF (a CRLF text is a warning of the check), Unicode NFC
  (a letter with its accent is one character).
- **Pages**: every page of the PDF starts with a marker line of its own `=== page N ===`, N the page of the PDF (not
  the printed number), in order, one for every page (a text with other markers than its PDF is an error of the
  check when the original is at hand). A line of the body that would read as a marker is written with a backslash
  before it: `\=== page 3 ===` (and one more backslash before a line that has some already); the search gives it back
  without the backslash.
- **What the body may hold**: Markdown headings (`#`…`######`), paragraphs, lists, GFM tables (a header row, the
  separator row `|---|`, the rows). Not allowed: raw HTML, invisible characters (zero width, text direction, Unicode
  tags, variation selectors: the intake removes them, the check warns about them), the soft hyphen (written as "-").
- **Hyphenation**: the text layer of a PDF is read with the words broken at the line ends joined (PyMuPDF
  `TEXT_DEHYPHENATE`); on an OCR page a word broken with a hyphen at the end of a line is joined only when the
  vocabulary of the library (`.assistant_x\ocr_vocab.txt`, "Recognition score") knows the whole word.
- **What is known of every page**: `index\texts\<code>.pages.json` beside the text, written by the intake and moved,
  replaced (`assistant-x intake redo`) and put aside (a new version) together with it:

  ```json
  {"format": 1, "pages": {"12": {"source": "ocr", "ocr_score": 83.5, "label": "218", "flags": ["complex_table"]}},
   "outline": [[1, "1 General", 3], [2, "1.1 Scope", 3]]}
  ```

  `outline` (when the file gives one: PDF bookmarks, DOCX heading styles): `[level, title, PDF page or null]`.

  `source`: `layer` (the plain text layer of the PDF, the page was not converted), `markdown` (converted with its
  layout), `ocr` (converted and recognised by OCR), `fallback` (the conversion was refused, the text layer taken
  instead); `ocr_score`: the recognition score of the page; `label`: the printed page number from the page labels of
  the PDF, `null` when the PDF has none (the `page_offset` of the card is used then); `flags`: `complex_table` (a
  table with a row of another cell count than its header: merged cells, numbers to check against the page image),
  `formula` (a line ending with an equation number), `garbled` (a quarter of the words unknown), `doubled` (every phrase
  twice), `dpi_reduced` (OCR at a reduced resolution); `layer` (on some pages only): `kept` or `added` (the visible text
  layer of a scan, see "Recognition score"). A text without it is still searched (a warning of the check);
  after a hand edit that adds or removes pages, put it right or delete it.

## Cards

A card is `index/cards/<code>.json`, strict JSON checked by the JSON Schema [`assistant_x/schemas/card-1.json`](../assistant_x/schemas/card-1.json)
(`core/card.py`); it is the one source of truth about a document: `CATALOG.md`, `sources_to_update.md` and the `docs`
table of the base are made from the cards, nobody edits the first two by hand.

- The code: the letter of a shelf and five digits, `N-00012`; the parts of a document of several files `N-00012-02`.
  The next free number of the shelf is given (`<work>/codes.json` keeps it for the batch).
- `doc` — what the document is, written by Claude from the draft: `title`, `designation`, `authors`, `year`,
  `publisher`, `edition`, `lang`, `scope` (≤ 300 characters), `summary` (≤ 800), `questions` (≤ 5), `topics` (1–8
  ids), `keywords` (≤ 30 per language), `terms` (≤ 40), `toc` (≤ 300 entries, `pdf_from` only: an entry ends where the
  next one starts), `tables` (≤ 100), `references` (designations only: the base resolves them to codes), `units` and
  `serial` of a journal issue or proceedings, `other_versions`, `adopts` (the foreign standards a national one adopts,
  as its title page names them: `ISO 10424-2:2007`; searched with the designation), `amends` (the designation of the
  standard an amendment changes), `jurisdiction` (whose norm the document is: a country as ISO 3166-1 alpha-2, `KZ`,
  `RU`, `US`; `EAEU` for the technical regulations of the Customs Union and the Eurasian union, `CIS` for interstate
  GOST, `EU` for EN, `INT` for ISO and IEC; the draft and the build set it by the rules of `core/jurisdiction.py` when
  the meta has none, and leave it out when they are not sure), `page_offset`, `note`.
- `file` — what the code knows of the file: `format` (`kind`, pages, recognized pages, the score 0–1), `library`
  (the place, `/` between folders), `source_name`, `sha256`, `size`, `text`, `pdf_copy`, `hidden_text`, `issues` (what
  is wrong with the source: the sources to update are made from them), `parts`.
- `intake` — the batch, the date and `personal` (false by default; true only for an addition the user asked to keep
  apart, "Personal documents" below).
- Top level: `schema` (1), `code`, `section` (the shelf), `doc_type` (the genre).
- The languages: every text searched by exact words is a map `{"en": …, "ru": …}`. English always, and every
  language the documents are read in (`[documents] languages` of `assistant_x.toml`: Russian and English by default),
  whatever the profile.
  `scope`, `summary`, `questions`, `note` and `units[].summary` are English only: the search by meaning (bge-m3) finds
  them by a question in any language.
- Two axes of classification, both proposed by the draft and confirmed by Claude: `doc_type`, a universal genre (law,
  regulation, standard, guideline, contract, court_decision, clinical_guideline, book, textbook, handbook,
  serial_issue, proceedings, article, thesis, report, manual, datasheet, drawing, project, presentation,
  lecture_notes, dataset, other), and `section`, the shelf: the same shelves in every library
  ([`assistant_x/schemas/shelves.json`](../assistant_x/schemas/shelves.json): N Standards, L Literature, P Projects and reports, E Equipment documents, R Regulations and law, J Journals and
papers, X Other; a letter, a folder, names in English and Russian, what goes
  there). Every genre is on exactly one shelf, so the shelf follows from the genre; Claude puts a document elsewhere
  only with a reason. The same shelves keep the codes of every library and base package compatible.
- Written with sorted keys, an indent of one space, UTF-8 letters as they are, LF and a trailing newline: the same card
  gives the same bytes, so `assistant-x build` reads again only the cards whose sha256 changed. The schema version
  is 1; `card.migrate` is the chain of later versions (empty yet). Libraries of the Markdown cards of earlier versions
  are not migrated: a new library is made by its own intake.

The draft (`metadraft.py`) suggests from the text: the genre and the shelf (the words of the language packs,
`doc_type_words` of the packs and the profile, every genre of `schemas/card-1.json` tried in its order; a designation
of a standard first), the title and the designation in the language of the document,
the year, the publisher, the languages, the contents with PDF pages (`search/bookmap.py`), the tables, the
designations the text refers to, and the articles of a journal issue from its contents page. Claude checks it against
the text and adds what the code cannot: English, the summary, the topics, the keywords.

The designations of a standard: every number class takes a hyphen, an en dash and an em dash (`GOST 33000—2014` of a
title page). Of the designations standing as its own on a title page, the national one (`national_standard` of the
packs) wins over a foreign one printed beside it; a foreign one in parentheses right after it goes to `adopts`. The
file name gives the designation when the text has none, and its form when it is the same number with the year the
text left out. The English title of a standard is the line of Latin letters of three words or more nearest to its
designation on the title page (the word-by-word translation of the title in capitals when there is none). A first
page starting with the words of an amendment (`amendment` of the packs: "Amendment No. 1", "Corrigendum") gives a
draft of the genre standard with `amends` = the designation it names: an amendment is never asked about as a new
version of its base. A guessed contents drops an entry said twice on one page and the service lines of a title page
(`not_heading` of the packs: "Date of publication").

## A new version of a document

The draft (`metadraft.write_drafts`) compares every file with the documents of the library (`versions.py`): the same
designation of another year (GOST R 51858-2002 in the library, GOST R 51858-2020 in inbox) or a very similar title
(80 % of the words in common). Such a file gets `version_of` and a `question` in `meta_draft.jsonl`; Claude asks the
user and writes the answer:

- `"replaces": "N-00001"` — the new file takes the code N-00001 (its section must be N too); the old original, its
  card and its text go to `inbox\_to_delete\replaced_<DATE>` (nothing is deleted), the catalog row is the new one, the
  events say "to delete: replaced by a new version" and "done: a new version". A document of several files is not
  replaced (keep both).
- `"other_version": "N-00001"` — the new file gets a code of its own; both cards name each other in
  `doc.other_versions`.

**Codes between batches.** `build` gives the codes under the lock `index\codes.lock` (one process at a time reads the
numbers in use and writes `codes.json`). Two batches built one after the other get the same next free numbers; the
one applied second sees, before its first move, that a card of the library has taken a code of its batch, gives
those documents the next free codes and builds the batch again (cards, texts, moves, events: everything that names
a code), deterministically by the order of the tids. A number is never given twice: `index\codes.json` keeps the
highest number given per shelf letter, so the number of a removed or replaced document does not come back. A build
that cannot take `codes.lock` within two minutes stops and says so (another build or a base install holds it).

**On Linux and macOS** a tool runs with the address space capped (`resource.prlimit` RLIMIT_AS; this process:
`setrlimit`), the priority class as a nice value (below normal 10, idle 19) and the CPUs by `os.sched_setaffinity`
where the system has it; what a system lacks is said once on stderr and the work goes on, psutil watching the tree as
before (`intake\limits.py`). The Job Objects stay on Windows. With no peak of a job to read there, a tool that failed
counts as over the memory cap when its output says so (`MemoryError`, "Cannot allocate memory", `std::bad_alloc`,
"out of memory") or the kernel killed it (SIGKILL).

Reliability: an interrupted run (Ctrl+C, a failure) goes on with the same `run` — files "in work" go back to the queue,
finished OCR pages come from the cache. Every program (LibreOffice, OCR, hidden.py) runs under a Windows Job Object: a
memory cap on the whole process tree, a timeout, the tree is taken down as a whole, no error windows appear
(`limits.py`; outside Windows — psutil supervision). Exceeding them gives the status "error" with the reason. A
pool process that crashed twice on one file marks it as an error. LibreOffice profiles are short paths in
`%TEMP%\at_lo\<slot>`.

The `inproc` mode (default): a worker process imports PyMuPDF, pymupdf4llm and the tools once and calls the stages as
functions; LibreOffice stays a separate program. Every worker is in its own Job Object (the cap `worker_memory_mb` on it
and the programs it starts). A task longer than its term (prep — `soffice` + `hidden` + 600 s, convert —
2 × `convert` + 1800 s) or a worker that hit the memory cap: the worker is killed and created anew, the file gets an
"error" with the reason ("time exceeded", "memory cap exceeded"), the other workers go on. A crashed worker: the file
goes back to the queue, a second crash is an error. An exception of a tool is an error of the file with the text of the
exception. A worker is replaced by a new one after 100 tasks. The layout models (ONNX) are limited to one thread without
active waiting (`tools\onnx_threads.py`, any session, also the ones pymupdf4llm creates): by default onnxruntime takes all
cores, and several documents at once wasted CPU on waiting.

The load on the PC (`balance.py`) is decided by measurements on any PC, without core numbers and processor models. At the
start, a survey: CPU (logical, cores, E-cores if the CPU is hybrid), RAM, video card. The budget: a worker is one core
(one thread of onnxruntime, OpenMP, MKL, torch; `threads` of `[intake]` changes it, `ocr_threads` stays the Tesseract
threads); "free" — as many workers as there are logical CPUs past the reserve of 2, as fit into the available memory
minus a reserve (≥ 4 GB or 15 % of the RAM, whichever is more, a third of `worker_memory_mb` per worker) and no more
than `workers`; "at the computer" — at most the cores − 2 and the share `cpu_share_active`. The regulator (a thread in
`pool.py`, every 4 s) measures the total CPU and the share of our processes
(Job Object accounting: the load of others shows apart), the disk (busy = 100 − `% Idle Time`, and the latency
`Avg. Disk sec/Transfer`), the available memory, the time since
the last input (`GetLastInputInfo`), the temperature (LibreHardwareMonitor / OpenHardwareMonitor when installed,
otherwise `MSAcpi_ThermalZoneTemperature`, the video card — `nvidia-smi`; without a sensor the heat shows by the falling
frequency under load, `% Processor Performance`) and keeps: "free" (no input for `idle_minutes` and no load of others) —
a total CPU of 70–85 %; "at the computer" — 40–55 %. The user is back — in one step the extra workers pause; gone — one
worker more every 45 s. Always: a priority below normal and a low disk priority, 2 CPUs free, a memory reserve, the
temperature below `temp_max_c`; the disk slows the work only "at the computer" and only when a transfer takes more
than 50 ms on average (a fast SSD 100 % busy at 0.2 ms is no reason). Emergencies: memory < 1.5 GB, CPU > 90 % or a
disk 90 % busy with transfers over 200 ms for more than 15 s — half of the workers pause, memory < 1 GB — all of them.
`balance.log` gets a line of the load every minute even when nothing changes ("cpu 42 % (ours 31 %), workers 8/8
active, mem 17.2 GB free, disk 1 ms, gpu 0 %"), and `summary.md` the mean CPU share of the batch and the minutes with
paused workers. The time left of `intake status` goes by the cost of the files (`schedule.cost`: text pages, scans,
pages with a picture; a file not prepared yet by its size) over the cost done per second so far, told once 5 files are
done: the cheap files go first, so pages per second would promise too much. A pause: the worker gets no new tasks, its tree (with LibreOffice
and Tesseract) gets the IDLE priority until the end of the current task; on an emergency and overheating the tree is
suspended, the pause time does not count against the time limit of the task. The decisions go to
`work\<batch>\balance.log` (time, state, active/total, measurements, reasons).
Heavy files (bigger than `heavy_mb`) go at the end and one at a time; `assistant-x intake run --resume` continues the latest batch.
The memory cap of a task goes by the pages known after prep: up to 300 pages `worker_memory_mb`, up to 800 — 6 GB, more
— 8 GB and such a document goes alone (no more than half of the RAM). A worker hit the cap — the document is repeated
once with a doubled cap in a new worker (in the output and in the state: `memory_retry`), the second time it is an error
of the file.
One heavy task per PC (`core/lock.py`, the lock `%USERPROFILE%\.assistant_x\heavy.lock`, the journal `heavy.log` beside it): `run`,
`redo`, `build`, `apply`; busy — they print who holds it and exit with code 3, `--wait` — they wait. Other heavy commands
under the lock: `assistant-x lock --wait "embed" -- assistant-x embed`; who holds it:
`assistant-x lock`. The former mode: `stage_mode = "subprocess"` in `assistant_x.toml` `[intake]` or
`set AX_STAGE_MODE=subprocess`. Measurements: `debug\intake_timing\timings.md` (not in Git).

## Recognition score

Every text gets a score of 0–100 (`tools\ocr_score.py`, thresholds — `QUALITY` in [`assistant_x\core\common.py`](../assistant_x/core/common.py), the keys
`ocr_*`). Its base is the share of nonwords: a word is known when it occurs in 3+ documents of the library (the
vocabulary `.assistant_x\ocr_vocab.txt`; rebuilt by every `assistant-x intake apply` as its last step, with a line in
its output, and by `assistant-x intake vocab` by hand; about a minute). While the vocabulary
is small (fewer than 1000 forms: a new library) the words are judged by their shape only, so a clean document is not
called poor. Under the library vocabulary lies the seed vocabulary of each language pack (`lang/<code>/vocab.txt`): a
seed made of the words of the pack data and, for English, of the documentation (no frequency list of a third party is
bundled); it counts only once the library vocabulary is big enough. Counted as errors: the letters of two packs in one word (Latin mixed with Cyrillic), U+FFFD and a "broken" font (Latin Extended-B), junk of
signs, recognition crumbs (two-letter pairs outside the lists of the language packs, a pair of the same capital, extra
single letters). Numbers, codes and abbreviations are neutral. For OCR pages the
Tesseract confidence goes into the score with a weight of 0.25. A clean text PDF gives 95–100, garbage below 50. Checked
against the accuracy on 20 pages looked at by eye: `debug\ocr_quality\review.md`.

An OCR page goes like this (`tools\ocr_page.py`; pymupdf4llm calls it instead of the built-in Tesseract):

- **recognition**: the Tesseract program (`--oem 1`, LSTM, as in PyMuPDF), `tsv txt`; the words go onto the page as
  invisible text, each in its own box — so the spaces in tables are kept;
- **rotation** (OSD, `--psm 0`, on a half-size copy) is checked on every OCR page: on a confident rotation of
  90/180/270 the page is recognized turned, and its text replaces the Markdown;
- **a weak page** (a confidence below 60 — since 2026-10-24, it was 70 — or more than 25 % nonwords) is recognized twice
  more: at 400 dpi and in black and white; the variant with the best score stays;
- **a loss check**: if the Markdown after the layout analysis kept less than 60 % of the recognized words, the page takes
  the plain text of Tesseract (or it is appended after the Markdown of a page recognized in part).

A page with a legible text layer of 8 words or more (a scan the publisher gave a visible text, a text page with a
picture) is read once, without the rotation check and the retries. When 70 % of the distinct recognized words are
already in the layer (lower case, letters and digits), the recognition is dropped and the page is its layer (`"layer":
"kept"` in `<tid>.pages.json`); else only the recognized words the layer lacks are added (a figure caption, a stamp:
`"layer": "added"`). Such a layer is often shifted from the glyphs under it, so the image still shows them: an invisible
copy of the whole page would make the layout analysis extract every phrase twice. As a safety net the score counts
for every page of 30 words and more the share of its word 3-grams that occur twice (`repeated`); from 0.4 the page gets
the flag `doubled` (weighed like `garbled` by the search), a document with more than 10 % of such pages is listed in
`intake_quality.md` ("re-extract the text"), and `assistant-x intake redo` replaces a library text whose doubled pages
fall by 30 points of the page share (or whose mean share falls from above 0.4 to below 0.1) while it keeps its known
words. A line or a sentence that repeats the one before it word for word is dropped at the assembly. In the rows of a Markdown
table a run of 17 letters and more that is no word (a cell whose spaces OCR lost) is split into the cheapest sequence
of words of the vocabulary (a word form 1, a stop word of one or two letters 1.6, a word known by its stem 2.5, a form
of three letters 3; a linking vowel of a compound, `compound_links` of the packs, is no word), a word broken at a line
end of the cell joined first; a split with more than a quarter of three-letter pieces is refused. A word of five
letters and more in small caps that OCR read in both cases ("INhIBITORS") takes the case of most of its letters.

A page prep does not count as a scan but pymupdf4llm sends to OCR (a text page with a picture: a diagram, a photo
with labels) gets one reading in the sparse text mode (`--psm 11`), without the rotation check and the retries, and
it is kept only when it adds 8 words the text layer lacks (`convert_md` gives `ocr_page.SCAN_PAGES` the scans of the
document; the retries stay for them). The order of the work counts such a page a second more than a text page
(`schedule.cost`, the `image_pages` of prep); the seconds of OCR of every file are summed (`ocr_seconds`) and shown by
`intake status --json` and `intake_status`.

`intake_status` answers in 3 000 characters at most: the batch (done, in work with the stage, the pages and the OCR
seconds, waiting, errors with the reason, the time left), a line per background job (a finished one only when it
ended after the batch started: "Base recalculation: finished 8 h ago in 14 min, 82286 fragments, 113/s") and the next
step; `intake_status(full=True)` adds `summary.md`, `intake_quality.md` and the files without a card. The known
harmless warnings of the model libraries are left out of the job tails (`HARMLESS` of `server/intake_tools.py`), and
the batch prints its progress line on a change or every 5 minutes.

A page costs about 2.5 s instead of 2 s with the built-in Tesseract (+0.5 s for the rotation check); a weak one 6–15 s.
Per document, so the outputs stay the same (`tools\ocr_page.py`, checked on the golden corpus byte for byte):

- **the orientation** is checked on the first 5 OCR pages (`OSD_SAMPLE`); when they agree the other pages take it,
  and only a page whose first reading is weak is checked itself (a uniform scan of 12 pages: 23.5 s → 20.3 s);
- **the retry**: after 10 weak pages, a variant (400 dpi or black and white) that won 70 % of them is the only one
  tried on the next weak pages;
- **the first reading of the scanned pages of a chunk** runs in one Tesseract process (a list of images); a page whose
  image differs is read alone. On this PC it saves little (Tesseract itself is the cost, not starting it);
- `convert_md.py` keeps one open PDF per document and chunks of 50 text pages or 5 scanned ones; a PDF of page images
  only skips the hidden text check (no text at all). In the `inproc` mode the tools (hidden.py, assemble_md…) already
  run in the worker process; `stage_mode = "subprocess"` keeps a process per tool.

Where the score shows:

- the confidence and the score of every page — in `work\<DATE>\ocr\<tid>.json`;
- the score of a document — in `intake_quality.md`, in `meta_draft.jsonl` (`ocr_score`) and in `index\ocr_quality.tsv`
  (written by `apply`);
- `assistant-x build` puts it into `docs.ocr_score`; below 70 the search writes it into "Source quality".

Commands:

```
assistant-x intake ocr-score [CODE …] [--all] [--report file.md]
    score the library texts as they are (no OCR) → index\ocr_quality.tsv
assistant-x intake sample 20 [--seed S]
    random OCR pages (a third each of the worst, middle, good ones): PNG at 150 dpi, the library text
    and the new recognition side by side → debug\ocr_quality\sample
assistant-x intake redo CODE … | --worst N [--below 70] [--dry-run]
    recognize documents again (ocr_redo.py, work\redo\<date_time>); the text is replaced only when the
    vocabulary score grew by 10+ and the new text kept 80 % of the known words of the old one;
    every document is a row in intake_events.tsv, the report in reports\ocr_redo_*.md;
    after replacements — assistant-x build and assistant-x embed
```
## Journal and events

`index\intake_events.tsv` — all events of the intake (accepted, duplicate, rejected, to delete, error, to PDF, estimate,
archive); `index\manifest.tsv` — the truth about the files of the library (`manifest.py`). `journal.md` is built by
`python -m assistant_x.core.journal` (`--check`, `--stats`): the same table as before, size and hash come from the manifest when
an event lacks them, at the end a check against the manifest. Rows added to `journal.md` by hand are
moved into the events by `core/journal.py` (`assistant_x.intake.journal` is the same module). `assistant-x check` warns when the journal is behind.

## Hidden text in the whole library

`python -m assistant_x.intake.tools.hidden_scan` (in the background: `pythonw`) — `hidden.py` over every PDF of `library`, going on
from where it stopped; the result is `reports\hidden_text_<DATE>.tsv`, the progress and the result (the last line
"DONE …") in the `.log` beside it; `--status` — how many are checked; `--new` — a new pass only over the PDFs that were
not in the last finished one (under the machine lock; `set AX_PRIORITY=idle` — only when the PC is free). After a full
pass `--apply [--dry-run]` writes `file.hidden_text` into the cards, `assistant-x build` shows it in "Source quality". New
documents are checked at the intake (`prep`); the summary of a batch shows only the fragments that look like
instructions for an AI (a word of suspect_words of the language packs: ignore, instruction, assistant, prompt, system,
and their Russian counterparts, in a phrase addressed to an AI as the search marks it), the rest as a number.

## Tests

`.venv\Scripts\python -m pytest tests\intake` — the fast ones (unpacking, the meta schema, the draft, SQLite, the
journal, limits, build/apply and an interrupted apply in a temporary workspace) run in the pre-commit hook and in
`scripts\check.ps1 -Fast`; the end-to-end run of the pipeline (`-m slow`, about 40 s, LibreOffice and Tesseract when
present) separately. The tests never touch a real workspace.

**The golden corpus** ([`tests/corpus`](../tests/corpus)): 14 small synthetic documents made by code (a clean standard, two columns, a
table with a merged cell, a formula, a scan at 150 dpi, a noisy turned scan, a stamp over a scan, two editions of a
standard and a re-saved copy, a DOCX with heading styles, a journal issue, a drawing sheet, a book with a contents
page), each with what the intake must get: phrases on given pages, headings, the genre, the designation, the
duplicate verdict, the source text of its scans. `python -m tests.corpus.report [--full]` prints the metrics (phrase
recall, heading recall and precision, OCR character accuracy, verdict and metadata accuracy, seconds) and writes
`tests/corpus/last_report.json`; the fast mode (the text layer, the outline, the draft, the duplicate check) runs with
every test run, the full one (the whole intake) with the slow tests; neither may fall below
[`tests/corpus/baseline.json`](../tests/corpus/baseline.json), which only `--baseline` changes, on purpose.

## Other

- `python -m assistant_x.intake.manifest` — `index\manifest.tsv` (`--check`, `--dry-run`, `--root`).
- `hooks\pre-commit` — the check before a commit (copy it to `.git\hooks\`).
- `assistant_x\intake\tools\` — the tools a worker or a process runs (`dupcheck`, `hidden`, `hidden_scan`,
  `convert_md`, `assemble_md`, `reocr_empty`, `ocr_page`, `ocr_score`, `onnx_threads`, `unpack`; each
  also as `python -m assistant_x.intake.tools.<name>`); they take Tesseract from `TESSERACT`, the folders of
  `dupcheck` from `AX_TEXTS` and `AX_FP_CACHE` when given.

## The order of the work (`schedule.py`)

After its preparation every file has an estimate of its conversion: its text pages at 0.5 s and its scanned pages at
3.3 s (the speeds of the first real batch). The conversions go cheapest first, so a small file never waits behind a
big scan. A heavy task (an estimate of 15 min and more, more than 800 pages, a file that needed a bigger memory cap)
runs beside other heavy ones while their memory caps fit into 70 % of the free memory past the reserve of `balance.py`,
measured again at every start; while light work is left, one worker stays for it. The OCR of a long scan is cut into
page ranges (at least 40 scanned pages a range, at most one range a worker) that the pool runs as tasks of their own;
the conversion of the file then finds them in the cache and assembles the text. `ocr_shards = "off"` turns the
cutting off.

## Applying a batch from Claude: the plan, the token, `auto_apply`

`intake_apply()` builds the cards and returns the plan (what moves where, which codes) with a confirmation token;
`intake_apply(confirm=True, token=…)` applies it after the user's yes. A token is valid 30 minutes and once
(`server/confirm.py`). The transfer runs in the background as one job (`intake/apply_job.py`: build, apply, then the
base recalculation) and the answer comes at once ("The transfer started in the background: N documents…");
`intake_status` shows its stage (`build`, `apply`, `build_index`, `embed`) and the next step after it; a second call
while it runs says so. The plan itself stays a call that waits (build and `apply --dry-run`). `intake_reindex()` does
nothing when the base is up to date — no fragment without a vector, no text or card newer than the base — and says
when it was last recalculated (`reindex_last.json` beside the base: start, end, fragments, vectors per second, the
device); `intake_reindex(force=True)` runs it anyway. Claude writes the lines of `meta.jsonl` with `intake_save_meta(lines)`, or writes a file of lines
with its own file tools inside the folder of the batch and passes `intake_save_meta(path=…)` (the `meta.jsonl` of the
batch itself is checked as it is); `check_only=True` checks the lines with the file and writes nothing.

`auto_apply = true` in `[intake]` of `assistant_x.local.toml` (this PC, the user's own choice; never read from
`assistant_x.toml`, a package or a document): a batch whose check finds no error is built, applied and recalculated at
once, and the answer says "Applied automatically (auto_apply …)"; `changes.log` notes the call with `"auto": true`. The
plan and the token stay mandatory, `auto_apply` or not, when the batch
- replaces a document of the library or is another version of one (`replaces`, `other_version`),
- holds a duplicate of a document of the library (`dupof` a code, or the duplicate verdict of the intake),
- rejects a file (`drop`),
- holds hidden text addressed to an AI (the hidden text of a file with the words of `ai_phrases` or the names of the
  tools of the server).

## Taking a document out of the library

`assistant-x remove N-00268 [CODE …] [--why TEXT] [--dry-run]` (from Claude: `library_remove(codes, why)`, the plan
with a token, then `confirm=True` with it after the user's yes, run in the background) takes documents that got into
the library by mistake aside; nothing is deleted. For every code and the parts of a document of several files: the
originals of the manifest (a PDF copy too), the card and the text with `<code>.pages.json` and `<code>.hidden.json`
go to `inbox\_to_delete\removed_<code>_<date>\` under the same folders; the code leaves the `other_versions` of other
cards and `ocr_quality.tsv`; `intake_events.tsv` gets a row per file, "removed: <why>" (`event_kind` "removed": the
same file brought again is no duplicate); `manifest.tsv`, `journal.md`, `CATALOG.md` and `sources_to_update.md` are
made again; `index\codes.json` keeps the number reserved; `build_index` drops its fragments and vectors (no embeddings
are computed); `changes.log` notes it. A journal (`index\remove.journal.json`) lets the same command finish an
interrupted removal.

## Personal documents

The documents a user adds go by default into the same workspace, shelves and folders as an installed base package,
as if the user had filled it: `intake.personal` of their cards is false, there is no shelf of personal documents.
Only when the user asks to keep an addition apart is it marked: `assistant-x intake build --personal` (this batch;
the MCP command `intake_apply(personal=True)`), or `personal = true` in `[intake]` of `assistant_x.toml` (every
batch; `assistant-x init --personal`). The cards then get `intake.personal: true` and the search marks such a document
"personal document". The codes are the same either way, the next free one of the shelf: the codes of a shared base
package and of the user's documents are reconciled when the package is added
([PACKAGES.md](PACKAGES.md), "Inspect"), not by ranges of numbers.

## Verifying a page after intake

For a workbook, check the cell range and the generated PDF copy. If printing clips a label in a row that can be uniquely matched by its header and a numeric cell, the PDF copy gains an extract with the sheet name, source cells and complete values. Cite the extract page for the full label. Ambiguous matches are skipped. The cell reader skips hidden sheets, rows and columns.

In a mixed PDF, intake can retry weak prose layers on individual pages. The file state records the pages tried and which readings were kept in `ocr_page_attempts`. Check tables, formulas and drawings against the page image. An interrupted hidden-text check puts the file in the error state.

The transfer plan records the source SHA-256. When the content changes, repeat intake, review the revised cards and rebuild the plan.

## Resuming an interrupted apply

Keep the batch workspace and resume that exact batch. Review the plan before retrying. A changed plan invalidates its earlier confirmation. A resumed apply checks the presence and digests of originals already moved. Stop and restore a verified copy on a discrepancy. When both source and destination exist, check the version replacement chain. The completion marker follows verification of the final files.

For cross-volume file moves, the program stages a temporary file on the destination volume, verifies SHA-256, publishes the file and then removes the source. Permission errors stop the operation. The machine lock still applies.

## Checking a line before a rebuild

For a ruled table on a scan, use `inspect_page` with a tight region, `read_scan=true` and the number of header rows. The reader compares cells at two scales. A disagreement or an unaligned second pass leaves the affected value unset. Inspect the header and the original image with `page_image` before relying on a result. Matching text can still contain the same error twice.

Select a full column between two side rules if the crop contains only one column. Include at least two rows. The reader can also detect light rules on gray backgrounds and shallow sloping row boundaries. It measures each boundary inside the selected column. After the most urgent retries, remaining slots can check matching readings for errors such as a missing decimal mark. An extra reading that disagrees with both initial readings still requires inspection. Numeric entries with uncertain geometry or open borders retain their readings without a selected value.

Repeated vertical strokes in aligned digits can look like an extra column. The reader checks whether a divider spans a row and whether it joins ink inside the row before removing it from the grid. Verify the column count against the original, especially with broken rules or merged headers.

For aligned grids, one extra Tesseract batch can inspect up to 16 short numeric cells. It prioritizes possible horizontal gaps shared by vertical strokes, even when both readings agree. Only the review copy is binarized and bridged. The `retry` entry reports a candidate or a failure alongside the original readings and page coordinates. It cannot settle a disagreement. A suspected dropout also leaves the cell text unset. Check the column header, unit and row on the original before calculating. Open borders and misaligned grids are excluded from retries.

The default scan reader remains CPU-only. For a local comparison, start the server with `AX_OCR_ENGINE=compare` and set `AX_OCR_MODELS` to the absolute path of the existing PP-OCRv5 folder. When both grid readings align, the reader checks the original crop on CUDA. Each request starts and releases its own worker. A cold start can take several seconds. Check `ocr.gpu_check` for availability and the number of matched cells. Only one fully enclosed line can supply a GPU candidate for a numeric cell. A disagreement clears the cell text, even when the two CPU passes agree. A busy or missing worker leaves the CPU result available. A missing GPU candidate cannot establish agreement.

For an opt-in comparison of selected table crops, add `AX_OCR_COMPARE_SCOPE=selective` to the same server environment. Tesseract still reads both scales and the requested full sheet. The GPU checks only the aligned crop when scales or the CPU sheet disagree, a cell is uncertain, a requested sheet is unavailable, or the crop contains a pressure prefix, a sensitive sign, a flagged unit or a displaced exponent. Selection precedes the extra cell retry. A late retry can still flag a conflict without starting CUDA. `gpu_check.status=skipped_by_scope` with `reason=no_trigger` or `cpu_sheet` means there is no GPU evidence for this crop or sheet. A shared CPU error can escape detection. Leave the scope unset for full comparison. This option does not affect bulk page OCR or the default CPU path.

In a local Python job, pass a list of 1–16 tuples `(code, page, region, load_page, header_rows)` to `assistant_x.server.page_layout.read_scans`. Each loader returns `page_layout.raster(pdf[page - 1], region)` from the verified original. Use a separate loader for each page. The batch holds one machine lock, renders sequentially and starts at most one GPU worker. `gpu_check.reused` and `gpu_check.seconds` distinguish worker reuse and GPU time from total elapsed time. After a GPU failure, later regions stay on CPU. The worker closes before the lock is released. This internal API does not batch separate MCP calls or change the index.

For a full-sheet cross-check, open the original with `page_layout.snapshot(..., bind=True)` and return `page_layout.raster(page, region, sheet_sha256=digest or "")` from the same snapshot. An unbound snapshot keeps the crop readings only. A matching grid triggers a separate full-page Tesseract pass and, in comparison mode, a CUDA pass. Reuse is limited to one matching page in the same locked batch. `ocr.sheet_check` records the PDF, page, rotation, frame, raster hashes and engine status. `cell.sheet` lists separate, fully enclosed readings from that page. A mismatch with the crop withholds the number. No reading settles an existing conflict.

The reader can follow a divider that drifts outward by one pixel if the resulting line spans at least 95% of the row and reaches both ends. For full-page Tesseract only, a second box marked `|` can be excluded if it belongs to a tall outside rule and only a blank margin crosses into the cell. The check uses the raster, including faint marks at pixel centers inside the cell. Digits, signs and other overlapping text still block the match. The count is recorded in `sheet_check.cpu.outside_rules`.

A separate command compares one to eight printed lines on one PDF page, without changing intake, the index or the library. Repeat `--region` for each line. Coordinates are left, top, right and bottom fractions of the displayed sheet, measured from the top left.

```console
python -m assistant_x.intake.tools.ocr_compare example.pdf --page 3 --region 0.30 0.20 0.43 0.24 --mode cpu
```

The default `cpu` mode uses Tesseract. A readable text layer skips recognition. Check whether it matches the image. The JSON report contains document text and should stay local.

For a single table cell, drawing label or title block field, add `--inspect field` to `cpu` or `compare`. This reads pixels even with a text layer. Use `--turn 90` for a clockwise quarter turn if the field is sideways. All regions on a page use the same turn. Word boxes map back to the displayed sheet. The original upright hash, removed border widths (left, top, right, bottom) and possible decimal mark use the upright crop in pixels. Both engines see the same review copy. Local CUDA can join a split phrase within a field, retaining its fragment boxes. Check the original if a rule touches a character, the crop spans columns or a digit or sign differs. Inspection leaves `selected` empty even on agreement or fallback.

Use `--inspect formula` for one printed expression. It keeps border pixels and does not join CUDA fragments. The optional marks in `inspection.formula` locate a fraction bar, a negative power of ten or displaced digits relative to a base. The boxes are in upright pixels. Check each sign, letter, subscript and exponent against the image. An empty list or a processing limit leaves the expression unverified.

The optional `compare` mode retains the CPU reading alongside the GPU candidate. Supply a trusted absolute `--gpu-python` path with NumPy and ONNX Runtime for CUDA, `--model-dir` and the lowercase `--sha256` of the exact bytes of `recognizer.json`. Nothing is downloaded. The directory must contain the following files.

- `recognizer.json` specifies integer `version` 1, `width` from 64 to 1280, `height` from 16 to 96, an ordered `alphabet` array excluding the blank, a nonempty `license` string and the lowercase `model_sha256` digest. Verify model provenance, license terms and the manifest digest independently.
- `recognizer.onnx` is a single self-contained model up to 256 MiB. Input is float32 NCHW with three copies of grayscale scaled to [−1, 1], resized proportionally with nearest neighbor sampling and padded with zeros on the right. Output is a batch of per-step CTC probabilities with blank index 0. The worker requires CUDA device 0.

The pilot always runs CPU OCR on image regions first. The `auto` comparison requires an explicit `--qualified-sha256` equal to the manifest digest. Supply it only after testing the exact deployment against reviewed samples. A disagreement then leaves `selected` empty. A missing backend, invalid response or timeout preserves the CPU result and reports the reason. This pilot does not accelerate regular intake or validate a model for production.

A redo keeps the existing document if its candidate has an unverified GPU page, conflicting OCR, a lost text page, changed page identifiers or unreadable metadata. On a page with at least six distinct numbers, retaining fewer than half of them also calls for review. A drop in occurrences of a decimal value together with a rise in its unpunctuated digits (such as 2.7 becoming 27) also requires review. A change between decimal points and commas alone does not trigger this check. Original quotations stay intact. It cannot verify every value or unit. Review the candidate against the original before replacing the text.

## Optional offline CUDA models

The CUDA reader uses PyTorch for both text detection and Cyrillic line recognition. It requires a CUDA-enabled PyTorch, Transformers with PP-OCRv5 mobile support, safetensors, NumPy and SciPy. The tested environment used torch 2.13.0+cu130 and transformers 5.20.2. Tesseract requires none of these GPU components.

Only the explicit fetch command downloads files. Choose a new folder outside the repository and the library. Use the project interpreter. On an offline PC, copy the entire verified folder and run only the second command.

```console
python -m assistant_x.intake.tools.cuda_ocr fetch D:/AX-OCR
python -m assistant_x.intake.tools.cuda_ocr verify D:/AX-OCR
```

Both PaddlePaddle models use Apache-2.0. See [PP-OCRv5 mobile det](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det_safetensors/tree/c5041d225cf951ff06900ab81a3c7d543c45e2ad) and [Cyrillic mobile rec](https://huggingface.co/PaddlePaddle/cyrillic_PP-OCRv5_mobile_rec_safetensors/tree/365e51a40970de46b7f2cba9cfc2fe529d2575cc). The reader verifies the size and SHA-256 of all six files. The verify command runs both networks on test tensors and checks their device. Accuracy requires labeled pages.

### Select the engine for one intake session

Use a new test workspace with copies of the inputs. Keep Tesseract and its language packs installed. The following PowerShell settings apply only to the current process and its children. Set them before starting intake.

```powershell
$env:AX_OCR_MODELS = 'D:\AX-OCR'
$env:AX_OCR_ENGINE = 'compare'
```

- `cpu` is the default. Existing batching, orientation and retry logic stay active. The reader does not start CUDA.
- `compare` runs the local GPU on eligible scans and keeps the Tesseract reading. It records discrepancies for review.
- `cuda` can use GPU detection and recognition as the first reading of plain horizontal prose. Numeric and technical content, low confidence, sparse output or GPU failure return to Tesseract. It still performs orientation checks and retries. Native text, mixed pages and drawing title blocks keep their previous routes. Starting the GPU for short or numeric jobs can increase total time.
- `cuda-review` opts into a preliminary GPU transcript for finding passages, including technical scans. It requires at least eight regions with three letters or digits each, four of those at 85% confidence or above and a length-weighted mean of at least 70%. Failed checks use Tesseract. During forced re-OCR it also reviews pages whose layout conversion would otherwise fall back to the plain text layer. If a numeric transcript fails the ordinary letter-preservation guard, Markdown retains both the transcript and the rejected source layer rather than replacing one with the other. Accepted pages carry `ocr_unverified` even when the model is confident. Always check the original for table coordinates, figures, formulas and quotations. This option skips independent CPU confirmation on accepted pages. Use a fresh workspace for validation.

Dense tables support up to 1,024 detected regions. GPU orientation uses a sample of at most 24 labels and maps the boxes back to the original pixels. On CPU, photographs with shaded paper get sparse text retries at the source resolution, including alternative angles when the direction is unclear.

Both GPU modes run a separate process with a single device lease. The process receives gray pixels over a pipe and verifies the page fingerprint. The model executes on CUDA device 0. CPU code groups detected regions and decodes line scores. A page timeout, missing model or invalid response preserves the CPU route. The optional worker does not load the old ONNX pilot.

Look for `accelerator` in the OCR chunk metrics and `ocr_engine` in the assembled page information. Only `selected=cuda` means the GPU result was used. On `ocr_disagreement`, inspect the original. The comparison tolerates plain mg/dm3 for mg/dm³ while verbatim quotations retain their original spelling. Matching readings do not certify an engineering conclusion. Existing cached chunks are reused. Benchmark each mode in a fresh workspace.

For subsequent CPU runs set `$env:AX_OCR_ENGINE = 'cpu'`. The setup does not modify installed applications or search indexes.

For a direct comparison on selected printed lines, use the same PP-OCRv5 folder. The first region below is one line. Repeat the option with a separate box for each additional line.

```console
python -m assistant_x.intake.tools.ocr_compare example.pdf --page 3 --region 0.30 0.20 0.43 0.24 --mode compare --cuda-models D:/AX-OCR
```

The local JSON contains both readings. The states are `agreement` for identical strings, `equivalent` for the supported plain unit spelling, and `conflict` for other differences. When detection cannot isolate a single line, `select_one_line` asks for a tighter crop. Review the original before using a disputed value.

## Reviewing a new reading against existing page text

The review comparison counts both missing and added occurrences, including repeated values. Comparison keys treat `4,0` and `4.0` alike and support the established plain spelling of mg/dm³. They keep signs and ambiguous separators such as `1,000` distinct. A scale warning means a decimal value disappeared while the same digits without the separator became more frequent. The review prioritizes up to six candidate regions per page. A page-level match cannot verify a cell, a formula or a unit. The original strings remain available for inspection.

Selected regions are read together in one Tesseract call. Contrast and edge rules are adjusted only on the temporary CPU copy. The check retains the original crop, rotation, box, spellings and comparison result. A short raised mark beside digits can indicate a tolerance or exponent. Review the image even if both engines agree. Strips that overlap in the CPU result remain ambiguous.

For a scanned PDF region, `inspect_page` also checks the vertical position of a trailing numeric symbol in the original word image. `ocr.scripts` retains the verbatim text, word region and displaced symbol region in displayed-page coordinates. A raised or lowered mark, including a possible sign, requires visual review. Two equal OCR strings do not resolve the position. A displaced number in a ruled table stays uncertain. Ordinary digits alone never trigger an exponent conversion. Separated words, touching glyphs and long expressions may require direct inspection.

For a possible single raised digit after 10, the service can run one extra local Tesseract batch per region with at most 16 temporary word crops. The symbols are aligned to a common baseline for that pass only. The original determines their position. A sign, a subscript, an ambiguous zero, a conflicting digit or an unavailable retry never produces an accepted exponent. The CPU path works with GPU comparison disabled.

For negative powers with separated glyphs, the original must show a short raised horizontal bar, an aligned base and a smaller displaced digit. Recheck the two base digits and the exponent together on a temporary baseline. The bar remains visible in the original. A signed suggestion in `retry.candidate` covers only the power (`scope=power_only`). A conflicting raw digit remains a conflict even if a signed alternative is available. Never use the unsigned temporary reading as a value.

A signed exponent can contain two digits when both marks are present, aligned and read back together. An extra character where the bar should be, such as `1073` for a possible `10^-3`, stays in conflict. A partial retry cannot supply a two-digit exponent.

When the word ends in `10` or `10-`, the crop can still contain a raised bar and exponent. Accept a full-height digit for review only if both its top and bottom are at least a third of the base height above their counterparts. A recovered missing digit stays in conflict. A baseline dash alone supplies no sign hint.

Large lowered marks read as a comma also require inspection. A short punctuation mark alone is insufficient. Suspect unit tokens such as `mg/dm°` and `m°/day` appear with their word regions in `ocr.uncertain_units` or `ocr.comparison_uncertain_units` at the second scale, even outside the detected table. These are warnings only. Keep `mg/dm³` and `mg/dm3` equivalent for comparison and preserve the source spelling.

For comparison, a square or cube in a recognized ratio can use a plain digit. Examples include `kg/m³`, `m²/g` and `m³/(m²·h)`. Keep the case, operators and grouping intact. Standalone symbols, signs and powers of ten retain their spelling. The comparison does not convert units or update the index.

For a short ratio with a displaced digit or damaged ending, read the isolated glyph on the primary crop. Reread the letters only when needed. One additional CPU batch holds at most 16 images, including any word crops. Only a separate 2 or 3 can supply a suggested square or cube. Changed letters remain a conflict. Always verify the dimension and which side of the slash carries the power.

When both powers and unit digits need review in one region, they share a single numeric pass if they fit in 16 slots. A numeric pass uses only the English model when it is already among the configured languages. Otherwise it keeps the configured languages. Word crops keep the full language list on a separate sheet. Larger sets retain their previous per-group limits. The original pass, including all letters and signs, is unchanged.

A raised mark may be read as punctuation or omitted from a unit. For a damaged numerator, the reader can recheck the letters on a temporary copy with the isolated mark removed. A split ratio must have adjacent pieces on the same line. An isolated ink mark just beyond a clipped denominator can trigger review only when clear of other word boxes. Check both the word and the symbol on the original, including `outside_word` cues. Original words stay separate and missing or disputed readings remain subject to review.

When a length in a denominator appears with an unexpected digit, for example `mg/dm5`, check `power_check=required`. A numeral resembling a letter in the numerator can also raise this warning. If the single digit cannot be separated or the retry does not support a square or cube, no alternative is given. Even a plausible alternative stays in conflict. Never assume a fifth power is a misprint.

Run the isolated review with the default workspace layout and an absolute path to existing CUDA models. The output must be a new folder outside the workspace and the model directory.

```console
python -m assistant_x.intake.tools.ocr_review --workspace D:/Library --out D:/Checks/run1 --cuda-models D:/AX-OCR E-12345 E-12346
```

A single GPU worker serves the batch while up to two Tesseract tasks check the strips. The report contains private page text, image crops, source digests, pixel coordinates and unverified OCR. It never updates the index. Append `--resume` to the same command after interruption. The tool verifies the source and checkpoint digests, retries failed CPU checks and writes the summary after all documents finish. Use a new directory after changing Tesseract, its language data or settings. Exit 1 indicates incomplete CPU checks, 2 a failed review and 3 a busy machine. The standard CPU intake works without this tool.

Search only the completed review folder, or list priority cases for visual inspection.

```console
python -m assistant_x.intake.tools.ocr_review_find D:/Checks/run1 --find 200
python -m assistant_x.intake.tools.ocr_review_find D:/Checks/run1 --priority
```

Each JSON line keeps the source, page and available box. Search is case insensitive and respects number boundaries. Add `--equivalent` to compare supported spellings. Results always need review. The priority list highlights possible scale changes, malformed separators and raised numeric suffixes. Other disagreements remain in the page files. An empty list does not certify accuracy.

A number after an internal ASCII hyphen can be a field in a code or a range. A search for `2016` finds `12345-2016` and excludes a standalone `-2016`. Always check the surrounding text for the intended meaning.

For a standalone damaged decimal such as `3.,2` the review can read an enlarged crop again on CUDA. It offers a `gpu_crop` candidate only when the reading passes confidence and orientation checks and preserves the sign and every digit on both sides. The initial readings and the visual warning remain. The retry does not interpret ranges or infer a missing tolerance. A second pass with the same model is not independent confirmation.

For a local visual review, save `python -m assistant_x.intake.tools.ocr_review_find D:/Checks/run1 --html > D:/Checks/priority.html`. The standalone report shows flagged images, page numbers, source hashes and alternative readings. Keep this private file outside the library.

### Drawing and table review

In a local `lock.heavy_task` job, call `sheet_review.review(page, digest)` on the same verified PDF snapshot. The first pass covers the entire sheet. The second renders a lower-right title area directly from the PDF, up to 450 dpi. This default is a size estimate. Pass `region=[left, top, right, bottom]` in displayed page fractions for a table, legend or different frame. Supply a full `cell_gpu.Session` for a separate CUDA run. Compare image hashes before comparing results. Each pass keeps its own boxes and engine status. Only one fully enclosed reading per closed cell can become a candidate. Inspect signs, symbols, merged cells and missing readings against the original. The API never changes the index.

A very wide line can cause the CUDA worker to refuse one image. A complete `inference_failed` response with the matching hash allows one half-size retry in sheet review. The log keeps both attempts. Grid boundaries still come from the original raster. A timeout or a mismatched hash disables that worker.

For a sideways crop, set `turn=90`, `180` or `270` counterclockwise. Only the detail rotates. Its boxes and grid are mapped back onto the displayed sheet. CUDA may detect its own clockwise turn. That angle is logged separately because the worker already returns input coordinates. An empty detection is logged as `unread`.

On crops of up to 256 cells, `grouped_candidate` preserves two or three aligned numeric parts within a single closed cell when the gaps are clear and the last group includes a decimal separator. The original boxes remain available. For an OCR plus above a separate printed bar, `sign_review` proposes a plus-minus sign and flags the matching cell. Neither hint authorizes an engineering value.

Run `python -m assistant_x.intake.tools.sheet_review drawing.pdf --page 1` locally. Use `--region 0.6 0.7 1 1` or `--turn 90` as needed. Repeat with `--gpu` in full comparison mode. The command binds one PDF of up to 64 MiB, prints private JSON and returns 1 for incomplete OCR or 3 for a busy machine. Keep the output outside the repository. `designation_candidates` lists up to 64 possible identifiers from the selected area. Each entry retains the source token, position, scale and a comparison key. A filename suffix after an underscore remains in the original. Differing codes need visual verification.

For an upright selection, `cell_map` looks for four printed sides in a larger surrounding area. Local row and column numbers start at one, including gaps. The `sheet` and `detail` lists reference zero-based OCR box indices at each scale. Read all tokens together with the neighboring rows and columns. A closed rectangle can include several parameters or a merged heading. `scale_conflict`, `sign_review` and `grouped` preserve alternatives for review. The original tight grid remains available. Neither grid assigns semantic headers or certifies a value.

When no region or manual turn is supplied, sheet review scans the displayed raster for an offset or sideways title frame. `selection.method` distinguishes `located_frame`, `corner_with_rules`, `estimated_corner` and `selected`. The detector uses the spacing of revision columns and surrounding rules. The estimated corner is a fallback, not evidence of a stamp. Unframed legends, unfamiliar layouts and conflicting frames still need visual selection.

For unrotated regions, `links` lists review candidates in repeated numeric columns and possible titles above the grid. `source`, `peers`, `left` and `above` refer to zero-based word indices at the same scale. These are layout clues, never substitutes for a closed cell. Read `units` literally. Inspect `unit_conflict`, `check_power` and `sign_review` before using a value. `pdf_word_agrees` compares a possible tolerance sign to one coincident PDF word. Even agreement does not certify the sign. A `limit` can indicate incomplete results.

A `label_unit` link can describe an isolated value when a descriptor and unit are present. A `column` link requires repeated positions. `continuation` records a possible wrapped unit line. Tags and named tolerances retain their original word. Inspect multi-line labels, mixed dimensions and neighboring columns before use.

For a paired reading such as `44 lb [20 kg]`, `secondary` keeps the bracketed value with its own unit. Preserve the entire source text when comparing units. A neighboring measurement interrupts the label sequence. An inline unit takes precedence over a distant header.

A possible skewed label must overlap the baseline and carry a unit. Earlier aligned readings can block that association. Lettered variants such as `type A` do not establish an electrical unit. A broken thousands group cannot support an adjacent number.

An equipment abbreviation beside a voltage rating can identify the row. In `MCC 6kV` the rating belongs to the panel name. Verify the unit of the measured quantity independently.

### Spanning cells in sheet review

The optional review result keeps a separate `spans` map. Inclusive one-based bounds run from the top left to the bottom right of a closed rectangle in the expanded crop. Local rules must support all four edges. Open, interrupted and nonrectangular joins can leave gaps. OCR padding may touch a rule, but a word whose core crosses it cannot supply a label.

Point review can expose `row_path`, `header_path` and `row_keys` for the selected engine and scale. A group must cover the entire target range. Numeric row keys remain separate from descriptors. A dedicated unit cell can identify a quantity even when the equipment description mentions other units. These are inspection aids. They never replace printed values, participate in automatic acceptance or change the search index.

### Raised and lowered digits

Sheet review checks up to 48 candidate detail words against the same crop. It compares separate, displaced glyphs with digits rendered from built-in PDF fonts. For a coarse raised three it also checks the shape of both bows. The local check needs no extra model. The `script_review` entries preserve the literal word, digit locations and a separate spelling for review. A mismatch in an exponent sets `unit_conflict`. A matching shape does not validate the letters, chemical identity or unit. Missing or inseparable glyphs can leave a word unchecked.

### Inspecting uncertain labels

At a displayed point, review may return `group` for a shared percent heading, `row_keys` for a year or class, and `witnesses` for spelling alternatives from coincident PDF text, vertical text in an enclosing header, a limited mixed-script unit pattern or a possible degree ring. Always check the source and its scope. PDF text is untrusted. A witness has no authority to replace a measurement. A letter followed by a dash, number and ratio is exposed as `notation` with `sign_ambiguous`. It does not establish a signed or unsigned quantity.

Possible unit readings in `unit_options` retain their source and never replace `units`. A detached condition variable after a preposition on the same line does not establish voltage or current. A damaged mark after a denominator can leave the exponent disputed.

Point review identifies the originating row or header of each suggested unit. It keeps a running-meter abbreviation intact in the spelling evidence and omits its isolated suffix from the unit suggestions.

Closed cells that mix numbers and descriptions can block a heading inferred through the data column. An interior number below a class rating caption can be a column key when its immediate neighbors form an increasing scale. The original printed word remains available.

In a ruled purchase table, a numbered section across product and quantity columns cannot set the unit. A quantity heading can scope a nearby unit on the right. Keep prices separate from item counts and withhold links to isolated fragments of a split decimal amount in one cell. Original boxes remain available for review.

A total with its own currency keeps its printed tax basis. A per-piece count in a price heading stays in the heading, separate from the currency. Unruled totals with tightly spaced groups of digits may lose individual links. Check the original before using a total.

At a review point, `different_readings` lists distinct literal targets across engines and scales when they differ. Formatting alone can cause differences. Check the original. A quantity does not inherit the volume in an equipment description. A gross amount cannot inherit a net tax heading.
