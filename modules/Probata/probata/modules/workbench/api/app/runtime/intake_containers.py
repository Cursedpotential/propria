"""Relay select-and-mark (containers, packages, tree, search) to the hosted Intake service.

Inputs: authenticated same-origin requests from the selection UI. Outputs: Intake's JSON with its
real status. Effects: one fixed-origin hosted call per request; credentials, actor and the server-selected
matter come from ``intake_connection.connection`` and never from the browser. Marking moves, copies
and deletes nothing. There is one operating mode (Live), so no request carries a mode.
"""

from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from app.runtime.intake_connection import connection

router = APIRouter(prefix="/api/intake", tags=["intake-containers"])
MAX_BODY_BYTES = 2 * 1024 * 1024
READ_PARAMS = {"root", "prefix", "cursor", "q", "members_cursor"}


def _require_owner(request: Request) -> None:
    """Refuse anyone but Matt on the relays that create a container or a package (403; 503 when the check is missing).

    Owner, 2026-11-16 11:13: "Just container creation, package membership and final commit to stores stops at me."
    These relays mark containers and packages outside Container Studio's proposal flow, so only Matt's own session may
    use them (Container Studio's ``is_owner``: a Keycloak service account or a tailnet device never is). Agents propose
    through ``/api/studio/api/proposals/...``. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).
    """
    try:
        from propria_containerkit.membership_api import is_owner
    except ImportError as exc:
        raise HTTPException(503, f"the owner check (propria_containerkit) is not installed: {exc}") from None
    subject = str(getattr(request.state, "subject_uid", "") or "")
    if not is_owner(subject, str(getattr(request.state, "principal", "") or "")):
        raise HTTPException(403, "Only Matt creates containers and packages; propose it through Container Studio")


def _ref(value: str) -> str:
    """Validate and percent-encode one path identity before it joins an upstream path."""
    if not value.strip() or len(value) > 256:
        raise HTTPException(422, "Exact identity required")
    return quote(value, safe="")


async def _relay(request: Request, method: str, path: str, *, body: bytes | None = None,
                 params: list[tuple[str, str]] | None = None) -> Response:
    """Send one fixed-path request to Intake and return its status and body unchanged.

    Inputs: request, method, upstream path, optional JSON bytes and query pairs. Output: the upstream
    response with its real status and error detail. Effects: one hosted call with the trusted
    actor/case headers; Idempotency-Key is forwarded by connection().
    """
    url, headers = connection(request)
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            result = await client.request(method, url + path, headers=headers, content=body, params=params)
    except httpx.HTTPError:
        raise HTTPException(503, "Intake container service is unavailable") from None
    return Response(result.content, status_code=result.status_code,
                    media_type=result.headers.get("content-type", "application/json"),
                    headers={"Cache-Control": "no-store"})


def _query(request: Request) -> list[tuple[str, str]]:
    """Pass through only the known read parameters, bounded."""
    pairs = request.query_params.multi_items()
    if any(k not in READ_PARAMS for k, _ in pairs):
        raise HTTPException(422, "Unsupported container query parameter")
    if any(len(v) > 2048 for _, v in pairs):
        raise HTTPException(422, "Container query parameter exceeds its bound")
    return list(pairs)


async def _body(request: Request) -> bytes:
    """Read the JSON command body, refusing anything over the bound Temporal can carry."""
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_BODY_BYTES:
            raise HTTPException(413, "Container command exceeds its bound; select folders instead of every file")
    return bytes(raw)


@router.get("/roots")
async def list_roots(request: Request) -> Response:
    """List selectable roots: configured B2 roots and the Superindex catalog.

    Inputs: none. Output: [{id, label, kind: "b2"|"catalog"}]. Effects: one hosted read. Choose it
    first; its ids are what tree, search and container creation accept.
    """
    return await _relay(request, "GET", "/context/containers/roots")


@router.get("/tree")
async def tree(request: Request) -> Response:
    """List one live B2 folder level with exact versions and catalog marks.

    Inputs: root, prefix, cursor. Output: {root, prefix, entries[{name, path, kind, size?, modified?,
    b2_version?, marks[]}], next_cursor}. Effects: one hosted B2 listing; the UI never pins versions.
    """
    return await _relay(request, "GET", "/context/containers/tree", params=_query(request))


@router.get("/search")
async def search(request: Request) -> Response:
    """Search the Superindex catalog and return tree-shaped entries with marks.

    Inputs: q, optional root. Output: {root, entries[]}. Effects: one hosted catalog read. A hit is a
    pointer, not an ingestion decision.
    """
    return await _relay(request, "GET", "/context/containers/search", params=_query(request))


@router.get("/containers")
async def list_containers(request: Request) -> Response:
    """Page the marked containers.

    Inputs: cursor. Output: {items[{container_id, label, root, path, member_count, package_count,
    manifest_status}], next_cursor}. Effects: one hosted read.
    """
    return await _relay(request, "GET", "/context/containers", params=_query(request))


@router.post("/containers", status_code=202)
async def create_container(request: Request) -> Response:
    """Mark a folder or archive as a container and start the Go ContainerWorkflow.

    Inputs: {root, path, label?, request_key} and an Idempotency-Key equal to request_key. Output:
    {container_id, workflow_id}. Effects: one hosted call that starts pinning, inventory, the manifest
    write and the catalog mark. Marking moves, copies and deletes nothing.
    """
    _require_owner(request)
    return await _relay(request, "POST", "/context/containers", body=await _body(request))


@router.post("/containers/guard")
async def guard(request: Request) -> Response:
    """Ask whether paths may be moved, deleted or split; marked members are refused.

    Inputs: {root, paths[], operation}. Output: {operation, blocked, reasons[]}. Effects: one hosted
    read; it changes nothing. Call it before any operation that would move or delete originals.
    """
    return await _relay(request, "POST", "/context/containers/guard", body=await _body(request))


@router.get("/containers/{container_id}")
async def read_container(container_id: str, request: Request) -> Response:
    """Reopen one container with its packages, manifest outcome and a page of members.

    Inputs: container ID and members_cursor. Output: {container, packages[], manifest{status, path?,
    revision?, mismatches[]}, members[], members_next_cursor}. Effects: one hosted read.
    """
    return await _relay(request, "GET", "/context/containers/" + _ref(container_id), params=_query(request))


@router.post("/containers/{container_id}/packages", status_code=202)
async def create_package(container_id: str, request: Request) -> Response:
    """Mark a package inside a container and start its ContainerWorkflow.

    Inputs: {name, members[{path}], request_key}; a member path ending in / selects everything beneath
    it. Output: {package_id, workflow_id}; 422 when a member lies outside the container. Effects: one
    hosted call.
    """
    _require_owner(request)
    return await _relay(request, "POST", "/context/containers/" + _ref(container_id) + "/packages",
                        body=await _body(request))


@router.post("/containers/{container_id}/packages/{package_id}/manifest")
async def republish_package_manifest(container_id: str, package_id: str, request: Request) -> Response:
    """Publish an existing package's manifest again, keeping its package ID and pinned members.

    Inputs: container ID and package ID; no body. Output: Intake's answer unchanged: 202 {package_id,
    workflow_id, status: "started", manifest} when a manifest run started (follow it with the
    workflow route), 200 {..., workflow_id: null, status: "current"} when the manifest is already
    written, 404 when the package is not in that container. Effects: one hosted call. Choose it for a
    package whose manifest is blocked or failed; marking it again with a new key would 409 on the name.
    """
    _require_owner(request)
    return await _relay(request, "POST", "/context/containers/" + _ref(container_id) + "/packages/"
                        + _ref(package_id) + "/manifest")


@router.get("/containers/{container_id}/workflow/{workflow_id}")
async def read_workflow(container_id: str, workflow_id: str, request: Request) -> Response:
    """Read live or final progress of one marking run.

    Inputs: container ID and the workflow ID from a create call. Output: {state, steps[{name, state,
    detail?}], pollers, activity_pollers} where a poller count is an integer or null when unreadable;
    0 means no worker is listening. Effects: one hosted Temporal read.
    """
    return await _relay(request, "GET", "/context/containers/" + _ref(container_id)
                        + "/workflow/" + _ref(workflow_id))
