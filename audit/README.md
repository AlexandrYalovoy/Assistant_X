English | [Русский](README.ru.md)

# Assistant X engineering audit

Use this directory for audit work across branches and releases. Start with the findings and the improvement plan,
then check the latest completed step. The current review covers retrieval, OCR, release readiness and answer quality through stage 53. [Stage 53](05_Results/STAGE-53-COMPLETE-ANSWERS.md) assembles complete engineering evidence and checks two authored answers. The last independent answers are from stage 42. The [stage 54 pipeline results](05_Results/STAGE-54-PIPELINE-RESULTS.md) record isolated OCR, intake, chunk, fixed-model runtime and long-load recovery experiments. The selective candidate preserves texts and removes the observed worker cascade. Embedding profiles and paired cold commands on 20 documents support explicit local CPU 16-thread / batch-2 and CUDA batch-8 candidates and admit them to an isolated representative pilot without changing defaults; no operating-library rebuild has run.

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
