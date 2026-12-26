"""Start and observe STEP 2 (process a package) through the Go PackageProcessWorkflow.

Inputs: caller identity headers, a package ID (the unit ID in the Surreal unit
catalog) and a request key. Outputs: Go workflow refs and live per-member progress. Effects:
Temporal start/describe/query only. HTTP never reads original bytes, never accepts a format, parser
or template (the Go orchestrator picks every one), and never gates on admission or evidence.
"""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import suppress
from pathlib import PurePosixPath
from typing import Annotated
from urllib.parse import unquote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.models import SourceVersion
from ..identity import Identity, caller_with_matter, verified_caller
from . import container_catalog as catalog
from . import studio_membership as studio
from .archive_materialization import materialize_archive
from .context_products import recover_context_products
from .container_models import ContainerRoot, configured_roots
from .synapse_activity import graph_session
from .unit_catalog import identity, read_unit_payload, temporal_client
from .unit_catalog import project as project_unit_source

WORKFLOW_PREFIX = "package-process-"
WORKFLOW_NAME = "PackageProcessWorkflow"
# Memo key naming the package a run belongs to. The run writes it itself at its start (engine packageprocess
# replace.go, RunPackageMemo), so runs the queue or the agent started are found too; the latest-run read uses it.
RUN_PACKAGE_MEMO = "package_id"
MEMBER_PAGE = 500
SOURCE_KINDS = frozenset({"ai_conversation", "human_messaging", "document", "image", "geodata"})
router = APIRouter(prefix="/context/packages", tags=["package-processing"])
Caller = Annotated[Identity, Depends(caller_with_matter)]
# Start and progress take only a verified identity (task gates, 2026-11-16), never
# X-Propria-* headers.
Verified = Annotated[Identity, Depends(verified_caller)]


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
    member's exact provider pins. A Container Studio package (``pkg_…``) lists its members from
    Studio's verified current placements. A direct unit lists its registered sources (with occurrence and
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
        from ..photo_metadata import takeout_json_candidates

        by_path: dict[str, list[dict]] = {}
        for member in listing["members"]:
            by_path.setdefault(member["path"], []).append(member)
        for member in listing["members"]:
            matches = takeout_json_candidates(member["path"], by_path)
            if matches:
                member["photo_sidecars"] = [
                    {key: item.get(key) for key in (
                        "path", "member_id", "source_ref", "b2_version", "byte_length", "record_pointer",
                    )}
                    for path in matches for item in by_path[path]
                ]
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
    if (
        studio_row
        and studio_row.get("source_kind") == "ai_conversation"
        and request["source_kind"] != "ai_conversation"
    ):
        raise ApplicationError(
            "Adopted AI-chat export requires its native archive or JSON reader", non_retryable=True
        )
    archive_member = request.get("archive_member")
    archive_member_bytes = request.get("archive_member_bytes")
    if archive_member is not None and (
        not isinstance(archive_member, str)
        or not archive_member
        or len(archive_member) > 4096
        or PurePosixPath(archive_member).is_absolute()
        or "\\" in archive_member
        or any(part in {"", ".", ".."} for part in archive_member.split("/"))
        or any(ord(char) < 32 for char in archive_member)
        or isinstance(archive_member_bytes, bool)
        or not isinstance(archive_member_bytes, int)
        or archive_member_bytes < 0
    ):
        raise ApplicationError(
            "Native archive member locator and exact size are required", non_retryable=True
        )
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
                "Member is not pinned by this Package at that storage version",
                non_retryable=True,
            )
        # Studio already verified this exact provider URI against its saved placement.
        source_ref = studio_row["source_ref"] if studio_row else member_source_ref(row, configured_roots())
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
        if archive_member is not None:
            metadata["archive_member"] = archive_member
            metadata["archive_member_bytes"] = archive_member_bytes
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
            attribution="owner_ai" if request["source_kind"] == "ai_conversation" else "unknown",
            metadata=metadata,
        )
        if studio_row is not None:
            retained = await store.get_source(matter, occurrence_id, source.version_id)
            if retained is not None and (
                member_source_without_receipt_updates(retained)
                == member_source_without_receipt_updates(source)
            ):
                source = retained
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


def member_source_without_receipt_updates(source: SourceVersion) -> dict:
    """Compare source pins independently of Studio placement receipt revisions."""
    document = source.model_dump(mode="json")
    member_metadata = document["metadata"].get("package_member_metadata")
    if isinstance(member_metadata, dict):
        receipt = member_metadata.get("location_receipt")
        if isinstance(receipt, dict):
            # Studio refreshes these receipt pointers and records the previous
            # placement when the original path and provider version stay fixed.
            for key in ("prior_placement", "verification_receipt_key", "verification_receipt_version"):
                receipt.pop(key, None)
    return document


async def studio_listing(package_id: str, request: Request | None = None) -> dict | None:
    """Return a Container Studio package's members, or None when it is not a Studio package.

    Inputs: package ID and optional host request. Output: committed members with
    exact read locations, or None for a legacy non-Studio ID. Incomplete placement
    is a conflict. This read never starts a move.
    """
    if not package_id.startswith("pkg_"):
        return None
    if request is not None:
        reader = getattr(request.app.state, "studio_processing_input", None)
        if reader is None:
            raise HTTPException(503, "Container Studio processing input is not registered")
        return await reader.read(package_id)
    return await studio.package_members(package_id)


async def studio_member_row(package_id: str, path: str) -> dict | None:
    """Shape one Container Studio member like a package-member row for the register check.

    Inputs: package ID and member path. Output: {b2_version, source_ref, size, container_id,
    record_pointer, role} or None when the package is not a Container Studio package. Effects:
    read-only Container Studio reads.
    """
    if not package_id.startswith("pkg_"):
        return None
    member = await studio.member_pin(package_id, path)
    if member is None:
        raise ApplicationError(
            "Member path is no longer included in this adopted package", non_retryable=True
        )
    return {
        "b2_version": member["b2_version"],
        "source_ref": member["source_ref"],
        "size": member["byte_length"],
        "container_id": member["container_id"],
        "source_kind": member.get("source_kind"),
        "record_pointer": member["record_pointer"],
        "role": member["role"],
        "metadata": {
            "membership_source": member.get("membership_source"),
            "location_receipt": member.get("location_receipt"),
            "membership_revision": member.get("membership_revision"),
            "consolidated": member.get("consolidated"),
        },
    }


ACTIVITIES = [resolve_members, register_member_source, materialize_archive, recover_context_products]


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


async def submit_package_task(task: dict) -> str:
    """Submit an authenticated, membership-validated task to the Go worker.

    The private socket uses the existing worker deployment and returns the
    durable package workflow identity. Repeating the same request key joins
    that workflow; the client need not stay connected for processing or review.
    """
    path = os.environ.get("PROPRIA_STUDIO_SOCKET_PATH")
    if not path:
        raise HTTPException(503, "The Go worker connection is unavailable")
    request = json.dumps({"operation": "start_package_task", "task": task},
                         ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
    try:
        async with asyncio.timeout(15):
            reader, writer = await asyncio.open_unix_connection(path)
            try:
                writer.write(request)
                await writer.drain()
                reply = json.loads(await reader.readline())
            finally:
                writer.close()
                with suppress(OSError):
                    await writer.wait_closed()
    except (OSError, TimeoutError, ValueError):
        raise HTTPException(503, "Could not reach the Go package agent. Retry the same request key.") from None
    result = reply.get("data") if isinstance(reply, dict) else None
    expected = workflow_id(task["package_id"], task["request_key"])
    if not isinstance(result, dict) or result.get("workflow_id") != expected or not result.get("run_id"):
        raise HTTPException(503, "The Go package agent did not confirm the task. Retry the same request key.")
    return expected


@router.post("/{package_id}/process", status_code=202)
async def start_processing(
    request: Request,
    who: Verified,
    package_id: Annotated[str, Path(min_length=1, max_length=512)],
    command: ProcessPackageCommand,
):
    """Start or join STEP 2 for a package: detect, route, extract and verify every member.

    Inputs: package ID and body {request_key}. No format, parser or member input is accepted
    (422); a ``mode`` query from an older client is ignored. Output: {workflow_id}. Effects: one
    durable Temporal start (USE_EXISTING); no model extraction, admission or evidence step.
    Choose it for a registered package; poll GET .../process/{workflow_id} for progress.

    Who (task gates, owner 2026-11-16 11:13 "You should be able to start a flow"): an agent with
    its own verified Logto token or Matt's session, through the Platform API's
    ``/api/intake/packages/{id}/process``; the subject is the verified one and the matter the one
    approved case identity, never X-Propria-* headers (401 on the tailnet-open ``/context`` path).
    Starting commits nothing: the run's output stays a draft until Matt's commit decision.
    """
    subject, matter = who
    # Verify a Studio package's committed home before starting any Temporal processing.
    try:
        listing = await studio_listing(package_id, request)
    except ApplicationError as exc:
        raise HTTPException(409 if exc.non_retryable else 503, str(exc)) from None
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
    task = {
        "subject": subject,
        "matter_id": matter,
        "request_key": command.request_key,
        "package_id": package_id,
    }
    if listing is not None and any(member.get("vault_member") for member in listing["members"]):
        queue = os.environ.get("PROPRIA_VAULT_WORKER_QUEUE", "").strip()
        if not queue:
            raise HTTPException(503, "Cell file worker is not configured for Messenger processing")
        task["vault_activity_task_queue"] = queue
    wf_id = await submit_package_task(task)
    return JSONResponse({"workflow_id": wf_id}, status_code=202)


@router.get("/{package_id}/process")
async def latest_processing(who: Verified, package_id: Annotated[str, Path(min_length=1, max_length=512)]) -> dict:
    """Name the newest processing run of a package, so a screen shows where it stands on any visit.

    Inputs: package ID. Output: {workflow_id}, None when the package has no run Temporal still keeps.
    Effects: one visibility list of this workflow type, reading each run's memo; no query per run and
    nothing stored, because the run itself is the saved state. Poll GET .../process/{workflow_id} with it.
    """
    client = await temporal_client()
    newest = None
    async for run in client.list_workflows(f'WorkflowType="{WORKFLOW_NAME}"'):
        if (await run.memo()).get(RUN_PACKAGE_MEMO) == package_id and (newest is None or run.start_time > newest.start_time):
            newest = run
    return {"workflow_id": newest.id if newest else None}


@router.get("/{package_id}/process/{workflow_id}")
async def read_processing(
    request: Request,
    who: Verified,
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

    Viewable as it processes (task gates, owner 2026-11-16 11:15): on an E1 run each member also
    carries file_key, stage, pause, revision, output_state (draft until Matt's commit decision,
    then current), committed_by, plan_ref, stage_note and restarts. A draft generation's rows are
    read at the tailnet-open ``/context/generation`` and ``/context/records`` routes with the
    member's occurrence_id, version_id and generation_id, while the run is still going. Same
    verified identity as the start route (agents may read; header identity refused).
    """
    from temporalio.client import WorkflowExecutionStatus
    from temporalio.service import RPCError, RPCStatusCode

    subject, matter = who
    if not workflow_id.startswith(WORKFLOW_PREFIX):
        raise HTTPException(404, "Processing workflow is unavailable")
    # Reading a run's progress reads the run, not the package's files: a Studio package needs no source lookup here.
    if not package_id.startswith("pkg_"):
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
