"""SMS Backup & Restore sets: one container per person across every backup under a root (owner 2026-11-05 22:21 EST).

> _Byline: Claude Code · Opus 5.5 · 2026-11-05. Owner: "same device, same file type, same person: one container. I might have
> changed my number 4 times, but as long as it came from my device, I'm the sender and it's SMS Backup & Restore, that's one
> container." Proposal of the grouping: docs/planning/container-studio-20261104/SMS-DEVICE-GROUPING-PROPOSAL-2026-11-05.md._

How a backup's owner is found, from the file itself (folder names never decide):

* **sms-*.xml**: the FROM address (type 137) of a sent MMS (msg_box 2) is the phone's own number. At most ``HEAD`` bytes are read.
* **calls-*.xml**: a call log holds no own number. It goes with the sms backup of the same stamp (the same backup run), else
  with the phone whose call log shares at least half of its records.
* **sms-*.xml with no sent MMS in the head**: the calls backup of the same stamp.
* A number becomes a person through ``providers/sms_backup/people.json``. A number not in that file is its own person,
  ``Owner +1…``, with a finding. A backup whose owner is not found goes to one staging container, ``Owner not determined``.

The detector (detectors/sms_backup.py) then recommends one package per backup file with its one dependent folder
(the ``attachments/`` folder beside it; there is no ``.derived/``, Matt 2026-11-17), carrying the person's owner numbers read here; it
reads only each file's first bytes and stores no record, counterpart or count (HARD RULES, Matt 2026-11-16 02:05,
``docs/OWNER-RULES.md``: never split a file; dependent files stay with their file; Claude Code · Opus 5.5, tasks S5
and S5b). Nothing is written to a source.
"""
from __future__ import annotations

import contextlib
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from importlib import resources
from pathlib import PurePosixPath
from typing import Any, BinaryIO

from .detectors.sms_backup import SmsBackupDetector, normalize_phone_number
from .inventory import inventory_from_records
from .models import Container, DiscoveryReport, Evidence
from .paths import stable_id
from .reader import SourceReader
from .reassembly import CatalogStorage

HEAD = 16 * 1024 * 1024
UNDETERMINED = "Owner not determined"  # one staging container for every backup whose owner is not found (2026-11-05)
NAME = re.compile(r"^(sms|calls)-(\d{14})[^/]*\.xml$", re.IGNORECASE)
Opener = Callable[[str], contextlib.AbstractContextManager[BinaryIO]]


def load_people() -> dict[str, list[str]]:
    """The owner-confirmed person -> own numbers map (providers/sms_backup/people.json), numbers in E.164."""
    data = json.loads(resources.files("propria_containerkit.providers.sms_backup").joinpath("people.json")
                      .read_text(encoding="utf-8"))
    return {person: [normalize_phone_number(n) for n in numbers] for person, numbers in data["people"].items()}


def read_backup(handle: BinaryIO, *, whole: bool) -> dict[str, Any]:
    """Read one backup's own fields: root attributes, the sent-MMS sender, and (calls) every call record.

    Inputs: a binary handle and whether to read the whole file (calls logs are small). An sms backup stops at the
    first sent MMS or after ``HEAD`` bytes. Output: {root, owner, sms, mms, calls: [(date, number, duration)]}.
    """
    parser = ET.XMLPullParser(events=("start", "end"))
    info: dict[str, Any] = {"root": None, "owner": None, "sms": 0, "mms": 0, "calls": [], "error": None}
    read = 0
    try:
        while whole or read < HEAD:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            read += len(chunk)
            parser.feed(chunk)
            for event, elem in parser.read_events():
                tag = elem.tag.lower()
                if event == "start":
                    if tag in ("smses", "calls") and info["root"] is None:
                        info["root"] = {"tag": tag, **dict(elem.attrib)}
                    continue
                if tag == "sms":
                    info["sms"] += 1
                elif tag == "mms":
                    info["mms"] += 1
                    if elem.attrib.get("msg_box") == "2" and not info["owner"]:
                        for addr in elem.iter("addr"):
                            number = normalize_phone_number(addr.attrib.get("address") or "")
                            if addr.attrib.get("type") == "137" and number:
                                info["owner"] = number
                                break
                elif tag == "call":
                    info["calls"].append((elem.attrib.get("date"), normalize_phone_number(elem.attrib.get("number") or ""),
                                          elem.attrib.get("duration")))
                if tag in ("sms", "mms", "call"):
                    elem.clear()
            if info["owner"] and not whole:
                break
    except ET.ParseError as exc:
        if whole or not read:
            info["error"] = str(exc)
    info["read_bytes"] = read
    return info


def _header_count(root: Mapping[str, Any] | None) -> int | None:
    """The record count a backup's root element declares (``count="12345"``), or None when absent or not a number."""
    try:
        return int((root or {}).get("count"))
    except (TypeError, ValueError):
        return None


def census(rows: Iterable[Mapping[str, Any]], *, key_prefix: str, opener: Opener,
           people: Mapping[str, list[str]] | None = None,
           reads: dict[tuple, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Find each backup's owner and person from its own fields.

    Inputs: the rows of the directory walk (``VaultListing.sms_backups``: {key, size, modtime, ...}), the root's key
    prefix, an opener for a path relative to the prefix (the read-only vault mount) and the people map. Output:
    {files: [...], people: {person: {...}}}; each file carries its owner number, how it was found, its person, and
    what its own header says: ``message_count`` (the root ``count`` attribute) and ``backup_date`` (``backup_date``).
    Effects: reads at most ``HEAD`` bytes of each sms backup and the whole of each calls backup; nothing is written.
    ``reads`` is an optional cache of each file's own fields keyed by (key, size, modtime): a file already read is
    not read again. Detectors fingerprint, validate and recommend; no message is parsed out or stored here (Matt
    2026-11-16 ~13:09). Byline: Claude Code · Sonnet 5.5 · 2026-11-16 (rows from the directory walk, header fields added)
    """
    people = load_people() if people is None else people
    person_of = {n: p for p, numbers in people.items() for n in numbers}
    files = []
    for row in rows:
        path = row["key"][len(key_prefix):]
        match = NAME.match(PurePosixPath(path).name)
        if not match:
            continue
        kind, stamp = match.group(1).lower(), match.group(2)
        ident = (row["key"], row.get("size"), row.get("modtime"))
        info = reads.get(ident) if reads is not None else None
        if info is None:
            try:
                with opener(path) as handle:
                    info = read_backup(handle, whole=kind == "calls")
            except Exception as exc:  # noqa: BLE001 - an unreadable file is reported, never dropped
                info = {"owner": None, "calls": [], "error": str(exc)}
            if reads is not None and not info.get("error"):
                reads[ident] = info
        files.append({"path": path, "key": row["key"], "size": row.get("size"), "sha1": row.get("sha1"),
                      "kind": kind, "stamp": stamp, "owner": info.get("owner"),
                      "how": "sent MMS FROM address" if info.get("owner") else None,
                      "root": info.get("root"), "error": info.get("error"), "_calls": info.get("calls") or [],
                      "message_count": _header_count(info.get("root")),
                      "backup_date": (info.get("root") or {}).get("backup_date")})
    by_stamp = defaultdict(set)
    for f in files:
        if f["kind"] == "sms" and f["owner"]:
            by_stamp[f["stamp"]].add(f["owner"])
    for f in files:
        if f["kind"] == "calls" and len(by_stamp.get(f["stamp"], ())) == 1:
            f["owner"], f["how"] = next(iter(by_stamp[f["stamp"]])), "same stamp as an sms backup of that phone"
    for _ in range(3):
        for f in files:
            if f["kind"] != "calls" or f["owner"] or not f["_calls"]:
                continue
            mine = set(f["_calls"])
            for g in files:
                if g["kind"] == "calls" and g["owner"] and g["_calls"]:
                    shared = len(mine & set(g["_calls"]))
                    if shared and shared >= 0.5 * min(len(mine), len(g["_calls"])):
                        f["owner"], f["how"] = g["owner"], "call records shared with " + PurePosixPath(g["path"]).name
                        break
    calls_by_stamp = defaultdict(set)
    for f in files:
        if f["kind"] == "calls" and f["owner"]:
            calls_by_stamp[f["stamp"]].add(f["owner"])
    for f in files:
        if f["kind"] == "sms" and not f["owner"] and len(calls_by_stamp.get(f["stamp"], ())) == 1:
            f["owner"], f["how"] = next(iter(calls_by_stamp[f["stamp"]])), "same stamp as a calls backup of that phone"
    summary: dict[str, dict[str, Any]] = {}
    for f in files:
        f.pop("_calls")
        if f["owner"]:
            f["person"] = person_of.get(f["owner"]) or "Owner " + f["owner"]
        else:
            f["person"] = UNDETERMINED
        entry = summary.setdefault(f["person"], {"person": f["person"], "numbers": set(), "files": 0, "messages": 0,
                                                 "bytes": 0,
                                                 "folders": set(), "in_people_map": f["person"] in people})
        if f["owner"]:
            entry["numbers"].add(f["owner"])
        entry["files"] += 1
        entry["messages"] += f.get("message_count") or 0
        entry["bytes"] += f.get("size") or 0
        entry["folders"].add(str(PurePosixPath(f["path"]).parent))
    for entry in summary.values():
        entry["numbers"], entry["folders"] = sorted(entry["numbers"]), sorted(entry["folders"])
    return {"files": files, "people": summary}


def propose_person(rows: list[Mapping[str, Any]], result: Mapping[str, Any], *, person: str, key_prefix: str,
                   bucket: str, opener: Opener, identity: str,
                   people: Mapping[str, list[str]] | None = None) -> tuple[DiscoveryReport, dict[str, Any]]:
    """Build the one sms_backup container for ``person`` from the census and run the SMS Backup detector on it.

    Inputs: the directory-walk rows, a ``census`` result, the person, the key prefix and bucket, the vault opener and the scan
    identity (the same every time, so a person always gets the same container ID). Output: (report, stats). Members are
    the person's backups from every folder plus the ``attachments/`` folder beside them and the app's resource files.
    Effects: the detector reads the first bytes of each backup; nothing is written to a source. Raises KeyError for a
    person the census does not know.
    """
    people = load_people() if people is None else people
    entry = result["people"].get(person)
    if entry is None:
        raise KeyError(person)
    paths = {f["path"] for f in result["files"] if f["person"] == person}
    keep = {key_prefix + p for p in paths}
    folders = {k.rsplit("/", 1)[0] + "/" if "/" in k else "" for k in keep}
    # A backup's one dependent folder: the ``attachments/`` folder in the same folder as the XML (Matt 2026-11-16
    # 02:02; there is no ``.derived/`` folder, 2026-11-17 05:49). Claude Code · Opus · 2026-11-17.
    attached = {r["key"] for r in rows if any(r["key"].startswith(f + "attachments/") for f in folders)}
    # The backup app's resource files (sms.js, *.css, *.xsl) and ``<xml>-drive-comments.html`` sitting directly in a
    # backup's folder join the person's candidate container by name only, so the detector can flag the resources and
    # offer each comments export as its own candidate (Matt 2026-11-16 11:20-11:22; task studio, Claude Code · Opus
    # 5.5 · 2026-11-16). No bytes are read for them; nothing moves.
    from .resources import classify

    beside = {r["key"] for r in rows
              if (r["key"].rsplit("/", 1)[0] + "/" if "/" in r["key"] else "") in folders and classify(r["key"])}
    records = [{"uri": f"b2://{bucket}/{r['key']}", "path": r["key"][len(key_prefix):], "size": r.get("size"),
                "sha256": None, "version_id": r.get("object_version_id"), "kind": "file",
                "metadata": {"source": "mount_scan", "provider": "b2", "bucket": bucket, "key": r["key"],
                             "sha1": r.get("sha1"), "md5": r.get("md5"), "modtime": r.get("modtime")}}
               for r in rows if r["key"] in keep or r["key"] in attached or r["key"] in beside]
    inventory = inventory_from_records(records)
    storage = CatalogStorage(inventory, opener, identity=identity)
    numbers = sorted(set(people.get(person, [])) | set(entry["numbers"]))
    container = Container(
        id=stable_id("ctr", identity, "sms_backup", "person:" + person), provider="sms_backup", account_id=None,
        export_key=person, confidence="probable" if entry["in_people_map"] else "candidate",
        members=sorted(r.path for r in inventory), identity_basis="sms_backup_owner_person",
        evidence=[Evidence("sms_backup_owner_numbers", "xml_records", ",".join(numbers), .85)],
        metadata={"source_group": "sms-person:" + person, "source_identity": identity, "person": person,
                  "sms_owner_numbers": numbers, "membership_count": len(inventory),
                  "folders": entry["folders"]})
    packages, issues = SmsBackupDetector().detect(container, SourceReader(storage))
    report = DiscoveryReport(containers=[container], packages=packages, inventory=inventory,
                             source_observations=len(inventory), status="index_confirmed_proposal")
    report.unresolved.extend({**i, "container_id": container.id} for i in issues)
    report.unresolved.append({
        "code": "sms_backup_person_set", "container_id": container.id, "person": person, "numbers": numbers,
        "folders": entry["folders"], "files": [{k: f[k] for k in ("path", "kind", "owner", "how")}
                                               for f in result["files"] if f["person"] == person],
        "detail": f"{len(paths)} SMS Backup & Restore files from {len(entry['folders'])} folder(s), owner numbers "
                  f"{', '.join(numbers) or 'not found'}."})
    if person == UNDETERMINED:
        report.unresolved.append({"code": "unknown_owner", "container_id": container.id,
                                  "detail": "No sent MMS and no matching backup run names the phone these backups came "
                                            "from; the owner says whose they are."})
    elif not entry["in_people_map"]:
        report.unresolved.append({"code": "owner_not_in_people_map", "container_id": container.id, "person": person,
                                  "detail": "This owner number is not in providers/sms_backup/people.json; "
                                            "the owner says whose it is."})
    stats = {"person": person, "files": len(paths), "attachments": len(attached), "numbers": numbers,
             "opened": len(storage.opened)}
    return report, stats
