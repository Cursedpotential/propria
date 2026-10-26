"""Verify the saved Semantica donor correspondence against immutable Git blobs.

Inputs: sibling receipt/API evidence, saved original CRLF files and local Git.
Outputs: a JSON count summary; raises on any source, mode or notice mismatch.
Side effects: none; no network, imports of donor code or service/provider calls.
Pick this for the provenance gate, not runtime or application acceptance.
"""
import hashlib
import json
from pathlib import Path
import subprocess


def git_blob(data):
    """Return Git SHA-1 for exact bytes; no state or network is accessed."""
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verify():
    """Check all recorded donor files and LICENSE using the saved source pin.

    Reads sibling evidence and the recorded local revision; prints counts.
    Has no writes; choose this instead of a runtime test for this notice audit.
    """
    evidence = Path(__file__).resolve().parent
    receipt = json.loads((evidence / "comparison.json").read_text(encoding="utf-8"))
    tree = json.loads((evidence / "upstream-tree.json").read_text(encoding="utf-8"))
    commit = json.loads((evidence / "upstream-commit.json").read_text(encoding="utf-8"))
    assert not tree["truncated"]
    assert commit["sha"] == receipt["upstream_commit"]
    assert tree["sha"] == receipt["upstream_tree"] == commit["commit"]["tree"]["sha"]
    upstream = {item["path"]: item for item in tree["tree"] if item["type"] == "blob"}
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    prefix = receipt["local_prefix"]
    listing = subprocess.check_output(
        ["git", "ls-tree", "-r", receipt["local_commit"], "--", prefix], text=True
    )
    local = {}
    for line in listing.splitlines():
        meta, path = line.split("\t", 1)
        mode, kind, oid = meta.split()
        assert kind == "blob"
        local[path.removeprefix(prefix)] = (mode, oid)
    assert len(local) == len(receipt["files"]) == 615
    exact = normalized = 0
    for row in receipt["files"]:
        source = upstream[row["path"]]
        assert local[row["path"]] == (row["mode"], row["local_blob"])
        assert source["mode"] == row["mode"] and source["sha"] == row["upstream_blob"]
        if row["match"] == "exact":
            assert row["local_blob"] == row["upstream_blob"]
            exact += 1
        else:
            assert row["match"] == "CRLF-to-LF-only"
            raw = (evidence / "upstream-crlf" / row["path"]).read_bytes()
            assert git_blob(raw) == row["upstream_blob"]
            assert hashlib.sha256(raw).hexdigest() == row["upstream_sha256"]
            normalized_bytes = raw.replace(b"\r\n", b"\n")
            assert git_blob(normalized_bytes) == row["local_blob"]
            assert hashlib.sha256(normalized_bytes).hexdigest() == row["local_sha256"]
            assert raw.count(b"\r\n") == row["crlf_count"]
            normalized += 1
    license_bytes = (root / prefix / "LICENSE").read_bytes()
    assert git_blob(license_bytes) == upstream["LICENSE"]["sha"] == receipt["license_blob"]
    assert hashlib.sha256(license_bytes).hexdigest() == receipt["license_sha256"]
    assert (exact, normalized) == (610, 5)
    print(json.dumps({"files": 615, "exact": exact, "CRLF_to_LF_only": normalized,
                      "modes": 615, "license": "exact", "upstream_commit": commit["sha"]}))


if __name__ == "__main__":
    verify()
