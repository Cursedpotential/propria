"""Temporal Activities that pin, inventory, write manifests for and mark containers and packages.

Inputs: JSON requests from the Go ContainerWorkflow. Outputs: small summaries (never member
lists). Effects: B2 reads, SurrealDB catalog writes and, only with a configured write credential,
manifest PUTs. Each Activity does one thing and is idempotent, so Temporal may retry it. Members
move through the catalog in pages; nothing here is capped by how large a container is.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
import zipfile
from collections.abc import AsyncIterator
from contextlib import suppress
from pathlib import Path, PurePosixPath
from typing import Any

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.store import ContextConflict
from ..object_store import ObjectStore, configured_credentials
from . import container_catalog as catalog
from .container_inventory import (
    TarFormatError,
    archive_kind,
    list_objects,
    map_entries,
    tar_entries,
    zip_entries,
)
from .container_manifest import (
    SCHEMA_CONTAINER,
    SCHEMA_PACKAGE,
    ManifestObjectStore,
    ManifestRefused,
    ManifestWriteError,
    entry_view,
    lock_state,
    member_view,
    spool_manifest,
    write_capability,
    write_credentials,
)
from .container_models import (
    ARCHIVE_SUFFIXES,
    ContainerRoot,
    configured_roots,
    manifest_keys,
)
from .synapse_activity import graph_session
from .unit_models import UnitDeclaration

SELECTION = "ContainerSelection"
# Keys per ListObjectVersions page while looking for one live object under a folder (any_under).
EXISTENCE_PAGE = 100


def beat(*details: Any) -> None:
    """Heartbeat the running Activity; a call outside an Activity (unit tests) is ignored."""
    with suppress(RuntimeError):
        activity.heartbeat(*details)


def refuse(message: str) -> ApplicationError:
    """Build a non-retryable error for a request no retry can fix."""
    return ApplicationError(message, type=SELECTION, non_retryable=True)


def resolve(command: dict) -> tuple[ContainerRoot, str, str, str]:
    """Validate the trusted fields of a workflow command and resolve its root.

    Output: (root, subject, matter, container_id). Raises a non-retryable error for an unknown
    root or a missing identity. A ``mode`` field from an older client is ignored.
    """
    subject, matter = command.get("subject", ""), command.get("matter_id", "")
    container_id = command.get("container_id", "")
    if not (subject.strip() and matter.strip() and container_id.strip()):
        raise refuse("Exact subject, matter and container required")
    root = configured_roots().get(command.get("root", ""))
    if root is None:
        raise refuse("Unknown or unavailable source root")
    return root, subject, matter, container_id


def spool_dir() -> Path:
    """Return the directory for manifest spool files (INTAKE_SPOOL_DIR or the system temp dir)."""
    configured = os.environ.get("INTAKE_SPOOL_DIR", "").strip()
    return Path(configured) if configured else Path(tempfile.gettempdir())


async def find_archive(
    store: ObjectStore, root: ContainerRoot, path: str, base: str
) -> dict | None:
    """Find the container's archive object: the selected one, or ``<base>.<suffix>`` beside a
    folder.

    Inputs: store, root, selected path, container base. Output: {path, size, version_id, etag,
    last_modified} for the newest version, or None. Effects: ListObjectVersions reads, following
    the continuation markers until an archive is found or the listing ends: sibling keys and old
    versions (such as accumulated ``<base>.propria.json`` versions) can fill the first pages, so
    one page is never taken as the whole answer (Codex P2, PR 49). The archive is only ever read,
    never changed.
    """
    wanted = {path} if path != base else {base + suffix for suffix in ARCHIVE_SUFFIXES}
    key_marker = version_marker = None
    while True:
        page = await store.list_versions(
            root.key(base),
            delimiter="/",
            key_marker=key_marker,
            version_id_marker=version_marker,
            max_keys=200,
        )
        for version in page.versions:
            relative = version.key[len(root.prefix) :]
            if relative in wanted:
                return {
                    "path": relative,
                    "size": version.size,
                    "version_id": version.version_id,
                    "etag": version.etag,
                    "last_modified": version.last_modified,
                }
        if not (page.next_key_marker or page.next_version_marker):
            return None
        key_marker, version_marker = page.next_key_marker, page.next_version_marker


async def any_under(store: ObjectStore, root: ContainerRoot, prefix: str) -> bool:
    """Whether at least one live object exists below a folder prefix.

    Inputs: store, root and a root-relative folder prefix ending in ``/``. Output: True once a
    live (latest, not deleted) object is found, False when the listing ends without one.
    Effects: ListObjectVersions reads, following the version cursor page by page. A page can hold
    only delete markers or superseded versions, which ``list_versions`` filters out, so an empty
    page with a cursor means "keep looking", not "nothing here". Choose it before marking a
    folder (``create_container`` and ``intake_container_members_activity``) to confirm the folder
    still holds files; it stops at the first live object, so a populated folder costs one page.
    """
    key_marker = version_marker = None
    while True:
        page = await store.list_versions(
            root.key(prefix),
            delimiter=None,
            key_marker=key_marker,
            version_id_marker=version_marker,
            max_keys=EXISTENCE_PAGE,
        )
        if page.versions:
            return True
        if not (page.next_key_marker or page.next_version_marker):
            return False
        key_marker, version_marker = page.next_key_marker, page.next_version_marker


def merge_archive(found: dict | None, previous: dict | None) -> dict | None:
    """Combine the archive found now with the one pinned at marking time.

    Inputs: the newest listed archive (or None) and the stored archive record (or None). Output:
    the record to keep: pinned version/size stay; ``status`` is ok, changed or missing. Effects:
    none.
    """
    if found is None:
        return None if previous is None else {**previous, "status": "missing"}
    if previous is None or previous.get("key") != found["path"]:
        return {
            "key": found["path"],
            "b2_version": found["version_id"],
            "size": found["size"],
            "etag": found["etag"],
            "format": archive_kind(found["path"]) or PurePosixPath(found["path"]).suffix,
            "current_version": found["version_id"],
            "current_size": found["size"],
            "status": "ok",
        }
    same = previous["b2_version"] == found["version_id"] and previous["size"] == found["size"]
    return {
        **previous,
        "current_version": found["version_id"],
        "current_size": found["size"],
        "status": "ok" if same else "changed",
    }


@activity.defn(name="intake_container_members_activity")
async def container_members_activity(request: dict) -> dict:
    """Pin every member of a container to its exact B2 version and record it in the catalog.

    Inputs: {command} from ContainerWorkflow (root, selected path, base, container ID,
    subject, matter). Output: summary {target_revision, archive, archive_state, member_count, new,
    changed,
    missing}. Effects: B2 ListObjectVersions reads and paged SurrealDB member writes; originals are
    never touched. A refresh keeps earlier pins and flags changed or missing members instead of
    dropping them. Choose it as the first step of marking a folder or archive; refuses
    (non-retryable)
    a selection that would split or nest inside another container.
    """
    command = request["command"]
    root, subject, matter, container_id = resolve(command)
    path, base = command["path"], command["base"]
    async with httpx.AsyncClient(timeout=60) as client:
        store = ObjectStore(configured_credentials(root.scheme), root.bucket, client)
        found = await find_archive(store, root, path, base)
        extracted = await any_under(store, root, base + "/")
        async with graph_session(subject) as (cs, _, _):
            existing = await catalog.get_container(cs, matter, container_id)
            if found is None and not extracted and not existing:
                raise refuse("Nothing exists at the selected path")
            clashes = catalog.overlapping(
                await catalog.containers_in_root(cs, matter, root.root_id),
                base,
                container_id,
            )
            if clashes:
                raise refuse(
                    "Selection would split or nest inside marked container: " + clashes[0]["label"]
                )
            revision = (existing["revision"] if existing else 0) + 1
            archive = merge_archive(found, existing.get("archive") if existing else None)
            totals = {"new": 0, "ok": 0, "changed": 0}
            if extracted:
                state = "extracted" if archive else "not_applicable"
                async for page in list_objects(store, root, base + "/"):
                    counts = await catalog.write_members(
                        cs,
                        matter,
                        container_id,
                        root.root_id,
                        revision,
                        [{**item, "role": "file"} for item in page],
                    )
                    totals = {k: totals[k] + counts[k] for k in totals}
                    beat(sum(totals.values()))
            elif found is not None:
                state = "archive_only: extraction pending"
                counts = await catalog.write_members(
                    cs,
                    matter,
                    container_id,
                    root.root_id,
                    revision,
                    [{**found, "role": "archive"}],
                )
                totals = {k: totals[k] + counts[k] for k in totals}
            else:
                state = "archive_only: extraction pending"
            missing = await catalog.flag_unseen_missing(cs, matter, container_id, revision)
            members = await catalog.count_rows(
                cs, catalog.MEMBERS, matter, "container_id = $cid", cid=container_id
            )
    return {
        "target_revision": revision,
        "archive": archive,
        "archive_state": state,
        "extracted": extracted,
        "member_count": members,
        "new": totals["new"],
        "changed": totals["changed"],
        "missing": missing,
        "detail": f"{members} members pinned ({totals['new']} new, {totals['changed']} changed, "
        f"{missing} missing); archive: {state if archive else 'none'}",
    }


async def read_archive_entries(
    store: ObjectStore, archive: dict, beat_fn=beat
) -> tuple[list[dict], str]:
    """Read the archive's entries at its pinned version. Returns (entries, error text or '').

    A zip is read from its central directory with ranged GETs; tar and tar.gz are streamed once.
    A damaged archive or an unsupported format is returned as an error string (a recorded
    mismatch), not raised; transport failures raise ObjectStoreError so Temporal retries them.
    """
    key = store_key = archive["key"]
    kind = archive_kind(key)
    version = archive.get("b2_version") or None
    if kind is None:
        return (
            [],
            f"archive_format_unsupported: no inventory reader for {PurePosixPath(key).suffix}",
        )
    try:
        if kind == "zip":

            def read() -> list[dict]:
                with httpx.Client(timeout=60) as sync_client:
                    return zip_entries(store, store_key, int(archive["size"]), version, sync_client)

            return await asyncio.to_thread(read), ""
        return await tar_entries(store, store_key, version, kind == "tar.gz", beat_fn), ""
    except (zipfile.BadZipFile, TarFormatError) as exc:
        return [], f"archive_unreadable: {exc}"


@activity.defn(name="intake_archive_inventory_activity")
async def archive_inventory_activity(request: dict) -> dict:
    """List an archive's entries and map them onto the extracted files, naming every mismatch.

    Inputs: {command, members} where members is the pin summary. Output: summary {state,
    entries, matched, mismatches, mismatch_kinds, error, object_lock}. Effects: ranged GETs of a
    zip's central directory (no full download) or one streamed pass over a tar.gz; entry rows and
    member flags are written to the catalog; the archive's Object Lock state is read and recorded,
    never changed. If only the archive exists the entries are recorded as ``archive_only: extraction
    pending`` and nothing is mapped; extraction is not faked. Choose after the members step.
    """
    command, pinned = request["command"], request["members"]
    root, subject, matter, container_id = resolve(command)
    archive = pinned.get("archive")
    if not archive:
        return {
            "state": "no_archive",
            "entries": 0,
            "matched": 0,
            "mismatches": 0,
            "detail": "no archive",
        }
    revision, prefix = pinned["target_revision"], command["base"] + "/"
    async with httpx.AsyncClient(timeout=60) as client:
        store = ObjectStore(configured_credentials(root.scheme), root.bucket, client)
        entries, error = await read_archive_entries(
            store, {**archive, "key": root.key(archive["key"])}
        )
        lock = await lock_state(store, root.key(archive["key"]), archive.get("b2_version") or None)
        kinds: dict[str, int] = {}
        matched = 0
        async with graph_session(subject) as (cs, _, _):
            files: dict[str, int] = {}
            after = ""
            while pinned["extracted"]:
                page, after = await catalog.page_members(
                    cs, matter, container_id, after=after, limit=500
                )
                files.update(
                    {
                        r["path"][len(prefix) :]: r["current_size"]
                        for r in page
                        if r["role"] == "file" and r["status"] != "missing"
                    }
                )
                beat(len(files))
                if after is None:
                    break
            if pinned["extracted"]:
                results, flags = map_entries(entries, files)
                await catalog.flag_members(
                    cs,
                    matter,
                    container_id,
                    [{"path": prefix + rel, **flag} for rel, flag in flags.items()],
                )
            else:
                results = [
                    {**e, "extracted_as": None, "mismatch": None, "mismatch_detail": None}
                    for e in entries
                ]
            seen: dict[str, int] = {}
            for item in results:
                # Repeated names stay separate rows (ADR-0101: every entry is recorded).
                item["occurrence"] = seen.get(item["path"], 0)
                seen[item["path"]] = item["occurrence"] + 1
            for start in range(0, len(results), catalog.BATCH):
                await catalog.write_entries(
                    cs,
                    matter,
                    container_id,
                    revision,
                    results[start : start + catalog.BATCH],
                )
                beat(start)
            for item in results:
                if item["mismatch"]:
                    kinds[item["mismatch"]] = kinds.get(item["mismatch"], 0) + 1
                elif item["extracted_as"]:
                    matched += 1
            if pinned["extracted"]:
                for flag in flags.values():
                    if flag["mismatch"] == "extracted_not_in_archive":
                        kinds["extracted_not_in_archive"] = (
                            kinds.get("extracted_not_in_archive", 0) + 1
                        )
    if archive.get("status") == "changed":
        kinds["archive_changed"] = 1
    if archive.get("status") == "missing":
        kinds["archive_missing"] = 1
    if error:
        kinds[error.split(":", 1)[0]] = 1
    total = sum(kinds.values())
    return {
        "state": "mapped" if pinned["extracted"] else "archive_only: extraction pending",
        "entries": len(entries),
        "matched": matched,
        "mismatches": total,
        "mismatch_kinds": kinds,
        "error": error,
        "object_lock": lock,
        "detail": f"{len(entries)} entries, {matched} matched, {total} mismatches",
    }


async def member_pages(cs, matter: str, container_id: str) -> AsyncIterator[list[dict]]:
    """Yield member views for the manifest, one catalog page at a time."""
    after: str | None = ""
    while after is not None:
        rows, after = await catalog.page_members(cs, matter, container_id, after=after, limit=500)
        beat(after or "")
        if rows:
            yield [member_view(r) for r in rows]


async def entry_pages(cs, matter: str, container_id: str) -> AsyncIterator[list[dict]]:
    """Yield archive entry views for the manifest, one catalog page at a time."""
    after, occurrence = "", -1
    while True:
        rows = await catalog.page_entries(
            cs, matter, container_id, after=after, after_occurrence=occurrence, limit=500
        )
        if not rows:
            return
        after, occurrence = rows[-1]["path"], rows[-1].get("occurrence") or 0
        beat(after)
        yield [entry_view(r) for r in rows]


async def mismatch_pages(cs, matter: str, container_id: str) -> AsyncIterator[list[dict]]:
    """Yield every recorded mismatch (member rows, then entry rows) page by page."""
    # Member rows are unique by path (occurrence absent, read as 0); entry rows may repeat a path.
    where = "container_id = $cid AND mismatch != NONE AND " + catalog.AFTER_ENTRY
    for table in (catalog.MEMBERS, catalog.ENTRIES):
        after, occurrence = "", -1
        while True:
            rows = (
                await cs._query(
                    f"SELECT path, occurrence, mismatch, mismatch_detail FROM {table} WHERE "
                    f"{catalog._where(matter, where)} ORDER BY path, occurrence LIMIT 500;",
                    catalog._vars(matter, cid=container_id, after=after, occ=occurrence),
                )
            )[0]
            if not rows:
                break
            after, occurrence = rows[-1]["path"], rows[-1].get("occurrence") or 0
            yield [
                {"kind": r["mismatch"], "path": r["path"], "detail": r.get("mismatch_detail") or ""}
                for r in rows
            ]


def root_view(root: ContainerRoot) -> dict:
    """Describe a root in a manifest: id, scheme, bucket and key prefix."""
    return {"id": root.root_id, "scheme": root.scheme, "bucket": root.bucket, "prefix": root.prefix}


async def publish(
    root: ContainerRoot, relative: str, header: dict, sections: list, footer: dict
) -> dict:
    """Spool a manifest and write it as a new B2 version, or report why it was not written.

    Output: {status: written|credential_missing|failed, path, b2_version, sha256, size, detail}.
    A missing write credential is a loud ``credential_missing`` status naming what is needed; it
    is returned, not raised, so marking still records the selection with the manifest pending.
    Each call spools to its own unique file and removes only that file.
    """
    capability = write_capability()
    if capability["status"] != "ready":
        return {
            "status": "credential_missing",
            "path": relative,
            "detail": capability["detail"],
            "needed": capability["needed"],
        }
    # One file per invocation: two publishes of the same manifest path in one worker must never
    # share (truncate or unlink) each other's spool (Codex P2, PR 49).
    handle, name = tempfile.mkstemp(prefix="manifest-", suffix=".json", dir=spool_dir())
    os.close(handle)
    spool = Path(name)
    try:
        sha256, size = await spool_manifest(spool, header, sections, footer)
        async with httpx.AsyncClient(timeout=120) as client:
            store = ManifestObjectStore(write_credentials(), root.bucket, client)
            version = await store.put_manifest(root, relative, spool, sha256, size)
        return {
            "status": "written",
            "path": relative,
            "b2_version": version,
            "sha256": sha256,
            "size": size,
            "detail": f"written as B2 version {version}",
        }
    except ManifestRefused as exc:
        return {"status": "failed", "path": relative, "detail": str(exc)}
    except ManifestWriteError as exc:
        raise ApplicationError(str(exc), type="ManifestWrite") from None
    finally:
        with suppress(OSError):
            spool.unlink()


async def package_member_count(cs, matter: str, request: dict) -> int:
    """Return a package's member count: from the resolve step, or from its stored member rows.

    Inputs: catalog session, matter, the Activity request. Output: the count. Effects: one count
    read only when no resolve step ran (a ``package_manifest`` republish keeps the pinned rows).
    """
    resolved = request.get("members") or {}
    if "member_count" in resolved:
        return int(resolved["member_count"])
    return await catalog.count_rows(
        cs,
        catalog.PACKAGE_MEMBERS,
        matter,
        "package_id = $pid",
        pid=request["command"]["package_id"],
    )


@activity.defn(name="intake_write_manifest_activity")
async def write_manifest_activity(request: dict) -> dict:
    """Write the container or package manifest next to the files as a new B2 version.

    Inputs: {command, members, inventory, marked_at}. For a container the file is
    ``<name>.propria.json`` (ADR-0101 section 4): the archive's B2 version, size and every entry
    (path, size, CRC32); the member files with size and B2 version mapped to entries; mismatches;
    who marked it, when, and the revision. For a package it is
    ``<name>.packages/<pkg>.propria.json``
    referencing container members. Output: {status, path, b2_version, ...}; ``credential_missing``
    when INTAKE_MANIFEST_WRITE_CREDENTIALS is not configured (fails loudly, writes nothing).
    Effects: spooled local file, then one B2 PUT of a manifest name only; earlier revisions stay as
    B2
    versions. Choose after inventory; it never moves, copies or deletes anything else. For a
    ``package_manifest`` republish there is no ``members`` input: the stored package member rows
    are read as they are, so pins never change. A package result also carries
    ``container_manifest_b2_version``, the container manifest it referenced.
    """
    command = request["command"]
    root, subject, matter, container_id = resolve(command)
    base = command["base"]
    keys = manifest_keys(base)
    inventory = request.get("inventory") or {}
    async with graph_session(subject) as (cs, _, _):
        container = await catalog.get_container(cs, matter, container_id)
        previous = (container or {}).get("manifest") or {}
        if command["kind"] in ("package", "package_manifest"):
            package_id = command["package_id"]
            relative = keys.package(command["package_name"])
            header = {
                "schema": SCHEMA_PACKAGE,
                "package_id": package_id,
                "name": command["package_name"],
                "container_id": container_id,
                "container_manifest": {
                    "path": keys.container,
                    "revision": (container or {}).get("revision"),
                    "b2_version": previous.get("b2_version"),
                },
                "root": root_view(root),
                "marked_by": subject,
                "marked_at": request["marked_at"],
                "revision": 1,
            }

            async def rows() -> AsyncIterator[list[dict]]:
                after = -1
                while True:
                    page = await catalog.page_package_members(
                        cs, matter, package_id, after_ordinal=after
                    )
                    if not page:
                        return
                    after = page[-1]["ordinal"]
                    beat(after)
                    yield [
                        {"path": r["path"], "b2_version": r["b2_version"], "size": r["size"]}
                        for r in page
                    ]

            footer = {
                "member_count": await package_member_count(cs, matter, request),
                "kind": "package-manifest",
            }
            if not footer["member_count"]:
                raise refuse("Package has no stored members; mark it again")
            result = await publish(root, relative, header, [("members", rows())], footer)
            return {**result, "container_manifest_b2_version": previous.get("b2_version")}
        revision = request["members"]["target_revision"]
        archive = request["members"].get("archive")
        header = {
            "schema": SCHEMA_CONTAINER,
            "container_id": container_id,
            "revision": revision,
            "label": command["label"],
            "marked_by": subject,
            "marked_at": request["marked_at"],
            "root": root_view(root),
            "path": command["path"],
            "base": base,
            "kind": command["path_kind"],
            "archive": archive,
            "archive_state": request["members"]["archive_state"],
            "inventory_error": inventory.get("error") or None,
            "object_lock": inventory.get("object_lock"),
            "previous_manifest": {
                "revision": previous.get("revision"),
                "b2_version": previous.get("b2_version"),
            }
            if previous.get("b2_version")
            else None,
        }
        footer = {
            "counts": {
                "members": request["members"]["member_count"],
                "entries": inventory.get("entries", 0),
                "matched": inventory.get("matched", 0),
                "mismatches": inventory.get("mismatches", 0),
                "mismatch_kinds": inventory.get("mismatch_kinds", {}),
            },
            "kind": "container-manifest",
        }
        sections = [
            ("entries", entry_pages(cs, matter, container_id)),
            ("members", member_pages(cs, matter, container_id)),
            ("mismatches", mismatch_pages(cs, matter, container_id)),
        ]
        return await publish(root, keys.container, header, sections, footer)


def committed_by_this_request(existing: dict | None, revision: int, request: dict) -> bool:
    """Say whether a container row already holds this exact mark, so a retried commit is a no-op.

    Inputs: the stored container row (or None), the ``target_revision`` this commit would write,
    and the Activity request. Output: True when the row is at ``revision`` and was written by the
    same workflow ID or the same non-empty request key. Effects: none. A row at the same revision
    written by anyone else is a genuinely competing write and returns False, so the CAS still
    conflicts. Choose it before the CAS in ``mark_container_activity``: Temporal retries an
    Activity whose completion was lost after the write committed, and without this the stored
    revision would equal ``revision`` and the CAS (which expects ``revision - 1``) would conflict
    forever.
    """
    if not existing or existing.get("revision") != revision:
        return False
    key = (request.get("command") or {}).get("request_key") or ""
    same_workflow = existing.get("last_workflow_id") == request.get("workflow_id")
    same_key = bool(key) and existing.get("last_request_key") == key
    return same_workflow or same_key


def mark_result(row: dict, container_id: str, revision: int) -> dict:
    """Build the Activity result for a committed container row.

    Inputs: the stored (or just-built) container document, container ID and revision. Output:
    {container_id, revision, manifest_status, member_count, detail}. Effects: none. The first
    commit and a retry that finds the commit already stored return the same dict.
    """
    status = row["manifest_status"]
    return {
        "container_id": container_id,
        "revision": revision,
        "manifest_status": status,
        "member_count": row["member_count"],
        "detail": f"revision {revision} recorded; manifest {status}",
    }


@activity.defn(name="intake_mark_container_activity")
async def mark_container_activity(request: dict) -> dict:
    """Commit the container mark: one catalog row recording the revision and the manifest outcome.

    Inputs: {command, members, inventory, manifest, marked_at, workflow_id}. Output: {container_id,
    revision, manifest_status, member_count}. Effects: one CAS write of the container row (a
    concurrent refresh raises a conflict and is retried by Temporal); member rows already hold the
    pins, so a refresh never drops a mark. It is idempotent on retry: if the stored row already
    carries this ``target_revision`` and was written by this workflow (or this request key), the
    commit succeeded earlier and only its completion was lost, so the stored result is returned
    and nothing is written. A different writer at the same revision still conflicts. Choose last:
    it records what the manifest step reported (written, credential_missing or failed), so a
    missing credential leaves the mark visible and the manifest explicitly pending rather than
    silently absent.
    """
    command, pinned = request["command"], request["members"]
    inventory, manifest = request.get("inventory") or {}, request["manifest"]
    root, subject, matter, container_id = resolve(command)
    base, archive = command["base"], pinned.get("archive")
    async with graph_session(subject) as (cs, _, _):
        existing = await catalog.get_container(cs, matter, container_id)
        revision = pinned["target_revision"]
        if committed_by_this_request(existing, revision, request):
            return mark_result(existing, container_id, revision)
        count = await catalog.count_rows(
            cs, catalog.MEMBERS, matter, "container_id = $cid", cid=container_id
        )
        flagged = await catalog.count_rows(
            cs,
            catalog.MEMBERS,
            matter,
            "container_id = $cid AND status != $ok",
            cid=container_id,
            ok="ok",
        )
        mismatches = await catalog.mismatch_rows(
            cs, matter, container_id, limit=catalog.MISMATCH_HEAD
        )
        mismatches += [
            {"kind": k, "path": (archive or {}).get("key", ""), "detail": "archive level"}
            for k in (inventory.get("mismatch_kinds") or {})
            if k
            in {
                "archive_changed",
                "archive_missing",
                "archive_unreadable",
                "archive_format_unsupported",
            }
        ]
        written = manifest["status"] == "written"
        previous = (existing or {}).get("manifest") or {}
        document = {
            "revision": revision,
            "root": root.root_id,
            "path": command["path"],
            "base": base,
            "label": command["label"],
            "kind": command["path_kind"],
            "mark_paths": sorted({base, *([archive["key"]] if archive else [])}),
            "archive": archive,
            "archive_state": pinned["archive_state"],
            "inventory": {
                k: inventory.get(k)
                for k in (
                    "state",
                    "entries",
                    "matched",
                    "mismatches",
                    "mismatch_kinds",
                    "error",
                )
            },
            "object_lock": inventory.get("object_lock"),
            "member_count": count,
            "flagged_member_count": flagged,
            "manifest": {
                "status": manifest["status"],
                "path": manifest.get("path"),
                "revision": revision if written else previous.get("revision"),
                "b2_version": manifest.get("b2_version") if written else previous.get("b2_version"),
                "detail": manifest.get("detail", ""),
                "needed": manifest.get("needed", ""),
            },
            "manifest_status": manifest["status"],
            "mismatch_count": inventory.get("mismatches", 0) + flagged,
            "mismatches": mismatches[: catalog.MISMATCH_HEAD],
            "marked_by": subject,
            "marked_at": request["marked_at"],
            "first_marked_by": (existing or {}).get("first_marked_by", subject),
            "first_marked_at": (existing or {}).get("first_marked_at", request["marked_at"]),
            "last_workflow_id": request["workflow_id"],
            "last_request_key": command.get("request_key", ""),
        }
        try:
            await catalog.write_container(cs, matter, container_id, document, revision - 1)
        except ContextConflict:
            raise ApplicationError(
                "Container changed while marking; retrying", type="ContainerConflict"
            ) from None
    return mark_result(document, container_id, revision)


@activity.defn(name="intake_package_members_activity")
async def package_members_activity(request: dict) -> dict:
    """Resolve a package's selectors to container members and store the references, paged.

    Inputs: {command} with members [{path}], where a path ending in ``/`` selects every container
    member beneath that folder. Output: {member_count}. Effects: reads the container's member rows
    and writes one reference row per selected member (pinning the version the container recorded).
    Raises (non-retryable) when a selector names no member or the container is not marked: a package
    never spans containers. Choose before writing the package manifest.
    """
    command = request["command"]
    root, subject, matter, container_id = resolve(command)
    package = {
        "package_id": command["package_id"],
        "name": command["package_name"],
        "container_id": container_id,
        "root": root.root_id,
    }
    ordinal = 0
    async with graph_session(subject) as (cs, _, _):
        if await catalog.get_container(cs, matter, container_id) is None:
            raise refuse("Container is not marked")
        selected: set[str] = set()
        for selector in command["members"]:
            path = selector["path"]
            if path.endswith("/"):
                after, found = "", 0
                while True:
                    page = await catalog.members_under(cs, matter, container_id, path, after=after)
                    if not page:
                        break
                    after = page[-1]["path"]
                    fresh = [r for r in page if r["path"] not in selected]
                    selected.update(r["path"] for r in fresh)
                    found += len(page)
                    await catalog.write_package_members(
                        cs,
                        matter,
                        package,
                        [
                            {
                                "path": r["path"],
                                "b2_version": r["b2_version"],
                                "size": r["size"],
                                "ordinal": ordinal + i,
                            }
                            for i, r in enumerate(fresh)
                        ],
                    )
                    ordinal += len(fresh)
                    beat(ordinal)
                if not found:
                    raise refuse(f"No container member lies under {path}")
            else:
                row = (await catalog.existing_members(cs, matter, container_id, [path])).get(path)
                if row is None:
                    raise refuse(f"{path} is not a member of the container")
                if path not in selected:
                    selected.add(path)
                    await catalog.write_package_members(
                        cs,
                        matter,
                        package,
                        [
                            {
                                "path": path,
                                "b2_version": row["b2_version"],
                                "size": row["size"],
                                "ordinal": ordinal,
                            }
                        ],
                    )
                    ordinal += 1
    return {"member_count": ordinal, "detail": f"{ordinal} members referenced"}


@activity.defn(name="intake_mark_package_activity")
async def mark_package_activity(request: dict) -> dict:
    """Register the package as a unit that references its container, with the manifest outcome.

    Inputs: {command, members, manifest, marked_at}. Output: {package_id, revision,
    manifest_status}. Effects: validates a UnitDeclaration carrying container_id and a member count
    (no inline members), then one CAS write to ``context_unit_catalog``; the package ID is the
    unit ID, so the existing unit routes see it. Choose after the package manifest step. A
    ``package_manifest`` republish carries the package's original request key and fingerprint and no
    ``members`` input; the count comes from the stored member rows.
    """
    command, manifest = request["command"], request["manifest"]
    root, subject, matter, container_id = resolve(command)
    async with graph_session(subject) as (cs, _, _):
        member_count = await package_member_count(cs, matter, request)
    declaration = UnitDeclaration.model_validate(
        {
            "unit_id": command["package_id"],
            "unit_slug": command["package_name"],
            "boundary": "atomic-package",
            "category": "unknown",
            "content_version": f"container-{container_id}",
            "member_revision": 1,
            "revision": 1,
            "container_id": container_id,
            "member_count": member_count,
            "source_root": root.uri(command["base"] + "/"),
            "metadata": {
                "package_manifest": {
                    "status": manifest["status"],
                    "path": manifest.get("path"),
                    "b2_version": manifest.get("b2_version"),
                    "container_manifest_b2_version": manifest.get("container_manifest_b2_version"),
                    "detail": manifest.get("detail", ""),
                    "needed": manifest.get("needed", ""),
                },
                "marked_by": subject,
                "marked_at": request["marked_at"],
                "request_key": command["request_key"],
                "fingerprint": command.get("fingerprint", ""),
            },
        }
    ).model_dump(mode="json")
    async with graph_session(subject) as (cs, _, _):
        revision = await catalog.write_package_row(
            cs,
            matter,
            command["package_id"],
            container_id,
            declaration,
            command["package_name"],
        )
    return {
        "package_id": command["package_id"],
        "revision": revision,
        "manifest_status": manifest["status"],
        "detail": f"package registered; manifest {manifest['status']}",
    }


ACTIVITIES = [
    container_members_activity,
    archive_inventory_activity,
    write_manifest_activity,
    mark_container_activity,
    package_members_activity,
    mark_package_activity,
]
