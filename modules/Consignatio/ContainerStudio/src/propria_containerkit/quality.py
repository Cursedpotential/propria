"""Copy quality from Unity's file index, for the places Container Studio chooses or shows copies.

Unity ``casevault.index.files`` carries ``copy_quality`` per file, keyed by content (Matt 2026-11-23 17:53: "you should
get not the fucking scrambled fucking copies"; proposal ``docs/planning/copy-quality-20261123/PROPOSAL.md``, approved
"Yes, as proposed"): ``scrambled``, ``zero_filled`` and ``empty`` are known-bad; ``scrambled_suspect`` is flagged only,
never excluded; ``verified_good``; None = unchecked, NOT proven good. ``good_copy_sha1`` names a scrambled copy's
intact twin (different bytes, same name and size).

``mark_members`` is the mount scan's step: after detection it looks up each member's B2 key in Unity and writes the
three fields into the member's metadata. It never filters, moves or re-ranks a member; a lookup failure is reported in
the returned stats, never a failed scan. Byline: Claude Code · Opus 5.5 · 2026-11-24
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .models import DiscoveryReport

BAD_QUALITY = frozenset({"scrambled", "zero_filled", "empty"})
QUALITY_FIELDS = ("copy_quality", "quality_basis", "good_copy_sha1")

# keys -> {key: {copy_quality, quality_basis, good_copy_sha1}} (``WorkbenchSearchClient.quality``)
QualityLookup = Callable[[list[str]], dict[str, dict[str, Any]]]


def mark_members(report: DiscoveryReport, key_prefix: str, lookup: QualityLookup) -> dict[str, Any]:
    """Write Unity's copy quality into every package member's metadata, by B2 key; report known-bad members.

    Inputs: a discovery report whose member paths are relative to the scanned folder, the B2 key prefix that folder
    stands for (``""`` = bucket top; ends with ``/`` otherwise) and the lookup. Effects: each member Unity holds gets
    ``metadata.copy_quality``, ``quality_basis`` and ``good_copy_sha1`` (members Unity does not hold are left as they
    are); one ``known_bad_copy`` finding per container that has scrambled, zero-filled or empty members, naming them
    and their twins. Output: ``{keys, in_index, by_quality, error}``. Never raises for a lookup failure.
    """
    members = [m for p in report.packages for m in p.members if m.path and not m.record_pointer]
    keys = sorted({key_prefix + m.path for m in members})
    stats: dict[str, Any] = {"keys": len(keys), "in_index": 0, "by_quality": {}, "error": None}
    if not keys:
        return stats
    try:
        found = lookup(keys)
    except Exception as exc:  # noqa: BLE001 - quality marks are information; the scan stands without them
        stats["error"] = f"Unity quality lookup failed: {exc}"
        return stats
    stats["in_index"] = len(found)
    bad: dict[str, list[dict[str, Any]]] = {}
    for package in report.packages:
        for member in package.members:
            row = found.get(key_prefix + member.path) if member.path and not member.record_pointer else None
            if row is None:
                continue
            member.metadata.update({k: row.get(k) for k in QUALITY_FIELDS})
            quality = row.get("copy_quality") or "unchecked"
            stats["by_quality"][quality] = stats["by_quality"].get(quality, 0) + 1
            if quality in BAD_QUALITY:
                bad.setdefault(package.container_id, []).append(
                    {"path": member.path, "package_id": package.id, **{k: row.get(k) for k in QUALITY_FIELDS}})
    for container_id, rows in bad.items():
        report.unresolved.append({
            "code": "known_bad_copy", "container_id": container_id, "count": len(rows), "members": rows[:200],
            "detail": "Unity's file index marks these members scrambled, zero-filled or empty; good_copy_sha1 names "
                      "an intact twin where one is known. Marked only: nothing was left out or moved."})
    return stats
