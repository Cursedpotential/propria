"""Start and observe first-run processing (DuckDB extract + verify) for a registered logical unit.

SUPERSEDED (2026-10-31) by package_process.py, where the orchestrator detects and picks every parser. This
route still lets the caller name AI-chat formats and is kept only while the deployed Workbench client calls it;
remove it with ProcessUnitWorkflow once the UI moves to /api/intake/packages.

Inputs: service-authenticated actor/matter headers, a registered unit and a request key.
Outputs: Go ProcessUnitWorkflow refs and its live progress. Effects: Temporal start/query
only; HTTP never reads original bytes, writes context or gates on admission or evidence.
"""

from __future__ import annotations

import json
import os
from contextlib import suppress
from datetime import timedelta
from pathlib import PurePosixPath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, ConfigDict, Field
from surrealdb import RecordID

from ..context.api import require_context_service
from .synapse import canonical
from .synapse_activity import graph_session
from .unit_catalog import SCOPE, caller, identity

AI_CHAT_FORMATS = ("chatgpt_json_array", "chatgpt_json_array_legacy", "claude_ai_export_json")
EXTRACTION_VERSION = "duckdb-context-v1"
WORKFLOW_PREFIX = "process-unit-"
router = APIRouter(
    prefix="/context/unit-catalog",
    tags=["logical-units"],
    dependencies=[Depends(require_context_service)],
)


class ProcessSource(BaseModel):
    """Name one registered original and, optionally, the retained AI-chat template to run on it.

    Inputs: occurrence/version refs plus format. Outputs: validated selection. Effects:
    none; the format list is closed, so callers never supply extraction SQL.
    """

    model_config = ConfigDict(extra="forbid")
    occurrence_id: str = Field(min_length=1, max_length=512)
    version_id: str = Field(min_length=1, max_length=512)
    format: Literal["chatgpt_json_array", "chatgpt_json_array_legacy", "claude_ai_export_json"]


class ProcessCommand(BaseModel):
    """Validate a processing request; sources are per-source format overrides, not the full list.

    Inputs: idempotency request key, LIVE mode, optional explicit sources. Outputs:
    validated command. Effects: none.
    """

    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(min_length=1, max_length=512)
    mode: Literal["LIVE", "DEV"] = "LIVE"
    sources: list[ProcessSource] | None = Field(default=None, min_length=1, max_length=200)


def generation_id(unit_id: str, source: dict) -> str:
    """Derive the deterministic generation ID for one unit source and template.

    Inputs: unit ID and an occurrence/version/format mapping. Output: hex digest. Effects:
    none; a retry or second request key for the same source reuses the same generation.
    """
    return identity(
        [
            unit_id,
            source["occurrence_id"],
            source["version_id"],
            source["format"],
            EXTRACTION_VERSION,
        ]
    )


def workflow_id(unit_id: str, request_key: str) -> str:
    """Name the processing workflow from the unit and request key only.

    Inputs: unit ID and request key. Output: workflow ID. Effects: none; same pair joins
    the same run (USE_EXISTING), a new request key starts a new run.
    """
    return WORKFLOW_PREFIX + identity([unit_id, request_key])


def infer_format(member: dict) -> str | None:
    """Infer an AI-chat template from explicit platform metadata and the file name.

    Inputs: one declaration member with its received source. Output: template name or None
    when it cannot be decided. Effects: none. Both ChatGPT and Claude exports are named
    conversations.json, so the source's platform metadata (or a platform word in the name)
    decides; the legacy ChatGPT template is only ever an explicit choice.
    """
    source = member.get("source") or {}
    if source.get("source_kind") != "ai_conversation":
        return None
    names = [
        PurePosixPath(str(v)).name.lower()
        for v in (member.get("native_path"), source.get("source_ref"))
        if v
    ]
    if not any(n.endswith(".json") for n in names):
        return None
    metadata = source.get("metadata") or {}
    platform = str(metadata.get("platform") or "").strip().lower()
    if not platform:
        platform = next((p for n in names for p in ("chatgpt", "claude") if p in n), "")
    if platform in {"chatgpt", "openai"}:
        return "chatgpt_json_array"
    if platform in {"claude", "anthropic"}:
        return "claude_ai_export_json"
    return None


def select_sources(unit: dict, requested: list[dict] | None) -> list[dict]:
    """Resolve the processing selection against a unit's canonical declaration.

    Inputs: stored unit payload and optional per-source overrides. Output: every received
    source of the unit with its format and deterministic generation ID. Effects: none.
    Overrides are merged onto the inferred formats; unlisted sources keep their inferred
    format. Raises 409 for an unregistered unit, 422 for an override outside the unit or a
    duplicate, or 422 {unresolved_sources, allowed_formats} while any format is still unknown.
    """
    declaration = unit.get("declaration")
    if not declaration:
        raise HTTPException(409, "Unit has no registered declaration")
    members = [m for m in declaration["members"] if m.get("source")]
    if not members:
        raise HTTPException(422, "Unit has no received sources to process")
    by_ref = {(m["source"]["occurrence_id"], m["source"]["version_id"]): m for m in members}
    overrides: dict[tuple[str, str], str] = {}
    for item in requested or []:
        key = (item["occurrence_id"], item["version_id"])
        if key not in by_ref:
            raise HTTPException(
                422, "Source is not a registered member of this unit: " + "/".join(key)
            )
        if key in overrides:
            raise HTTPException(422, "Duplicate source selection: " + "/".join(key))
        overrides[key] = item["format"]
    chosen: list[dict] = []
    unresolved = []
    for (occurrence, version), member in by_ref.items():
        fmt = overrides.get((occurrence, version)) or infer_format(member)
        if fmt is None:
            unresolved.append(
                {
                    "occurrence_id": occurrence,
                    "version_id": version,
                    "source_name": PurePosixPath(member["native_path"]).name,
                }
            )
        else:
            chosen.append({"occurrence_id": occurrence, "version_id": version, "format": fmt})
    if unresolved:
        raise HTTPException(
            422, {"unresolved_sources": unresolved, "allowed_formats": list(AI_CHAT_FORMATS)}
        )
    return [{**s, "generation_id": generation_id(unit["unit_id"], s)} for s in chosen]


async def temporal_client():
    """Connect to the configured Temporal service or answer 503 when unconfigured.

    Inputs: TEMPORAL_ADDRESS / TEMPORAL_NAMESPACE. Output: client. Effects: one connection.
    """
    from temporalio.client import Client

    address = os.environ.get("TEMPORAL_ADDRESS", "")
    if not address or not os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", ""):
        raise HTTPException(503, "Existing Go Intake workflow is not configured")
    return await Client.connect(address, namespace=os.environ.get("TEMPORAL_NAMESPACE", "default"))


async def read_unit_payload(subject: str, matter: str, unit_id: str) -> dict:
    """Read the actor-bound stored unit payload or answer 404.

    Inputs: trusted actor/matter and unit ID. Output: the catalog row JSON. Effects: one
    keyed hosted read, the same record GET /context/unit-catalog/{unit_id} serves.
    """
    async with graph_session(subject) as (store, _, binding):
        key = identity([SCOPE, binding.actor, matter, unit_id])
        row = (
            await store._query(
                "SELECT revision, payload_json FROM ONLY $id;",
                {"id": RecordID("context_unit_catalog", key)},
            )
        )[0]
    if row is None:
        raise HTTPException(404, "Logical unit is unavailable in the selected scope")
    return json.loads(row["payload_json"])


@router.post("/{unit_id}/process", status_code=202)
async def start_processing(
    request: Request,
    unit_id: Annotated[str, Path(min_length=1, max_length=512)],
    command: ProcessCommand,
) -> dict:
    """Start or join Go ProcessUnitWorkflow to extract and verify a unit's AI-chat context.

    Inputs: trusted actor/matter, unit ID, request key, optional per-source format overrides merged
    onto the inferred formats of all registered sources (a 422 lists sources still unresolved).
    Output: workflow ID plus the sources with their deterministic generation IDs. Effects:
    one durable Temporal start (USE_EXISTING); no model extraction, admission or evidence step.
    Choose after registration; poll GET .../process/{workflow_id} for progress.
    """
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    subject, matter = caller(request)
    if command.mode != "LIVE":
        raise HTTPException(409, "DEV unit processing requires isolated storage")
    unit = await read_unit_payload(subject, matter, unit_id)
    requested = [s.model_dump() for s in command.sources] if command.sources is not None else None
    sources = select_sources(unit, requested)
    client = await temporal_client()
    wf_id = workflow_id(unit_id, command.request_key)
    payload = {
        "mode": "LIVE",
        "subject": subject,
        "matter_id": matter,
        "request_key": command.request_key,
        "unit_id": unit_id,
        "sources": sources,
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"),
    }
    if len(canonical(payload).encode()) > 512 * 1024:
        raise HTTPException(413, "Processing command exceeds its metadata bound")
    with suppress(WorkflowAlreadyStartedError):
        await client.start_workflow(
            "ProcessUnitWorkflow",
            payload,
            id=wf_id,
            task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            execution_timeout=timedelta(hours=2),
            rpc_timeout=timedelta(seconds=5),
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    return {"workflow_id": wf_id, "unit_id": unit_id, "sources": sources}


@router.get("/{unit_id}/process/{workflow_id}")
async def read_processing(
    request: Request,
    unit_id: Annotated[str, Path(min_length=1, max_length=512)],
    workflow_id: Annotated[str, Path(min_length=1, max_length=256)],
) -> dict:
    """Report live or final progress of one ProcessUnitWorkflow.

    Inputs: trusted actor/matter, unit ID and workflow ID from the start call. Output: the
    workflow's progress {unit_id, state, sources[]} plus temporal_status. Effects: one Temporal
    describe, then a `progress` query while running or the stored result once closed; 404 when
    the workflow is unknown or belongs to a different unit.
    """
    from temporalio.client import WorkflowExecutionStatus
    from temporalio.service import RPCError, RPCStatusCode

    subject, matter = caller(request)
    if not workflow_id.startswith(WORKFLOW_PREFIX):
        raise HTTPException(404, "Processing workflow is unavailable")
    await read_unit_payload(subject, matter, unit_id)
    client = await temporal_client()
    handle = client.get_workflow_handle(workflow_id)
    status = None
    try:
        status = (await handle.describe()).status
        if status == WorkflowExecutionStatus.RUNNING:
            progress = await handle.query("progress")
        else:
            progress = await handle.result()
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(404, "Processing workflow is unavailable") from None
        raise HTTPException(503, "Workflow service is unavailable") from None
    except Exception as exc:  # closed without a result (invalid input, cancel, timeout)
        cause = getattr(exc, "cause", None) or exc
        return {
            "unit_id": unit_id,
            "state": "failed",
            "sources": [],
            "error": str(cause)[:500],
            "temporal_status": status.name if status else "UNKNOWN",
        }
    if progress.get("unit_id") != unit_id:
        raise HTTPException(404, "Processing workflow is unavailable")
    return {**progress, "temporal_status": status.name}
