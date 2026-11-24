"""Copy quality from Unity's file index, for the places Container Studio chooses or shows copies.

Unity ``casevault.index.files`` carries ``copy_quality`` per file, keyed by content (Matt 2026-11-23 17:53: "you should
get not the fucking scrambled fucking copies"; proposal ``docs/planning/copy-quality-20261123/PROPOSAL.md``, approved
"Yes, as proposed"): ``scrambled``, ``zero_filled`` and ``empty`` are known-bad; ``scrambled_suspect`` is flagged only,
never excluded; ``verified_good``; None = unchecked, NOT proven good. ``good_copy_sha1`` names a scrambled copy's
intact twin (different bytes, same name and size).

``mark_members`` is the mount scan's step: after detection it looks up each scanned file's B2 key in Unity and writes
the three fields into its metadata (inventory rows and package members). It never filters, moves or re-ranks a file;
a lookup failure is reported in the returned stats, never a failed scan. Byline: Claude Code · Opus 5.5 · 2026-11-24
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .models import DiscoveryReport

BAD_QUALITY = frozenset({"scrambled", "zero_filled", "empty"})
# What a chooser that pins one member's location refuses (the rescan re-find): bytes that are not the file. An empty
# file is a real zero-byte file, so it is shown and ranked last but never refused: refusing it would unpin every empty
# member of a package (packages stay whole). Agent choice 2026-11-24 (Claude Code), not a ruling by Matt; he can flip it.
REFUSE_QUALITY = frozenset({"scrambled", "zero_filled"})
QUALITY_FIELDS = ("copy_quality", "quality_basis", "good_copy_sha1")

# keys -> {key: {copy_quality, quality_basis, good_copy_sha1}} (``WorkbenchSearchClient.quality``)
QualityLookup = Callable[[list[str]], dict[str, dict[str, Any]]]


def mark_members(report: DiscoveryReport, key_prefix: str, lookup: QualityLookup) -> dict[str, Any]:
    """Write Unity's copy quality into every scanned file and package member, by B2 key; report known-bad ones.

    Inputs: a discovery report whose paths are relative to the scanned folder, the B2 key prefix that folder stands
    for (``""`` = bucket top; ends with ``/`` otherwise) and the lookup. Effects: every inventory file row (saved as a
    container's source occurrence) and every package member that Unity holds gets ``metadata.copy_quality``,
    ``quality_basis`` and ``good_copy_sha1``; files Unity does not hold are left as they are. One ``known_bad_copy``
    finding per container that has scrambled, zero-filled or empty files, naming them and their twins. Output:
    ``{keys, in_index, by_quality, error}`` (counted per file key). Never raises for a lookup failure.
    """
    files = [r for r in report.inventory if r.kind == "file" and r.path and not r.record_pointer]
    members = [m for p in report.packages for m in p.members if m.path and not m.record_pointer]
    keys = sorted({key_prefix + x.path for x in [*files, *members]})
    stats: dict[str, Any] = {"keys": len(keys), "in_index": 0, "by_quality": {}, "error": None}
    if not keys:
        return stats
    try:
        found = lookup(keys)
    except Exception as exc:  # noqa: BLE001 - quality marks are information; the scan stands without them
        stats["error"] = f"Unity quality lookup failed: {exc}"
        return stats
    stats["in_index"] = len(found)
    for key in keys:
        if key in found:
            quality = found[key].get("copy_quality") or "unchecked"
            stats["by_quality"][quality] = stats["by_quality"].get(quality, 0) + 1
    for item in [*files, *members]:
        row = found.get(key_prefix + item.path)
        if row is not None:
            item.metadata.update({k: row.get(k) for k in QUALITY_FIELDS})
    owners: dict[str, set[str]] = {}
    for container in report.containers:
        for path in container.members:
            owners.setdefault(path, set()).add(container.id)
    for package in report.packages:
        for member in package.members:
            owners.setdefault(member.path, set()).add(package.container_id)
    bad: dict[str, list[dict[str, Any]]] = {}
    for path in sorted(owners):
        row = found.get(key_prefix + path)
        if row is not None and row.get("copy_quality") in BAD_QUALITY:
            for container_id in sorted(owners[path]):
                bad.setdefault(container_id, []).append({"path": path, **{k: row.get(k) for k in QUALITY_FIELDS}})
    for container_id, rows in bad.items():
        report.unresolved.append({
            "code": "known_bad_copy", "container_id": container_id, "count": len(rows), "members": rows[:200],
            "detail": "Unity's file index marks these files scrambled, zero-filled or empty; good_copy_sha1 names "
                      "an intact twin where one is known. Marked only: nothing was left out or moved."})
    return stats
