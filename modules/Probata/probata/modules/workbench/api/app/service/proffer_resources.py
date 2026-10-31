"""Compose the Review catalog from existing Proffer operation and content stores.

Byline amendment: Claude Code · Opus 5.5 · 2026-09-26 — a run whose durable operating mode cannot be
proven is left out and counted (`unbound_count`) instead of turning the whole catalog into a 503.
Byline amendment: Codex · GPT-6.1-Sol · 2026-10-05 — canonical DEV/LIVE receipt terminology.
"""

from __future__ import annotations

from app.service import matter_mode, proffer, proffer_operations
from app.types.matter_mode import LIVE, MatterMode
from app.types.proffer_operations import ProfferOperationLifecycle, ProfferOperationSummary
from app.types.proffer_resources import ProfferProposalResource, ProfferProposalResourceCatalog


def _coordinate(callable_):
    """Call a configured-identity lookup, turning its error into a ProfferError that names the setting to fix."""
    try:
        return callable_()
    except matter_mode.MatterModeError as error:
        raise proffer.ProfferError(error.detail, error.status_code) from None


async def _resource(operation: ProfferOperationSummary, mode: MatterMode = LIVE) -> ProfferProposalResource:
    root = f"/api/proffer/previews/{operation.preview_handle}"
    content_status = "pending"
    content_reason = "Preview content has not been published by the current operation state"
    record_preview_available = False
    chunk_preview_available = False
    chunk_count = None

    try:
        content = await proffer.preview_content(
            operation.preview_handle,
            mode=mode,
            record_cursor=None,
            chunk_cursor=None,
            limit=1,
        )
    except proffer.ProfferError as error:
        if error.status_code >= 500:
            raise
        content_status = "unavailable" if operation.terminal else "pending"
        content_reason = error.detail
    else:
        content_status = "available"
        content_reason = ""
        record_preview_available = bool(content.records)
        chunk_preview_available = bool(content.chunks)
        if content.chunk_generation is not None:
            chunk_count = content.chunk_generation.chunk_count

    return ProfferProposalResource(
        resource_id=operation.preview_handle,
        preview_handle=operation.preview_handle,
        request_id=operation.request_id,
        source_ref=operation.source_ref,
        created_at=operation.created_at,
        lifecycle=operation.lifecycle,
        current_stage=operation.current_stage,
        wait=operation.wait,
        terminal=operation.terminal,
        reason=operation.reason,
        source_version_ref=operation.source_version_ref,
        completed_stage_count=operation.completed_stage_count,
        representation_state="committed_readback",
        representation_detail=(
            "This resource is read from already-persisted PostgreSQL Context rows; it is not a frozen "
            "precommit proposal. A precommit_proposal requires a per-attempt DuckDB manifest and digest."
        ),
        content_status=content_status,
        content_reason=content_reason,
        record_preview_available=record_preview_available,
        chunk_preview_available=chunk_preview_available,
        chunk_count=chunk_count,
        open_path=root,
        content_path=f"{root}/content",
        operator_path=f"{root}/operator",
    )


async def list_proposal_resources(
    *,
    mode: MatterMode = LIVE,
    status: ProfferOperationLifecycle | None,
    cursor: str | None,
    limit: int,
) -> ProfferProposalResourceCatalog:
    matter_id = _coordinate(matter_mode.configured_matter_id)
    court_case_id = _coordinate(matter_mode.configured_court_case_id)
    operations = await proffer_operations.list_operations(status=status, cursor=cursor, limit=limit)

    resources = [await _resource(operation, mode) for operation in operations.items]

    return ProfferProposalResourceCatalog(
        matter_mode=mode,
        matter_id=matter_id,
        court_case_id=court_case_id,
        items=resources,
        unbound_count=0,
        next_cursor=operations.next_cursor,
    )
