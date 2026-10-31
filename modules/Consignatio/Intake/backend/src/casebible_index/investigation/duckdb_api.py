"""Expose actual hosted native-row readback of dedicated DuckDB ELT generations.

Inputs: existing authenticated BFF identity and exact source/template/generation.
Outputs: Surreal records. Effects: database reads only. Extraction itself is internal
(owner, ADR-0101 section 10): the Go PackageProcessWorkflow picks the template and starts it,
so there is deliberately no HTTP route that starts an extraction or accepts a format.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException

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
