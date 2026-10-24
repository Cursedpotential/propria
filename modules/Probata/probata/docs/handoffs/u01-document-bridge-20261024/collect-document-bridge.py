"""Collect bounded synthetic bridge evidence without deleting or modifying fixture artifacts.

Inputs: owned runner root. Outputs: test summary, runtime source hashes and receipt copies.
Effects: writes summary only. Choose after tests to keep exact fixture provenance.
"""
import json
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1])
events = [json.loads(line) for line in (root / "tests-document-bridge-final.jsonl").read_text().splitlines() if line.startswith("{")]
passed = [e["Test"] for e in events if e.get("Action") == "pass" and e.get("Test")]
failed = [e for e in events if e.get("Action") in ("fail", "build-fail")]
skipped = [e["Test"] for e in events if e.get("Action") == "skip" and e.get("Test")]
fixture = next(e["Output"].split("retained fixture: ", 1)[1].strip() for e in events if "retained fixture: " in e.get("Output", ""))
summary = {"passed_including_subtests": len(passed), "passed_top_level": len([name for name in passed if "/" not in name]),
           "failed": failed, "skipped": skipped, "fixture_root": fixture,
           "bridge_result": json.loads((Path(fixture) / "bridge-result.json").read_text()),
           "scope": "Go SDK scheduling plus actual Python producer JSON bridge; synthetic external ports; not dual-SDK live Temporal"}
(root / "document-bridge-summary.json").write_text(json.dumps(summary, indent=2))
overlay = json.loads((root / "document-bridge-overlay.json").read_text(encoding="utf-8-sig"))
peer = [row for row in overlay["files"] if row["owner"] == "U09-checkpoint"]
errors = [row["path"] for row in peer if hashlib.sha256((root / row["path"]).read_bytes()).hexdigest() != row["sha256"]]
(root / "document-bridge-peer-readback.json").write_text(json.dumps({"matched": not errors, "files": peer, "errors": errors}, indent=2))
print(json.dumps({"passed_top_level": summary["passed_top_level"], "passed_including_subtests": len(passed), "failed": len(failed), "skipped": skipped, "fixture": fixture, "peer_hashes_match": not errors}))
raise SystemExit(bool(failed or errors))
