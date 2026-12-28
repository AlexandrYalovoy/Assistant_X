English | [Русский](README.ru.md)

# Assistant X engineering audit

Use this directory for audit work across branches and releases. Start with the findings and the improvement plan,
then check the latest completed step. The current review covers retrieval, OCR, release readiness and answer quality through stage 57. [Stage 57](05_Results/STAGE-57-FULL-CORPUS.md) verifies a full snapshot of 7,671 documents / 370,936 pages / 1,109,139 chunks: the 60-case panel reaches 75.56% Recall@1 and 88.89% Recall@2, final-20 retains 100%, and negative clearance is 100%. ANN has 40/40 identical first candidates and 98.675% mean recall@200. However, multi-process `cuda-review` stalls again on two scanned documents; one worker recovers the panel. Candidate `b046655` is preserved, while a full source rebuild remains unauthorized until the stall and independent acceptance are resolved.

| Section | Contents |
| --- | --- |
| [01 · Audits](01_Audits/README.md) | Findings, evidence limits and open risks |
| [02 · Improvement plans](02_Improvement_Plans/README.md) | Next steps, acceptance criteria and a reusable task prompt |
| [03 · Development history](03_Development_History/README.md) | Decisions, implementation commits and handoff notes |
| [04 · Test methodology](04_Test_Methodology/README.md) | Paired trials, scoring, performance and recovery checks |
| [05 · Results](05_Results/README.md) | Reviewed measurements and limits of each comparison |
| [06 · Archive](06_Archive/README.md) | Earlier reports and the route to historical protocols |

## Local evidence

On the maintainer's machine, open `audit/private/README.md` for the full audit, detailed prompt, original protocols
and links to reading copies. A fresh clone contains only reviewed summaries. The private directory is excluded from
Git and needs separate backup. Keep the operating library outside this repository.

## Continuing the work

Give each new stage a number and date. Save raw evidence under the matching local categories, then add a
de-identified report in `05_Results/`, link it from the history and update findings and next steps. Keep earlier
reports intact. Use relative links and maintain both languages. Follow [the repository instructions](../AGENTS.md).
