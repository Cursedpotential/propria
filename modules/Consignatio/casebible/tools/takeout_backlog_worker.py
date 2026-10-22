"""Process a reviewed Takeout ZIP backlog sequentially with durable per-group receipts.

Inputs: a dated candidate-group JSONL, append-only status ledger, B2 connection paths,
the single-export restoration tool, and receipts that free one payload-work slot.
Outputs: status events, a compact status summary, and a terminal or resumable progress receipt.
Side effects: at most one additional export group copies/extracts on B2 at a time.
Choose this after candidate discovery; it does not guess account identity or group malformed parts.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any


TERMINAL = {"extracted-verified", "held-corrupt", "needs-review"}
STAGES = ("candidate", "current-listed", "manifest-verified", "copied-fullhash",
          "extracted-verified", "held-corrupt", "needs-review")
PART = re.compile(r"takeout-([0-9]{8}T[0-9]{6}Z)-([0-9]{3})\.zip", re.IGNORECASE)


def digest(path: Path) -> str:
    """Hash one receipt in bounded chunks; input path, output SHA256."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def now() -> str:
    """Return a UTC timestamp for a status event."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_groups(path: Path, expected_sha256: str) -> list[dict[str, Any]]:
    """Pin the dated candidate roster and preserve its exact order."""
    if digest(path) != expected_sha256:
        raise ValueError("candidate_group_roster_changed")
    rows = [json.loads(line) for line in path.open(encoding="utf-8")]
    if len({row["group_id"] for row in rows}) != len(rows):
        raise ValueError("duplicate_group_id")
    return rows


def latest_status(path: Path) -> dict[str, str]:
    """Return the last append-only status for each group."""
    latest: dict[str, str] = {}
    if path.exists():
        for line in path.open(encoding="utf-8"):
            row = json.loads(line)
            latest[row["group_id"]] = row["status"]
    return latest


def append_event(options: argparse.Namespace, group: dict[str, Any], status: str,
                 objects: list[dict[str, Any]], member_count: int | None,
                 receipts: dict[str, str], reason: str) -> None:
    """Append one source-pinned transition and refresh a bounded derived status summary."""
    if status not in STAGES:
        raise ValueError("unknown_status")
    event = {
        "at": now(), "group_id": group["group_id"], "status": status,
        "source_prefix": group["source_prefix"],
        "export_stamp_candidate": group["export_stamp_candidate"],
        "account_identity": "unverified; source path is retained as provenance",
        "zip_objects": group["zip_objects"], "zip_bytes": group["zip_bytes"],
        "member_count": member_count, "objects": objects,
        "receipt_sha256": receipts, "reason": reason[:600],
    }
    with options.status_ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        handle.flush()
    last = latest_status(options.status_ledger)
    summary = {
        "candidate_objects": sum(row["zip_objects"] for row in options.groups),
        "candidate_bytes": sum(row["zip_bytes"] for row in options.groups),
        "candidate_group_total": len(options.groups),
        **{stage.replace("-", "_") + "_groups": sum(value == stage for value in last.values())
           for stage in STAGES},
        "ledger_sha256": digest(options.status_ledger), "updated_at": now(),
    }
    options.status_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")


def classify(group: dict[str, Any]) -> str | None:
    """Return a precise preflight hold reason, or None for canonical complete numbering."""
    stamp = group["export_stamp_candidate"]
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", stamp):
        return "no unambiguous export timestamp"
    numbered = []
    for key in group["object_keys"]:
        match = PART.fullmatch(key.rsplit("/", 1)[-1])
        if not match or match.group(1).upper() != stamp:
            return "nonstandard or mangled part filename; exact unit mapping needs review"
        numbered.append(int(match.group(2)))
    if sorted(numbered) != list(range(1, len(numbered) + 1)):
        return "numbered ZIP parts are missing, duplicated, or do not start at 001"
    if group["zip_bytes"] <= 0:
        return "zero-byte ZIP candidate cannot be extracted"
    return None


def dated_object_sizes(ledger: Path, group_id: str) -> dict[str, int]:
    """Recover exact per-key sizes from the immutable candidate event."""
    for line in ledger.open(encoding="utf-8"):
        event = json.loads(line)
        if event["group_id"] == group_id and event["status"] == "candidate":
            return {row["key"]: row["size"] for row in event["objects"]}
    raise ValueError("dated_candidate_event_missing")


def current_objects(group: dict[str, Any], remote: str, bucket: str,
                    expected_sizes: dict[str, int]) -> list[dict[str, Any]]:
    """Refresh exact group keys, sizes and native IDs from a current B2 prefix listing."""
    command = ["rclone", "lsjson", f"{remote}:{bucket}/{group['source_prefix']}",
               "--files-only", "--hash"]
    run = subprocess.run(command, capture_output=True, text=True, check=True)
    rows = json.loads(run.stdout)
    by_key = {group["source_prefix"] + "/" + row["Name"]: row for row in rows}
    expected = set(group["object_keys"])
    if expected != set(expected_sizes):
        raise ValueError("dated_candidate_key_set_differs")
    stamp_marker = "takeout-" + group["export_stamp_candidate"].lower()
    current_same_stamp = {
        group["source_prefix"] + "/" + row["Name"] for row in rows
        if stamp_marker in row["Name"].lower() and row["Name"].lower().endswith(".zip")
    }
    if current_same_stamp != expected:
        raise ValueError("current_export_part_set_differs_from_dated_candidate")
    if not expected <= set(by_key):
        raise ValueError("one_or_more_cataloged_ZIP_keys_absent_from_current_B2_listing")
    selected = []
    for key in sorted(expected):
        row = by_key[key]
        if not row.get("ID") or row.get("Size", -1) <= 0:
            raise ValueError("current_ZIP_missing_native_ID_or_zero_bytes")
        if row["Size"] != expected_sizes[key]:
            raise ValueError("current_ZIP_per_key_size_differs_from_dated_catalog")
        selected.append({"key": key, "current_native_id": row["ID"],
                         "size": row["Size"],
                         "provider_sha1": (row.get("Hashes") or {}).get("sha1")})
    if sum(row["size"] for row in selected) != group["zip_bytes"]:
        raise ValueError("current_ZIP_size_sum_differs_from_dated_catalog")
    return selected


def invoke(tool: Path, phase: str, group: dict[str, Any], options: argparse.Namespace,
           work: Path) -> tuple[bool, str]:
    """Run one finite tool phase and return a bounded diagnostic on failure."""
    lane = hashlib.sha256(group["source_prefix"].encode()).hexdigest()[:12]
    command = [sys.executable, "-B", str(tool), "--phase", phase,
               "--bucket", options.bucket, "--rclone-remote", options.rclone_remote,
               "--zip-prefix", group["source_prefix"],
               "--export-stamp", group["export_stamp_candidate"],
               "--dest-parent", options.dest_parent.rstrip("/") + "/source-" + lane,
               "--workdir", str(work), "--credentials-env", str(options.credentials_env)]
    run = subprocess.run(command, capture_output=True, text=True)
    if run.returncode:
        return False, (run.stderr or run.stdout)[-500:]
    return True, run.stdout[-300:]


def capacity_ready(receipts: list[Path]) -> bool:
    """Recognize one completed prior payload job without loading large reports."""
    for path in receipts:
        if not path.exists():
            continue
        value = json.loads(path.read_text(encoding="utf-8"))
        if path.name == "extraction-summary.json":
            return True
        if value.get("completed") is True:
            return True
    return False


def wait_for_capacity(options: argparse.Namespace) -> None:
    """Wait for the queued pilot and one active payload job to finish before this queue."""
    deadline = time.monotonic() + options.wait_hours * 3600
    while time.monotonic() < deadline:
        state = subprocess.run(
            ["systemctl", "show", options.prior_unit, "--property=ActiveState", "--value"],
            capture_output=True, text=True,
        ).stdout.strip()
        if state in {"inactive", "failed"} and capacity_ready(options.capacity_receipt):
            return
        time.sleep(60)
    raise TimeoutError("payload_capacity_gate_timed_out")


def process_group(group: dict[str, Any], options: argparse.Namespace) -> None:
    """Advance one group through current listing, manifest, fullhash copy and extraction."""
    if latest_status(options.status_ledger).get(group["group_id"]) in TERMINAL:
        return
    reason = classify(group)
    if reason:
        state = "held-corrupt" if "zero-byte" in reason else "needs-review"
        append_event(options, group, state, [], None, {}, reason)
        return
    try:
        objects = current_objects(
            group, options.rclone_remote, options.bucket,
            dated_object_sizes(options.status_ledger, group["group_id"]),
        )
    except Exception as exc:
        append_event(options, group, "needs-review", [], None, {},
                     "current B2 listing failed: " + type(exc).__name__ + ": " + str(exc))
        return
    append_event(options, group, "current-listed", objects, None, {},
                 "current native IDs and byte sizes pinned to exact dated candidate keys")
    work = options.work_root / hashlib.sha256(group["group_id"].encode()).hexdigest()[:20]
    work.mkdir(parents=True, exist_ok=True)
    success, error = invoke(options.tool, "plan", group, options, work)
    if not success:
        state = "held-corrupt" if any(word in error.lower() for word in
                                    ("badzipfile", "crc", "truncated")) else "needs-review"
        append_event(options, group, state, objects, None, {},
                     "native-pinned ZIP member manifest failed: " + error)
        return
    plan, members = work / "plan.json", work / "members.json"
    manifest = json.loads(members.read_text(encoding="utf-8"))
    counts = {"plan": digest(plan), "members": digest(members)}
    append_event(options, group, "manifest-verified", objects, len(manifest), counts,
                 "all ZIP central directories read by native ID; paths safe and unique")
    success, error = invoke(options.tool, "copy-zips", group, options, work)
    if not success or not (work / "zip-copy-verified.json").exists():
        append_event(options, group, "needs-review", objects, len(manifest), counts,
                     "group ZIP copy or fullhash readback failed: " + error)
        return
    counts["zip_copy"] = digest(work / "zip-copy-verified.json")
    append_event(options, group, "copied-fullhash", objects, len(manifest), counts,
                 "untouched grouped ZIP copies full-body hash-equal to pinned originals")
    success, error = invoke(options.tool, "extract", group, options, work)
    if not success or not (work / "extraction-summary.json").exists():
        append_event(options, group, "needs-review", objects, len(manifest), counts,
                     "CRC extraction incomplete or failed: " + error)
        return
    summary = json.loads((work / "extraction-summary.json").read_text(encoding="utf-8"))
    counts["extraction_summary"] = digest(work / "extraction-summary.json")
    counts["extracted_jsonl"] = digest(work / "extracted.jsonl")
    if summary["recorded_members"] != len(manifest):
        status, reason = "needs-review", "not all archive members have a receipt"
    elif summary["quarantined"]:
        status, reason = "held-corrupt", f"{summary['quarantined']} members quarantined by source key and ZIP CRC"
    else:
        status, reason = "extracted-verified", "all archive members CRC checked and B2 size/source metadata read back"
    append_event(options, group, status, objects, len(manifest), counts, reason)


def parse_args() -> argparse.Namespace:
    """Require all source, destination and concurrency gates as explicit arguments."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups-jsonl", type=Path, required=True)
    parser.add_argument("--groups-sha256", required=True)
    parser.add_argument("--status-ledger", type=Path, required=True)
    parser.add_argument("--status-summary", type=Path, required=True)
    parser.add_argument("--work-root", type=Path, required=True)
    parser.add_argument("--tool", type=Path, required=True)
    parser.add_argument("--tool-sha256", required=True)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--rclone-remote", required=True)
    parser.add_argument("--dest-parent", required=True)
    parser.add_argument("--credentials-env", type=Path, required=True)
    parser.add_argument("--capacity-receipt", action="append", type=Path, required=True)
    parser.add_argument("--prior-unit", required=True)
    parser.add_argument("--skip-group", required=True, help="Group owned by the already queued pilot")
    parser.add_argument("--wait-hours", type=int, default=336)
    parser.add_argument("--max-groups", type=int, default=0)
    return parser.parse_args()


def main() -> None:
    """Process all remaining groups once in roster order and retain terminal counts."""
    options = parse_args()
    options.groups = load_groups(options.groups_jsonl, options.groups_sha256)
    if digest(options.tool) != options.tool_sha256:
        raise ValueError("single_export_tool_changed")
    if options.skip_group not in {row["group_id"] for row in options.groups}:
        raise ValueError("queued_pilot_group_absent")
    options.work_root.mkdir(parents=True, exist_ok=True)
    wait_for_capacity(options)
    pilot = next(row for row in options.groups if row["group_id"] == options.skip_group)
    if latest_status(options.status_ledger).get(options.skip_group) not in TERMINAL:
        append_event(options, pilot, "needs-review", [], None, {},
                     "prior queued pilot ended without terminal status; inspect its work receipt")
    processed = 0
    execution_order = sorted(
        options.groups,
        key=lambda group: (0 if classify(group) else 1, group["zip_bytes"], group["group_id"]),
    )
    for group in execution_order:
        if group["group_id"] == options.skip_group:
            continue
        if options.max_groups and processed >= options.max_groups:
            break
        try:
            process_group(group, options)
        except Exception as exc:
            append_event(options, group, "needs-review", [], None, {},
                         "unexpected group failure: " + type(exc).__name__ + ": " + str(exc))
        processed += 1
        progress = {"at": now(), "processed_this_run": processed,
                    "total_groups": len(options.groups),
                    "latest_status_counts": {stage: sum(value == stage for value in
                                             latest_status(options.status_ledger).values())
                                             for stage in STAGES},
                    "ledger_sha256": digest(options.status_ledger)}
        (options.work_root / "progress.json").write_text(json.dumps(progress, indent=2), encoding="utf-8")
    last = latest_status(options.status_ledger)
    terminal = all(last.get(row["group_id"]) in TERMINAL for row in options.groups)
    receipt = {"at": now(), "all_groups_terminal_or_held": terminal,
               "group_count": len(options.groups), "processed_this_run": processed,
               "status_counts": {stage: sum(value == stage for value in last.values())
                                 for stage in STAGES},
               "ledger_sha256": digest(options.status_ledger)}
    (options.work_root / "terminal.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
