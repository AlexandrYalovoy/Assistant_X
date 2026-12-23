# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Check the boundary without reading, listing or requiring local audit material."""

from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def test_private_audit_tree_stays_out_of_git():
    private = ["audit/private/README.md", "audit/private/Logs/run/trace.json", "audit/private/History/test.pdf"]
    public = ["audit/README.md", "audit/01_Audits/README.md"]
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--", *private, *public], cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert result.stdout.splitlines() == private
    assert not subprocess.check_output(["git", "ls-files", "--", "audit/private"], cwd=ROOT)
