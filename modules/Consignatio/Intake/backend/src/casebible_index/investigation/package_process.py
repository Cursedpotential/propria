"""Start and observe STEP 2 (process a package) through the Go PackageProcessWorkflow.

Inputs: caller identity headers, a package ID (the unit ID in the Surreal unit
catalog) and a request key. Outputs: Go workflow refs and live per-member progress. Effects:
Temporal start/describe/query only. HTTP never reads original bytes, never accepts a format, parser
or template (the Go orchestrator picks every one), and never gates on admission or evidence.
"""

from __future__ import annotations

import os
from contextlib import suppress
from typing import Annotated
from urllib.parse import unquote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.models import SourceVersion
from ..identity import Identity, caller_with_matter
from . import container_catalog as catalog
from . import studio_membership as studio
from .container_models import ContainerRoot, configured_roots
from .synapse_activity import graph_session
from .unit_catalog import identity, read_unit_payload, temporal_client
from .unit_catalog import project as project_unit_source

WORKFLOW_PREFIX = "package-process-"
WORKFLOW_NAME = "PackageProcessWorkflow"
MEMBER_PAGE = 500
SOURCE_KINDS = frozenset({"ai_conversation", "human_messaging", "document", "image", "geodata"})
router = APIRouter(prefix="/context/packages", tags=["package-processing"])
Caller = Annotated[Identity, Depends(caller_with_matter)]


class ProcessPackageCommand(BaseModel):
    """Accept only the idempotency key; any format, parser, template or member input is refused.

    Inputs: request key. Outputs: validated command. Effects: none. extra=forbid is the
    contract: the orchestrator, never the caller, chooses how every member is processed.
    """

    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(min_length=1, max_length=512)


def workflow_id(package_id: str, request_key: str) -> str:
    """Name the processing workflow from the package and request key only.

    Inputs: package ID and request key. Output: workflow ID. Effects: none; the same pair joins
    the same run (USE_EXISTING) and a new request key starts a new run.
    """
    return WORKFLOW_PREFIX + identity([package_id, request_key])


def members_of(unit: dict) -> list[dict]:
    """List a unit's received members as the workflow consumes them.

    Inputs: the stored unit payload. Output: one dict per member with a received source:
    path, member_id, occurrence_id, version_id, b2_version, source_ref, source_kind. Effects:
    none. Members still missing their source are not listed; the unit keeps them as slots.
    """
    declaration = unit.get("declaration") or {}
    members = []
    for member in declaration.get("members", []):
        source = member.get("source")
        if not source:
            continue
        members.append(
            {
                "path": member["native_path"],
                "member_id": member["member_id"],
                "occurrence_id": source["occurrence_id"],
                "version_id": source["version_id"],
                "b2_version": source["provider_version_id"],
                "source_ref": source["source_ref"],
                "source_kind": source.get("source_kind", ""),
            }
        )
    return members


def container_of(unit: dict) -> str:
    """Return the container ID of a package marked inside a container, or "" for a direct unit.

    Inputs: the stored unit payload. Output: the declaration's container_id. Effects: none. A
    container package (ADR-0101) lists no inline members: its members are reference rows in the
    package-member table, so resolve and the Process route must read them from there.
    """
    return (unit.get("declaration") or {}).get("container_id") or ""


def declared_member_count(unit: dict) -> int:
    """Return how many members a container package declares (0 for a direct unit).

    Inputs: the stored unit payload. Output: the declaration's member_count. Effects: none.
    """
    return int((unit.get("declaration") or {}).get("member_count") or 0)


def member_source_ref(row: dict, roots: dict[str, ContainerRoot]) -> str:
    """Resolve a catalog pin inside configured roots without guessing from its display path.

    Inputs: authoritative package-member row and allowed roots. Output: exact original URI.
    Effects: none. Accept's display path is export-relative and its catalog namespace is not a
    source root. A pinned URI therefore takes precedence; legacy rows still use root plus path.
    Both forms must stay within a configured B2 bucket and prefix before detection reads bytes.
    """
    ref = row.get("source_ref")
    if ref is None or ref == "":
        root = roots.get(row.get("root"))
        if root is None:
            raise ApplicationError(
                "Unknown or unavailable source root for a package member",
                non_retryable=True,
            )
        ref = root.uri(row["path"])
    if not isinstance(ref, str):
        raise ApplicationError("Invalid pinned member source URI", non_retryable=True)
    try:
        location = urlsplit(ref)
        key = unquote(location.path.removeprefix("/"))
        allowed = (
            location.scheme == "b2"
            and not location.query
            and not location.fragment
            and not location.username
            and not location.password
            and bool(key)
            and "\\" not in key
            and not any(part in {"", ".", ".."} for part in key.split("/"))
            and not any(ord(char) < 32 for char in key)
            and any(
                location.netloc == root.bucket and key.startswith(root.prefix)
                for root in roots.values()
                if root.scheme == "b2"
            )
        )
    except ValueError:
        allowed = False
    if not allowed:
        raise ApplicationError(
            "Pinned member source is outside configured B2 roots", non_retryable=True
        )
    return ref


async def container_members(
    subject: str, matter: str, package_id: str, container_id: str
) -> list[dict]:
    """Page every member reference of a container package into the workflow's member shape.

    Inputs: trusted subject, matter and package ID. Output: one dict per member in selection
    order: path, member_id (= path), b2_version, source_ref (the exact pinned B2 URI, or the
    legacy root-relative URI), byte_length (= the pinned size), source_kind "" and empty
    occurrence_id/version_id,
    because the member is not registered as a source until the Go workflow has detected its
    format. Effects: keyed paged reads of ``context_package_member`` (no member cap, MEMBER_PAGE
    rows a page). Raises a non-retryable error when a member's source is outside configured
    roots. Choose it for a package whose declaration carries a container_id; a direct unit
    uses members_of.
    """
    # Owner, 2026-11-09 12:44: the move is not a processing prerequisite, so a container is
    # processed wherever its bytes are now. Every member must still carry its pinned B2 version.
    members: list[dict] = []
    roots = configured_roots()
    async with graph_session(subject) as (store, _, _):
        container = await catalog.get_container(store, matter, container_id)
        if not container:
            raise ApplicationError("Intake catalog has no published container", non_retryable=True)
        after = -1
        while True:
            page = await catalog.page_package_members(
                store, matter, package_id, after_ordinal=after, limit=MEMBER_PAGE
            )
            for row in page:
                source_ref = member_source_ref(row, roots)
                if not row.get("b2_version"):
                    raise ApplicationError(
                        "Package member has no pinned B2 version", non_retryable=True
                    )
                members.append(
                    {
                        "path": row["path"],
                        "member_id": row["path"],
                        "occurrence_id": "",
                        "version_id": "",
                        "b2_version": row["b2_version"],
                        "source_ref": source_ref,
                        "byte_length": row["size"],
                        "source_kind": "",
                    }
                )
            if len(page) < MEMBER_PAGE:
                return members
            after = page[-1]["ordinal"]


@activity.defn(name="package_resolve_members_activity")
async def resolve_members(request: dict) -> dict:
    """Resolve a package's members from Container Studio, or from the unit catalog.

    Inputs: subject, matter_id and package_id. Output: {package_id, members[]} with each
    member's exact B2 pins. A Container Studio package (``pkg_…``) lists its members from
    Container Studio's membership, in place, unmoved (studio_membership, a STUB bridge until the
    listing API lands). A direct unit lists its registered sources (with occurrence and
    version IDs); a container package lists its package-member rows with empty occurrence_id,
    version_id and source_kind, plus byte_length, so the workflow registers each source after
    detecting its format. Effects: keyed hosted reads; no parsing, no writes. Choose it as the
    first step of PackageProcessWorkflow; it is the one place that knows how packages are
    stored, so the container/package model can change underneath without touching the workflow.
    """
    for key in ("subject", "matter_id", "package_id"):
        value = request.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 512:
            raise ApplicationError("Exact package selection required", non_retryable=True)
    # Container Studio governs membership (owner, 2026-11-09 12:40): its packages resolve from
    # Container Studio, never from rows the retired accept step copied into Intake.
    listing = await studio_listing(request["package_id"])
    if listing is not None:
        roots = configured_roots()
        for member in listing["members"]:
            member_source_ref({"source_ref": member["source_ref"]}, roots)
        return {"package_id": request["package_id"], "members": listing["members"]}
    try:
        unit = await read_unit_payload(
            request["subject"], request["matter_id"], request["package_id"]
        )
    except HTTPException as exc:
        raise ApplicationError(str(exc.detail), non_retryable=exc.status_code < 500) from None
    if container_of(unit):
        members = await container_members(
            request["subject"], request["matter_id"], request["package_id"], container_of(unit)
        )
    else:
        members = members_of(unit)
    return {"package_id": request["package_id"], "members": members}


def member_occurrence_id(package_id: str, path: str) -> str:
    """Derive the stable occurrence ID of one container member within its package.

    Inputs: package ID and the member's root-relative path. Output: a hex identity. Effects:
    none. The same pair always yields the same ID, so a retried Activity and a second processing
    run register the same source rather than a duplicate.
    """
    return identity(["package-member", package_id, path])


@activity.defn(name="package_register_member_source_activity")
async def register_member_source(request: dict) -> dict:
    """Register one container member as a context source once its kind is known.

    Inputs: subject, matter_id, package_id, path, b2_version, source_ref, byte_length and
    source_kind (derived by the Go orchestrator from the detected format). Output:
    {occurrence_id, version_id}, where occurrence_id is a stable identity of (package_id, path)
    and version_id is the B2 version. Effects: refuses (non-retryable) a member that is not one
    of the package's pinned member rows at that exact B2 version; registers an idempotent
    ``SourceVersion`` (attribution "unknown": the device holder is resolved later, ADR-0101
    section 9) and adds the source's version entry to the package's unit-catalog row so the
    reader can open it. Choose it between detection and extraction for a container package; a
    direct unit registers its sources when the unit is declared.
    """
    for key in (
        "subject",
        "matter_id",
        "package_id",
        "path",
        "b2_version",
        "source_ref",
        "source_kind",
    ):
        value = request.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 4096:
            raise ApplicationError(f"Exact member source required: {key}", non_retryable=True)
    size = request.get("byte_length")
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise ApplicationError("Exact member source required: byte_length", non_retryable=True)
    if request["source_kind"] not in SOURCE_KINDS:
        raise ApplicationError("Unknown source kind for a member source", non_retryable=True)
    subject, matter, package_id = (
        request["subject"],
        request["matter_id"],
        request["package_id"],
    )
    studio_row = await studio_member_row(package_id, request["path"])
    async with graph_session(subject) as (store, _, _):
        row = (
            studio_row
            or (
                await store._query(
                    "SELECT * FROM ONLY $id;",
                    {"id": catalog.package_member_rid(matter, package_id, request["path"])},
                )
            )[0]
        )
        if row is None or row.get("b2_version") != request["b2_version"]:
            raise ApplicationError(
                "Member is not pinned by this package at that B2 version",
                non_retryable=True,
            )
        source_ref = member_source_ref(row, configured_roots())
        if request["source_ref"] != source_ref or size != row.get("size"):
            raise ApplicationError(
                "Member source URI or size differs from its package pin",
                non_retryable=True,
            )
        metadata = {
            "byte_length": size,
            "path": request["path"],
            "container_id": row["container_id"],
        }
        # Only authoritative catalog data may select a record from the shared original.
        for key in ("record_pointer", "role"):
            if key in row and row[key] is not None:
                metadata[key] = row[key]
        if row.get("metadata"):
            metadata["package_member_metadata"] = row["metadata"]
        occurrence_id = member_occurrence_id(package_id, request["path"])
        source = SourceVersion(
            matter_id=matter,
            unit_id=package_id,
            occurrence_id=occurrence_id,
            version_id=request["b2_version"],
            source_ref=source_ref,
            provider_version_id=request["b2_version"],
            source_kind=request["source_kind"],
            attribution="unknown",
            metadata=metadata,
        )
        await store.register_source(source)
    await project_unit_source(
        {
            "subject": subject,
            "matter_id": matter,
            "unit_id": package_id,
            "occurrence_id": occurrence_id,
            "version_id": source.version_id,
        },
        enrich=False,
    )
    return {"occurrence_id": occurrence_id, "version_id": source.version_id}


async def studio_listing(package_id: str) -> dict | None:
    """Return a Container Studio package's members, or None when it is not a Studio package.

    Inputs: package ID. Output: {container_id, members[]} or None. Effects: read-only Container
    Studio reads, only for ``pkg_`` IDs and only when the Container Studio login is configured.
    """
    if not package_id.startswith("pkg_") or not studio.configured():
        return None
    return await studio.package_members(package_id)


async def studio_member_row(package_id: str, path: str) -> dict | None:
    """Shape one Container Studio member like a package-member row for the register check.

    Inputs: package ID and member path. Output: {b2_version, source_ref, size, container_id,
    record_pointer, role} or None when the package is not a Container Studio package. Effects:
    read-only Container Studio reads.
    """
    if not package_id.startswith("pkg_") or not studio.configured():
        return None
    member = await studio.member_pin(package_id, path)
    if member is None:
        return None
    return {
        "b2_version": member["b2_version"],
        "source_ref": member["source_ref"],
        "size": member["byte_length"],
        "container_id": member["container_id"],
        "record_pointer": member["record_pointer"],
        "role": member["role"],
    }


ACTIVITIES = [resolve_members, register_member_source]


async def count_pollers(client) -> int | None:
    """Count workers polling the workflow task queue; None when it cannot be determined.

    Inputs: a connected Temporal client; the queue comes from PROPRIA_WORKSPACE_WORKFLOW_QUEUE.
    Output: the poller count, which may be a real 0, or None when the queue is unset or the
    lookup fails (never a fabricated 0). Effects: one DescribeTaskQueue call.
    """
    queue = os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "")
    if not queue:
        return None
    try:
        from temporalio.api.enums.v1 import TaskQueueType
        from temporalio.api.taskqueue.v1 import TaskQueue
        from temporalio.api.workflowservice.v1 import DescribeTaskQueueRequest

        response = await client.workflow_service.describe_task_queue(
            DescribeTaskQueueRequest(
                namespace=client.namespace,
                task_queue=TaskQueue(name=queue),
                task_queue_type=TaskQueueType.TASK_QUEUE_TYPE_WORKFLOW,
            )
        )
        return len(response.pollers)
    except Exception:  # lookup failure is reported as unknown, not as zero
        return None


@router.post("/{package_id}/process", status_code=202)
async def start_processing(
    who: Caller,
    package_id: Annotated[str, Path(min_length=1, max_length=512)],
    command: ProcessPackageCommand,
):
    """Start or join STEP 2 for a package: detect, route, extract and verify every member.

    Inputs: package ID and body {request_key}. No format, parser or member input is accepted
    (422); a ``mode`` query from an older client is ignored. Output: {workflow_id}. Effects: one
    durable Temporal start (USE_EXISTING); no model extraction, admission or evidence step.
    Choose it for a registered package; poll GET .../process/{workflow_id} for progress.
    """
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    subject, matter = who
    # A container is workable from creation; the move is never a prerequisite (owner 12:44).
    listing = await studio_listing(package_id)
    if listing is not None:
        if not listing["members"]:
            raise HTTPException(422, "Package has no members to process")
    else:
        unit = await read_unit_payload(subject, matter, package_id)
        if container_id := container_of(unit):
            async with graph_session(subject) as (store, _, _):
                container = await catalog.get_container(store, matter, container_id)
            if not container:
                raise HTTPException(404, "Intake catalog has no published container")
        if not members_of(unit) and not (container_of(unit) and declared_member_count(unit)):
            raise HTTPException(422, "Package has no received members to process")
    client = await temporal_client()
    wf_id = workflow_id(package_id, command.request_key)
    payload = {
        "mode": "LIVE",  # the Go workflow still expects the field
        "subject": subject,
        "matter_id": matter,
        "request_key": command.request_key,
        "package_id": package_id,
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"),
    }
    with suppress(WorkflowAlreadyStartedError):
        # No execution timeout: members stream files of any size.
        await client.start_workflow(
            WORKFLOW_NAME,
            payload,
            id=wf_id,
            task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    return JSONResponse({"workflow_id": wf_id}, status_code=202)


@router.get("/{package_id}/process/{workflow_id}")
async def read_processing(
    who: Caller,
    package_id: Annotated[str, Path(min_length=1, max_length=512)],
    workflow_id: Annotated[str, Path(min_length=1, max_length=256)],
) -> dict:
    """Report live or final progress of one package processing run.

    Inputs: package ID and the workflow ID from the start call. Output: {package_id, state
    (running | completed | completed_with_issues | failed), temporal_status, pollers, members[]}
    where each member has path, b2_version, detected_format, route, step and, when known,
    record_count, generation_id, native_count and error; pollers is the live count of workers on
    the workflow task queue, or null when unknown. Effects: one describe, one `progress` query
    (it works on closed runs too) and one DescribeTaskQueue; 404 when the workflow is unknown or
    belongs to another package.
    """
    from temporalio.client import WorkflowExecutionStatus
    from temporalio.service import RPCError, RPCStatusCode

    subject, matter = who
    if not workflow_id.startswith(WORKFLOW_PREFIX):
        raise HTTPException(404, "Processing workflow is unavailable")
    if await studio_listing(package_id) is None:
        await read_unit_payload(subject, matter, package_id)
    client = await temporal_client()
    handle = client.get_workflow_handle(workflow_id)
    try:
        status = (await handle.describe()).status
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(404, "Processing workflow is unavailable") from None
        raise HTTPException(503, "Workflow service is unavailable") from None
    pollers = await count_pollers(client)
    try:
        progress = await handle.query("progress")
    except RPCError as exc:
        raise HTTPException(503, "Workflow service is unavailable") from exc
    except Exception as exc:  # a closed run whose history cannot be replayed for the query
        cause = getattr(exc, "cause", None) or exc
        return {
            "package_id": package_id,
            "state": "failed",
            "temporal_status": status.name,
            "pollers": pollers,
            "members": [],
            "error": str(cause)[:500],
        }
    if progress.get("package_id") != package_id:
        raise HTTPException(404, "Processing workflow is unavailable")
    if progress.get("state") == "running" and status != WorkflowExecutionStatus.RUNNING:
        progress = {
            **progress,
            "state": "failed",
        }  # closed without finishing: never show it running
    return {**progress, "temporal_status": status.name, "pollers": pollers}
