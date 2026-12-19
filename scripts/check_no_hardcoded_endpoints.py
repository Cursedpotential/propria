"""Guard against reintroducing hardcoded Coolify/tailnet endpoints in deploy/ and scripts/.

Scans added lines in a Git range (or staged changes) for:
  * hardcoded tailnet 100.x IPs (Tailscale CGNAT 100.64.0.0/10)
  * stale :8000 / :8765 endpoint literals (closed public Coolify API / old MCP listen)
  * generated Coolify container / image IDs (sha256:...)

A value already present on the base revision is audited (warning); a value not
present on the base revision is newly introduced and fails the build.

Run:
  python scripts/check_no_hardcoded_endpoints.py --cached        (staged additions)
  python scripts/check_no_hardcoded_endpoints.py --range BASE..HEAD
  python scripts/check_no_hardcoded_endpoints.py --range BASE...HEAD
  python scripts/check_no_hardcoded_endpoints.py --audit          (whole tracked tree)
"""

from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Tailscale tailnet range 100.64.0.0/10 (same class as check_storage_config.py).
TAILNET_IP = re.compile(
    r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2}\b"
)
# Stale endpoint literal: a scheme/host prefix carrying :8000 or :8765.
STALE_ENDPOINT = re.compile(
    r"(?:https?://|tcp://|TCP:)[^\s'\"`,}]*:(?:8000|8765)\b", re.I
)
# Generated Coolify container / image IDs.
CONTAINER_ID = re.compile(r"\bsha256:[0-9a-f]{64}\b")

KINDS = ("tailnet-ip", "stale-endpoint", "container-id")

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout.decode("utf-8", errors="replace")


def in_scope(path: str) -> bool:
    """Only deploy/ + scripts/ code/config files, excluding this checker itself."""
    file = Path(path)
    if not any(part in ("deploy", "scripts") for part in file.parts):
        return False
    if file.name == "check_no_hardcoded_endpoints.py":
        return False
    suffix = file.suffix.lower()
    return (
        suffix in {".py", ".yaml", ".yml", ".sh", ".ps1", ".env", ".conf",
                   ".json", ".jsonc", ".toml", ".ini", ".cfg", ".zone"}
        or file.name in {"Dockerfile", "Containerfile", "Makefile"}
        or file.name.startswith((".env", "Dockerfile", "Containerfile"))
    )


def violations(path: str, line: str) -> list[tuple[str, str, str]]:
    """Endpoint violations on one source line (kind, value, message)."""
    if line.lstrip().startswith(("#", "//", "/*", "* ", "--", '"""', "'''")):
        return []
    out: list[tuple[str, str, str]] = []
    for match in TAILNET_IP.finditer(line):
        value = match.group(0)
        out.append(("tailnet-ip", value, f"hardcoded tailnet IP {value}"))
    for match in STALE_ENDPOINT.finditer(line):
        value = match.group(0)
        out.append(("stale-endpoint", value, f"stale endpoint literal {value}"))
    for match in CONTAINER_ID.finditer(line):
        value = match.group(0)
        out.append(("container-id", value, f"generated Coolify container/image ID {value}"))
    return out


def added_lines(comparison: str):
    """Yield (path, line_number, added_line) for added lines in deploy/ + scripts/."""
    path = ""
    line_number = 0
    in_hunk = False
    patch = git(
        "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--unified=0",
        "--diff-filter=ACMR", comparison, "--",
    )
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
            path = ""
        elif not in_hunk and line.startswith("+++ "):
            target = line[4:].rstrip("\t")
            if target.startswith('"'):
                target = ast.literal_eval(target)
            path = target.removeprefix("b/")
        elif match := HUNK.match(line):
            in_hunk = True
            line_number = int(match[1])
        elif in_hunk and line.startswith(("+", " ")):
            if line.startswith("+") and in_scope(path):
                yield path, line_number, line[1:]
            line_number += 1


def tracked_lines():
    """Yield (path, line_number, line) for every tracked deploy/ + scripts/ file."""
    for path in git("ls-files", "-z").split("\0"):
        if not path or not in_scope(path):
            continue
        file = ROOT / path
        if file.is_file() and not file.is_symlink():
            for line_number, line in enumerate(
                file.read_text(encoding="utf-8", errors="replace").splitlines(), 1
            ):
                yield path, line_number, line


def baseline_values() -> dict[str, set[str]]:
    """All endpoint values already present on HEAD under deploy/ + scripts/.

    One `git grep` over the HEAD tree is far cheaper than reading every blob
    individually. Exit code 1 from git grep means no matches (clean baseline).
    """
    values: dict[str, set[str]] = {kind: set() for kind in KINDS}
    combined = (
        r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2}\b"
        r"|(?:https?://|tcp://|TCP:)[^\s'\"`,}]*:(?:8000|8765)\b"
        r"|\bsha256:[0-9a-f]{64}\b"
    )
    try:
        output = git(
            "grep", "-I", "-n", "-P", combined, "HEAD", "--",
            "deploy", "scripts", "modules/Probata/probata/deploy",
            "modules/Probata/probata/scripts",
        )
    except subprocess.CalledProcessError:
        return values
    for line in output.splitlines():
        try:
            _path, _lineno, content = line.split(":", 2)
        except ValueError:
            continue
        for kind, value, _ in violations(_path, content):
            values[kind].add(value)
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cached", action="store_true", help="check staged additions")
    mode.add_argument("--range", metavar="BASE..HEAD", help="check additions between Git refs")
    mode.add_argument("--audit", action="store_true", help="audit all tracked deploy/ + scripts/ files")
    args = parser.parse_args()
    if args.range and (args.range.startswith("-") or ".." not in args.range):
        parser.error("--range requires a BASE..HEAD or BASE...HEAD range")

    findings: list[tuple[str, int, str, str, str, bool]] = []
    comparison = args.range or "--cached"
    baseline = baseline_values()
    lines = tracked_lines() if args.audit else added_lines(comparison)
    for path, line_number, line in lines:
        for kind, value, message in violations(path, line):
            is_new = value not in baseline[kind]
            findings.append((path, line_number, kind, value, message, is_new))

    for path, line_number, kind, value, message, is_new in findings:
        tag = "NEW (fail build)" if is_new else "existing (audit)"
        print(f"{path}:{line_number}: [{kind}] {value} — {message} [{tag}]")
    new_count = sum(1 for finding in findings if finding[5])
    print(f"{len(findings)} endpoint reference(s) flagged, {new_count} newly introduced")
    return 1 if new_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
