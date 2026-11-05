"""Start and reopen one native ChatGPT generation from pinned Intake membership."""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import closing, suppress
from datetime import timedelta
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from surrealdb import RecordID
from temporalio.client import WorkflowExecutionStatus
from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode

from ..identity import Identity, caller_with_matter
from .synapse_activity import graph_session
from .unit_catalog import identity, read_unit_payload, temporal_client

router = APIRouter(prefix="/context/native-chatgpt", tags=["native-chatgpt"])
Caller = Annotated[Identity, Depends(caller_with_matter)]
Member = Annotated[str, Query(min_length=1, max_length=512)]


async def _selection(who: Identity, unit_id: str, member_id: str) -> dict[str, str]:
    unit = await read_unit_payload(who.subject, who.matter, unit_id)
    declaration = unit.get("declaration") or {}
    member = next((m for m in declaration.get("members", ()) if m["member_id"] == member_id), None)
    source = member.get("source") if member else None
    if not source or source.get("source_kind") != "ai_conversation":
        raise HTTPException(
            404, "The selected unit has no received AI conversation member with that ID"
        )
    if any(entry.get("metadata", {}).get("record_pointer") for entry in (member, source)):
        raise HTTPException(409, "Select the whole native export as an explicit member")
    uri, version = source["source_ref"], source.get("provider_version_id")
    if not uri.startswith("b2://") or not version or version == "null":
        raise HTTPException(409, "The selected source needs an immutable B2 object version")
    scope = str(
        source.get("metadata", {}).get("account_scope") or "unresolved:" + source["occurrence_id"]
    )
    revision = str(declaration["member_revision"])
    generation = identity(
        [
            "native-chatgpt-delta-v1",
            who.matter,
            unit_id,
            revision,
            source["occurrence_id"],
            uri,
            version,
            scope,
        ]
    )
    return {
        "source_occurrence_id": source["occurrence_id"],
        "source_version_id": version,
        "source_uri": uri,
        "unit_id": unit_id,
        "membership_revision": revision,
        "processing_generation": generation,
        "account_scope": scope,
    }


@router.post("/{unit_id}/run", status_code=202)
async def start_native_chatgpt(who: Caller, unit_id: str, member_id: Member) -> dict:
    """Dispatch native normalization for a catalog-pinned unit member.

    Inputs: selected unit and member IDs plus authenticated matter. Output: generation
    and workflow IDs. Effects: joins or starts the Go workflow with exact original pins.
    Choose for native ChatGPT context without starting a container move.
    """
    selected = await _selection(who, unit_id, member_id)
    client = await temporal_client()
    generation = selected["processing_generation"]
    workflow_id = "native-chatgpt-" + generation
    with suppress(WorkflowAlreadyStartedError):
        await client.start_workflow(
            "NativeChatGPTExportWorkflow",
            selected | {"activity_task_queue": "superindex"},
            id=workflow_id,
            task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            execution_timeout=timedelta(hours=3),
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    return {"workflow_id": workflow_id, "generation_id": generation}


@router.get("/{unit_id}/run")
async def read_native_chatgpt_run(who: Caller, unit_id: str, member_id: Member) -> dict:
    """Read Temporal status for the currently pinned native export selection.

    Inputs: the original unit/member selection. Output: progress and a final receipt
    when complete. Effects: read only. Use to poll after dispatch or reopen an existing run.
    """
    selected = await _selection(who, unit_id, member_id)
    client = await temporal_client()
    handle = client.get_workflow_handle("native-chatgpt-" + selected["processing_generation"])
    try:
        status = (await handle.describe()).status
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            return {"state": "not_started"}
        raise HTTPException(503, "Temporal is unavailable") from None
    if status == WorkflowExecutionStatus.COMPLETED:
        return {"state": "completed", "step": "completed", "receipt": await handle.result()}
    if status == WorkflowExecutionStatus.RUNNING:
        return await handle.query("progress")
    return {"state": "failed", "step": status.name.lower()}


@router.get("/{unit_id}/conversations")
async def read_native_chatgpt(
    who: Caller,
    unit_id: str,
    member_id: Member,
    conversation: Annotated[int | None, Query(ge=0)] = None,
) -> dict:
    """Read a completed conversation list or the full native mapping for one conversation.

    Inputs: selected unit/member and optional original array index. Output: conversation
    metadata or one complete conversation with exact native locators. Effects: hosted reads.
    Choose for branch navigation after the projection receipt is present.
    """
    selected = await _selection(who, unit_id, member_id)
    generation = selected["processing_generation"]
    from .native_chatgpt_delta import _generation_key

    async with graph_session(who.subject) as (store, _, _):
        receipt = (
            await store._query(
                "SELECT * FROM ONLY $record;",
                {
                    "record": RecordID(
                        "context_native_chatgpt_receipt", _generation_key(generation)
                    ),
                },
            )
        )[0]
        if not receipt or receipt["generation_id"] != generation:
            raise HTTPException(404, "The selected native export has no completed projection")
        params = {
            "generation": generation,
            "unit": unit_id,
            "source": selected["source_version_id"],
        }
        scope = (
            " FROM context_native_chatgpt WHERE generation_id = $generation "
            "AND unit_id = $unit AND source_version_id = $source AND kind = 'conversations'"
        )
        if conversation is None:
            values = (
                await store._query(
                    "SELECT conversation_index, native_conversation_id, "
                    "native_json_pointer, title" + scope + " ORDER BY conversation_index;",
                    params,
                )
            )[0]
            return {"generation_id": generation, "conversations": values}
        values = (
            await store._query(
                "SELECT native_json, native_json_pointer"
                + scope
                + " AND conversation_index = $conversation;",
                params | {"conversation": conversation},
            )
        )[0]
        if len(values) != 1:
            raise HTTPException(404, "Conversation is unavailable in the selected generation")
        return {
            "generation_id": generation,
            "conversation": json.loads(values[0]["native_json"]),
            "native_json_pointer": values[0]["native_json_pointer"],
            "source_uri": selected["source_uri"],
            "source_version_id": selected["source_version_id"],
        }


@router.get("/{unit_id}/original", response_model=None)
async def open_native_chatgpt_original(
    who: Caller,
    unit_id: str,
    member_id: Member,
    pointer: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
) -> StreamingResponse | JSONResponse:
    """Stream the exact B2 object recorded in the authenticated unit membership.

    Inputs: unit/member IDs. Output: versioned export bytes. Effects: one B2 read.
    Use with the conversation or mapping JSON pointer to verify an original record.
    """
    from app.repo.object_store_client import get_store_client

    selected = await _selection(who, unit_id, member_id)
    loc = urlsplit(selected["source_uri"])
    version = selected["source_version_id"]
    try:
        response = await asyncio.to_thread(
            get_store_client("b2").get_object,
            Bucket=loc.netloc,
            Key=loc.path.lstrip("/"),
            VersionId=version,
        )
    except Exception:
        raise HTTPException(503, "The exact original version could not be opened") from None
    if response.get("VersionId") != version:
        response["Body"].close()
        raise HTTPException(502, "The object store returned a different original version")

    if pointer is not None:

        def read_value():
            """Resolve one JSON pointer against the pinned original object."""
            from server.analysis.ai_context_native import NativeDecodeInvalid, _array_documents

            with closing(response["Body"]) as body:
                tokens = pointer.split("/")
                if (
                    tokens[0]
                    or len(tokens) < 2
                    or not tokens[1].isascii()
                    or not tokens[1].isdigit()
                ):
                    raise HTTPException(422, "Use an original JSON pointer from this conversation")
                try:
                    for index, _, value in _array_documents(body):
                        if str(index) != tokens[1]:
                            continue
                        for token in tokens[2:]:
                            token = token.replace("~1", "/").replace("~0", "~")
                            if isinstance(value, list) and token.isascii() and token.isdigit():
                                value = value[int(token)]
                            elif isinstance(value, dict):
                                value = value[token]
                            else:
                                raise KeyError(token)
                        return value
                except (NativeDecodeInvalid, KeyError, IndexError, ValueError):
                    raise HTTPException(
                        404, "Original JSON pointer could not be resolved"
                    ) from None
                raise HTTPException(404, "Original conversation index does not exist")

        value = await asyncio.to_thread(read_value)
        return JSONResponse(
            {"source_version_id": version, "native_json_pointer": pointer, "value": value}
        )

    def stream():
        with closing(response["Body"]) as body:
            yield from body.iter_chunks(chunk_size=1024 * 1024)

    return StreamingResponse(
        stream(),
        media_type="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="conversations.json"',
            "X-Propria-Source-Version": version,
        },
    )
