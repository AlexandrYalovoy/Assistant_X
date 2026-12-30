English | [Русский](README.ru.md)

# Assistant X engineering audit

Use this directory for audit work across branches and releases. Start with the findings and the improvement plan,
then check the latest completed step. The current review covers retrieval, OCR, release readiness and answer quality through stage 78. [Stage 78](05_Results/STAGE-78-V10-PILOT.md) passes the complete v10 pilot: 5/5 complete answers and independent grades, 4/4 candidate and delivered hits, 1/1 negative clearance, 5/5 modes, 4/4 `--check-answer`, and zero external transitions or content errors. Installed `0.1.0+local.20261231-004900` is confirmed. The full 30-question series remains a mandatory release gate and a separate maintainer decision.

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
