# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every document for people has a Russian twin name.ru.md (the author, 2026-10-28) that cannot drift from it: a line
to switch the language at the top of both, the same headings by level and order, the same code blocks, the same
links (a link to a document that has a twin leads to the twin in the Russian one) and the same versions."""

import os, re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = [
    "README.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "INSTALL_FOR_AI.md",
    "COLLEAGUES.md",
    "docs/INSTALL_REFERENCE.md",
    "docs/INTAKE.md",
    "docs/SEARCH.md",
    "docs/PACKAGES.md",
    "docs/GLOSSARY.md",
    "docs/CLIENTS.md",
    "docs/LMSTUDIO.md",
    "docs/API.md",
    "docs/SKILL_CLIENT.md",
    "docs/COST.md",
    "docs/AUDIT-0.7.2.md",
    "audit/README.md",
    "audit/01_Audits/README.md",
    "audit/02_Improvement_Plans/README.md",
    "audit/02_Improvement_Plans/RELEASE-0.9.0.md",
    "audit/02_Improvement_Plans/STAGE-49-REGISTRY.md",
    "audit/02_Improvement_Plans/STAGE-54-PIPELINE.md",
    "audit/02_Improvement_Plans/STAGE-56-QUALITY-BLOCKERS.md",
    "audit/02_Improvement_Plans/STAGE-57-FULL-CORPUS.md",
    "audit/02_Improvement_Plans/STAGE-58-REVIEW-STALL.md",
    "audit/02_Improvement_Plans/STAGE-59-PER-PID-TRACE.md",
    "audit/02_Improvement_Plans/STAGE-60-VISUAL-ACCEPTANCE.md",
    "audit/02_Improvement_Plans/STAGE-61-UNVERIFIED-CONTRACT.md",
    "audit/02_Improvement_Plans/STAGE-62-REVIEW-DETERMINISM.md",
    "audit/02_Improvement_Plans/STAGE-63-GPU-RECOVERY.md",
    "audit/02_Improvement_Plans/STAGE-64-LIVE-ACCEPTANCE.md",
    "audit/02_Improvement_Plans/STAGE-65-LIVE-CORRECTIONS.md",
    "audit/02_Improvement_Plans/STAGE-66-ORIGINAL-READING.md",
    "audit/02_Improvement_Plans/STAGE-67-FORMAL-RECORD-RETRIEVAL.md",
    "audit/02_Improvement_Plans/STORAGE-0.9.0.md",
    "audit/03_Development_History/README.md",
    "audit/04_Test_Methodology/README.md",
    "audit/05_Results/README.md",
    "audit/05_Results/STAGE-51-ANSWER-QUALITY.md",
    "audit/05_Results/STAGE-52-ANSWER-FIXES.md",
    "audit/05_Results/STAGE-53-COMPLETE-ANSWERS.md",
    "audit/05_Results/STAGE-54-PIPELINE-RESULTS.md",
    "audit/05_Results/STAGE-55-REBUILD-RAG.md",
    "audit/05_Results/STAGE-56-QUALITY-BLOCKERS.md",
    "audit/05_Results/STAGE-57-FULL-CORPUS.md",
    "audit/05_Results/STAGE-58-REVIEW-STALL.md",
    "audit/05_Results/STAGE-59-PER-PID-TRACE.md",
    "audit/05_Results/STAGE-60-VISUAL-ACCEPTANCE.md",
    "audit/05_Results/STAGE-61-UNVERIFIED-CONTRACT.md",
    "audit/05_Results/STAGE-62-REVIEW-DETERMINISM.md",
    "audit/05_Results/STAGE-63-GPU-RECOVERY.md",
    "audit/05_Results/STAGE-64-LIVE-ACCEPTANCE.md",
    "audit/05_Results/STAGE-65-LIVE-CORRECTIONS.md",
    "audit/05_Results/STAGE-66-ORIGINAL-READING.md",
    "audit/05_Results/STAGE-67-FORMAL-RECORD-RETRIEVAL.md",
    "audit/05_Results/STAGE-68-EVIDENCE-TARGET.md",
    "audit/05_Results/STAGE-69-FOCUSED-CLEARANCE.md",
    "audit/05_Results/STAGE-70-NAMED-SOURCE-ABSTENTION.md",
    "audit/05_Results/STAGE-71-COMBINED-ACCEPTANCE.md",
    "audit/05_Results/STAGE-72-FINAL-ANSWER-CONTRACT.md",
    "audit/05_Results/STAGE-73-ANSWER-VERIFICATION.md",
    "audit/05_Results/STAGE-74-VERIFIED-SERIES.md",
    "audit/05_Results/STAGE-75-V9-UPDATE.md",
    "audit/05_Results/STAGE-76-INSTALLED-ROUTE-REVIEW.md",
    "audit/05_Results/STAGE-77-ACTIVATION-PREFLIGHT.md",
    "audit/05_Results/STAGE-78-V10-PILOT.md",
    "audit/05_Results/STAGE-79-REDUCED10.md",
    "audit/05_Results/STAGE-80-CITATION-IDENTITY.md",
    "audit/05_Results/STAGE-81-RELEASE-READINESS.md",
    "audit/05_Results/STAGE-82-RELEASE-0-9-1.md",
    "audit/05_Results/STAGE-83-LOCAL-DIAGNOSTICS.md",
    "audit/05_Results/STAGE-84-INTAKE-EXPANSION.md",
    "audit/05_Results/STAGE-85-OCR-SIX-REVIEW.md",
    "audit/05_Results/STAGE-86-GPU-OCR-TWO-REPAIRS.md",
    "audit/05_Results/STAGE-87-GPU-PROVENANCE.md",
    "audit/05_Results/STAGE-88-MAIN-COLLEAGUE-HANDOFF.md",
    "audit/05_Results/STAGE-89-RELEASE-0-9-2.md",
    "audit/06_Archive/README.md",
]
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
LINK = re.compile(r"\]\(([^)\s]+)\)")
VERSION = re.compile(r"(?<![\d,.])\d+\.\d+\.\d+(?![\d.])")  # 0.5.4; a decimal "0.5 s" may be "0,5 с" in Russian
HEAD_VERSION = re.compile(r"^#{1,6} v?(\d+\.\d+(?:\.\d+)?)(?![\d.])", re.M)  # a heading that is a version: "## 0.5 — …"


def versions(text):
    text = FENCE.sub("", text)
    return sorted(set(VERSION.findall(text)) | set(HEAD_VERSION.findall(text)))


def twin(path):
    return path[:-3] + ".ru.md"


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def body(text):
    return text.split("\n", 2)[2] if text.count("\n") >= 2 else ""


def headings(text):
    return [len(m) for m in re.findall(r"^(#{1,6}) ", FENCE.sub("", text), re.M)]


def links(text, russian):
    out = []
    names = {os.path.basename(d) for d in DOCS}
    for target in LINK.findall(FENCE.sub("", text)):
        path, _, anchor = target.partition("#")
        if not russian and os.path.basename(path) in names:
            path = twin(path)
        out.append(path if not anchor or path else "#")  # an anchor in the same document is translated with it
    return out


@pytest.mark.parametrize("doc", DOCS)
def test_the_russian_twin_holds_to_the_english_document(doc):
    en, ru = read(doc), read(twin(doc))
    name = os.path.basename(doc)
    assert en.splitlines()[0] == f"English | [Русский]({twin(name)})", "the switch line of the English document"
    assert ru.splitlines()[0] == f"[English]({name}) | Русский", "the switch line of the Russian document"
    en, ru = body(en), body(ru)
    assert headings(ru) == headings(en), "the headings by level and order"
    assert FENCE.findall(ru) == FENCE.findall(en), "the code blocks"
    assert links(ru, True) == links(en, False), "the links"
    assert versions(ru) == versions(en), "the versions named"


@pytest.mark.parametrize("doc", DOCS + [twin(d) for d in DOCS])
def test_local_links_resolve(doc):
    for target in LINK.findall(FENCE.sub("", read(doc))):
        link = urlsplit(target)
        if link.scheme or link.netloc or not link.path:
            continue
        assert (Path(ROOT, doc).parent / unquote(link.path)).exists(), f"{doc}: {target}"


@pytest.mark.parametrize("doc", DOCS + [twin(d) for d in DOCS])
def test_a_document_has_no_lone_carriage_return(doc):
    # a "\r" of a Windows path once became a carriage return (inbox\_to_delete\removed_…): text mode reads it as a new line
    with open(os.path.join(ROOT, doc), "rb") as f:
        assert re.search(rb"\r(?!\n)", f.read()) is None
