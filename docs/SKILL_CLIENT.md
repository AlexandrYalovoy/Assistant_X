English | [Русский](SKILL_CLIENT.ru.md)

# Using Assistant X from another skill

Add a source-selection rule to the calling skill. Its description should identify the user's task so the host can select it. For example, a document reviewer's SKILL.md can contain:

```markdown
---
name: document-reviewer
description: Check design requirements against the cited project standard.
---
When the answer needs a clause or limit, consult Assistant X for page evidence
from the first question. Follow its client lookup instructions. Respect AX stop
and user opt-outs. Cite the document code, clause and PDF page you read.
```

No role registration is needed. In a host with the connected MCP server, discover `assistant-x library` and call `library(action="library_guide", args={"detail":"evidence"})` once. Use `answer_context` with the question, check `evidence_status`, and inspect the page text. A value of `no_pages` means no supporting page was retrieved. Older servers can return the general guide for this argument. Keep the reviewer's role and restrict the lookup to reading. For a dedicated connection use `assistant-x connect APP --tools one_evidence`. The server and bridge restrict it to reading and citation checks. An ordinary `one_reader` connection also permits reference export.

If MCP is unavailable, a local host with permission to read the installed library can run `assistant-x context "question" --mode balanced`. On Windows PowerShell:

```powershell
$python = Get-Content -LiteralPath "$env:USERPROFILE/.assistant_x/python.txt" -Encoding utf8 -TotalCount 1
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
& $python -X utf8 -m assistant_x context "question" --mode balanced
```

Decode the redirected JSON as UTF-8. Reuse its page bodies within the question. Each CLI process can reload models. Repeat only for a specific evidence gap. Check the passage and any truncation even with status `ok`. An empty library, no matches, or hits without a supporting page leave the claim unconfirmed. Without MCP or local execution, report the library as unavailable. A web source needs its own attribution.

Clients with a managed skills folder receive the generated skill on connect. An application update reconnects configured clients. On reconnect, an unchanged generated skill is refreshed and a hand-edited copy gets a sibling `SKILL.md.new`. For an uploaded skill, replace the upload. Open a fresh client session to test discovery. The tool list, the model's choice to use it, and the page actually read are separate observations.

## First question without a key

For engineering design, calculations or comparisons, the oil and gas profile names the optional `role-tekhnolog-ai` skill in the description visible to the host. The host selects the skill. Include the same tasks in the role's own description. Use the current conversation only. Skip lookup for self-contained arithmetic. When the answer depends on a document, consult the local library before public catalogs. Respect AX stop and opt-outs. This one-question route only reads. Keep private identifiers and extracts out of external searches.

Match the designation, revision, caption and object together. If two editions disagree, show both citations and ask which applies. Verify the row, column, units and notes on the original. For Excel, use `read_cells` and cite file, sheet and addresses. A cached result can be stale. If the original is unavailable, request that file or sheet. A prompt cannot isolate conversations or guarantee skill selection. For a blind benchmark use fresh sessions with history and answer keys inaccessible, then measure actual calls separately from answer quality.
