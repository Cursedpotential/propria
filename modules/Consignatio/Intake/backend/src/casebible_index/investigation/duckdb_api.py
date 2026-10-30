"""Expose dedicated DuckDB ELT execution and actual hosted native-row readback.

Inputs: existing authenticated BFF identity and exact source/template/generation.
Outputs: Temporal run refs or Surreal records. Effects: explicit workflow start or
database reads only; select retained parsers without changing existing format routes.
"""

import hashlib
import os
from contextlib import suppress
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException

from .synapse import canonical
from .synapse_activity import graph_session
from .synapse_api import Selection, authenticated

router = APIRouter(prefix="/context/duckdb", tags=["dedicated-duckdb-elt"])


class ELTSelection(Selection):
    """Select an existing retained SQL parser, never accept user-provided extraction SQL.

    Inputs: exact source/generation plus known format. Outputs: validated selection.
    Effects: none; choose for dedicated extraction while preserving all native columns.
    """

    format: Literal[
        "csv",
        "ndjson",
        "sms_xml",
        "chatgpt_json_array",
        "chatgpt_json_array_legacy",
        "claude_ai_export_json",
        "imessage_text",
        "facebook_messenger_json",
        "facebook_messenger_html",
        "generic_html_document",
        "plain_text_document",
    ]


@router.post("/extract")
async def start_extraction(
    selection: ELTSelection,
    authorization: Annotated[str, Header()] = "",
    subject: Annotated[str, Header(alias="X-Propria-Subject")] = "",
) -> dict:
    """Start or join exact Go-owned dedicated ELT with direct Surreal persistence.

    Inputs: authenticated original/template/output-generation refs. Outputs: workflow ID.
    Effects: durable Temporal start only; choose instead of writing extraction sidecars.
    """
    from temporalio.client import Client
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    request = authenticated(selection, authorization, subject)
    if selection.mode != "LIVE":
        raise HTTPException(409, "DEV extraction requires isolated storage")
    address = os.environ.get("TEMPORAL_ADDRESS", "")
    queue = os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "")
    if not address or not queue:
        raise HTTPException(503, "Existing workflow worker is not configured")
    client = await Client.connect(
        address, namespace=os.environ.get("TEMPORAL_NAMESPACE", "default")
    )
    workflow_id = "duckdb-context-" + hashlib.sha256(canonical(request).encode()).hexdigest()
    with suppress(WorkflowAlreadyStartedError):
        await client.start_workflow(
            "DuckDBContextWorkflow",
            request,
            id=workflow_id,
            task_queue=queue,
            execution_timeout=timedelta(minutes=15),
            rpc_timeout=timedelta(seconds=5),
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    return {
        "status": "started_or_existing",
        "workflow_id": workflow_id,
        "result_destination": "hosted_surreal",
    }


@router.post("/read")
async def read_extraction(
    selection: ELTSelection,
    authorization: Annotated[str, Header()] = "",
    subject: Annotated[str, Header(alias="X-Propria-Subject")] = "",
    after_ordinal: int = -1,
) -> dict:
    """Page actual stored native extraction rows without rerunning the parser.

    Inputs: exact authenticated selection/cursor. Outputs: native rows with metadata.
    Effects: hosted reads only; choose for retry/reconnect and Surreal delivery proof.
    """
    authenticated(selection, authorization, subject)
    args = [selection.matter_id, selection.occurrence_id, selection.version_id]
    async with graph_session(subject) as (store, _, _):
        source = await store.get_source(*args)
        generation = await store.get_generation(*args, selection.generation_id)
        if source is None or source.unit_id != selection.unit_id or generation is None:
            raise HTTPException(404, "Exact extraction generation unavailable")
        if generation.metadata.get("template") != selection.format:
            raise HTTPException(409, "Stored template differs from selected parser")
        page = await store.list_records(
            *args, selection.generation_id, after_ordinal=after_ordinal, limit=500
        )
        return {
            "source": source.model_dump(mode="json"),
            "generation": generation.model_dump(mode="json"),
            **page,
        }
