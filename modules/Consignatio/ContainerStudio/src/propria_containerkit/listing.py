"""Container listing: containers -> packages -> member files with B2 locators, from committed membership.

> _Byline: Claude Code · Opus 5.5 · 2026-11-09; relative_path null when no layout is set, 2026-11-13_

This is the read contract the Go engine and the Studio UI share (``container-studio.listing/v1``). It reads
only committed membership revisions of working containers: discovery proposals and excluded members are never
listed. Each file carries its B2 locator (bucket, key, version, size) and the hashes the catalog row had when
it was observed (SHA-1 and MD5 from the Unity file index at adoption; SHA-256 when known). Read-only; no source bytes are read.
"""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

from .membership import MembershipError, MembershipStore
from .metadata_paths import CELL_METADATA, LEGACY_METADATA
from .workspace import digest_id

CONTRACT = "container-studio.listing/v1"
from .locations import DEFAULT_BUCKET as HOME_BUCKET, accepted_storage_schemes, primary_storage_bucket, primary_storage_home_root
HOME_ROOT = primary_storage_home_root()
SUMMARY_KIND = "listing_summary/v2"  # v2 (2026-11-23): each package carries its ``folder``


HOME_FOLDER_FIELD = "home_folder"  # key in the container head's payload; set once at creation (Matt 2026-11-23 08:36)


def stored_home_folder(row: dict | None, container_id: str) -> str:
    """Return the home folder name STORED on a container head, or ``container_id`` for one that has none.

    Input: the ``cs_container`` head row (or None) and the container ID. Output: the folder name under
    ``vault/propria-containers/``. A container created before Name + ID folders has no stored folder and keeps its
    ``<ctr_id>`` folder; nothing is renamed or moved. Pure; never recomputes a folder from the label.
    """
    folder = ((row or {}).get("payload") or {}).get(HOME_FOLDER_FIELD)
    return folder if isinstance(folder, str) and folder else container_id


def home_of(container_id: str, folder: str | None = None, written: dict | None = None) -> dict:
    """Return the Cell's B2 home, canonical keys and known legacy read keys.

    ``folder`` is the stored home folder (``stored_home_folder``); without it the legacy ``<ctr_id>`` folder is used
    (owner ruling 2026-11-09). Readers that have a workspace call ``home_for`` so they never guess the folder.
    """
    prefix = f"{primary_storage_home_root()}/{folder or container_id}/"
    metadata_prefix = f"{prefix}{CELL_METADATA}/"
    legacy_prefix = f"{prefix}{LEGACY_METADATA}/"
    keys = (written or {}).get("keys", [])
    selected = (legacy_prefix if metadata_prefix + "manifest.json" not in keys
                and legacy_prefix + "manifest.json" in keys else metadata_prefix)
    return {"bucket": primary_storage_bucket(), "prefix": prefix, "metadata_prefix": metadata_prefix,
            "propria_prefix": legacy_prefix,
            "manifest_key": selected + "manifest.json",
            "inventory_key": selected + "inventory.parquet",
            "legacy_manifest_key": legacy_prefix + "manifest.json",
            "legacy_inventory_key": legacy_prefix + "inventory.parquet",
            "folder": folder or container_id}


def home_for(workspace, container_id: str) -> dict:
    """The home of one container read from its stored head: the one way a later reader finds the folder."""
    return home_of(container_id, stored_home_folder(workspace.get_container(container_id), container_id))


def b2_locator(uri: str | None) -> dict | None:
    """Split ``<scheme>://bucket/key`` for any accepted storage scheme into bucket and key; else None."""
    if not uri:
        return None
    scheme, sep, rest = uri.partition("://")
    if not sep or scheme not in accepted_storage_schemes():
        return None
    bucket, _, key = rest.partition("/")
    # Pinned locators are percent-encoded except '/' (pins.b2_uri, placement); the listing shows the real key.
    key = unquote(key)
    return {"bucket": bucket, "key": key} if bucket and key else None


def _hashes(occurrence: dict | None) -> dict:
    """Read the catalog hashes saved with an observation; absent values stay None, never invented."""
    payload = (occurrence or {}).get("payload") or {}
    meta = payload.get("metadata") or {}
    return {"sha1": meta.get("sha1") or payload.get("sha1"), "md5": meta.get("md5") or payload.get("md5"),
            "sha256": payload.get("sha256") or meta.get("sha256")}


class ContainerListing:
    """Read committed membership as the engine-facing listing. One instance per request; holds no state."""

    def __init__(self, workspace):
        self.ws = workspace
        self.store = MembershipStore(workspace)

    def containers(self, after: str = "", limit: int = 100) -> dict:
        """List working containers that have a committed revision, keyset-paged by container ID.

        Inputs: ``after`` (the previous page's ``next_cursor``), ``limit`` 1-500. Output: ``{contract,
        containers, next_cursor}``; each container has its head revision, digest, counts and B2 home.
        Read-only. Pick ``container`` for one container's packages and files.
        """
        if not 1 <= limit <= 500:
            raise MembershipError("invalid_page_size", "Page size must be 1-500", 422)
        rows = self.ws._query(
            "SELECT * FROM cs_container WHERE record_kind = 'working' AND (membership_revision ?? 0) >= 1 "
            "AND unit_id > $after ORDER BY unit_id LIMIT $limit;", {"after": after, "limit": limit + 1})
        items = []
        for row in rows[:limit]:
            row = self.ws._strip(row)
            header = self.store._revision(row["container_id"])
            summary = self._summary(row["container_id"], header)
            items.append(self._head(row, header) | {"counts": summary["counts"]})
        return {"contract": CONTRACT, "containers": items,
                "next_cursor": rows[limit - 1]["unit_id"] if len(rows) > limit else None}

    def container(self, container_id: str, revision: int | None = None, after: str = "",
                  limit: int = 500, package_id: str | None = None) -> dict:
        """Return one container's packages and a page of its included member files at one committed revision.

        Inputs: container ID, ``revision`` (default: the head), ``after`` cursor, ``limit`` 1-2000, optional
        ``package_id`` (only that package's files; the package list is unchanged). Output:
        ``{contract, container_id, label, membership_revision, membership_revision_id, membership_digest,
        home, packages, files, next_cursor}``. The cursor is bound to the revision, so a page walk never mixes
        revisions; the package list repeats on every page. Read-only.
        """
        head, header, entries, next_cursor = self.entries_page(container_id, revision, after, limit, package_id)
        summary = self._summary(container_id, header)
        return (self._head(head, header) | {
            "packages": summary["packages"], "counts": summary["counts"],
            "files": self._files(entries), "next_cursor": next_cursor})

    def entries_page(self, container_id: str, revision: int | None = None, after: str = "", limit: int = 500,
                     package_id: str | None = None) -> tuple[dict, dict, list[dict], str | None]:
        """One revision-bound page of the raw included membership entries (the paging ``container`` shapes).

        Output: ``(head row, revision header, entries, next_cursor)``. Entries keep their full ``source`` record
        (observation ID, locator, pins) for callers that must look the object up, not just list it. Read-only.
        """
        if not 1 <= limit <= 2000:
            raise MembershipError("invalid_page_size", "Page size must be 1-2000", 422)
        head = self.store._head(container_id)
        header = self.store._revision(container_id, revision)
        prefix = header["unit_id"] + ":"
        if after and not after.startswith(prefix):
            raise MembershipError("cursor_revision_mismatch", "Cursor belongs to another membership revision")
        last = after[len(prefix):] if after else ""
        files: list[dict] = []
        cursor = last
        more = False
        # Excluded entries are skipped, so read in batches until the page is full or the revision ends.
        while len(files) < limit:
            rows = self.ws._query(
                "SELECT unit_id, decision_json FROM cs_membership_entry WHERE revision_id = $revision "
                "AND unit_id > $after ORDER BY unit_id LIMIT $batch;",
                {"revision": header["entry_revision_id"], "after": cursor, "batch": 1000})
            if not rows:
                break
            for row in rows:
                cursor = row["unit_id"]
                entry = json.loads(row["decision_json"])
                if entry["decision"] == "include" and (package_id is None or entry["package_id"] == package_id):
                    files.append(entry)
                    if len(files) == limit:
                        break
            if len(files) == limit:
                more = bool(self.ws._query(
                    "SELECT VALUE unit_id FROM cs_membership_entry WHERE revision_id = $revision "
                    "AND unit_id > $after LIMIT 1;", {"revision": header["entry_revision_id"], "after": cursor}))
                break
        return head, header, files, prefix + cursor if more else None

    def all_files(self, container_id: str, revision: int | None = None) -> tuple[dict, list[dict]]:
        """Return the listing head and every included file of one revision (for metadata writing)."""
        page = self.container(container_id, revision, limit=2000)
        files = list(page["files"])
        while page["next_cursor"]:
            page = self.container(container_id, page["membership_revision"], page["next_cursor"], 2000)
            files.extend(page["files"])
        return page | {"files": []}, files

    def _head(self, row: dict, header: dict) -> dict:
        """Shape the container header fields shared by both listing calls."""
        first = self.ws._read("cs_membership_revision", digest_id(row["container_id"], "1")) or {}
        written = self._home_state(row["container_id"])
        return {"contract": CONTRACT, "container_id": row["container_id"], "label": row.get("label"),
                "created_at": first.get("committed_at"), "membership_revision": header["revision"],
                "membership_revision_id": header["unit_id"], "membership_digest": header["digest"],
                "home": home_of(row["container_id"], stored_home_folder(row, row["container_id"]), written)
                        | {"written": written}}

    def _home_state(self, container_id: str) -> dict | None:
        """The last metadata write recorded for this container (revision, keys, error), or None."""
        record = self.ws._read("cs_meta", digest_id("home-write", container_id))
        return record.get("result") if record else None

    def _summary(self, container_id: str, header: dict) -> dict:
        """Per-package file counts and bytes for one immutable revision, computed once and cached in cs_meta."""
        key = digest_id(SUMMARY_KIND, header["unit_id"], header["digest"])
        cached = self.ws._read("cs_meta", key)
        if cached:
            return cached["summary"]
        _, entries, packages = self.store.snapshot(container_id, header["revision"])
        stats: dict[str | None, dict] = {}
        for entry in entries:
            if entry["decision"] != "include":
                continue
            item = stats.setdefault(entry["package_id"], {"file_count": 0, "bytes": 0})
            item["file_count"] += 1
            item["bytes"] += entry["source"].get("size") or 0
        listed = []
        for pid, package in sorted(packages.items()):
            definition = package["definition"]
            evidence = definition.get("evidence") or []
            listed.append({"package_id": pid, "package_revision": package["package_revision"],
                           "label": definition.get("group_key"),
                           # The package's folder in the container home (stored at adoption since 2026-11-23).
                           "folder": definition.get("folder"), "kind": definition.get("kind"),
                           "representation": definition.get("representation"),
                           "detector": definition.get("detector") or (evidence[0].get("rule") if evidence else None),
                           "identity": definition.get("identity") or {}, "stats": definition.get("stats") or {},
                           **stats.get(pid, {"file_count": 0, "bytes": 0})})
        loose = stats.get(None, {"file_count": 0, "bytes": 0})
        summary = {"packages": listed,
                   "counts": {"packages": len(listed), "files": sum(s["file_count"] for s in stats.values()),
                              "bytes": sum(s["bytes"] for s in stats.values()),
                              "loose_files": loose["file_count"]}}
        self.ws._write("cs_meta", key, {"unit_id": key, "kind": SUMMARY_KIND, "revision_id": header["unit_id"],
                                        "summary": summary})
        return summary

    def _files(self, entries: list[dict]) -> list[dict]:
        """Shape included entries as listing files, joining each to its saved observation for hashes."""
        ids = sorted({entry["source"]["observation_id"] for entry in entries})
        occurrences = {}
        for start in range(0, len(ids), 500):
            rows = self.ws._query("SELECT * FROM $records;",
                                  {"records": [self.ws._rid("cs_occurrence", oid) for oid in ids[start:start + 500]]})
            occurrences.update({row["unit_id"]: row for row in rows or []})
        files = []
        for entry in entries:
            source = entry["source"]
            occurrence = occurrences.get(source["observation_id"])
            locator = b2_locator(source.get("source_locator"))
            internal = source.get("internal_locator") or {}
            files.append({
                "association_id": entry["association_id"], "package_id": entry["package_id"],
                "role": entry["role"], "required": entry["required"],
                # Null means no layout is set; the scan path is never offered as a destination (owner, 2026-11-13).
                "relative_path": entry.get("container_relative_path"),
                "record_pointer": internal.get("value"),
                "uri": source.get("source_locator"),
                "b2": (locator | {"version_id": source.get("source_version_id"), "size": source.get("size"),
                                  **_hashes(occurrence),
                                  # A pinned source carries the Unity row's hashes (pins.pinned_source).
                                  **{k: v for k, v in (source.get("catalog") or {}).items()
                                     if k in ("sha1", "sha256") and v}}) if locator else None,
                "version_state": source.get("version_state"),
                # Why a member is not pinned (processing refuses it for this reason); None when pinned.
                "unpinned_reason": source.get("unpinned_reason"),
                "catalog": source.get("catalog"),
                "source_occurrence_id": source.get("source_occurrence_id")})
        return files
