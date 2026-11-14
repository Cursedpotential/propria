"""Adapt retained DuckDB generations without fetching or parsing original bytes."""

from __future__ import annotations

import json
from typing import Any, cast

from fastapi import HTTPException

from server.analysis.intermediate.extraction import _ref, fingerprint
from server.contracts.intermediate_extraction import LoadedSelection, SourceRole, SourceTurn
from server.contracts.intermediate_graph import RevisionRef

_AI_TEMPLATES = {"chatgpt_json_array", "chatgpt_json_array_legacy", "claude_ai_export_json"}
_DOCUMENT_TEMPLATES = {"plain_text_document", "generic_html_document"}


def native_turn(row: dict, source: dict, generation: dict) -> tuple[SourceTurn | None, dict | None]:
    """Map an existing retained row and preserve its native role, clock and locator.

    Inputs: immutable ContextStore envelopes. Output: a text turn and optional
    native clock reference, or no text turn for an attachment/structural row.
    Effects: none. Exact coordinates refer to retained content, with the full
    native locator back to the original; they never claim original byte offsets.
    """
    if not isinstance(row.get("content"), str) or not row["content"]:
        return None, None
    fields = row.get("native", {}).get("fields", {})
    metadata = row.get("locator", {}).get("native_metadata", {})
    template = generation["metadata"].get("template")
    conversation = fields.get("conversation_id") or metadata.get("conversation_id")
    if template in _DOCUMENT_TEMPLATES:
        conversation = source["occurrence_id"]
    if not isinstance(conversation, str) or not conversation:
        raise ValueError("Retained text row has no native conversation identity; extend its parser adapter")
    role = row.get("role") or fields.get("source_role") or fields.get("role") or "unknown"
    if not isinstance(role, str) or role not in {"user", "assistant", "system", "tool", "human", "unknown"}:
        role = "unknown"
    turn_id = fields.get("message_id") or fields.get("id") or metadata.get("message_id") or row["native_id"]
    # The retained row owns its full native payload. A locator carries coordinates
    # and version pins, so passing it to Brain does not duplicate an entire message.
    native_locator = {key: value for key, value in row["locator"].items() if key != "native_metadata"}
    native_locator["native_metadata"] = {key: value for key, value in metadata.items() if key != "source_row"}
    locator = {
        "source_ref": source["source_ref"],
        "source_version_id": source["version_id"],
        "provider_version_id": source.get("provider_version_id"),
        "archive_member": source.get("metadata", {}).get("archive_member"),
        "generation_id": generation["generation_id"],
        "retained_record": row["native_id"],
        "ordinal": row["ordinal"],
        "native_locator": native_locator,
        "parent_native_ids": row.get("parent_native_ids", []),
        "branch_id": row.get("branch_id"),
    }
    ref = RevisionRef(
        item_id="source-turn:" + fingerprint({"occurrence": source["occurrence_id"], "native_id": row["native_id"]}),
        revision_id=fingerprint(
            {"version": source["version_id"], "generation": generation["generation_id"], "row": row}
        ),
    )
    clock = row.get("raw_time") if row.get("raw_time") is not None else row.get("occurred_at")
    clock_field = "raw_time" if row.get("raw_time") is not None else "occurred_at"
    if clock is None:
        for field in ("source_created_at", "created_at", "create_time", "timestamp", "occurred_at"):
            if fields.get(field) is not None:
                clock, clock_field = fields[field], "native.fields." + field
                break
    native_time = None
    if clock is not None:
        clock_ref = _ref("native-time", {"source_turn": ref.model_dump(), "field": clock_field, "value": clock})
        native_time = {
            "ref": clock_ref.model_dump(),
            "kind": "native_source_time",
            "payload": {
                "native_value": clock,
                "field": clock_field,
                "source_ref": ref.model_dump(),
                "basis": "retained_native_value",
            },
        }
    speaker = fields.get("speaker") or fields.get("sender_name") or fields.get("author_name")
    return SourceTurn(
        ref=ref,
        source_occurrence_id=source["occurrence_id"],
        source_version_id=source["version_id"],
        conversation_id=conversation,
        turn_id=str(turn_id),
        native_locator=json.dumps(locator, ensure_ascii=False, sort_keys=True),
        role=cast(SourceRole, role),
        source_kind=source.get("source_kind", "unknown"),
        attribution=source.get("attribution", "unknown"),
        speaker=str(speaker) if speaker else None,
        text=row["content"],
        statement_time_ref=RevisionRef.model_validate(native_time["ref"]) if native_time else None,
    ), native_time


async def read_loaded_context(
    *, actor: str, matter_ref: str, container_id: str, package_id: str, selection: LoadedSelection
) -> dict[str, Any]:
    """Read and verify one published loaded generation through the existing reader.

    Inputs: server-resolved scope plus exact selection. Output: bounded selected
    turns and full-generation digest/coverage. Effects: hosted reads through the
    current reader connection; its existing first-use schema preparation still
    applies. No originals, models, ingestion, new database or helper service.
    """
    from casebible_index.investigation.context_reader import canonical_selection
    from casebible_index.investigation.duckdb_context import RecordsDigest

    async with canonical_selection(
        actor, matter_ref, package_id, selection.occurrence_id, selection.version_id, selection.generation_id
    ) as (store, native_source, matches, envelope):
        if not matches or any(x.get("metadata_state") != "enriched_from_retained_generation" for x in matches):
            raise HTTPException(409, "Selected generation is not published by the existing package workflow")
        source = native_source.model_dump(mode="json")
        if source["unit_id"] != package_id or source.get("metadata", {}).get("container_id") not in (
            None,
            container_id,
        ):
            raise HTTPException(403, "Loaded source does not belong to the adopted package/container")
        generation = await store.get_generation(
            matter_ref, selection.occurrence_id, selection.version_id, selection.generation_id
        )
        if generation is None:
            raise HTTPException(404, "Exact loaded generation is unavailable")
        generation = generation.model_dump(mode="json")
        template = generation.get("metadata", {}).get("template")
        if template not in _AI_TEMPLATES | _DOCUMENT_TEMPLATES:
            raise HTTPException(409, "No intermediate text adapter for retained parser template: " + str(template))
        digest, after = RecordsDigest(), -1
        turns: list[SourceTurn] = []
        clocks: list[dict[str, Any]] = []
        selected_ordinals: list[int] = []
        conversation_ids, matching_rows, omitted_nontext = set(), 0, 0
        while True:
            page = await store.list_records(
                matter_ref,
                selection.occurrence_id,
                selection.version_id,
                selection.generation_id,
                after_ordinal=after,
                limit=500,
            )
            for row in page["items"]:
                digest.add(row)
                try:
                    turn, clock = native_turn(row, source, generation)
                except ValueError as error:
                    raise HTTPException(409, str(error)) from None
                if turn is None:
                    omitted_nontext += 1
                    continue
                conversation_ids.add(turn.conversation_id)
                if turn.conversation_id != selection.conversation_id or row["ordinal"] <= selection.after_ordinal:
                    continue
                matching_rows += 1
                if len(turns) < selection.max_turns:
                    turns.append(turn)
                    selected_ordinals.append(row["ordinal"])
                    if clock:
                        clocks.append(clock)
            after = page["next_after_ordinal"]
            if after is None:
                break
        metadata = generation["metadata"]
        verification = {
            "record_count": digest.count,
            "records_sha256": digest.hexdigest(),
            "expected_record_count": metadata.get("record_count"),
            "expected_records_sha256": metadata.get("records_sha256"),
        }
        if digest.count != metadata.get("record_count") or digest.hexdigest() != metadata.get("records_sha256"):
            raise HTTPException(
                409,
                "Retained DuckDB generation count/hash mismatch; existing records remain readable but cannot publish derived output",
            )
        if not turns:
            raise HTTPException(404, "No retained text in the exact selected conversation/window")
        generation_ref = RevisionRef(
            item_id="context-generation:" + selection.generation_id,
            revision_id=fingerprint({"source": source, "generation": generation}),
        )
        return {
            "turns": turns,
            "native_times": clocks,
            "source_uri": source["source_ref"],
            "source_version_id": source["version_id"],
            "conversation_locator": selection.conversation_id,
            "conversation_count": len(conversation_ids),
            "generation_ref": generation_ref,
            "generation_payload": {"source": source, "generation": generation},
            "source_pin": {"source": source, "generation": generation, "verification": verification},
            "loaded_generation_verified": True,
            "coverage": {
                "selected_ordinals": selected_ordinals,
                "selected_text_rows": len(turns),
                "matching_text_rows_after_cursor": matching_rows,
                "nontext_rows_in_generation": omitted_nontext,
                "next_after_ordinal": selected_ordinals[-1] if matching_rows > len(turns) else None,
                "catalog": envelope["catalog"],
            },
        }
