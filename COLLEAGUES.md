English | [Русский](COLLEAGUES.ru.md)

# Assistant X for colleagues: installation through your AI agent

This handoff contains exactly two files: one base package (`.axbase`) and this guide. The program itself is not
copied from the author's computer. Your AI agent installs the latest stable tagged release, connects your apps and
then checks the result.

The primary source repository is https://gitverse.ru/AlexandrYalovoy/Assistant_X. Release assets are currently
published on GitHub; an agent must install a release, never `main`, another branch or a source snapshot of a working
branch.

## What you need

- Windows 10/11 or Linux and an AI agent that can run local commands. Allow downloads and changes to your AI app's
  settings only after it explains them.
- The `.axbase` file and this guide in the same folder. Give the agent the full absolute path to the package.
- Free space for the program and models (about 6 GB) plus approximately twice the base-package size on the disk that
  will hold the library.

## 1. First installation of Assistant X and the base

Copy this request to your AI agent, replacing the example path with the actual absolute path of your `.axbase`:

> Install Assistant X and its base package for me. Follow the official [INSTALL_FOR_AI.md](https://github.com/AlexandrYalovoy/Assistant_X/blob/main/INSTALL_FOR_AI.md). Use only the latest stable tagged release, never `main` or a working branch. The base package is `D:\AssistantX\base.axbase`. Ask me once about the downloads, folders and privacy, then use the documented background installation with models and `--base`. Verify the release checksum, connect my supported AI apps, wait for completion and run `doctor --json` and `connect --check --json`. Do not copy database folders manually. Report any unresolved problem instead of claiming success.

Restart the apps when the agent asks. Claude Desktop also needs the uploaded skill described in the official guide.
Kimi Work's personal Assistant X plugin is installed or updated separately through Personal → ＋ or Update.

## 2. Update Assistant X without replacing the base

Use this request when Assistant X is already installed:

> Update Assistant X using the official [installation reference](https://github.com/AlexandrYalovoy/Assistant_X/blob/main/docs/INSTALL_REFERENCE.md). Use only the latest stable tagged release from `https://github.com/AlexandrYalovoy/Assistant_X`. First ask my permission and run the documented update with `--dry-run`; then run the actual update. Do not replace or rebuild my workspace or base package. Reconnect the apps, run `doctor --json` and `connect --check --json`, and tell me which apps need a restart. If the update fails, preserve or restore the previous working version.

The update installs beside the previous version. It does not install the latest commit of a branch and does not touch
the documents, workspace settings or installed base.

## 3. Install or update the base later

Use this request when the program is already installed and you have received a new `.axbase`:

> AX: install the base package `D:\AssistantX\base.axbase` using the official [base-package workflow](https://github.com/AlexandrYalovoy/Assistant_X/blob/main/docs/PACKAGES.md). If this package ID is not installed, inspect and install it; if it is already installed, inspect and update it with the new package. First show me the inspection plan, including code collisions, merges, compatibility, disk space and embedding work. Change nothing until I explicitly confirm the plan. Then run the confirmed install or update, poll `base_status` until completion, and report changed codes and unresolved problems. Finish with `doctor --json` and `connect --check --json`. If package tools are unavailable, enable the documented full `one` tool set for this operation with my permission; restore my previous read-only access afterwards. Never copy workspace folders manually and never delete replaced documents.

An empty workspace normally takes the package codes. If you already have documents, answer the agent's question about
whose codes to keep only after reading its collision plan.

## 4. Check that everything works

Ask the agent:

> Check Assistant X now: run `doctor --json`, `connect --check --json` and show the installed base packages. Then ask one ordinary `AX:` question whose answer exists in the base. The answer must cite the document code and PDF page and must not invent a source. If anything fails, follow the documented `fix` and tell me what remains unresolved.

The installation is complete only when the doctor is healthy, every app you use passes its connection check, the base
is listed and a test answer contains verifiable source references.

## Boundaries of the handoff

- Do not turn the working source branch into an installation archive. A colleague receives a released program from
  `main` and the separately supplied `.axbase`.
- Do not add PDF reports, database visualizations, diagnostic images or other files to this two-file handoff. They
  are produced only by a separate request.
- Do not assemble or export a new base while following this guide. This guide only installs the package you received.
- Documents and search data remain local. Pages read by a cloud model are sent to that model's provider; use a local
  model when your documents require it.
