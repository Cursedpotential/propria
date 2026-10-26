"""Compare deployed test bytes with raw Git blobs and report synthetic coverage."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

root = Path(sys.argv[1])
manifest = Path(sys.argv[2])
verified = []
for line in manifest.read_text(encoding="utf-8-sig").splitlines():
    metadata, name = line.split("\t", 1)
    mode, kind, expected = metadata.split()
    assert kind == "blob", (name, kind)
    body = (root / name).read_bytes()
    observed = hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
    assert observed == expected, (name, expected, observed)
    if name.endswith(".py"):
        assert b"\r\n" not in body, name
    verified.append({"path": name, "git_blob": observed, "sha256": hashlib.sha256(body).hexdigest()})

module = root / "modules/Probata/probata"
sys.path.insert(0, str(module))
fixture = runpy.run_path(str(module / "tests/test_semantica_worker_atomicity.py"))
records = fixture["records"].__wrapped__()
batch = fixture["_batch"]
worker = fixture["SemanticaPatternWorker"]()
families = (*fixture["FAMILIES"], "failures")
complete = worker.extract(batch(records))
original = worker._events

def fail_after_events(record):
    result = original(record)
    if record.source_raw_id == "failure":
        raise RuntimeError("injected after _events")
    return result

worker._events = fail_after_events
partial = worker.extract(batch(records))
coverage = {}
for label, result in (("complete", complete), ("event_failure", partial)):
    coverage[label] = {
        "source_count": result.source_count,
        "by_record": {
            record.source_raw_id: {
                family: sum(
                    (item.source_raw_id if family in ("rejections", "failures") else item.provenance.source_raw_id)
                    == record.source_raw_id
                    for item in getattr(result, family)
                )
                for family in families
            }
            for record in records
        },
    }
print(json.dumps({"verified_blob_count": len(verified), "files": verified, "coverage": coverage}, indent=2))
