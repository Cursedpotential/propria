"""Record verified storage operations in Studio's existing per-operation journal."""

import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from propria_containerkit.preview import PinnedPreviewUnavailable
from propria_containerkit.workspace import digest_id

from server.studio.cell_vault import CellVault


def check(ok, detail):
    if not ok:
        raise HTTPException(409, detail)


def state(workspace, cell, package):
    vault = CellVault(workspace, cell)
    check(package in vault.members.values(), "Package is outside current Cell membership")
    return vault


def snapshot(workspace, cell, package):
    vault = state(workspace, cell, package)
    try:
        completed = vault.require_completed(package)
    except PinnedPreviewUnavailable as exc:
        if exc.status != 409:
            raise
        completed = None
    return dict(cell=cell, package=package, membership_revision=vault.revision,
                home={k: vault.home[k] for k in ("folder", "prefix", "bucket")},
                latest={k: v for k, v in vault.latest.items() if v["package"] == package},
                verified={k: v for k, v in vault.verified.items() if v["package"] == package},
                completed=completed)


def validate_file(vault, event, root):
    op = event["operation"]
    kind = event["event"]
    path = event["path"]
    source = event["source"]
    check(path.startswith(root) and not any(p in ("", ".", "..") for p in path[1:].split("/"))
          and not re.search(r'[\x00-\x1f\\"]', path), "Path outside Package")
    if source is not None:
        key = source["key"]
        check(key == vault.home["prefix"] + path.split("/", 2)[2] and
              all(source[k] for k in ("bucket", "storage_scheme", "version")) and
              type(source["size"]) is int and source["size"] >= 0 and
              op == digest_id("seafile", event["cell"], key, source["version"], event["library"], path),
              "Transfer identity differs from its source pin")
    previous = vault.latest.get(op)
    if previous:
        check(all(event[k] == previous[k] for k in ("library", "cell", "package", "path", "source")),
              "Operation already belongs to another source or destination")
        check(previous["event"] != "source removal verified", "Operation already retired")
    if kind == "transfer intent":
        check(op not in vault.verified and (not previous or previous["event"] == "failed"),
              "Transfer already started")
        if source is None:
            check(type(event["size"]) is int and event["size"] >= 0 and
                  re.fullmatch("[0-9a-f]{64}", event["sha256"]), "Generated file needs size and digest")
        return
    check(previous, "Missing transfer intent")
    if kind == "failed":
        check(previous["event"] in ("transfer intent", "source removal intent"), "No in-flight operation")
        return
    if kind == "verified copy":
        check(previous["event"] == "transfer intent" and event["commit"]
              and re.fullmatch("[0-9a-f]{64}", event["sha256"]), "Unverified transfer")
        expected = source if source is not None else previous
        check(type(event["size"]) is int and expected["size"] == event["size"]
              and (not expected.get("sha256") or expected["sha256"] == event["sha256"]),
              "Destination size or digest mismatch")
        return
    verified = vault.verified.get(op)
    check(source and verified and all(event[k] == verified[k] for k in ("commit", "size", "sha256")),
          "Removal needs a verified copy")
    if kind == "source removal intent":
        check(previous["event"] in ("verified copy", "failed"), "Removal is already in progress")
        return
    check(kind == "source removal verified" and previous["event"] == "source removal intent"
          and event["source_state"] == "absent", "Removal has no matching intent or proof")


def append(workspace, cell, package, event, revision, folder, associations):
    """Serialize check and append. A retry of a recorded event does not advance the journal."""
    ledger = Path(os.environ["PROPRIA_CELL_RECEIPTS"])
    fd = os.open(ledger, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        vault = state(workspace, cell, package)
        check(event["cell"] == cell and event["package"] == package and
              revision == vault.revision == event["membership_revision"], "Stale Package revision")
        check(all(isinstance(event[k], str) and event[k].strip() for k in ("time", "actor", "operation"))
              and str(UUID(event["library"])) == event["library"], "Invalid operation metadata")
        op = event["operation"]
        check(re.fullmatch("[0-9a-f]{32}", op), "Invalid operation ID")
        root = "/" + vault.home["folder"] + "/" + folder + "/"
        if event["event"] == "completed move":
            name = "move-" + hashlib.sha256((cell + "/" + package).encode()).hexdigest() + ".jsonl"
        else:
            check("contract" not in event, "Invalid file event")
            name = op + ".jsonl"
        flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW
        with os.fdopen(os.open(name, flags, 0o600, dir_fd=fd), "a+b") as out:
            out.seek(0)
            for line in out:
                check(line.endswith(b"\n"), "Journal has a partial write")
                old = json.loads(line)
                check(old["cell"] == cell and old["package"] == package, "Journal identity collision")
                if old == event:
                    return {"operation": op, "event": event["event"], "recorded": True, "replayed": True}
            if event["event"] == "completed move":
                check(event["manifest"]["path"] == root + ".PACK/manifest.json", "Wrong Package manifest")
                expected = {a for a, pid in vault.members.items() if pid == package}
                check(set(associations) == expected, "Membership changed")
                vault._check_move(event, expected)
                for item in event["members"]:
                    for aid in item.get("association_ids", []):
                        check("/" + vault.home["folder"] + "/" + associations[aid] == item["path"],
                              "Member path mismatch")
            else:
                validate_file(vault, event, root)
            out.write(json.dumps(event, separators=(",", ":"), allow_nan=False).encode() + b"\n")
            out.flush()
            os.fsync(out.fileno())
        os.fsync(fd)
        return {"operation": op, "event": event["event"], "recorded": True, "replayed": False}
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
        raise HTTPException(409, "Incomplete or inconsistent vault receipt") from exc
    finally:
        os.close(fd)
