"""Select and mark containers and packages (ADR-0101) through the existing Intake API.

Inputs: caller identity headers and the selection UI's requests. Outputs: roots,
a live B2 tree with catalog marks, catalog search, container and package records, and
ContainerWorkflow
progress. Effects: B2 listing reads, SurrealDB catalog reads, and Temporal starts/queries. Routes
never write the catalog or a bucket; the Go ContainerWorkflow does, through Activities.
"""

from __future__ import annotations

import asyncio
import os
from contextlib import suppress
from datetime import timedelta
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from pydantic import ValidationError

from ..catalog_source import catalog_dsn
from ..identity import Identity, caller_with_matter
from ..object_store import ObjectStore, ObjectStoreError, configured_credentials
from . import container_catalog as catalog
from .container_models import (
    MAX_PACKAGE_BODY_BYTES,
    ContainerRoot,
    CreateContainerBody,
    CreatePackageBody,
    archive_suffix,
    clean_path,
    configured_roots,
    container_base,
    container_uuid,
    package_uuid,
    slug,
)
from .container_tree import (
    ancestors,
    catalog_search,
    catalog_tree,
    connect_catalog,
    decode_cursor,
    encode_cursor,
    locate_hit,
    shape_listing,
)
from .synapse import canonical
from .synapse_activity import graph_session
from .unit_catalog import SCOPE, identity, temporal_client

WORKFLOW_NAME = "ContainerWorkflow"
CONTAINER_PREFIX, PACKAGE_PREFIX = "container-", "package-"
router = APIRouter(prefix="/context/containers", tags=["containers"])
Id = Annotated[str, Path(min_length=1, max_length=256)]
Caller = Annotated[Identity, Depends(caller_with_matter)]


def root_of(root_id: str) -> ContainerRoot:
    """Look up a configured B2 root or answer 422."""
    try:
        root = configured_roots().get(root_id)
    except ValueError:
        raise HTTPException(503, "Source roots are misconfigured") from None
    if root is None:
        raise HTTPException(422, "Unknown or unavailable source root")
    return root


def read_store(root: ContainerRoot, client: httpx.AsyncClient) -> ObjectStore:
    """Build the read-only store for a root or answer 503 when its credential is absent."""
    try:
        return ObjectStore(configured_credentials(root.scheme), root.bucket, client)
    except ObjectStoreError:
        raise HTTPException(503, "Object store credential is not configured") from None


@router.get("/roots")
async def roots(who: Caller) -> list[dict]:
    """List selectable roots: configured B2 roots, plus the Superindex catalog when it is
    configured.

    Inputs: caller identity. Output: [{id, label, kind: "b2"|"catalog"}]. Effects: environment
    read only. Choose it first; its ids are what tree, search and container creation accept.
    """
    try:
        items = [
            {"id": r.root_id, "label": r.label, "kind": "b2"} for r in configured_roots().values()
        ]
    except ValueError:
        raise HTTPException(503, "Source roots are misconfigured") from None
    if catalog_dsn():
        items.append({"id": "catalog", "label": "Superindex catalog", "kind": "catalog"})
    return items


async def join_marks(
    request_scope: Identity,
    root_id: str,
    prefix: str,
    entries: list[dict],
    *,
    scattered: bool = False,
) -> None:
    """Attach catalog marks to listed entries in place (container covering and package members).

    Inputs: caller identity, root ID, the listed folder prefix, entries whose ``path`` is relative
    to the root, and ``scattered``. Output: none. Effects: two indexed reads. A listing shares one
    folder, so that folder's ancestors cover every entry; with ``scattered`` (search hits from
    many folders) each entry's own ancestors are added so a container above any hit is found.
    """
    subject, matter = request_scope
    paths = [e["path"] for e in entries]
    if not paths:
        return
    covering = {*ancestors(prefix), *paths}
    if scattered:
        covering.update(a for path in paths for a in ancestors(path))
    async with graph_session(subject) as (cs, _, _):
        marks = await catalog.marks_for(cs, matter, root_id, paths, sorted(covering))
    for entry in entries:
        entry["marks"] = marks.get(entry["path"], [])


@router.get("/tree")
async def tree(
    who: Caller,
    root: Annotated[str, Query(min_length=1, max_length=128)],
    prefix: Annotated[str, Query(max_length=1024)] = "",
    cursor: Annotated[str, Query(max_length=2048)] = "",
) -> dict:
    """List one folder level of a root, live from B2 (or from the catalog for the catalog root).

    Inputs: root ID, folder prefix and an opaque cursor. Output: {root, prefix, entries[{name,
    path, kind: folder|file|archive, size?, modified?, b2_version?, marks[]}], next_cursor}.
    Effects:
    one B2 ListObjectVersions (or one catalog query) and one marks read. Choose it to browse; the
    live listing is the truth and carries exact versions, the catalog root may lag the bucket.
    """
    scope = who
    try:
        folder = clean_path(prefix, allow_empty=True)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if root == "catalog":
        # The catalog pages by entry name; only B2 cursors carry encoded version markers.
        dsn = catalog_dsn()
        buckets = {r.bucket for r in configured_roots().values()}
        if not dsn or len(buckets) != 1:
            raise HTTPException(503, "The Superindex catalog is not configured for one bucket")
        con = await asyncio.to_thread(connect_catalog, dsn)
        try:
            entries, nxt = await asyncio.to_thread(
                catalog_tree, con, next(iter(buckets)), folder + "/" if folder else "", after=cursor
            )
        finally:
            con.close()
        return {"root": root, "prefix": folder, "entries": entries, "next_cursor": nxt}
    try:
        key_marker, version_marker = decode_cursor(cursor)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    chosen = root_of(root)
    async with httpx.AsyncClient(timeout=60) as client:
        store = read_store(chosen, client)
        try:
            page = await store.list_versions(
                chosen.key(folder + "/" if folder else ""),
                key_marker=key_marker,
                version_id_marker=version_marker,
            )
        except ObjectStoreError:
            raise HTTPException(502, "Bucket listing failed") from None
    entries = shape_listing(chosen, folder, page)
    await join_marks(scope, chosen.root_id, folder, entries)
    return {
        "root": root,
        "prefix": folder,
        "entries": entries,
        "next_cursor": encode_cursor(page.next_key_marker, page.next_version_marker),
    }


@router.get("/search")
async def search(
    who: Caller,
    q: Annotated[str, Query(min_length=2, max_length=256)],
    root: Annotated[str, Query(max_length=128)] = "",
    cursor: Annotated[str, Query(max_length=4096)] = "",
) -> dict:
    """Search catalog object keys, optionally inside one root.

    Inputs: query text (literal, case-insensitive), optional root ID and the cursor from the
    previous page. Output: {root, entries[], next_cursor} (null at the end; pass it back as
    ``cursor`` to read the next page, so no hit is silently dropped) in the tree entry shape with
    marks. Scoped to a root, ``path`` is relative to that root.
    Unscoped, ``root`` is "catalog" and ``path`` is the full bucket key; each entry also has
    ``root`` (the configured root ID that holds the key, or null) and ``root_path`` (the path
    relative to that root, or null), and marks are joined for the matched ones. A hit with null
    ``root`` lies outside every configured root and cannot be marked. Effects: one read-only catalog
    query and one marks read per matched root. A hit is a pointer from the Superindex, not an
    ingestion decision; use the live tree for versions.
    """
    scope = who
    dsn = catalog_dsn()
    if not dsn:
        raise HTTPException(503, "The Superindex catalog is not configured")
    available = configured_roots()
    chosen = available.get(root) if root and root != "catalog" else None
    if root and root != "catalog" and chosen is None:
        raise HTTPException(422, "Unknown or unavailable source root")
    buckets = [chosen.bucket] if chosen else sorted({r.bucket for r in available.values()})
    con = await asyncio.to_thread(connect_catalog, dsn)
    try:
        try:
            entries, next_cursor = await asyncio.to_thread(
                catalog_search, con, buckets, chosen.prefix if chosen else "", q, after=cursor
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
    finally:
        con.close()
    if chosen:
        for entry in entries:
            entry.pop("bucket", None)
            entry["path"] = entry["path"][len(chosen.prefix) :]
        await join_marks(scope, chosen.root_id, "", entries, scattered=True)
        return {"root": root, "entries": entries, "next_cursor": next_cursor}
    await place_hits(scope, list(available.values()), entries)
    return {"root": "catalog", "entries": entries, "next_cursor": next_cursor}


async def place_hits(scope: Identity, roots: list[ContainerRoot], entries: list[dict]) -> None:
    """Add ``root`` and ``root_path`` to unscoped search hits and join their marks, in place.

    Inputs: caller identity, the configured roots, and hits that carry ``bucket`` and a full key as
    ``path``. Output: none. Effects: sets ``root`` (root ID or None) and ``root_path`` (path
    relative to that root or None) on every hit, removes ``bucket``, and reads marks once per
    matched root. ``path`` keeps the full bucket key. Choose it for a search that names no root,
    so the caller can mark a hit under the root and path the tree uses.
    """
    by_root: dict[str, list[dict]] = {}
    for entry in entries:
        located = locate_hit(roots, entry.pop("bucket", ""), entry["path"])
        entry["root"], entry["root_path"] = (
            (located[0].root_id, located[1]) if located else (None, None)
        )
        if located:
            by_root.setdefault(located[0].root_id, []).append(entry)
    for root_id, hits in by_root.items():
        relative = [{"path": hit["root_path"]} for hit in hits]
        await join_marks(scope, root_id, "", relative, scattered=True)
        for hit, joined in zip(hits, relative, strict=True):
            hit["marks"] = joined["marks"]


async def start_workflow(prefix: str, key: list[str], payload: dict[str, Any]) -> str:
    """Start (or join, for the same key) the Go ContainerWorkflow and return its workflow ID."""
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    queue = os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "")
    if len(canonical(payload).encode()) > MAX_PACKAGE_BODY_BYTES + 64 * 1024:
        raise HTTPException(
            413, "Command exceeds its bound; select folders instead of listing files"
        )
    client = await temporal_client()
    workflow_id = prefix + identity([SCOPE, *key])
    with suppress(WorkflowAlreadyStartedError):
        await client.start_workflow(
            WORKFLOW_NAME,
            payload,
            id=workflow_id,
            task_queue=queue,
            execution_timeout=timedelta(hours=12),
            rpc_timeout=timedelta(seconds=5),
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    return workflow_id


@router.post("", status_code=202)
async def create_container(who: Caller, body: CreateContainerBody) -> dict:
    """Mark a folder or archive as a container and start ContainerWorkflow.

    Inputs: {root, path, label?, request_key}; path is a folder or an archive. Output:
    {container_id, workflow_id}. Effects: one Temporal start. The workflow pins each member's B2
    version, inventories an archive, writes the manifest next to the files and records the mark;
    it also refuses a path that holds nothing or a selection that would split or nest inside
    a marked container, and that error shows on the progress card. Marking moves, copies and
    deletes nothing. Selecting the same export again is a refresh, by any subject in the matter;
    it never drops a mark. Effects also include one catalog read to find an existing container.
    """
    subject, matter = who
    root = root_of(body.root)
    base = container_base(body.path)
    path_kind = "archive" if archive_suffix(body.path) else "folder"
    async with graph_session(subject) as (cs, _, _):
        marked = await catalog.containers_in_root(cs, matter, root.root_id)
    # The same export is one container whoever marks it; an existing row (including one whose ID
    # predates matter-only identity) keeps its ID so selecting it again is a refresh.
    same = [r["container_id"] for r in marked if r["base"] == base]
    container_id = same[0] if same else container_uuid(matter, root.root_id, base)
    label = (body.label or "").strip() or base.rsplit("/", 1)[-1]
    payload = {
        "kind": "container",
        "mode": "LIVE",  # the Go workflow still expects the field
        "subject": subject,
        "matter_id": matter,
        "request_key": body.request_key,
        "container_id": container_id,
        "root": root.root_id,
        "path": body.path,
        "base": base,
        "path_kind": path_kind,
        "label": label,
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"),
    }
    workflow_id = await start_workflow(
        CONTAINER_PREFIX, [subject, matter, container_id, body.request_key], payload
    )
    return {"container_id": container_id, "workflow_id": workflow_id}


def list_view(row: dict, packages: int) -> dict:
    """Project a container row to the list shape."""
    return {
        "container_id": row["container_id"],
        "label": row["label"],
        "root": row["root"],
        "path": row["path"],
        "member_count": row["member_count"],
        "package_count": packages,
        "manifest_status": row["manifest_status"],
    }


@router.get("")
async def list_containers(who: Caller, cursor: Annotated[str, Query(max_length=512)] = "") -> dict:
    """Page the marked containers.

    Inputs: opaque cursor. Output: {items[{container_id, label, root, path, member_count,
    package_count, manifest_status}], next_cursor}. Effects: hosted reads only.
    """
    subject, matter = who
    async with graph_session(subject) as (cs, _, _):
        rows, nxt = await catalog.list_containers(cs, matter, after=cursor)
        items = [
            list_view(
                r,
                await catalog.count_rows(
                    cs,
                    "context_unit_catalog",
                    matter,
                    "container_id = $cid",
                    cid=r["container_id"],
                ),
            )
            for r in rows
        ]
    return {"items": items, "next_cursor": nxt}


def member_view(row: dict) -> dict:
    """Project a member row to the API shape: path, pinned size and B2 version, mapping, status."""
    view = {k: row[k] for k in ("path", "size", "b2_version", "status")}
    if row.get("archive_entry"):
        view["archive_entry"] = row["archive_entry"]
    if row.get("mismatch"):
        view["mismatch"] = row["mismatch"]
    return view


@router.get("/{container_id}")
async def read_container(
    who: Caller,
    container_id: Id,
    members_cursor: Annotated[str, Query(max_length=1024)] = "",
) -> dict:
    """Reopen one container with its packages, manifest outcome and a page of members.

    Inputs: container ID and a members cursor (the last path of the previous page). Output:
    {container, packages[], manifest{status: pending|written|credential_missing|failed, path?,
    revision?, mismatches[]}, members[{path, size, b2_version, archive_entry?, status:
    ok|changed|missing}], members_next_cursor}. Effects: hosted reads. Members are paged, so a
    container of any size reopens in bounded responses.
    """
    subject, matter = who
    async with graph_session(subject) as (cs, _, _):
        row = await catalog.get_container(cs, matter, container_id)
        if row is None:
            raise HTTPException(404, "Container is unavailable in the selected scope")
        packages = await catalog.packages_of(cs, matter, container_id)
        members, nxt = await catalog.page_members(cs, matter, container_id, after=members_cursor)
    detail = {
        k: v
        for k, v in row.items()
        if k not in {"manifest", "mismatches", "scope", "actor", "matter_id"}
    }
    manifest = {k: v for k, v in (row.get("manifest") or {}).items() if v not in (None, "")}
    return {
        "container": {**detail, "package_count": len(packages)},
        "packages": packages,
        "manifest": {
            **manifest,
            "mismatch_count": row.get("mismatch_count", 0),
            "mismatches": row.get("mismatches", []),
        },
        "members": [member_view(m) for m in members],
        "members_next_cursor": nxt,
    }


async def read_package_body(request: Request) -> CreatePackageBody:
    """Read the package request with a bound that Temporal can carry, or answer 413/422."""
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_PACKAGE_BODY_BYTES:
            raise HTTPException(
                413,
                "Package request is too large; select folders ending in / instead of every file",
            )
    try:
        return CreatePackageBody.model_validate_json(raw)
    except ValidationError as exc:
        raise HTTPException(422, "Invalid package request: " + str(exc)) from None


@router.post("/{container_id}/packages", status_code=202)
async def create_package(who: Caller, container_id: Id, request: Request) -> dict:
    """Mark a package inside a container and start ContainerWorkflow for it.

    Inputs: {name, members[{path}], request_key}; a member path is a container member, or a folder
    ending in / that selects every member beneath it, so the body stays small for a large package.
    Output: {package_id, workflow_id}; package_id is the unit ID. Effects: reads the container
    row, then one Temporal start. The workflow checks every member lies inside the container and
    that error shows on the progress card. Packages may overlap without copying; a package never
    spans containers; names are unique per container (409).
    """
    subject, matter = who
    body = await read_package_body(request)
    package_id = package_uuid(subject, matter, container_id, body.request_key)
    fingerprint = identity([canonical(body.model_dump(exclude={"request_key"}))])
    async with graph_session(subject) as (cs, _, _):
        row = await catalog.get_container(cs, matter, container_id)
        if row is None:
            raise HTTPException(
                404, "Container is unavailable in the selected scope (mark it first)"
            )
        existing = await catalog.packages_of(cs, matter, container_id)
        # Names are unique by their manifest-key slug: "SMS backup" and "SMS-backup" would both
        # write <container>.packages/SMS-backup.propria.json (Codex P2, 2026-11-04).
        key = slug(body.name)
        clash = [p for p in existing if slug(p["name"]) == key and p["package_id"] != package_id]
        if clash:
            raise HTTPException(
                409,
                f"A package named {clash[0]['name']!r} already exists in this container "
                f"(manifest name {key!r}); choose a different name",
            )
        if any(p["package_id"] == package_id and p["fingerprint"] != fingerprint for p in existing):
            raise HTTPException(409, "Request key already identifies a different package")
    payload = {
        "kind": "package",
        "mode": "LIVE",  # the Go workflow still expects the field
        "subject": subject,
        "matter_id": matter,
        "request_key": body.request_key,
        "container_id": container_id,
        "root": row["root"],
        "path": row["path"],
        "base": row["base"],
        "path_kind": row["kind"],
        "label": row["label"],
        "package_id": package_id,
        "package_name": body.name,
        "fingerprint": fingerprint,
        "members": [m.model_dump() for m in body.members],
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"),
    }
    workflow_id = await start_workflow(
        PACKAGE_PREFIX, [subject, matter, container_id, body.request_key, fingerprint], payload
    )
    return {"package_id": package_id, "workflow_id": workflow_id}


def manifest_current(package: dict, container: dict) -> bool:
    """Say whether a package's manifest is written and references the container's current manifest.

    Inputs: the package (``get_package``) and container rows. Output: True when nothing needs
    republishing. Effects: none. A package written before the container manifest existed (or
    before the container manifest moved to a new B2 version) is stale and gets republished.
    """
    manifest = package.get("manifest") or {}
    container_version = ((container.get("manifest") or {}).get("b2_version")) or None
    return manifest.get("status") == "written" and (
        (manifest.get("container_manifest_b2_version") or None) == container_version
    )


@router.post("/{container_id}/packages/{package_id}/manifest")
async def republish_package_manifest(
    who: Caller, container_id: Id, package_id: Id, response: Response
) -> dict:
    """Publish an existing package's manifest again, keeping its package ID and pinned members.

    Inputs: container ID and package ID (no body). Output: {package_id, workflow_id, status:
    started|current, manifest}. ``started`` (202) means a ContainerWorkflow run of kind
    ``package_manifest`` was started (or joined while one is running): it writes
    ``<container>.packages/<name>.propria.json`` from the stored member rows through
    intake_write_manifest_activity, then re-records the mark. ``current`` (200, workflow_id null)
    means the manifest is already written against the container's current manifest and nothing was
    started. Effects: catalog reads and at most one Temporal start; members are never re-resolved.
    404 when the container or package is unknown in the caller's scope. Choose it to recover a
    package whose manifest was blocked (credential missing) or failed; marking the package again
    with a new request key would mint a new package ID and hit the name 409.
    """
    subject, matter = who
    async with graph_session(subject) as (cs, _, _):
        row = await catalog.get_container(cs, matter, container_id)
        if row is None:
            raise HTTPException(404, "Container is unavailable in the selected scope")
        package = await catalog.get_package(cs, matter, container_id, package_id)
    if package is None:
        raise HTTPException(404, "Package is unavailable in this container")
    if manifest_current(package, row):
        response.status_code = 200
        return {
            "package_id": package_id,
            "workflow_id": None,
            "status": "current",
            "manifest": package["manifest"],
        }
    payload = {
        "kind": "package_manifest",
        "mode": "LIVE",  # the Go workflow still expects the field
        "subject": subject,
        "matter_id": matter,
        "request_key": package["request_key"] or package_id,
        "container_id": container_id,
        "root": row["root"],
        "path": row["path"],
        "base": row["base"],
        "path_kind": row["kind"],
        "label": row["label"],
        "package_id": package_id,
        "package_name": package["name"],
        "fingerprint": package["fingerprint"],
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"),
    }
    # The package row's revision moves on every recorded run, so each completed attempt frees a new
    # ID while concurrent clicks during one run join it.
    workflow_id = await start_workflow(
        PACKAGE_PREFIX,
        ["manifest", subject, matter, container_id, package_id, str(package["revision"])],
        payload,
    )
    response.status_code = 202
    return {
        "package_id": package_id,
        "workflow_id": workflow_id,
        "status": "started",
        "manifest": package["manifest"],
    }


async def queue_pollers(client: Any, task_queue: str, activity: bool = False) -> int | None:
    """Count the workers currently polling a Temporal task queue, or None when it cannot be read.

    Inputs: a connected Temporal client, the queue name, and whether to ask about Activity (not
    workflow) pollers. Output: the poller count, where 0 truly means no worker is listening, or
    None if the lookup failed. Effects: one DescribeTaskQueue call. A failure is never reported as
    0.
    """
    from temporalio.api.enums.v1 import TaskQueueType
    from temporalio.api.taskqueue.v1 import TaskQueue
    from temporalio.api.workflowservice.v1 import DescribeTaskQueueRequest

    if not task_queue:
        return None
    try:
        response = await client.workflow_service.describe_task_queue(
            DescribeTaskQueueRequest(
                namespace=client.namespace,
                task_queue=TaskQueue(name=task_queue),
                task_queue_type=TaskQueueType.TASK_QUEUE_TYPE_ACTIVITY
                if activity
                else TaskQueueType.TASK_QUEUE_TYPE_WORKFLOW,
            )
        )
        return len(response.pollers)
    except Exception:
        return None


@router.get("/{container_id}/workflow/{workflow_id}")
async def read_workflow(who: Caller, container_id: Id, workflow_id: Id) -> dict:
    """Report live or final progress of one ContainerWorkflow run.

    Inputs: container ID and the workflow ID returned by a create call. Output: {state, steps[{name,
    state, detail?}]} from the workflow's `progress` query while it runs, or its final result once
    closed, plus `pollers` (workers polling the workflow's task queue) and `activity_pollers`
    (the Activity queue). Each is an integer from DescribeTaskQueue, or null when that lookup
    failed; 0 means no worker is listening and the run will not advance. Effects: one Temporal
    describe, one query and two DescribeTaskQueue calls; 404 when the workflow is unknown or
    belongs to another container.
    """
    from temporalio.client import WorkflowExecutionStatus
    from temporalio.service import RPCError, RPCStatusCode

    if not workflow_id.startswith((CONTAINER_PREFIX, PACKAGE_PREFIX)):
        raise HTTPException(404, "Workflow is unavailable")
    client = await temporal_client()
    handle = client.get_workflow_handle(workflow_id)
    status, queue = None, ""
    try:
        description = await handle.describe()
        status, queue = description.status, description.task_queue
        progress = await (
            handle.query("progress")
            if status == WorkflowExecutionStatus.RUNNING
            else handle.result()
        )
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(404, "Workflow is unavailable") from None
        raise HTTPException(503, "Workflow service is unavailable") from None
    except Exception as exc:  # closed without a result (failure, cancel, timeout)
        cause = getattr(exc, "cause", None) or exc
        return {
            "state": "failed",
            "steps": [],
            "error": str(cause)[:500],
            "temporal_status": status.name if status else "UNKNOWN",
            "pollers": await queue_pollers(client, queue),
        }
    if progress.get("container_id") != container_id:
        raise HTTPException(404, "Workflow is unavailable")
    return {
        **progress,
        "temporal_status": status.name,
        "pollers": await queue_pollers(client, queue),
        "activity_pollers": await queue_pollers(
            client, os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"), activity=True
        ),
    }


@router.post("/guard")
async def guard(who: Caller, body: dict) -> dict:
    """Say whether paths may be moved, deleted or split: marked members are refused.

    Inputs: {root, paths[], operation}. Output: {blocked, reasons[{path, container_id, container,
    rule}]}. Effects: hosted reads only. Every path in the request is checked; none is skipped.
    A path is blocked if it is, or lies under, a marked container's folder or archive, or is its
    manifest or manifest folder, or if it is a folder that holds any of those (an ancestor, or ""
    for the whole root). 422 for a path that escapes the root. Call it before any operation that
    would move or delete originals; it changes nothing itself.
    """
    subject, matter = who
    root = root_of(str(body.get("root", "")))
    try:
        # "" is the whole root: it holds every container, so it is checked rather than refused.
        paths = [clean_path(str(p), allow_empty=True) for p in body.get("paths", [])]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    async with graph_session(subject) as (cs, _, _):
        containers = await catalog.containers_in_root(cs, matter, root.root_id)
    return catalog.blocked_paths(containers, paths, str(body.get("operation", "")))
