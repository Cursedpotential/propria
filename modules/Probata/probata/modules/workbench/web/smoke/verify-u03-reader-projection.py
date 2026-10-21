"""Compare the browser fixture with actual U03 cold-reopen output on synthetic files.

Inputs: U03 module root, synthetic closure, browser JSON fixture. Output: receipt
to stdout. Effects: reads only; never fetches exports, databases or providers.
Choose to prove the cross-language projection rather than a hand-authored shape.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from server.analysis.portable_master.reopen import digest, reopen  # noqa: E402
from server.analysis.portable_master.files import load_context  # noqa: E402

root = Path(sys.argv[2])
expected = digest((root / "manifest.json").read_bytes())
master = reopen(root, expected)
projection = {"manifest": master.manifest, "records": master.records}
browser = Path(sys.argv[3])
assert json.loads(browser.read_text(encoding="utf-8")) == projection
context = load_context(root)
assert context["manifest"] == master.manifest
assert context["units"] == master.records["units"]
assert context["readIssues"] == []
partial = load_context(Path(sys.argv[4]))
assert partial["units"] == master.records["units"]
assert any("Attachment read issue" in issue for issue in partial["readIssues"])
print(json.dumps({"passed": True, "master_id": master.manifest["master_id"],
                  "generation": master.manifest["generation"], "manifest_digest": expected,
                  "fixture_sha256": hashlib.sha256(browser.read_bytes()).hexdigest(),
                  "records": {key: len(value) for key, value in master.records.items()},
                  "assets": len(master.asset_bytes),
                  "load_context_equal": True, "missing_asset_retains_all_units": True,
                  "readIssues": partial["readIssues"],
                  "scope": "Synthetic U03 closure read and browser projection equality; not production transport"}))
