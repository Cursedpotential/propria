"""Static restore-contract coverage for the operational hot-backup script.

Byline: Codex · GPT-5 · 2026-08-18
Byline: Claude Code · Opus 5.5 · 2026-11-25 (the vector-store export and its test removed; that store is dead)
"""

from __future__ import annotations

import re
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "backup_ovhdata_hot.sh"


def test_backup_script_contains_no_permanent_delete_command() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert re.search(r"(?m)^\s*rm(?:\s|$)", source) is None
