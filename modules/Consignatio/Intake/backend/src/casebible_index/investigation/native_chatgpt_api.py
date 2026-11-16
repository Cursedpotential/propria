"""Start and reopen one native ChatGPT generation from pinned Intake membership."""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import closing, suppress
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from surrealdb import RecordID
from temporalio.client import WorkflowExecutionStatus
from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode

from ..context.store import ContextConflict, ContextStore, ContextStoreError
from ..identity import Identity, caller_with_matter, owner_caller
from .native_chatgpt_delta import _generation_key
from .native_chatgpt_selection import (
    StudioNativeSelection,
    authorized_b2_source,
    reopen_selection,
    studio_selection,
)
from .synapse_activity import graph_session
from .unit_catalog import identity, read_unit_payload, temporal_client

router = APIRouter(prefix="/context/native-chatgpt", tags=["native-chatgpt"])
Caller = Annotated[Identity, Depends(caller_with_matter)]
# Routes that create a unit or commit output without a review: Matt's own session only
# (task gates, 2026-11-16).
Owner = Annotated[Identity, Depends(owner_caller)]
Member = Annotated[str, Query(min_length=1, max_length=512)]
Generation = Annotated[str | None, Query(pattern=r"^[a-f0-9]{64}$")]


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


def _receipt_id(generation: str) -> RecordID:
    return RecordID("context_native_chatgpt_receipt", _generation_key(generation))


async def _saved_selection(
    who: Identity, unit_id: str, member_id: str, generation: str | None
) -> tuple[dict[str, str], dict | None]:
    """Read a frozen generation and its receipt; retain compatibility with the first draft."""
    selected = None
    if generation is None:
        selected = await _selection(who, unit_id, member_id)
        generation = selected["processing_generation"]
    async with graph_session(who.subject) as (store, _, _):
        try:
            receipt = (
                await store._query(
                    "SELECT * FROM ONLY $record;", {"record": _receipt_id(generation)}
                )
            )[0]
        except ContextStoreError as exc:
            if str(exc) != "The table 'context_native_chatgpt_receipt' does not exist":
                raise
            receipt = None
    if receipt and receipt.get("frozen_selection_json"):
        frozen = json.loads(receipt["frozen_selection_json"])
        return reopen_selection(frozen, who.matter, unit_id, member_id, generation), receipt
    selected = selected or await _selection(who, unit_id, member_id)
    if selected["processing_generation"] != generation:
        raise HTTPException(404, "Native generation is unavailable in this selection")
    return selected, receipt


async def _freeze_selection(
    store: ContextStore, matter: str, member_id: str, pins: dict[str, str], membership: dict
) -> None:
    """Write the generation's source pins once in the existing projection receipt record."""
    generation = pins["processing_generation"]
    frozen = json.dumps(
        {"matter_id": matter, "member_id": member_id, "pins": pins, "membership": membership},
        sort_keys=True,
        separators=(",", ":"),
    )
    try:
        await store._query("DEFINE TABLE IF NOT EXISTS context_native_chatgpt_receipt SCHEMALESS;")
        await store._query(
            """
                BEGIN TRANSACTION;
                LET $old = (SELECT * FROM ONLY $record);
                IF $old.frozen_selection_json != NONE AND $old.frozen_selection_json != $frozen {
                    THROW 'context_native_chatgpt_selection_conflict';
                };
                IF $old = NONE OR $old.frozen_selection_json = NONE {
                    UPSERT $record SET generation_id = $generation, frozen_selection_json = $frozen;
                };
                COMMIT TRANSACTION;
                """,
            {"record": _receipt_id(generation), "generation": generation, "frozen": frozen},
        )
    except ContextConflict:
        raise HTTPException(
            409, "Native generation already has different frozen source pins"
        ) from None


@router.post("/{unit_id}/run", status_code=202)
async def start_native_chatgpt(
    request: Request,
    who: Owner,
    unit_id: str,
    member_id: Member,
    studio: StudioNativeSelection | None = None,
) -> dict:
    """Dispatch native normalization for one selected member of a saved revision.

    Inputs: selected unit and member IDs, authenticated matter, and optional Studio
    revisions. Output: generation and workflow IDs. Effects: freezes the selection,
    then joins or starts the existing workflow. Use for a complete native JSON export.

    Matt's own session only (task gates, 2026-11-16): this older path projects its output with no
    review pause, so it is a final commit to the stores, which stops at Matt (owner 11:13).
    Agents start PackageProcessWorkflow instead, whose output waits for his commit decision.
    """
    membership = None
    if studio is None:
        selected = await _selection(who, unit_id, member_id)
    else:
        if getattr(request.state, "subject_uid", None) != who.subject:
            raise HTTPException(
                403, "Starting from Studio requires the signed-in Workbench session"
            )
        if os.getenv("PROPRIA_NATIVE_CHATGPT_STUDIO_DISPATCH_ENABLED") != "1":
            raise HTTPException(
                503, "Studio native ChatGPT processing is waiting for the updated worker"
            )
        from propria_containerkit.membership import MembershipError, MembershipStore

        mount = getattr(request.app.state, "container_studio", None)
        workspace = getattr(mount, "workspace", None)
        if workspace is None or mount.app.state.database_error:
            raise HTTPException(503, "Container Studio membership is unavailable")
        try:
            bundle = await asyncio.to_thread(
                MembershipStore(workspace).bundle, studio.container_id, studio.membership_revision
            )
        except MembershipError as exc:
            raise HTTPException(exc.status, exc.error["message"]) from None
        selected, membership = studio_selection(bundle, studio, who.matter, unit_id, member_id)
        from app.repo.object_store_client import SOURCE_ROOTS

        authorized_b2_source(selected["source_uri"], SOURCE_ROOTS.values())
    client = await temporal_client()
    generation = selected["processing_generation"]
    workflow_id = "native-chatgpt-" + generation
    if membership is not None:
        async with graph_session(who.subject) as (store, _, _):
            await _freeze_selection(store, who.matter, member_id, selected, membership)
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
async def read_native_chatgpt_run(
    who: Caller,
    unit_id: str,
    member_id: Member,
    generation_id: Generation = None,
) -> dict:
    """Read Temporal status for a pinned native export selection.

    Inputs: unit/member and the returned generation for a Studio run. Output:
    progress and the final receipt. Effects: read only. Use to poll after dispatch.
    """
    selected, _ = await _saved_selection(who, unit_id, member_id, generation_id)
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
    generation_id: Generation = None,
    view: Literal["native", "ingested"] = "native",
) -> dict:
    """Read a completed conversation list or the full native mapping for one conversation.

    Inputs: selected unit/member and optional original array index. Output: conversation
    metadata or one complete conversation with exact native locators. Effects: hosted reads.
    Choose for branch navigation after the projection receipt is present.
    """
    selected, receipt = await _saved_selection(who, unit_id, member_id, generation_id)
    generation = selected["processing_generation"]
    if (
        not receipt
        or receipt.get("generation_id") != generation
        or not receipt.get("projection_receipt_id")
    ):
        raise HTTPException(404, "The selected native export has no completed projection")

    async with graph_session(who.subject) as (store, _, _):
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
        fields = (
            "native_json, native_json_pointer"
            if view == "native"
            else "title, current_node, native_json_pointer"
        )
        values = (
            await store._query(
                "SELECT " + fields + scope + " AND conversation_index = $conversation;",
                params | {"conversation": conversation},
            )
        )[0]
        if len(values) != 1:
            raise HTTPException(404, "Conversation is unavailable in the selected generation")
        value = values[0]
        if view == "ingested":
            projected = await _ingested_conversation(
                store, params | {"conversation": conversation}, value
            )
        else:
            projected = json.loads(value["native_json"])
        return {
            "generation_id": generation,
            "conversation": projected,
            "native_json_pointer": value["native_json_pointer"],
            "source_uri": selected["source_uri"],
            "source_version_id": selected["source_version_id"],
        }


async def _ingested_conversation(store, params, header):
    """Assemble the ingested display from separately projected mapping and ordered part rows."""
    scope = (
        " FROM context_native_chatgpt WHERE generation_id = $generation AND unit_id = $unit "
        "AND source_version_id = $source AND conversation_index = $conversation"
    )
    nodes = (
        await store._query(
            "SELECT node_key, parent_json, role, record_status"
            + scope
            + " AND kind = 'mapping_nodes';",
            params,
        )
    )[0]
    parts = (
        await store._query(
            "SELECT node_key, native_part_json, part_index"
            + scope
            + " AND kind = 'message_parts' ORDER BY part_index;",
            params,
        )
    )[0]
    grouped = {}
    for part in parts:
        grouped.setdefault(part["node_key"], []).append(json.loads(part["native_part_json"]))
    return {
        "title": header.get("title"),
        "current_node": header.get("current_node"),
        "mapping": {
            row["node_key"]: {
                "parent": json.loads(row["parent_json"]) if row.get("parent_json") else None,
                "message": {
                    "author": {"role": row.get("role")},
                    "content": {"parts": grouped.get(row["node_key"], [])},
                }
                if row["record_status"] == "message"
                else None,
            }
            for row in nodes
        },
    }


@router.get("/{unit_id}/original", response_model=None)
async def open_native_chatgpt_original(
    who: Caller,
    unit_id: str,
    member_id: Member,
    pointer: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
    generation_id: Generation = None,
) -> StreamingResponse | JSONResponse:
    """Stream the exact B2 object recorded in the authenticated unit membership.

    Inputs: unit/member IDs, generation and optional JSON pointer. Output: versioned
    export bytes or one original value. Effects: one authorized B2 version read.
    Use with a conversation or mapping pointer to verify an original record.
    """
    from app.repo.object_store_client import SOURCE_ROOTS, get_store_client

    selected, receipt = await _saved_selection(who, unit_id, member_id, generation_id)
    if not receipt or not receipt.get("projection_receipt_id"):
        raise HTTPException(404, "The selected native export has no completed projection")
    bucket, key = authorized_b2_source(selected["source_uri"], SOURCE_ROOTS.values())
    version = selected["source_version_id"]
    try:
        response = await asyncio.to_thread(
            get_store_client("b2").get_object,
            Bucket=bucket,
            Key=key,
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
