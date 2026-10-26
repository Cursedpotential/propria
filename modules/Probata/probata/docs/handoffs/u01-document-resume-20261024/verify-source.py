"""Verify exact integration source bytes and complete Go directory membership.

Inputs: runner root and source manifest. Output: bounded verification JSON.
Effects: reads only; use after server checks, never to repair differing sources.
"""
import hashlib
import json
import sys
from pathlib import Path

root, manifest = map(Path, sys.argv[1:])
data = json.loads(manifest.read_text(encoding="utf-8-sig"))
errors = []
for row in data["files"]:
    path = root / row["path"]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
        errors.append(row["path"])
for directory in data["go_directories"]:
    expected = {r["path"] for r in data["files"] if r["path"].endswith(".go") and Path(r["path"]).parent.as_posix() == directory}
    actual = {p.relative_to(root).as_posix() for p in (root / directory).glob("*.go")}
    if actual != expected:
        errors.append({"directory": directory, "extra": sorted(actual-expected), "missing": sorted(expected-actual)})
print(json.dumps({"matched": not errors, "files": len(data["files"]), "go_directories": len(data["go_directories"]), "errors": errors}, indent=2))
raise SystemExit(bool(errors))
