"""Select and mark containers and packages (ADR-0101) through the existing Intake API.

Inputs: service-authenticated actor/matter headers and the selection UI's requests. Outputs: roots,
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
from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from ..context.api import require_context_service
from ..object_store import ObjectStore, ObjectStoreError, configured_credentials
from . import container_catalog as catalog
from .container_activities import any_under, find_archive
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
from .unit_catalog import SCOPE, caller, identity
from .unit_process import temporal_client

WORKFLOW_NAME = "ContainerWorkflow"
CONTAINER_PREFIX, PACKAGE_PREFIX = "container-", "package-"
router = APIRouter(
    prefix="/context/containers",
    tags=["containers"],
    dependencies=[Depends(require_context_service)],
)
Id = Annotated[str, Path(min_length=1, max_length=256)]


def live(request: Request) -> tuple[str, str]:
    """Resolve trusted actor/matter and refuse DEV, which has no isolated storage yet."""
    subject, matter = caller(request)
    if request.query_params.get("mode", "LIVE") != "LIVE":
        raise HTTPException(409, "DEV container catalog isolation is unavailable")
    return subject, matter


DEV_BLOCKER = "dev_mode_canonical_mutation"
DEV_DETAIL = (
    "Dev operating mode has no isolated data workspace yet, so marking would change canonical "
    "Live state; nothing was persisted or dispatched (root AGENTS.md, single-case operating flags)"
)


def dev_blocked(request: Request) -> JSONResponse | None:
    """Refuse a canonical mutation in Dev mode before anything is read, persisted or dispatched.

    Inputs: the request (its ``mode`` query; DEV, TEST or any value other than LIVE/REAL is Dev).
    Output: a 409 response {"blocker": "dev_mode_canonical_mutation", "detail": why}, or None in
    Live.
    Effects: none. Call it first in every route that marks; Live keeps its normal gates.
    """
    mode = request.query_params.get("mode", "LIVE").upper()
    if mode in {"LIVE", "REAL"}:
        return None
    return JSONResponse(status_code=409, content={"blocker": DEV_BLOCKER, "detail": DEV_DETAIL})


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
async def roots(request: Request) -> list[dict]:
    """List selectable roots: configured B2 roots, plus the Superindex catalog when it is
    configured.

    Inputs: trusted actor/matter. Output: [{id, label, kind: "b2"|"catalog"}]. Effects: environment
    read only. Choose it first; its ids are what tree, search and container creation accept.
    """
    live(request)
    try:
        items = [
            {"id": r.root_id, "label": r.label, "kind": "b2"} for r in configured_roots().values()
        ]
    except ValueError:
        raise HTTPException(503, "Source roots are misconfigured") from None
    if os.environ.get("INTAKE_CATALOG_DSN", "").strip():
        items.append({"id": "catalog", "label": "Superindex catalog", "kind": "catalog"})
    return items


async def join_marks(
    request_scope: tuple[str, str],
    root_id: str,
    prefix: str,
    entries: list[dict],
    *,
    scattered: bool = False,
) -> None:
    """Attach catalog marks to listed entries in place (container covering and package members).

    Inputs: trusted scope, root ID, the listed folder prefix, entries whose ``path`` is relative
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
    async with graph_session(subject) as (cs, _, binding):
        await catalog.ensure_schema(cs)
        marks = await catalog.marks_for(cs, binding.actor, matter, root_id, paths, sorted(covering))
    for entry in entries:
        entry["marks"] = marks.get(entry["path"], [])


@router.get("/tree")
async def tree(
    request: Request,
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
    scope = live(request)
    try:
        folder = clean_path(prefix, allow_empty=True)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if root == "catalog":
        # The catalog pages by entry name; only B2 cursors carry encoded version markers.
        dsn = os.environ.get("INTAKE_CATALOG_DSN", "").strip()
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
    request: Request,
    q: Annotated[str, Query(min_length=2, max_length=256)],
    root: Annotated[str, Query(max_length=128)] = "",
) -> dict:
    """Search catalog object keys, optionally inside one root.

    Inputs: query text (literal, case-insensitive) and optional root ID. Output: {root, entries[]}
    in the tree entry shape with marks. Scoped to a root, ``path`` is relative to that root.
    Unscoped, ``root`` is "catalog" and ``path`` is the full bucket key; each entry also has
    ``root`` (the configured root ID that holds the key, or null) and ``root_path`` (the path
    relative to that root, or null), and marks are joined for the matched ones. A hit with null
    ``root`` lies outside every configured root and cannot be marked. Effects: one read-only catalog
    query and one marks read per matched root. A hit is a pointer from the Superindex, not an
    ingestion decision; use the live tree for versions.
    """
    scope = live(request)
    dsn = os.environ.get("INTAKE_CATALOG_DSN", "").strip()
    if not dsn:
        raise HTTPException(503, "The Superindex catalog is not configured")
    available = configured_roots()
    chosen = available.get(root) if root and root != "catalog" else None
    if root and root != "catalog" and chosen is None:
        raise HTTPException(422, "Unknown or unavailable source root")
    buckets = [chosen.bucket] if chosen else sorted({r.bucket for r in available.values()})
    con = await asyncio.to_thread(connect_catalog, dsn)
    try:
        entries = await asyncio.to_thread(
            catalog_search, con, buckets, chosen.prefix if chosen else "", q
        )
    finally:
        con.close()
    if chosen:
        for entry in entries:
            entry.pop("bucket", None)
            entry["path"] = entry["path"][len(chosen.prefix) :]
        await join_marks(scope, chosen.root_id, "", entries, scattered=True)
        return {"root": root, "entries": entries}
    await place_hits(scope, list(available.values()), entries)
    return {"root": "catalog", "entries": entries}


async def place_hits(
    scope: tuple[str, str], roots: list[ContainerRoot], entries: list[dict]
) -> None:
    """Add ``root`` and ``root_path`` to unscoped search hits and join their marks, in place.

    Inputs: trusted scope, the configured roots, and hits that carry ``bucket`` and a full key as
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


def check_key(body_key: str, header_key: str) -> None:
    """The Idempotency-Key header, when sent, must equal the body's request_key."""
    if header_key and header_key != body_key:
        raise HTTPException(422, "Idempotency-Key must equal request_key")


@router.post("", status_code=202, response_model=None)
async def create_container(
    request: Request,
    body: CreateContainerBody,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", max_length=512)] = "",
) -> Any:
    """Mark a folder or archive as a container and start ContainerWorkflow.

    Inputs: {root, path, label?, request_key} (path is a folder or an archive; Idempotency-Key
    equals request_key). Output: {container_id, workflow_id}. Effects: reads B2 once to confirm the
    path exists and the catalog once to refuse a selection that would split a marked container
    (409), then one Temporal start. The workflow pins each member's B2 version, inventories an
    archive, writes the manifest next to the files and records the mark. Marking moves, copies and
    deletes nothing. Selecting the same export again is a refresh; it never drops a mark. In Dev
    mode it answers 409 {"blocker": "dev_mode_canonical_mutation", "detail"} before any read.
    """
    if (blocked := dev_blocked(request)) is not None:
        return blocked
    subject, matter = live(request)
    check_key(body.request_key, idempotency_key)
    root = root_of(body.root)
    base = container_base(body.path)
    path_kind = "archive" if archive_suffix(body.path) else "folder"
    container_id = container_uuid(subject, matter, root.root_id, base)
    async with httpx.AsyncClient(timeout=60) as client:
        store = read_store(root, client)
        try:
            found = await find_archive(store, root, body.path, base)
            extracted = await any_under(store, root, base + "/")
        except ObjectStoreError:
            raise HTTPException(502, "Bucket listing failed") from None
    async with graph_session(subject) as (cs, _, binding):
        await catalog.ensure_schema(cs)
        known = await catalog.get_container(cs, binding.actor, matter, container_id)
        clashes = catalog.overlapping(
            await catalog.containers_in_root(cs, binding.actor, matter, root.root_id),
            base,
            container_id,
        )
    if found is None and not extracted and known is None:
        raise HTTPException(422, "Nothing exists at the selected path")
    if clashes:
        raise HTTPException(
            409, f"Selection would split or nest inside marked container {clashes[0]['label']!r}"
        )
    label = (body.label or "").strip() or base.rsplit("/", 1)[-1]
    payload = {
        "kind": "container",
        "mode": "LIVE",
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
async def list_containers(
    request: Request, cursor: Annotated[str, Query(max_length=512)] = ""
) -> dict:
    """Page the marked containers.

    Inputs: opaque cursor. Output: {items[{container_id, label, root, path, member_count,
    package_count, manifest_status}], next_cursor}. Effects: hosted reads only.
    """
    subject, matter = live(request)
    async with graph_session(subject) as (cs, _, binding):
        await catalog.ensure_schema(cs)
        rows, nxt = await catalog.list_containers(cs, binding.actor, matter, after=cursor)
        items = [
            list_view(
                r,
                await catalog.count_rows(
                    cs,
                    "context_unit_catalog",
                    binding.actor,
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
    request: Request,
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
    subject, matter = live(request)
    async with graph_session(subject) as (cs, _, binding):
        await catalog.ensure_schema(cs)
        row = await catalog.get_container(cs, binding.actor, matter, container_id)
        if row is None:
            raise HTTPException(404, "Container is unavailable in the selected scope")
        packages = await catalog.packages_of(cs, binding.actor, matter, container_id)
        members, nxt = await catalog.page_members(
            cs, binding.actor, matter, container_id, after=members_cursor
        )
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


@router.post("/{container_id}/packages", status_code=202, response_model=None)
async def create_package(
    request: Request,
    container_id: Id,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", max_length=512)] = "",
) -> Any:
    """Mark a package inside a container and start ContainerWorkflow for it.

    Inputs: {name, members[{path}], request_key}; a member path is a container member, or a folder
    ending in / that selects every member beneath it, so the body stays small for a large package.
    Output: {package_id, workflow_id}; package_id is the unit ID. Effects: reads the catalog to
    check every member lies inside this container (422 otherwise), then one Temporal start. Packages
    may overlap without copying; a package never spans containers; names are unique per container
    (409).
    In Dev mode it answers 409 {"blocker": "dev_mode_canonical_mutation", "detail"} before any read.
    """
    if (blocked := dev_blocked(request)) is not None:
        return blocked
    subject, matter = live(request)
    body = await read_package_body(request)
    check_key(body.request_key, idempotency_key)
    package_id = package_uuid(subject, matter, container_id, body.request_key)
    fingerprint = identity([canonical(body.model_dump(exclude={"request_key"}))])
    async with graph_session(subject) as (cs, _, binding):
        await catalog.ensure_schema(cs)
        row = await catalog.get_container(cs, binding.actor, matter, container_id)
        if row is None:
            raise HTTPException(
                404, "Container is unavailable in the selected scope (mark it first)"
            )
        existing = await catalog.packages_of(cs, binding.actor, matter, container_id)
        if any(p["name"] == body.name and p["package_id"] != package_id for p in existing):
            raise HTTPException(
                409, f"A package named {body.name!r} already exists in this container"
            )
        if any(p["package_id"] == package_id and p["fingerprint"] != fingerprint for p in existing):
            raise HTTPException(409, "Request key already identifies a different package")
        outside = []
        for member in body.members:
            if member.path.endswith("/"):
                found = await catalog.members_under(
                    cs, binding.actor, matter, container_id, member.path, limit=1
                )
                if not found:
                    outside.append(member.path)
            elif not (
                await catalog.existing_members(
                    cs, binding.actor, matter, container_id, [member.path]
                )
            ):
                outside.append(member.path)
            if len(outside) >= 20:
                break
    if outside:
        raise HTTPException(
            422, {"detail": "Members must lie inside the container", "outside": outside}
        )
    payload = {
        "kind": "package",
        "mode": "LIVE",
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
async def read_workflow(request: Request, container_id: Id, workflow_id: Id) -> dict:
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

    live(request)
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
async def guard(request: Request, body: dict) -> dict:
    """Say whether paths may be moved, deleted or split: marked members are refused.

    Inputs: {root, paths[], operation}. Output: {blocked, reasons[{path, container_id, container,
    rule}]}. Effects: hosted reads only. A path is blocked if it is, or lies under, a marked
    container's folder or archive, or is its manifest or manifest folder. Call it before any
    operation that would move or delete originals; it changes nothing itself.
    """
    subject, matter = live(request)
    root = root_of(str(body.get("root", "")))
    paths = [clean_path(str(p)) for p in body.get("paths", [])][:1000]
    async with graph_session(subject) as (cs, _, binding):
        await catalog.ensure_schema(cs)
        containers = await catalog.containers_in_root(cs, binding.actor, matter, root.root_id)
    return catalog.blocked_paths(containers, paths, str(body.get("operation", "")))
