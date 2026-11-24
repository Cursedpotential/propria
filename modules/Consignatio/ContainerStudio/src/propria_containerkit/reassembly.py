"""Reassemble a scanned folder's containers: confirm from their own indexes, then look elsewhere (plan C2, §2a).

A directory scan proposes containers from the folder's file list alone. Reassembly then runs the normal
provider detectors over those same rows through ``CatalogStorage``: listings and sizes come
from the walk, and bytes are fetched only when a detector opens a file (a TXT attachment
list, a ZIP central directory, an export index). Whatever a container's own index expects but
its scope does not hold is looked up by name through the platform's one search module, so a
piece that was split off and moved (even into the Case Vault already) is found and linked as a
candidate with its evidence, or reported missing with the exact scope that was searched.
Nothing here moves, copies or deletes; matches by name are candidates until the owner confirms.
"""
from __future__ import annotations

import contextlib
from typing import Any, BinaryIO, Callable, Iterable, Iterator, Mapping

from .engine import discover
from .quality import BAD_QUALITY
from .models import DiscoveryReport, InventoryRow, ObjectInfo

Lookup = Callable[[str], list[Mapping[str, Any]]]


def quality_rank(hit: Mapping[str, Any]) -> int:
    """Sort key for name-lookup hits by Unity's ``copy_quality``: verified_good 0, unchecked or suspect 1, bad 2.

    Replaces the folder-name ranking (``_quarantine``, ``to_be_deleted``...), which broke the rule that folders never
    decide what counts (docs/OWNER-RULES.md; copy-quality proposal §4, Matt 2026-11-23). Bad = scrambled, zero_filled,
    empty: ranked last, never dropped (they are still where the file was found).
    """
    quality = hit.get("copy_quality")
    return 0 if quality == "verified_good" else 2 if quality in BAD_QUALITY else 1


class CatalogStorage:
    """Read-only Storage over catalog rows: list/stat from the rows, bytes from ``opener`` on demand.

    Inputs: inventory rows (paths relative to the scanned prefix), an opener that returns a
    binary file for a relative path, and an identity string. Effects: only ``open`` touches the
    object store, and only for files a detector asks for. ``write`` is refused.
    """

    def __init__(self, rows: Iterable[InventoryRow], opener: Callable[[str], contextlib.AbstractContextManager[BinaryIO]],
                 *, identity: str):
        self.rows = {r.path: r for r in rows if r.kind == "file" and r.path}
        self.opener = opener
        self.identity = identity
        self.opened: list[str] = []

    def _info(self, row: InventoryRow) -> ObjectInfo:
        return ObjectInfo(uri=row.uri, key=row.path, size=row.size or 0, version_id=row.version_id,
                          modified_at=row.metadata.get("modtime"), metadata=dict(row.metadata))

    def list(self, prefix: str = "") -> Iterator[ObjectInfo]:
        """Catalog rows under ``prefix``, in key order; no object-store listing."""
        for path in sorted(self.rows):
            if path.startswith(prefix):
                yield self._info(self.rows[path])

    def stat(self, key: str) -> ObjectInfo | None:
        """The catalog's record of one object, or None."""
        row = self.rows.get(key)
        return self._info(row) if row else None

    def open(self, key: str) -> contextlib.AbstractContextManager[BinaryIO]:
        """Fetch one object's bytes on demand; records which objects were read."""
        if key not in self.rows:
            raise FileNotFoundError(key)
        self.opened.append(key)
        return self.opener(key)

    def write(self, key: str, body: BinaryIO, length: int) -> ObjectInfo:
        raise PermissionError("CatalogStorage is read only")


def reassemble(rows: list[InventoryRow], *, opener: Callable[[str], contextlib.AbstractContextManager[BinaryIO]],
               lookup: Lookup, scope: str, provider: str = "auto",
               identity: str = "vault-scan", root_name: str = "") -> tuple[DiscoveryReport, dict[str, Any]]:
    """Confirm catalog proposals from their own indexes and look for what they expect bucket-wide.

    Inputs: the catalog rows of one scope (e.g. a folder of vault/v1), a byte opener, a lookup
    that returns the search module's hits for a file name anywhere in the file index, and a scope label for
    reports. Output: (report, stats). The report holds the confirmed containers and packages, a
    FOUND_ELSEWHERE_CANDIDATE relationship for each expected file found outside the scope (with
    key, size, version and SHA-1 of every hit), and an ``expected_not_found`` entry naming the
    scope searched for each that was not. Effects: byte reads only of files detectors open; one
    lookup per unresolved name. Names never become members on their own: the owner confirms.
    """
    storage = CatalogStorage(rows, opener, identity=identity)
    report = discover(storage, provider=provider, source_id=identity,
                      root_name=root_name or scope.rstrip("/").rpartition("/")[2])
    report.status = "index_confirmed_proposal"
    found = not_found = 0
    extra: list[dict[str, Any]] = []
    for issue in report.unresolved:
        names = issue.get("filenames") or []
        if not names:
            continue
        for name in names:
            # Good copies first, known-bad copies last, by Unity's copy_quality; folders never rank (stable sort).
            hits = sorted((dict(h) for h in lookup(name)), key=quality_rank)[:15]
            if hits:
                found += 1
                report.relationships.append({
                    "type": "FOUND_ELSEWHERE_CANDIDATE", "container_id": issue.get("container_id"),
                    "expected_by": issue.get("reference_source"), "name": name, "candidates": hits,
                    "basis": "the container's own index names this file; the file index holds a file of that "
                             "name elsewhere; bytes not compared",
                    "confidence": "candidate"})
            else:
                not_found += 1
                extra.append({"code": "expected_not_found", "container_id": issue.get("container_id"),
                              "expected_by": issue.get("reference_source"), "name": name,
                              "searched": "name search of the file index (at most 100 rows per name)", "scope": scope})
    report.unresolved.extend(extra)
    stats = {"scope": scope, "rows": len(storage.rows), "objects_read": len(storage.opened),
             "expected_found_elsewhere": found, "expected_not_found": not_found,
             "containers": len(report.containers), "packages": len(report.packages)}
    return report, stats
