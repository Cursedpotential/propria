"""Preserve a Takeout ZIP set and reconstruct one adjacent extracted tree on B2.

When to use: A reviewed, numbered Google Takeout ZIP set needs untouched ZIP copies,
one merged Extracted/Takeout tree, evidence sidecars, and optional older-extraction hold copies.
Inputs: A JSON job file or command flags supplying B2 bucket and native rclone remote, exact ZIP
prefix, export timestamp, destination parent, work directory, and credentials env file. Command
flags override job-file values. Optional pinned full-hash receipt avoids
rehashing original ZIPs. Optional labeled legacy prefixes stage old extractions separately.
Outputs: a takeout-<timestamp> group with Original ZIPs, Extracted, and Quarantine; a separate
Existing extracted - review sibling when requested; resumable receipts and ZIP hash sidecars.
Side effects: additive B2 writes and VPS receipt files. Neither originals nor old extractions
are removed. Extraction reads each member by native source file ID, checks ZIP CRC before
upload, and does not create individual member hash reports yet.
Choose plan before writes; choose all for a reviewed end-to-end run, or individual phases
for bounded execution. Use --max-members for a small live extraction pilot.

Skill workflow:
1. Select only one exact export timestamp and source prefix. Keep other accounts and
   export timestamps in separate groups. Run --phase plan and inspect its part/member counts.
2. Run --phase all with the same arguments after confirming the plan. The grouped ZIP copies
   receive full-body SHA1/SHA256/MD5 readback against pinned originals before extraction.
3. If an older extracted root has been identified, add --legacy-source LABEL=PREFIX and run
   --phase stage-legacy. That copies it to the sibling Existing extracted - review and verifies bytes;
   it does not merge it into the rebuilt extraction or remove its old location.
4. Inspect extraction-summary.json and quarantine markers. Quarantined members remain
   recoverable from the untouched ZIPs. Never call a partial run complete.

Repository tool: modules/Consignatio/casebible/tools/takeout_bundle_restore.py.
Run python takeout_bundle_restore.py --help for exact flags. The operator supplies all
paths, source prefixes, account scope, and credentials at invocation; no export is baked in.
For repeated phases, put the same named options in a JSON job file, then invoke
python takeout_bundle_restore.py --job-file "$TAKEOUT_JOB_JSON" --phase plan
and later use --phase copy-zips or --phase extract with that same job file. The job
file contains only the credentials file path, never credential values. All cloud
writes remain held until the Go/Temporal orchestration route is ready.

Example job.json (replace each value for the exact reviewed export):
{"bucket":"YOUR_BUCKET","rclone_remote":"YOUR_REMOTE",
 "zip_prefix":"EXACT_EXISTING_ZIP_PREFIX","export_stamp":"YYYYMMDDTHHMMSSZ",
 "dest_parent":"REVIEWED_DESTINATION_PARENT","workdir":"RECEIPT_DIRECTORY",
 "credentials_env":"CREDENTIALS_FILE_PATH"}

Reusable command shape (replace the variables with reviewed values):
python takeout_bundle_restore.py --phase all --bucket "$B2_BUCKET" \
  --rclone-remote "$B2_REMOTE" --zip-prefix "$EXACT_ZIP_PREFIX" \
  --export-stamp "$EXPORT_STAMP" --dest-parent "$DEST_PARENT" \
  --workdir "$RECEIPT_DIR" --credentials-env "$B2_CREDENTIALS_ENV"
Add --verified-manifest FILE --verified-manifest-sha256 SHA when full ZIP hashes
were already proven. Add --legacy-source LABEL=PREFIX only for an exact reviewed root.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any
import zipfile
import zlib

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from botocore.exceptions import ClientError
import requests


def utc_now() -> str:
    """Return a UTC receipt timestamp; no external side effect."""
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    """Hash one local receipt without loading it into memory; input path, output digest."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_once(path: Path, value: Any) -> None:
    """Create an immutable JSON receipt; input path/value, output file, no overwrite."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def credentials(path: Path) -> tuple[str, str]:
    """Read only the two B2 keys from a named env file; never emit secret values."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"\s*(?:export\s+)?(RCLONE_CONFIG_B2_(?:ACCOUNT|KEY))\s*=\s*(.*?)\s*", line)
        if match:
            values[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    return values["RCLONE_CONFIG_B2_ACCOUNT"], values["RCLONE_CONFIG_B2_KEY"]


class B2:
    """Access B2 native version-pinned downloads and S3-compatible additive uploads."""

    def __init__(self, credentials_file: Path, bucket: str) -> None:
        """Authorize once; inputs credential path/bucket, output clients, no data mutation."""
        account, key = credentials(credentials_file)
        self.account, self.key = account, key
        self.http = requests.Session()
        self._authorize()
        self.bucket = bucket
        self.s3 = boto3.client(
            "s3", endpoint_url=self.s3_url,
            aws_access_key_id=account, aws_secret_access_key=key,
            config=Config(signature_version="s3v4", retries={"max_attempts": 4}),
        )

    def _authorize(self) -> None:
        """Refresh a native download token for a long-running finite extraction."""
        reply = requests.get(
            "https://api.backblazeb2.com/b2api/v3/b2_authorize_account",
            auth=(self.account, self.key), timeout=45,
        )
        reply.raise_for_status()
        auth = reply.json()
        storage = auth["apiInfo"]["storageApi"]
        self.token = auth["authorizationToken"]
        self.download_url = storage["downloadUrl"].rstrip("/")
        self.s3_url = storage["s3ApiUrl"]

    def range(self, file_id: str, total: int, start: int, length: int) -> bytes:
        """Read exact bytes from one native file ID; reject changed version or ignored Range."""
        end = start + length - 1
        response = self.http.get(
            self.download_url + "/b2api/v3/b2_download_file_by_id",
            params={"fileId": file_id},
            headers={"Authorization": self.token, "Range": f"bytes={start}-{end}"},
            timeout=120,
        )
        if response.status_code == 401:
            self._authorize()
            response = self.http.get(
                self.download_url + "/b2api/v3/b2_download_file_by_id",
                params={"fileId": file_id},
                headers={"Authorization": self.token, "Range": f"bytes={start}-{end}"},
                timeout=120,
            )
        response.raise_for_status()
        if (response.status_code != 206 or len(response.content) != length
                or response.headers.get("X-Bz-File-Id") != file_id
                or response.headers.get("Content-Range") != f"bytes {start}-{end}/{total}"):
            raise ValueError("version_pinned_range_response_differs")
        return response.content

    def full_hashes(self, file_id: str, total: int) -> dict[str, Any]:
        """Read every byte of one pinned ZIP and return size, SHA1, SHA256, and MD5."""
        hashes = {name: hashlib.new(name) for name in ("sha1", "sha256", "md5")}
        for start in range(0, total, 16 * 1024 * 1024):
            data = self.range(file_id, total, start, min(16 * 1024 * 1024, total - start))
            for digest in hashes.values():
                digest.update(data)
        return {"size": total, **{name: digest.hexdigest() for name, digest in hashes.items()}}

    def head(self, key: str) -> dict[str, Any] | None:
        """Read destination metadata for one exact key; return None only for a missing key."""
        try:
            return self.s3.head_object(Bucket=self.bucket, Key=key)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code in {"404", "NoSuchKey", "NotFound"}:
                return None
            raise

    def upload_json_once(self, key: str, value: Any) -> None:
        """Write a small evidence JSON object once, comparing bytes if it already exists."""
        body = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
        prior = self.head(key)
        if prior is not None:
            existing = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
            if existing != body:
                raise ValueError("existing_evidence_sidecar_differs:" + key)
            return
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=body, ContentType="application/json")
        got = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        if got != body:
            raise ValueError("evidence_sidecar_readback_differs:" + key)


class PinnedZip(io.RawIOBase):
    """Expose one immutable B2 native file ID as a seekable ZIP input."""

    def __init__(self, b2: B2, file_id: str, size: int) -> None:
        """Pin a ZIP native ID and byte size; output seekable reader state."""
        self.b2, self.file_id, self.size, self.position = b2, file_id, size, 0

    def readable(self) -> bool:
        """Return true for the read-only stream protocol."""
        return True

    def seekable(self) -> bool:
        """Return true because native ranged reads support random access."""
        return True

    def tell(self) -> int:
        """Return the current uncompressed ZIP-object byte offset."""
        return self.position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        """Move within the pinned ZIP; input offset/origin, output bounded position."""
        base = (0, self.position, self.size)[whence]
        self.position = max(0, min(self.size, base + offset))
        return self.position

    def read(self, size: int = -1) -> bytes:
        """Read an exact native-version range; input length, output bytes."""
        if size is None or size < 0:
            size = self.size - self.position
        size = min(size, self.size - self.position)
        if size <= 0:
            return b""
        data = self.b2.range(self.file_id, self.size, self.position, size)
        self.position += len(data)
        return data


def member_key(name: str) -> str:
    """Validate a Takeout member path and return its exact relative object key."""
    if "\\" in name or "\x00" in name or name.startswith("/"):
        raise ValueError("unsafe_member_path")
    parts = PurePosixPath(name).parts
    if len(parts) < 2 or parts[0] != "Takeout" or any(part in {".", ".."} for part in name.split("/")):
        raise ValueError("unsafe_or_non_takeout_member_path")
    if any(part.endswith(":") for part in parts):
        raise ValueError("drive_like_member_path")
    if name != "/".join(parts):
        raise ValueError("noncanonical_member_path")
    return "/".join(parts)


def select_parts(rows: list[dict[str, Any]], stamp: str) -> list[dict[str, Any]]:
    """Select one exact numbered export and reject missing, duplicate, or mangled parts."""
    pattern = re.compile(rf"takeout-{re.escape(stamp)}-([0-9]{{3}})\.zip", re.IGNORECASE)
    selected: dict[int, dict[str, Any]] = {}
    for row in rows:
        match = pattern.fullmatch(row["Name"])
        if match:
            number = int(match.group(1))
            if number in selected or not row.get("ID") or row.get("Size", 0) <= 0:
                raise ValueError("duplicate_or_versionless_part")
            selected[number] = row
    if not selected or sorted(selected) != list(range(1, max(selected) + 1)):
        raise ValueError("incomplete_numbered_export")
    return [selected[number] for number in sorted(selected)]


def rclone_json(prefix: str, bucket: str, remote: str) -> list[dict[str, Any]]:
    """List one exact B2 prefix with native IDs; input prefix/bucket/remote, output rows."""
    run = subprocess.run(
        ["rclone", "lsjson", f"{remote}:{bucket}/{prefix}", "--files-only", "--hash"],
        capture_output=True, text=True, check=True,
    )
    return json.loads(run.stdout)


def load_trusted_hashes(path: Path | None, expected_sha256: str | None) -> dict[str, dict[str, Any]]:
    """Read an optional full-body verification receipt, pinned by its SHA256."""
    if path is None:
        return {}
    if not expected_sha256 or sha256_file(path) != expected_sha256:
        raise ValueError("verified_manifest_sha256_missing_or_wrong")
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    result = {}
    for row in rows:
        name = PurePosixPath(row["b2_key"]).name
        if row["status"] != "verified_full_body" or name in result:
            raise ValueError("unverified_or_duplicate_manifest_row")
        result[name] = row
    return result


def plan_members(b2: B2, parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """List all ZIP directories by pinned native ID and reject collisions/unsafe paths."""
    seen: set[str] = set()
    result = []
    for part in parts:
        with zipfile.ZipFile(PinnedZip(b2, part["ID"], part["Size"])) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                key = member_key(info.filename)
                if key in seen or ((info.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError("duplicate_or_symlink_member:" + key)
                seen.add(key)
                result.append({"part": part["Name"], "member": info.filename,
                               "size": info.file_size, "crc32": info.CRC})
    return result


def run_rclone_copy(source: str, destination: str, names: list[str], work: Path) -> None:
    """Copy only named objects additively and retain exact transfer diagnostics."""
    files = work / "zip-files-from.txt"
    if not files.exists():
        files.write_text("\n".join(names) + "\n", encoding="utf-8")
    elif files.read_text(encoding="utf-8").splitlines() != names:
        raise ValueError("existing_files_from_differs")
    run = subprocess.run(
        ["rclone", "copy", source, destination, "--files-from", str(files),
         "--immutable", "--size-only", "--transfers", "2", "--checkers", "4"],
        capture_output=True, text=True,
    )
    (work / "zip-copy.stderr").write_text(run.stderr[-4000:], encoding="utf-8")
    if run.returncode:
        raise RuntimeError("grouped_zip_copy_failed; see zip-copy.stderr")


def stage_legacy(remote: str, bucket: str, group: str,
                 specifications: list[str], work: Path) -> list[dict[str, str]]:
    """Copy exact older extracted roots into separate hold folders and full-byte-check them."""
    results = []
    for specification in specifications:
        if "=" not in specification:
            raise ValueError("legacy_source_requires_LABEL=PREFIX")
        label, prefix = specification.split("=", 1)
        prefix = prefix.strip("/")
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", label)
                or not prefix or prefix.startswith(group + "/") or group.startswith(prefix + "/")):
            raise ValueError("unsafe_legacy_label_or_prefix")
        destination = group.rsplit("/", 1)[0] + "/Existing extracted - review/" + label
        source_remote = f"{remote}:{bucket}/{prefix}"
        destination_remote = f"{remote}:{bucket}/{destination}"
        copied = subprocess.run(
            ["rclone", "copy", source_remote, destination_remote,
             "--immutable", "--size-only", "--transfers", "2", "--checkers", "4"],
            capture_output=True, text=True,
        )
        if copied.returncode:
            raise RuntimeError("legacy_copy_failed:" + label + ":" + copied.stderr[-400:])
        checked = subprocess.run(
            ["rclone", "check", source_remote, destination_remote,
             "--download", "--one-way", "--checkers", "4"],
            capture_output=True, text=True,
        )
        if checked.returncode:
            raise RuntimeError("legacy_full_byte_check_failed:" + label + ":" + checked.stderr[-400:])
        result = {"label": label, "source_prefix": prefix,
                  "review_hold_prefix": destination, "byte_check": "passed",
                  "source_retained": "true"}
        receipt = work / ("legacy-" + label + ".json")
        if receipt.exists():
            old = json.loads(receipt.read_text(encoding="utf-8"))
            if any(old[k] != result[k] for k in result):
                raise ValueError("legacy_receipt_scope_differs")
        else:
            write_once(receipt, result)
        results.append(result)
    return results


def extract_member(b2: B2, archive: zipfile.ZipFile, info: zipfile.ZipInfo,
                   destination: str, part: dict[str, Any], quarantine: str) -> dict[str, Any]:
    """CRC-check then stream one member to B2; quarantine a failed member reference."""
    key = destination.rstrip("/") + "/" + member_key(info.filename)
    metadata = {"source-zip-id": part["ID"], "source-zip-name": part["Name"],
                "zip-crc32": f"{info.CRC:08x}"}
    try:
        existing = b2.head(key)
        if existing is not None:
            if existing["ContentLength"] != info.file_size or any(
                existing.get("Metadata", {}).get(k) != v for k, v in metadata.items()
            ):
                raise ValueError("existing_extracted_object_conflicts")
            return {"status": "already_present", "key": key, "size": info.file_size,
                    "crc32": info.CRC, "part": part["Name"]}
        count = crc = 0
        with archive.open(info) as member:
            for block in iter(lambda: member.read(1024 * 1024), b""):
                count += len(block)
                crc = zlib.crc32(block, crc)
        if count != info.file_size or crc != info.CRC:
            raise ValueError("member_size_or_crc_differs")
        with archive.open(info) as member:
            b2.s3.upload_fileobj(
                member, b2.bucket, key,
                ExtraArgs={"Metadata": metadata, "ContentType": "application/octet-stream"},
                Config=TransferConfig(
                    multipart_threshold=32 * 1024 * 1024,
                    multipart_chunksize=16 * 1024 * 1024,
                    max_concurrency=1,
                ),
            )
        head = b2.head(key)
        if not head or head["ContentLength"] != info.file_size or any(
            head.get("Metadata", {}).get(k) != v for k, v in metadata.items()
        ):
            raise ValueError("uploaded_extracted_object_head_differs")
        return {"status": "uploaded_crc_validated", "key": key,
                "size": count, "crc32": crc, "part": part["Name"]}
    except (zipfile.BadZipFile, ValueError) as exc:
        marker = {"schema": "propria.takeout-member-quarantine.v1",
                  "source_zip": part["Name"], "source_native_id": part["ID"],
                  "member": info.filename, "expected_size": info.file_size,
                  "expected_crc32": info.CRC, "destination_key": key,
                  "error_type": type(exc).__name__, "error": str(exc)[:300],
                  "source_archive_retained": True}
        marker_key = quarantine.rstrip("/") + "/" + hashlib.sha256(
            (part["ID"] + "\0" + info.filename).encode()
        ).hexdigest() + ".json"
        b2.upload_json_once(marker_key, marker)
        return {"status": "quarantined", "key": key, "part": part["Name"],
                "member": info.filename, "quarantine_marker": marker_key,
                "error": type(exc).__name__}


def args(argv: list[str] | None = None) -> argparse.Namespace:
    """Merge a JSON job file and explicit flags; return validated run inputs without writes."""
    bootstrap = argparse.ArgumentParser(add_help=False)
    bootstrap.add_argument("--job-file", type=Path)
    job_path = bootstrap.parse_known_args(argv)[0].job_file
    defaults: dict[str, Any] = {}
    if job_path is not None:
        loaded = json.loads(job_path.read_text(encoding="utf-8"))
        allowed = {"bucket", "rclone_remote", "zip_prefix", "export_stamp", "dest_parent",
                   "workdir", "credentials_env", "verified_manifest",
                   "verified_manifest_sha256", "legacy_source", "phase", "max_members"}
        if not isinstance(loaded, dict) or set(loaded) - allowed:
            raise ValueError("invalid_job_file_keys")
        for key, value in loaded.items():
            if key in {"workdir", "credentials_env", "verified_manifest"}:
                if not isinstance(value, str) or not value:
                    raise ValueError("invalid_job_file_path:" + key)
                defaults[key] = Path(value)
            elif key == "legacy_source":
                if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                    raise ValueError("invalid_job_file_legacy_source")
                defaults[key] = value
            elif key == "max_members":
                if type(value) is not int:
                    raise ValueError("invalid_job_file_max_members")
                defaults[key] = value
            else:
                if not isinstance(value, str) or not value:
                    raise ValueError("invalid_job_file_value:" + key)
                defaults[key] = value
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--job-file", type=Path, help="JSON object with the named options below")
    parser.add_argument("--bucket", help="Destination B2 bucket")
    parser.add_argument("--rclone-remote", help="Configured native B2 rclone remote name")
    parser.add_argument("--zip-prefix", help="Existing B2 prefix holding one export's numbered ZIPs")
    parser.add_argument("--export-stamp", help="Timestamp from takeout-YYYYMMDDTHHMMSSZ-NNN.zip")
    parser.add_argument("--dest-parent", help="B2 parent for the new export group")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--credentials-env", type=Path)
    parser.add_argument("--verified-manifest", type=Path)
    parser.add_argument("--verified-manifest-sha256")
    parser.add_argument("--legacy-source", action="append", default=[], help="Optional LABEL=exact_B2_prefix")
    parser.add_argument("--phase", choices=("plan", "copy-zips", "extract", "stage-legacy", "all"))
    parser.add_argument("--max-members", type=int, default=0, help="Bounded extraction pilot; zero means all")
    parser.set_defaults(**defaults)
    parsed = parser.parse_args(argv)
    missing = [name for name in ("bucket", "rclone_remote", "zip_prefix", "export_stamp",
                                 "dest_parent", "workdir", "credentials_env", "phase")
               if not getattr(parsed, name)]
    if missing:
        parser.error("missing required job values: " + ", ".join(missing))
    return parsed


def main() -> None:
    """Run a resumable plan, ZIP copy/hash report, or merged extraction phase."""
    opt = args()
    if opt.phase == "all":
        phases = ["plan", "copy-zips", "extract"]
        if opt.legacy_source:
            phases.append("stage-legacy")
        for phase in phases:
            command = [sys.executable, "-B", str(Path(__file__).resolve()),
                       *sys.argv[1:], "--phase", phase]
            subprocess.run(command, check=True)
        return
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", opt.export_stamp):
        raise ValueError("export_stamp_format")
    if opt.max_members < 0:
        raise ValueError("max_members_negative")
    source = opt.zip_prefix.strip("/")
    parent = opt.dest_parent.strip("/")
    if not source or not parent or parent == source or parent.startswith(source + "/"):
        raise ValueError("invalid_or_nested_destination")
    group = parent + "/takeout-" + opt.export_stamp
    zips = group + "/Original ZIPs"
    extracted = group + "/Extracted"
    quarantine = group + "/Quarantine"
    opt.workdir.mkdir(parents=True, exist_ok=True)
    b2 = B2(opt.credentials_env, opt.bucket)
    parts = select_parts(rclone_json(source, opt.bucket, opt.rclone_remote), opt.export_stamp)
    trusted = load_trusted_hashes(opt.verified_manifest, opt.verified_manifest_sha256)
    if trusted and set(trusted) != {p["Name"] for p in parts}:
        raise ValueError("trusted_manifest_part_set_differs")
    for part in parts:
        if trusted:
            row = trusted[part["Name"]]
            if (row["b2_version"]["fileId"] != part["ID"]
                    or row["size"] != part["Size"]
                    or row["b2_key"] != source + "/" + part["Name"]):
                raise ValueError("trusted_manifest_source_version_differs")
    plan = {"schema": "propria.takeout-restoration-plan.v1", "at": utc_now(),
            "bucket": opt.bucket, "source_prefix": source, "export_stamp": opt.export_stamp,
            "group_prefix": group, "zip_prefix": zips, "extracted_prefix": extracted,
            "quarantine_prefix": quarantine,
            "parts": [{"name": p["Name"], "bytes": p["Size"], "native_id": p["ID"]} for p in parts]}
    plan_path = opt.workdir / "plan.json"
    if not plan_path.exists():
        write_once(plan_path, plan)
    else:
        old = json.loads(plan_path.read_text(encoding="utf-8"))
        for field in ("bucket", "source_prefix", "export_stamp", "group_prefix", "parts"):
            if old[field] != plan[field]:
                raise ValueError("saved_plan_source_or_destination_changed")
    if opt.phase == "plan":
        members = plan_members(b2, parts)
        if not (opt.workdir / "members.json").exists():
            write_once(opt.workdir / "members.json", members)
        print(json.dumps({"phase": "plan", "parts": len(parts), "members": len(members),
                          "zip_bytes": sum(p["Size"] for p in parts), "group": group}))
        return
    if opt.phase == "stage-legacy":
        if not opt.legacy_source:
            raise ValueError("stage_legacy_requires_source")
        results = stage_legacy(opt.rclone_remote, opt.bucket, group,
                               opt.legacy_source, opt.workdir)
        print(json.dumps({"phase": "stage-legacy", "review_holds_verified": len(results),
                          "sources_retained": True}))
        return
    if not (opt.workdir / "members.json").exists():
        raise ValueError("run_plan_first")
    members = json.loads((opt.workdir / "members.json").read_text(encoding="utf-8"))
    if opt.phase == "copy-zips":
        completed_copy = opt.workdir / "zip-copy-verified.json"
        if completed_copy.exists():
            report = json.loads(completed_copy.read_text(encoding="utf-8"))
            if report["group"] != group or report["parts"] != len(parts):
                raise ValueError("saved_zip_copy_scope_differs")
            print(json.dumps({"phase": "copy-zips", "already_verified": True,
                              "parts": len(parts), "group": group}))
            return
        evidence: list[dict[str, Any]] = []
        for part in parts:
            row = trusted.get(part["Name"])
            hashes = row["observed"] if row else b2.full_hashes(part["ID"], part["Size"])
            if hashes["size"] != part["Size"]:
                raise ValueError("source_zip_size_differs")
            evidence.append({"schema": "propria.zip-evidence-sidecar.v1",
                             "original_key": source + "/" + part["Name"],
                             "original_native_id": part["ID"], "bytes": part["Size"],
                             "full_body_hashes": hashes,
                             "zip_member_count": sum(m["part"] == part["Name"] for m in members),
                             "source_receipt_sha256": sha256_file(opt.verified_manifest) if row else None,
                             "individual_member_full_hashes": "deferred"})
        run_rclone_copy(f"{opt.rclone_remote}:{opt.bucket}/{source}",
                        f"{opt.rclone_remote}:{opt.bucket}/{zips}",
                        [p["Name"] for p in parts], opt.workdir)
        copies = select_parts(rclone_json(zips, opt.bucket, opt.rclone_remote), opt.export_stamp)
        if len(copies) != len(parts):
            raise ValueError("grouped_zip_count_differs")
        for source_part, copy, sidecar in zip(parts, copies, evidence, strict=True):
            if source_part["Name"] != copy["Name"] or source_part["Size"] != copy["Size"]:
                raise ValueError("grouped_zip_name_or_size_differs")
            observed = b2.full_hashes(copy["ID"], copy["Size"])
            if observed != sidecar["full_body_hashes"]:
                raise ValueError("grouped_zip_full_hash_differs:" + copy["Name"])
            sidecar["grouped_key"] = zips + "/" + copy["Name"]
            sidecar["grouped_native_id"] = copy["ID"]
            sidecar["grouped_full_body_verified_at"] = plan["at"]
            b2.upload_json_once(zips + "/.evidence/" + copy["Name"] + ".json", sidecar)
        report = {"schema": "propria.zip-set-evidence.v1", "at": plan["at"],
                  "group": group, "parts": len(parts), "zip_bytes": sum(p["Size"] for p in parts),
                  "extracted_member_count": len(members), "all_grouped_zips_full_body_verified": True,
                  "individual_member_full_hashes": "deferred"}
        b2.upload_json_once(zips + "/.evidence/ZIP-SET.json", report)
        write_once(completed_copy, report)
        print(json.dumps({"phase": "copy-zips", "parts": len(parts), "bytes": report["zip_bytes"],
                          "full_body_verified": True}))
        return
    if not (opt.workdir / "zip-copy-verified.json").exists():
        raise ValueError("copy_and_verify_grouped_zips_first")
    completed_path = opt.workdir / "extracted.jsonl"
    completed = {}
    if completed_path.exists():
        for line in completed_path.read_text(encoding="utf-8").splitlines():
            item = json.loads(line)
            if item["status"] != "quarantined":
                completed[item["key"]] = item
    limit = opt.max_members or len(members)
    count = 0
    with completed_path.open("a", encoding="utf-8") as receipt:
        for part in parts:
            with zipfile.ZipFile(PinnedZip(b2, part["ID"], part["Size"])) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    key = extracted + "/" + member_key(info.filename)
                    if key in completed:
                        continue
                    if count >= limit:
                        break
                    item = extract_member(b2, archive, info, extracted, part, quarantine)
                    receipt.write(json.dumps(item, ensure_ascii=False) + "\n")
                    receipt.flush()
                    os.fsync(receipt.fileno())
                    count += 1
                if count >= limit:
                    break
    latest = {}
    for line in completed_path.open(encoding="utf-8"):
        item = json.loads(line)
        latest[item["key"]] = item["status"]
    summary = {"schema": "propria.takeout-extraction-summary.v1", "at": utc_now(),
               "group": group, "total_members": len(members),
               "recorded_members": len(latest),
               "uploaded_or_present": sum(v != "quarantined" for v in latest.values()),
               "quarantined": sum(v == "quarantined" for v in latest.values()),
               "receipt_sha256": sha256_file(completed_path),
               "per_member_full_hashes": "deferred"}
    (opt.workdir / "extraction-summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if summary["recorded_members"] == summary["total_members"]:
        b2.upload_json_once(
            extracted + "/.evidence/EXTRACTION-SET-" + summary["receipt_sha256"] + ".json",
            summary,
        )
    print(json.dumps({"phase": "extract", "attempted_this_run": count,
                      "previously_completed": len(completed), **summary}))


if __name__ == "__main__":
    main()
