"""Pure inventory and durable receipt helpers for the proposed U05 job."""
import hashlib
import json
import os
import stat
from pathlib import Path


def digest(path):
    """Hash one file in bounded chunks without modifying it."""
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def inventory(root):
    """Inventory every entry, including modes and symlinks, without following links."""
    root = Path(root)
    rows = []
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in sorted(dirs + files):
            path = Path(parent) / name
            info = path.lstat()
            kind = "link" if path.is_symlink() else "dir" if path.is_dir() else "file"
            row = dict(path=path.relative_to(root).as_posix(), kind=kind,
                       mode=stat.S_IMODE(info.st_mode))
            if kind == "file":
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError(f"unsupported entry: {path}")
                row.update(size=info.st_size, sha256=digest(path))
            elif kind == "link":
                row["target"] = os.readlink(path)
            rows.append(row)
    rows.sort(key=lambda row: row["path"])
    encoded = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return dict(entries=len(rows), files=sum(row["kind"] == "file" for row in rows),
                sha256=hashlib.sha256(encoded).hexdigest(), rows=rows)


def write_new(path, value):
    """Create and fsync one JSON receipt; never overwrite a prior receipt."""
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def journal(path, event, **fields):
    """Append and fsync one timestamped event without truncating history."""
    from datetime import datetime, timezone
    with Path(path).open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(dict(time=datetime.now(timezone.utc).isoformat(),
                                     event=event, **fields), sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def allocated_bytes(root):
    """Measure owned entries without following links; tolerate disappearing volatile files.

    Outputs: allocated bytes and vanished-entry count. Directory traversal errors other
    than ENOENT propagate. This is a monitor sample, not a source-integrity check.
    """
    total, vanished, seen = 0, 0, set()
    pending = [Path(root)]
    while pending:
        path = pending.pop()
        try:
            info = path.lstat()
            identity = (info.st_dev, info.st_ino)
            if identity in seen:
                continue
            seen.add(identity)
            total += info.st_blocks * 512
            if stat.S_ISDIR(info.st_mode):
                with os.scandir(path) as entries:
                    pending.extend(Path(entry.path) for entry in entries)
        except FileNotFoundError:
            vanished += 1
    return total, vanished


def verify_source(root, manifest):
    """Check every pinned raw Git blob and executable mode; follow no source symlinks."""
    root = Path(root)
    for entry in manifest["files"]:
        path = root / entry["path"]
        if entry["mode"] == "120000":
            if not path.is_symlink():
                raise ValueError(f"source link missing: {path}")
            data = os.readlink(path).encode()
        else:
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"source file missing: {path}")
            data = path.read_bytes()
            actual = stat.S_IMODE(path.stat().st_mode)
            expected = 0o755 if entry["mode"] == "100755" else 0o644
            if actual != expected:
                raise ValueError(f"source mode changed: {path}: {oct(actual)}")
        if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError(f"source bytes changed: {path}")
    return dict(files=len(manifest["files"]), raw_bytes=sum(e["size"] for e in manifest["files"]), matched=True)


def budget_errors(spec, sample, start=False):
    """Return all breached resource bounds; perform no I/O or lifecycle action."""
    errors = []
    if sample["root_free"] < spec["root_reserve_bytes"] or sample["data_free"] < spec["data_reserve_bytes"]:
        errors.append("filesystem reserve breached")
    floor = spec["start_memory_bytes"] if start else spec["minimum_memory_bytes"]
    if sample["memory_available"] < floor:
        errors.append("host MemAvailable floor breached")
    if sample["workload_bytes"] > spec["workload_stop_bytes"]:
        errors.append("workload storage bound exceeded")
    if sample["data_growth_bytes"] > spec["data_growth_limit_bytes"]:
        errors.append("aggregate /data growth allowance exceeded")
    if sample["elapsed_seconds"] > spec["total_timeout_seconds"]:
        errors.append("job wall-clock limit exceeded")
    return errors


def verify_owned_identity(actual, container_id, spec, labels):
    """Permit a stop target only when captured ID, name, image and all owner labels match."""
    if actual["Id"] != container_id or actual["Name"] != "/" + spec["container_name"] or actual["Image"] != spec["image"]:
        raise RuntimeError("captured container identity mismatch; manual owner action required")
    if any(actual["Config"].get("Labels", {}).get(key) != value for key, value in labels.items()):
        raise RuntimeError("captured container ownership mismatch; manual owner action required")


def emergency_journal(path, event, **fields):
    """Try to record a stop-path event without allowing a full disk to block stopping."""
    try:
        journal(path, event, **fields)
    except OSError as error:
        try:
            os.write(2, f"STOP-PATH RECEIPT WRITE FAILED: {event}: {error}\n".encode())
        except OSError:
            pass
