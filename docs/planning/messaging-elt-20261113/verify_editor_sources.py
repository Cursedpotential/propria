"""Compare every reviewed editor source hash to the exact isolated VPS copy.

Inputs: task-local manifest. Outputs: hash readback receipt. Effects: reads source
and writes the receipt only; no project execution, credentials or corpus reads.
"""
import hashlib
import json
from pathlib import Path

root = Path("/home/kasm-user/work/message-editor-01a1d85b")
expected = json.loads((root / "final-source-hashes.json").read_text(encoding="utf-8-sig"))
results = []
for item in expected:
    actual = hashlib.sha256((root / item["path"]).read_bytes()).hexdigest()
    results.append({"path": item["path"], "sha256": actual, "matches": actual == item["sha256"]})
receipt = {"base_revision": "8b0fe202c829bfc60bc11a156aa291731d923343", "files": results,
           "all_match": all(item["matches"] for item in results)}
(root / "source-verification.json").write_text(json.dumps(receipt, indent=2))
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt["all_match"] else 1)
