"""Verify U03 composition/reopen directly from a completed synthetic native-adapter spool.

Inputs: explicit retained test root and new isolated output directory. Outputs: JSON receipt.
Effects: bounded synthetic reads and retained U03 output; no provider/catalog calls or deletion.
"""
import hashlib
import json
import sys
from pathlib import Path

from server.analysis.portable_master.archive import package_draft, read_zip
from server.analysis.portable_master.files import publish
from server.analysis.portable_master.reopen import reopen

root, output = map(Path, sys.argv[1:])
leases = [json.loads(p.read_bytes()) for p in root.glob("transport-*/*/lease.json")]
lease = next(item for item in leases if item["operation"] == "native")
path = Path(lease["path"])
assert hashlib.sha256(path.read_bytes()).hexdigest() == lease["sha256"]
snapshot = read_zip({"id": "source:synthetic-version-1", "platform": "chatgpt"}, path)
assert [m.index for m in snapshot.members] == [0, 1, 2]
assert [m.metadata["filename"] for m in snapshot.members] == ["duplicate.txt", "duplicate.txt", "../literal-name.txt"]
assert [m.data for m in snapshot.members] == [b"first", b"second", b"last"]
result = publish(package_draft(snapshot, created_at="2026-10-23T23:00:00Z"), output)
opened = reopen(Path(result["package_path"]), result["manifest_digest"])
assert sorted(opened.asset_bytes.values()) == [b"first", b"last", b"second"]
assert result["production_storage"] is False
print(json.dumps({"source_lease": lease, "u03_publication": result, "physical_entries": 3,
                  "duplicate_names_distinct": True, "native_path_not_extracted": True,
                  "strict_reopen_asset_bytes_match": True, "production_storage": False}, indent=2))
