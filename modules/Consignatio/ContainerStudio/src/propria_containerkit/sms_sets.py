"""SMS Backup & Restore sets: one candidate container per folder of backups under a root.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05; pattern match only, grouped by folder: Claude Code · Opus · 2026-11-17._

Detector rule (``docs/OWNER-RULES.md``, top box, 2026-11-17): a detector matches a file-name pattern, a file type and a
structural pattern, suggests a candidate and stops. It does not hash, index or read through records. Hashing,
indexing, processing and moving happen only after Matt creates the container and adopts the package.

What this module reads, per backup:

* the file name (``sms-<14 digits>*.xml`` or ``calls-<14 digits>*.xml``);
* the ``<smses>``/``<calls>`` root element and its attributes, from at most ``HEAD`` bytes.

No record is read, so the phone owner's number is unknown at this stage. Backups are grouped by the folder they sit in;
each group is one candidate container, shown with the owner number unknown. No person is named and no placeholder person
is made: Matt says whose device a group is when he creates the container.

The detector (detectors/sms_backup.py) recommends one whole package per backup XML with the ``attachments/`` folder
beside it, its only dependent folder. Nothing is written to a source.
"""
from __future__ import annotations

import contextlib
import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import PurePosixPath
from typing import Any, BinaryIO

from .detectors.sms_backup import SmsBackupDetector
from .inventory import inventory_from_records
from .locations import primary_storage_scheme
from .models import Container, DiscoveryReport, Evidence
from .paths import stable_id
from .reader import SourceReader
from .reassembly import CatalogStorage

HEAD = 64 * 1024  # enough for the XML declaration and the root element's start tag
NAME = re.compile(r"^(sms|calls)-(\d{14})[^/]*\.xml$", re.IGNORECASE)
ROOT = re.compile(rb"<(smses|calls)\b([^>]*)>", re.IGNORECASE)
ATTR = re.compile(rb'([A-Za-z_][\w.-]*)\s*=\s*"([^"]*)"')
Opener = Callable[[str], contextlib.AbstractContextManager[BinaryIO]]


def read_backup(handle: BinaryIO) -> dict[str, Any]:
    """Read one backup's structural pattern only: the ``<smses>``/``<calls>`` root element and its attributes.

    Input: a binary handle. Reads at most ``HEAD`` bytes. Output: ``{root: {tag, <root attributes>} | None, error,
    read_bytes}``. No record is read, nothing is hashed or indexed.
    """
    start = handle.read(HEAD)
    match = ROOT.search(start)
    info: dict[str, Any] = {"root": None, "error": None, "read_bytes": len(start)}
    if match:
        attrs = {k.decode("ascii", "replace"): v.decode("utf-8", "replace") for k, v in ATTR.findall(match.group(2))}
        info["root"] = {"tag": match.group(1).decode().lower(), **attrs}
    else:
        info["error"] = "no <smses> or <calls> root element in the first bytes"
    return info


def outside_takeouts(rows: Iterable[Mapping[str, Any]], *, key_prefix: str, base: Any,
                     locked: set[str]) -> list[Mapping[str, Any]]:
    """Drop every listed file that belongs to a provisional Takeout, before the SMS detector reads anything.

    Matt, 2026-11-18 08:50-08:52: "you don't run detectors inside of a takeout"; "while it's provisionally a takeout.
    Nothing else scans it." ``VaultListing.sms_backups`` already skips folders named ``Takeout…``; this also covers
    an extracted Takeout under any folder name and any file a stored Takeout candidate holds.

    Inputs: the directory-walk rows ({key, ...}), the root's key prefix, the root's mount folder (a ``Path``) and
    ``locations.takeout_locked_files`` (resolved local paths). Output: the rows whose file is not locked. Pure apart
    from resolving each row's mount path (no bytes read). Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
    """
    if not locked:
        return list(rows)
    out = []
    for row in rows:
        relative = row["key"][len(key_prefix):]
        if str(base.joinpath(*relative.split("/")).resolve()) not in locked:
            out.append(row)
    return out


def _header_count(root: Mapping[str, Any] | None) -> int | None:
    """The record count a backup's root element declares (``count="12345"``), or None when absent or not a number."""
    try:
        return int((root or {}).get("count"))
    except (TypeError, ValueError):
        return None


def _folder(path: str) -> str:
    """The folder a path sits in, relative to the root (``''`` at the root)."""
    parent = str(PurePosixPath(path).parent)
    return "" if parent == "." else parent


def census(rows: Iterable[Mapping[str, Any]], *, key_prefix: str, opener: Opener,
           reads: dict[tuple, dict[str, Any]] | None = None, **_ignored: Any) -> dict[str, Any]:
    """Match every SMS Backup & Restore file under a root by name and root element, and group the backups by folder.

    Inputs: the rows of the directory walk (``VaultListing.sms_backups``: {key, size, modtime, ...}), the root's key
    prefix, an opener for a path relative to the prefix (the read-only vault mount) and an optional ``reads`` cache
    keyed (key, size, modtime). Output: ``{files: [...], groups: {folder: {...}}}``. Each file carries its path, key,
    size, kind (sms or calls), stamp, root element, ``message_count`` (the root ``count`` attribute), ``backup_date``,
    ``owner`` (always None: no record is read) and ``group`` (its folder). Effects: reads at most ``HEAD`` bytes of each
    backup; writes nothing. Extra keyword arguments from older callers (``people``) are ignored.
    """
    files = []
    for row in rows:
        path = row["key"][len(key_prefix):]
        match = NAME.match(PurePosixPath(path).name)
        if not match:
            continue
        ident = (row["key"], row.get("size"), row.get("modtime"))
        info = reads.get(ident) if reads is not None else None
        if info is None:
            try:
                with opener(path) as handle:
                    info = read_backup(handle)
            except Exception as exc:  # noqa: BLE001 - an unreadable file is reported, never dropped
                info = {"root": None, "error": str(exc)}
            if reads is not None and not info.get("error"):
                reads[ident] = info
        files.append({"path": path, "key": row["key"], "size": row.get("size"), "sha1": row.get("sha1"),
                      "kind": match.group(1).lower(), "stamp": match.group(2), "owner": None,
                      "root": info.get("root"), "error": info.get("error"),
                      "message_count": _header_count(info.get("root")),
                      "backup_date": (info.get("root") or {}).get("backup_date"), "group": _folder(path)})
    groups: dict[str, dict[str, Any]] = {}
    for f in files:
        entry = groups.setdefault(f["group"], {"group": f["group"], "owner_number": None, "files": 0,
                                               "messages": 0, "bytes": 0})
        entry["files"] += 1
        entry["messages"] += f.get("message_count") or 0
        entry["bytes"] += f.get("size") or 0
    return {"files": files, "groups": groups}


def propose_group(rows: list[Mapping[str, Any]], result: Mapping[str, Any], *, group: str, key_prefix: str,
                  bucket: str, opener: Opener, identity: str) -> tuple[DiscoveryReport, dict[str, Any]]:
    """Build the one sms_backup candidate container for one folder of backups and run the SMS Backup detector on it.

    Inputs: the directory-walk rows, a ``census`` result, the folder (``group``), the key prefix and bucket, the vault
    opener and the scan identity (the same every time, so a folder always gets the same candidate ID). Output: (report,
    stats). Members are the folder's backups, the ``attachments/`` folder beside them and the app's resource files.
    Effects: the detector reads the first bytes of each backup; nothing is written to a source. Raises KeyError for a
    folder the census does not know.
    """
    entry = result["groups"].get(group)
    if entry is None:
        raise KeyError(group)
    paths = {f["path"] for f in result["files"] if f["group"] == group}
    keep = {key_prefix + p for p in paths}
    folders = {k.rsplit("/", 1)[0] + "/" if "/" in k else "" for k in keep}
    # The backup's one dependent folder: ``attachments/`` in the same folder as the XML.
    attached = {r["key"] for r in rows if any(r["key"].startswith(f + "attachments/") for f in folders)}
    # The app's resource files (sms.js, *.css, *.xsl) beside a backup join the candidate container by name only, so the
    # detector flags them as resources ("That's a resource file / It has a different home", Matt 2026-11-16 11:20).
    # No other file is brought in (Claude Code · Fable 5.2 · 2026-11-19: the drive-comments carry-in removed).
    from .resources import classify

    beside = {r["key"] for r in rows
              if (r["key"].rsplit("/", 1)[0] + "/" if "/" in r["key"] else "") in folders and classify(r["key"])}
    scheme = primary_storage_scheme()
    records = [{"uri": f"{scheme}://{bucket}/{r['key']}", "path": r["key"][len(key_prefix):], "size": r.get("size"),
                "sha256": None, "version_id": r.get("object_version_id"), "kind": "file",
                "metadata": {"source": "mount_scan", "provider": scheme, "bucket": bucket, "key": r["key"],
                             "sha1": r.get("sha1"), "md5": r.get("md5"), "modtime": r.get("modtime")}}
               for r in rows if r["key"] in keep or r["key"] in attached or r["key"] in beside]
    inventory = inventory_from_records(records)
    storage = CatalogStorage(inventory, opener, identity=identity)
    label = group or "(root)"
    container = Container(
        id=stable_id("ctr", identity, "sms_backup", "folder:" + group), provider="sms_backup", account_id=None,
        export_key=PurePosixPath(label).name, confidence="candidate",
        members=sorted(r.path for r in inventory), identity_basis="sms_backup_folder",
        evidence=[Evidence("sms_backup_folder", "file_names", label, .6)],
        metadata={"source_group": "sms-folder:" + group, "source_identity": identity, "folder": group,
                  "sms_owner_numbers": [], "membership_count": len(inventory)})
    packages, issues = SmsBackupDetector().detect(container, SourceReader(storage))
    report = DiscoveryReport(containers=[container], packages=packages, inventory=inventory,
                             source_observations=len(inventory), status="index_confirmed_proposal")
    report.unresolved.extend({**i, "container_id": container.id} for i in issues)
    report.unresolved.append({
        "code": "sms_backup_folder_set", "container_id": container.id, "folder": group, "owner_number": None,
        "files": [{k: f[k] for k in ("path", "kind")} for f in result["files"] if f["group"] == group],
        "detail": f"{len(paths)} SMS Backup & Restore files in folder {label}. The owner's number is not read at "
                  "detection; Matt says whose device this is when he creates the container."})
    stats = {"group": group, "files": len(paths), "attachments": len(attached), "opened": len(storage.opened)}
    return report, stats
