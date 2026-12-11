"""Google Takeout part sets across the whole vault: one container per export, wherever its parts sit.

> _Byline: Claude Code · Opus 5.5 · 2026-11-04_

Owner requirements (modules/Probata/probata/docs/decisions/2026-09-20-bulk-intake-owner-requirements.md, 1, 7, 8):
one Takeout = every part named ``takeout-<stamp>-<job>-<NNN>.zip|tgz`` (a "(copy N)" is the same part), presented as
one unit with one member list and no byte-joining; the set is one candidate container and each part is one whole
package, with the services inside it named as metadata (HARD RULES, Matt 2026-11-16 02:05, ``docs/OWNER-RULES.md``:
never split a file; dependent files stay with their file; Claude Code · Opus 5.5, tasks S5 and S5b); a
highly supervised flow: the app
proposes a set (parts present, parts missing, tiny/suspect parts, account to be confirmed) and nothing runs until
the owner confirms it. The parts of one export were scattered across many vault/v1 folders, so a folder scan only
ever sees part of a set. This module takes the directory walk of the whole vault root instead (``VaultListing``);
parts that sit outside the root are found by name through the shared search module.

Two steps, both read-only on sources:
* ``takeout_census`` lists every set from the directory-walk rows alone (no bytes read).
* ``propose_takeout_set`` builds the one container for a chosen set by running the owner's grouping (B) and
  Takeout detector over that set's rows; only each part's ZIP central directory and export index are read.
"""
from __future__ import annotations

import contextlib
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any, BinaryIO, Callable, Iterable, Mapping

from .grouping import takeout_part
from .inventory import inventory_from_records
from .locations import primary_storage_scheme
from .models import DiscoveryReport
from .reassembly import Lookup, reassemble

#: A part this small cannot hold export data (the owner's census found a 174-byte part, 2026-09-20).
SUSPECT_PART_BYTES = 1024


def set_key(stem: str, job: str) -> str:
    """The readable name of one export: ``<stamp>-<job>`` (or ``<stamp>`` for a single-job export)."""
    return stem + ("-" + job if job else "")


def part_name(stem: str, job: str, number: int, width: int = 3) -> str:
    return f"takeout-{set_key(stem, job)}-{number:0{width}d}.zip"


def takeout_census(rows: Iterable[Mapping[str, Any]], *, key_prefix: str = "") -> list[dict]:
    """Every Takeout part set in catalog rows, with what is present, missing and suspect.

    Inputs: directory-walk rows ({key, size, ...}); ``key_prefix`` is stripped for display. Output: one dict per
    set, sorted by set: ``stem``, ``job``, ``set``, ``parts`` (distinct part numbers present), ``copies``
    (extra copies of a part), ``highest_part``, ``missing_parts`` (names), ``suspect_parts`` (keys under
    SUSPECT_PART_BYTES), ``folders`` (where its parts sit), ``bytes`` (one copy of each part), ``keys``.
    The highest part number seen is the only evidence of how many parts exist; a set whose last parts are
    all lost looks complete. Effects: none.
    """
    sets: dict[tuple[str, str], dict[int, list[Mapping[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        hit = takeout_part(PurePosixPath(row["key"]).name)
        if hit:
            stem, job, number = hit
            sets[(stem, job)][number].append(row)
    out = []
    for (stem, job), parts in sorted(sets.items()):
        top = max(parts)
        missing = [n for n in range(1, top + 1) if n not in parts]
        keys = sorted(r["key"] for copies in parts.values() for r in copies)
        out.append({
            "stem": stem, "job": job, "set": set_key(stem, job),
            "parts": len(parts), "copies": sum(len(c) - 1 for c in parts.values()), "highest_part": top,
            "missing_parts": [part_name(stem, job, n) for n in missing],
            "suspect_parts": [r["key"][len(key_prefix):] if r["key"].startswith(key_prefix) else r["key"]
                              for copies in parts.values() for r in copies
                              if r.get("size") is not None and r["size"] < SUSPECT_PART_BYTES],
            "folders": sorted({PurePosixPath(k[len(key_prefix):] if k.startswith(key_prefix) else k).parent.as_posix()
                               for k in keys}),
            "bytes": sum(min((r.get("size") or 0) for r in copies) for copies in parts.values()),
            "keys": keys,
        })
    return out


def set_finding(entry: Mapping[str, Any], container_id: str) -> dict:
    """The owner's proposal screen as a finding: parts present, missing, suspect, folders; account to confirm."""
    detail = (f"{entry['parts']} of {entry['highest_part']} parts found across {len(entry['folders'])} folder(s)"
              f"{f', {len(entry['missing_parts'])} missing' if entry['missing_parts'] else ''}"
              f"{f', {len(entry['suspect_parts'])} suspect (under {SUSPECT_PART_BYTES} bytes)' if entry['suspect_parts'] else ''}"
              f"{f', {entry['copies']} extra copies' if entry['copies'] else ''}. "
              "Parts are matched by name across the vault root's directory listing; confirm the account and "
              "the parts before anything runs.")
    return {"code": "takeout_set", "container_id": container_id, "set": entry["set"], "stem": entry["stem"],
            "job": entry["job"], "parts_found": entry["parts"], "highest_part": entry["highest_part"],
            "missing_parts": entry["missing_parts"], "suspect_parts": entry["suspect_parts"],
            "copies": entry["copies"], "folders": entry["folders"], "bytes": entry["bytes"],
            "paths": entry["missing_parts"] + entry["suspect_parts"], "detail": detail}


def propose_takeout_set(rows: list[Mapping[str, Any]], *, set_name: str, key_prefix: str, bucket: str,
                        opener: Callable[[str], contextlib.AbstractContextManager[BinaryIO]], lookup: Lookup,
                        identity: str) -> tuple[DiscoveryReport, dict[str, Any]]:
    """Build the one container for a Takeout set from the directory-walk rows of all its parts.

    Inputs: catalog rows (every Takeout part under ``key_prefix``), the chosen ``set_name`` (``<stamp>-<job>``),
    the bucket, an opener for a path relative to ``key_prefix`` (the read-only vault mount), the bucket-wide
    name lookup, and the scan identity (the same for every set, so a set always gets the same container ID).
    Output: (report, stats). The report holds exactly one google_takeout container whose members are every part
    of the set from every folder, one whole package per part from the owner's Takeout detector (archive_browser.html
    indexes, account e-mail signals), and a ``takeout_set`` finding. Raises KeyError when the set is unknown.
    Effects: reads only the ZIP central directories and export indexes the detector opens.
    """
    census = {entry["set"]: entry for entry in takeout_census(rows, key_prefix=key_prefix)}
    if set_name not in census:
        raise KeyError(set_name)
    entry = census[set_name]
    wanted = set(entry["keys"])
    scheme = primary_storage_scheme()
    records = [{"uri": f"{scheme}://{bucket}/{r['key']}", "path": r["key"][len(key_prefix):], "size": r.get("size"),
                "sha256": None, "version_id": r.get("object_version_id"), "kind": "file",
                "metadata": {"source": "mount_scan", "provider": scheme, "bucket": bucket, "key": r["key"],
                             "sha1": r.get("sha1"), "md5": r.get("md5"), "modtime": r.get("modtime")}}
               for r in rows if r["key"] in wanted]
    report, stats = reassemble(inventory_from_records(records), opener=opener, lookup=lookup, scope=key_prefix,
                               provider="google_takeout", identity=identity, root_name="")
    takeouts = [c for c in report.containers if c.provider == "google_takeout"]
    if len(takeouts) != 1:
        raise RuntimeError(f"Takeout set {set_name} grouped into {len(takeouts)} containers; expected one")
    container = takeouts[0]
    container.metadata["takeout_set"] = {k: entry[k] for k in ("stem", "job", "set", "parts", "highest_part", "copies")}
    container.metadata["owner_confirmation"] = "required: account, parts and gaps (requirement 7)"
    report.unresolved.append(set_finding(entry, container.id))
    stats["set"] = set_name
    stats["folders"] = len(entry["folders"])
    return report, stats
