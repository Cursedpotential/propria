"""Validate existing Drive triage metadata exports and render discovery candidates.

No provider access, payload reading, catalog mutation, or index publication.
Run on the authorized server against already acquired metadata-only export parts.
"""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

MAX_MANIFEST = 2 * 1024 * 1024
MAX_PART = 16 * 1024 * 1024
MAX_LINE = 128 * 1024
MAX_PARTS = 1000
MAX_ROWS = 2_000_000
PART = re.compile(r"drive_triage_(index|bundles)_[0-9]{8}_[0-9]{4}_part_[0-9]+[.]ndjson")
NATIVE = re.compile(r"[A-Za-z0-9_-]{10,256}")
FIELDS = frozenset(("native_id", "filename", "account", "mime_type", "size", "modified_time",
                    "created_time", "parent_ids", "folder_path", "md5"))


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(compact(value).encode()).hexdigest()


def file_json(path, limit=MAX_MANIFEST):
    with path.open("rb") as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Metadata control file exceeds size limit")
    return json.loads(data), hashlib.sha256(data).hexdigest()


def checked_manifest(path):
    """Return only recognized, bounded parts; bundle data are accounted for but not files."""
    manifest, sha = file_json(path)
    sheet = manifest["source_spreadsheet_id"]
    if not isinstance(sheet, str) or not NATIVE.fullmatch(sheet):
        raise ValueError("Invalid source spreadsheet ID")
    when = datetime.fromisoformat(manifest["exported_at"])
    if when.utcoffset() is None:
        raise ValueError("Manifest timestamp requires an offset")
    files = manifest["files"]
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_PARTS:
        raise ValueError("Invalid manifest part list")
    seen_ids, seen_names, index, bundles = set(), set(), [], []
    for row in files:
        name, native = row["name"], row["file_id"]
        match = PART.fullmatch(name) if isinstance(name, str) else None
        if not match or not isinstance(native, str) or not NATIVE.fullmatch(native):
            raise ValueError("Invalid manifest part name or ID")
        if name in seen_names or native in seen_ids:
            raise ValueError("Duplicate manifest part identity")
        seen_names.add(name)
        seen_ids.add(native)
        if type(row["line_count"]) is not int or not 0 <= row["line_count"] <= MAX_ROWS:
            raise ValueError("Invalid part row count")
        if type(row["bytes"]) is not int or not 0 <= row["bytes"] <= MAX_PART:
            raise ValueError("Invalid manifest part size")
        (index if match[1] == "index" else bundles).append(row)
    total = manifest["total_index_rows_exported"]
    if type(total) is not int or not 0 < total <= MAX_ROWS or sum(x["line_count"] for x in index) != total:
        raise ValueError("Manifest index-row count mismatch")
    return manifest, sha, index, bundles


def parse_mapping(path):
    """Require explicit field names; never infer account or authority from a name."""
    fields, _ = file_json(path)
    if not isinstance(fields, dict) or set(fields) - FIELDS or not {"native_id", "filename"} <= fields.keys():
        raise ValueError("Mapping requires native_id and filename with recognized optional metadata fields")
    if not all(isinstance(v, str) and 0 < len(v) <= 128 for v in fields.values()):
        raise ValueError("Each mapping value must be a literal top-level JSON key")
    if len(set(fields.values())) != len(fields):
        raise ValueError("Mapping must not assign one field to multiple meanings")
    return fields


def part_lines(path):
    """Bound file size and individual records; do not follow local symlinks."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_PART:
        raise ValueError("Missing, linked or oversized metadata part")
    with path.open("rb") as source:
        while data := source.readline(MAX_LINE + 1):
            if len(data) > MAX_LINE:
                raise ValueError("Metadata record exceeds size limit")
            yield data


def part_rows(directory, part, provider_receipts, audits):
    """Verify immutable export metadata bytes and count; allow differing manifest sizes only with a strong readback."""
    path = directory / part["name"]
    sha, count, actual = hashlib.sha256(), 0, 0
    for line in part_lines(path):
        count += 1
        actual += len(line)
        sha.update(line)
        item = json.loads(line)
        if not isinstance(item, dict):
            raise ValueError("Metadata part records must be JSON objects")
        yield count, item
    if count != part["line_count"]:
        raise ValueError("Metadata part row count mismatch")
    receipt = (provider_receipts or {}).get(part["file_id"])
    if receipt is not None:
        if not isinstance(receipt, dict) or receipt.get("size") != actual or receipt.get("sha256") != sha.hexdigest():
            raise ValueError("Provider receipt did not match downloaded metadata part bytes")
    if actual != part["bytes"] and receipt is None:
        raise ValueError("Manifest byte count differs; server-side exact provider size+SHA256 receipt required")
    audits.append({"part_file_id": part["file_id"], "actual_bytes": actual, "rows": count,
                   "manifest_bytes_match": actual == part["bytes"], "supplied_provider_receipt_matches": receipt is not None})


def normalize(row, fields, manifest, authorized_accounts):
    """Produce only file metadata; unverified accounts and roots remain unassigned."""
    values = {k: row.get(v) for k, v in fields.items()}
    native, name = values.get("native_id"), values.get("filename")
    if not isinstance(native, str) or not NATIVE.fullmatch(native) or not isinstance(name, str) or not name or len(name) > 4096:
        raise ValueError("Metadata row lacks valid mapped file identity")
    source_account = values.pop("account", None)
    account = source_account if isinstance(source_account, str) and source_account in authorized_accounts else None
    # Source account is not current root authorization; a result requires a separate current provider check.
    scope = ["account", account] if account else ["export", manifest["source_spreadsheet_id"]]
    result = {"kind": "discovery_candidate", "candidate_id": digest(["gdrive", scope, native]),
              "provider": "gdrive", "source_account": account, "account_verified": False,
              "root": None, "native_version": None, "catalog_complete": False,
              "requires_current_provider_resolution": True, "availability": "unknown",
              "match": "name", "native_id": native, "filename": name,
              "observed_at": manifest["exported_at"]}
    for key in ("mime_type", "modified_time", "created_time", "folder_path"):
        v = values.get(key)
        if isinstance(v, str) and 0 < len(v) <= 4096:
            result[key] = v
    size = values.get("size")
    if type(size) is int and 0 <= size < 2**63:
        result["size"] = size
    md5 = values.get("md5")
    if isinstance(md5, str) and re.fullmatch(r"[0-9A-Fa-f]{32}", md5):
        result["reported_md5"] = md5.lower()  # metadata only; not a verified content digest
    parents = values.get("parent_ids")
    if isinstance(parents, list) and len(parents) <= 100 and all(isinstance(p, str) and NATIVE.fullmatch(p) for p in parents):
        result["reported_parent_ids"] = parents
    elif isinstance(parents, str) and len(parents) <= 4096:
        result["reported_parent_ids"] = parents
    return result


def preview(manifest_path, directory, mapping_path, *, receipts_path=None, accounts=(), output=sys.stdout, temp_dir=None):
    """Bound memory with a temporary SQLite dedup spool; print only after all rows validate."""
    manifest, sha, index, bundles = checked_manifest(manifest_path)
    fields = parse_mapping(mapping_path)
    receipts = file_json(receipts_path)[0] if receipts_path else {}
    if not isinstance(receipts, dict):
        raise ValueError("Provider receipts must be keyed by immutable part file ID")
    with tempfile.TemporaryDirectory(prefix="drive-triage-discovery-", dir=temp_dir) as scratch:
        with sqlite3.connect(Path(scratch) / "preview.sqlite3") as spool:
            spool.execute("CREATE TABLE candidates (id TEXT, fingerprint TEXT, data TEXT, first_source TEXT, last_source TEXT, n INTEGER, PRIMARY KEY(id,fingerprint))")
            count = 0
            audits = []
            for part in index:
                for number, row in part_rows(directory, part, receipts, audits):
                    candidate = normalize(row, fields, manifest, frozenset(accounts))
                    ref = compact({"part_file_id": part["file_id"], "part_name": part["name"], "line": number})
                    data = compact(candidate)
                    spool.execute("INSERT INTO candidates VALUES(?,?,?,?,?,1) ON CONFLICT(id,fingerprint) DO UPDATE SET n=n+1,last_source=excluded.last_source",
                                  (candidate["candidate_id"], digest(candidate), data, ref, ref))
                    count += 1
                spool.commit()
            if count != manifest["total_index_rows_exported"]:
                raise ValueError("Export row count differed from manifest")
            identities, groups = spool.execute("SELECT count(DISTINCT id),count(*) FROM candidates").fetchone()
            unknown = spool.execute("SELECT count(DISTINCT id) FROM candidates WHERE json_extract(data, '$.source_account') IS NULL").fetchone()[0]
            conflicts = spool.execute("SELECT count(*) FROM (SELECT id FROM candidates GROUP BY id HAVING count(*)>1)").fetchone()[0]
            for fingerprint, data, first, last, n, variants in spool.execute(
                "SELECT fingerprint,data,first_source,last_source,n,count(*) OVER(PARTITION BY id) "
                "FROM candidates ORDER BY id,fingerprint"):
                row = json.loads(data)
                # A candidate groups variants; the immutable snapshot observation gives each
                # variant its own replay-stable key without inventing a provider revision.
                row["snapshot_observation_id"] = digest([
                    "drive-triage-snapshot-observation-v1", sha, row["candidate_id"], fingerprint,
                ])
                row["source_ref"] = {"manifest_sha256": sha, "source_spreadsheet_id": manifest["source_spreadsheet_id"],
                                     "first": json.loads(first), "last": json.loads(last), "observations": n}
                row["conflicting_metadata"] = variants > 1
                print(compact(row), file=output)
            receipt = {"kind":"summary", "catalog_complete":False, "publication":False, "metadata_only":True,
                       "source_rows":count, "candidate_identities":identities, "metadata_variants":groups,
                       "repeated_rows":count-groups, "conflicting_identities":conflicts,
                       "unknown_account_identities":unknown, "bundle_parts_not_file_rows":len(bundles),
                       "manifest_sha256":sha, "parts_validated":len(audits),
                       "manifest_byte_mismatches":sum(not a["manifest_bytes_match"] for a in audits),
                       "supplied_provider_receipts_matched":sum(a["supplied_provider_receipt_matches"] for a in audits)}
            print(compact(receipt), file=output)
            return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--parts-dir", type=Path, required=True)
    parser.add_argument("--field-map", type=Path)
    parser.add_argument("--provider-receipts", type=Path)
    parser.add_argument("--account", action="append", default=[])
    parser.add_argument("--temp-dir", type=Path)
    parser.add_argument("--show-schema", action="store_true", help="Print top-level keys from one metadata record only")
    args = parser.parse_args()
    if args.show_schema:
        _, _, parts, _ = checked_manifest(args.manifest)
        first = next(part_lines(args.parts_dir / parts[0]["name"]), None)
        if first is None:
            raise ValueError("First metadata part is empty")
        row = json.loads(first)
        if not isinstance(row, dict):
            raise ValueError("First metadata record is not an object")
        print(compact({"preview_only": True, "keys": sorted(row)}))
    else:
        if not args.field_map:
            parser.error("--field-map is required except in --show-schema mode")
        preview(args.manifest, args.parts_dir, args.field_map, receipts_path=args.provider_receipts,
                accounts=args.account, temp_dir=args.temp_dir)


if __name__ == "__main__":
    main()
