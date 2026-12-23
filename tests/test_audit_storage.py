# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Check the boundary without reading, listing or requiring local audit material."""

from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]


def test_private_audit_tree_stays_out_of_git():
    private = ["audit/private/README.md", "audit/private/Logs/run/trace.json", "audit/private/History/test.pdf"]
    public = ["audit/README.md", "audit/01_Audits/README.md"]
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--", *private, *public], cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert result.stdout.splitlines() == private
    assert not subprocess.check_output(["git", "ls-files", "--", "audit/private"], cwd=ROOT)


def test_agent_instructions_point_to_the_shared_audit_workflow():
    instructions = [
        "AGENTS.md",
        "CLAUDE.md",
        "KIMI.md",
        "GEMINI.md",
        ".github/copilot-instructions.md",
        ".cursor/rules/assistant-x-audit.mdc",
        ".clinerules/assistant-x-audit.md",
        ".windsurf/rules/assistant-x-audit.md",
    ]
    for name in instructions:
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        links = {(path.parent / dest).resolve() for dest in re.findall(r"\]\(([^)\s]+)\)", text)}
        assert ROOT / "audit/README.md" in links, name
        assert "audit/private/" in text, name
        if name != "AGENTS.md":
            assert ROOT / "AGENTS.md" in links, name


def test_audit_links_are_available_in_a_fresh_checkout():
    tracked = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf-8").split("\0"))
    for name in tracked:
        if not name.startswith("audit/") or name.startswith("audit/private/") or not name.endswith(".md"):
            continue
        path = ROOT / name
        for dest in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
            url = urlsplit(dest)
            if url.scheme or url.netloc or not url.path:
                continue
            target = (path.parent / unquote(url.path)).resolve().relative_to(ROOT)
            assert target.as_posix() in tracked, (name, dest)
