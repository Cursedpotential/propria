"""Validate this handoff's links, syntax, contract example, and phase references.

Inputs: fixed build-kit tree. Outputs: a JSON validation summary or an actionable error.
Effects: reads only; no network, dependency install, services, source moves, or bytecode.
Choose for scaffold integrity, not production implementation or runtime acceptance.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import sys
import tomllib

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
PHASES = {"P0", "B1", "B2", "B3", "B4", "B5", "F0", "F1", "F2"}


def main() -> None:
    """Check the local deliverable; fail rather than implying a live integration result."""
    from jsonschema import Draft202012Validator, FormatChecker

    required = [
        "README.md", "HANDOFF.md", "BUILD_GUIDE.md", "STACK.md", "SPLIT.md",
        "CONTRACT.md", "DATA-CONTRACT.md", "GOTCHAS.md", "PHASES.md",
        "PHASES.backend.md", "PHASES.frontend.md", "PROMPTS.md", "PROMPTS.backend.md",
        "PROMPTS.frontend.md", "TOOL-CATALOG.md", "EXECUTION-MAP.md", "WALKTHROUGH.md",
        "SOURCE-MAP.md", "DECISIONS.md", "VERIFICATION.md", "TASKS.md", "scaffold/MAP.md",
    ]
    for item in required:
        if not (ROOT / item).is_file():
            raise AssertionError(f"Missing handoff file: {item}")
    counts = {"markdown": 0, "python": 0, "json": 0, "toml": 0, "local_links": 0}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix == ".py":
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            counts["python"] += 1
        elif path.suffix == ".json":
            json.loads(path.read_text(encoding="utf-8"))
            counts["json"] += 1
        elif path.suffix == ".toml":
            tomllib.loads(path.read_text(encoding="utf-8"))
            counts["toml"] += 1
        elif path.suffix == ".md":
            counts["markdown"] += 1
            content = path.read_text(encoding="utf-8")
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", content):
                if "://" in target or target.startswith("#"):
                    continue
                dest = (path.parent / target.split("#", 1)[0]).resolve()
                if not dest.exists():
                    raise AssertionError(f"Broken link in {path.name}: {target}")
                counts["local_links"] += 1
        if path.suffix in {".py", ".go", ".ts", ".toml"}:
            for phase in re.findall(r"TODO\(codex\) \[([^]]+)\]", path.read_text(encoding="utf-8")):
                if phase not in PHASES:
                    raise AssertionError(f"Unknown phase {phase} in {path}")
    schema = json.loads((ROOT / "contracts/run-status.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    example = json.loads((ROOT / "examples/run-status.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(example)
    if example["state"] == "completed" or example["batch_id"] is not None:
        raise AssertionError("Synthetic status must not imply completed live processing")
    print(json.dumps({"result": "pass", "scope": "buildkit_integrity_only", **counts}, indent=2))


if __name__ == "__main__":
    main()
