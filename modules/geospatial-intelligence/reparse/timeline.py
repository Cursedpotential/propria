"""Export original Google Timeline JSON into verified, private NDJSON families."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
from google_timeline import (  # noqa: E402
    FAMILIES, KINDS, STATES, decode_source, hash_key, packed, pointer, timeline_rows,
)


def read_source(path):
    blob = path.read_bytes()
    return blob, decode_source(blob)


def resolve(document, address):
    result = document
    if address:
        for token in address[1:].split("/"):
            key = token.replace("~1", "/").replace("~0", "~")
            result = result[int(key)] if isinstance(result, list) else result[key]
    return result


def expected_addresses(document):
    """Independent structural census from original JSON pointers."""
    if isinstance(document, list):
        return {"other": {pointer(i) for i in range(len(document))}}
    keys = {family: set() for family in FAMILIES}
    for k, value in document.items():
        if k == "semanticSegments" and isinstance(value, list):
            for i, segment in enumerate(value):
                keys["segments"].add(pointer(k, i))
                if not isinstance(segment, dict):
                    continue
                keys["children"].update(pointer(k, i, role) for role in KINDS if role in segment)
                path = segment.get("timelinePath")
                if isinstance(path, list):
                    keys["points"].update(pointer(k, i, "timelinePath", j) for j in range(len(path)))
        elif k == "rawSignals" and isinstance(value, list):
            keys["signals"].update(pointer(k, i) for i in range(len(value)))
        elif k == "userLocationProfile":
            keys["profiles"].add(pointer(k))
        elif k not in ("semanticSegments", "rawSignals") and isinstance(value, list) and value:
            keys["other"].update(pointer(k, i) for i in range(len(value)))
        else:
            keys["other"].add(pointer(k))
    return keys


def digest_file(path):
    with path.open("rb") as handle:
        return sha256_chunks(handle)


def sha256_chunks(handle):
    digest = sha256()
    for block in iter(lambda: handle.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def write_extract(source_paths, output, source_locators=None):
    inputs = [path.resolve(strict=True) for path in source_paths]
    if len(set(inputs)) != len(inputs):
        raise ValueError("A source locator was supplied twice")
    locators = source_locators if source_locators is not None else [str(path) for path in inputs]
    if len(locators) != len(inputs) or any(not loc.strip() for loc in locators):
        raise ValueError("Supply exactly one logical locator per input or omit all locators")
    if len(set(locators)) != len(locators):
        raise ValueError("A logical source locator was supplied twice")
    if output.exists():
        raise FileExistsError("Output directory already exists")
    manifest = {"contract": "google-timeline-ledger/1", "sources": [], "artifacts": {}}
    with tempfile.TemporaryDirectory(prefix=".timeline-extract-", dir=output.parent) as tmp:
        stage = Path(tmp) / "output"
        stage.mkdir(mode=0o700)
        counters = {family: Counter() for family in FAMILIES}
        with ExitStack() as stack:
            handles = {
                family: stack.enter_context((stage / (family + ".ndjson")).open("x", encoding="utf-8"))
                for family in (*FAMILIES, "exceptions")
            }
            for path, loc in zip(inputs, locators, strict=True):
                blob, document = read_source(path)
                sha = sha256(blob).hexdigest()
                source = {
                    "source_id": hash_key(loc, sha), "source_locator": loc,
                    "source_sha256": sha, "source_bytes": len(blob), "verification_path": str(path),
                }
                seen = {family: set() for family in FAMILIES}
                for row in timeline_rows(document, source):
                    family = row["family"]
                    address = row["pointer"]
                    if address in seen[family]:
                        raise ValueError("Duplicate row address")
                    seen[family].add(address)
                    handles[family].write(packed(row) + "\n")
                    counters[family][row["status"]] += 1
                    if row["status"] != "accepted":
                        handles["exceptions"].write(packed({
                            key: row[key] for key in ("family", "source_id", "occurrence_id", "pointer", "status", "reasons")
                        }) + "\n")
                source["rows"] = {family: len(addresses) for family, addresses in seen.items()}
                manifest["sources"].append(source)
        for family, counts in counters.items():
            total = counts.total()
            manifest["artifacts"][family] = {
                "path": family + ".ndjson", "sha256": digest_file(stage / (family + ".ndjson")),
                "raw": total, "total": total, **{state: counts[state] for state in STATES},
            }
        manifest["artifacts"]["exceptions"] = {
            "path": "exceptions.ndjson", "sha256": digest_file(stage / "exceptions.ndjson"),
            "index_only": True,
            "total": sum(sum(counts[state] for state in STATES if state != "accepted") for counts in counters.values()),
        }
        (stage / "manifest.json").write_text(packed(manifest) + "\n", encoding="utf-8")
        verify_extract(stage)
        if output.exists():
            raise FileExistsError("Output directory already exists")
        stage.rename(output)
    return manifest


def verify_extract(directory):
    manifest = json.loads((directory / "manifest.json").read_bytes())
    sources = {}
    seen = {}
    actual_ids = set()
    targets = set()
    expected_exceptions = {}
    for source in manifest["sources"]:
        blob, document = read_source(Path(source.get("verification_path", source["source_locator"])))
        if source["source_bytes"] != len(blob) or source["source_sha256"] != sha256(blob).hexdigest():
            raise ValueError("Original byte hash or size changed")
        source_id = hash_key(source["source_locator"], source["source_sha256"])
        if source_id in sources or source_id != source["source_id"]:
            raise ValueError("Source identity mismatch")
        sources[source_id] = source, document, expected_addresses(document)
        seen[source_id] = {family: set() for family in FAMILIES}
    for family in (*FAMILIES, "exceptions"):
        spec = manifest["artifacts"][family]
        path = directory / (family + ".ndjson")
        if spec["path"] != path.name or spec["sha256"] != digest_file(path):
            raise ValueError("Artifact digest or path mismatch")
        counts = Counter()
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                status, address, identity = row["status"], row["pointer"], row["occurrence_id"]
                counts[status] += 1
                if family == "exceptions":
                    if row != expected_exceptions.pop(identity, None):
                        raise ValueError("Exception ledger differs from occurrence rows")
                    continue
                source, document, expected = sources[row["source_id"]]
                family_seen = seen[row["source_id"]][family]
                valid_id = hash_key(source["source_locator"], source["source_sha256"], address)
                if identity in actual_ids or identity != valid_id or address in family_seen:
                    raise ValueError("Occurrence identity mismatch")
                if row["family"] != family or address not in expected.get(family, set()):
                    raise ValueError("Unexpected family or structural pointer")
                if row["source_locator"] != source["source_locator"] or row["source_sha256"] != source["source_sha256"]:
                    raise ValueError("Occurrence source mismatch")
                if packed(resolve(document, address)) != packed(row["raw"]):
                    raise ValueError("Source pointer does not replay to the original raw value")
                if status not in STATES or (status == "accepted") == bool(row["reasons"]):
                    raise ValueError("Occurrence status or reason mismatch")
                if row["parent_occurrence_id"]:
                    targets.add(row["parent_occurrence_id"])
                if status != "accepted":
                    expected_exceptions[identity] = {
                        key: row[key] for key in ("family", "source_id", "occurrence_id", "pointer", "status", "reasons")
                    }
                family_seen.add(address)
                actual_ids.add(identity)
        if counts.total() != spec["total"]:
            raise ValueError("Manifest total differs from the artifact")
        if family != "exceptions" and (
            spec["raw"] != counts.total() or any(counts[status] != spec[status] for status in STATES)
        ):
            raise ValueError("Manifest outcome counts differ from the artifact")
    if expected_exceptions or targets - actual_ids:
        raise ValueError("Missing exception or occurrence parent")
    for source_id, (source, _, expected) in sources.items():
        for family, addresses in seen[source_id].items():
            if addresses != expected.get(family, set()) or len(addresses) != source["rows"][family]:
                raise ValueError("Structural source census differs from written occurrences")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    extract = sub.add_parser("extract")
    extract.add_argument("--out", type=Path, required=True)
    extract.add_argument("--locator", action="append", help="stable source locator, in input order; kept apart from verification path")
    extract.add_argument("originals", nargs="+", type=Path)
    verifier = sub.add_parser("verify")
    verifier.add_argument("directory", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    manifest = (
        write_extract(args.originals, args.out, args.locator) if args.command == "extract" else verify_extract(args.directory)
    )
    print(packed({
        "contract": manifest["contract"], "verified": True,
        "sources": len(manifest["sources"]),
        "rows": {name: spec["total"] for name, spec in manifest["artifacts"].items()},
    }))


if __name__ == "__main__":
    main()
