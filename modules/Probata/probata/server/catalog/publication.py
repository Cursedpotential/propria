"""Read publication evidence without conflating processing, storage, catalog and indexing.

The first adapter covers native ChatGPT generations, not arbitrary derived artifacts.
Existing Intake readers own authorization and frozen-selection resolution. No writes,
repair, processing dispatch, new catalog, or placement prerequisite are introduced.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query


def publication_status(
    unit_id: str, member_id: str, generation_id: str, run: dict, retained: dict | None
) -> dict[str, Any]:
    """Compose exact-generation observations; absence of evidence stays unknown."""
    receipt = run.get("receipt") or {}
    if receipt and receipt.get("generation_id") != generation_id:
        raise HTTPException(409, "Processing receipt belongs to a different generation")
    if retained is not None and retained.get("generation_id") != generation_id:
        raise HTTPException(409, "Retained readback belongs to a different generation")
    count = len(retained["conversations"]) if retained is not None else None
    expected = receipt.get("counts", {}).get("conversations")
    if count is not None and expected is not None and count != expected:
        raise HTTPException(409, "Retained conversation count differs from the processing receipt")
    verified = retained is not None
    return {
        "scope": {
            "kind": "native_chatgpt_generation",
            "unit_id": unit_id,
            "member_id": member_id,
            "generation_id": generation_id,
        },
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "processing": {"state": run.get("state", "unknown"), "step": run.get("step")},
        "retained": {
            "state": "verified" if verified else "unverified",
            "authority": "native_chatgpt_reader",
            "coverage": "conversation_headers_and_projection_receipt",
            "conversation_count": count,
            "projection_receipt_id": receipt.get("projection_receipt_id"),
        },
        "source_catalog": {
            "state": "unknown",
            "reason": "No exact derived-output catalog readback is bound to this adapter",
        },
        "content_index": {
            "state": "unknown",
            "reason": "No exact-generation content-index receipt is bound to this adapter",
        },
        "derived_workspace": {
            "state": "unknown",
            "reason": "A native record projection does not prove a container-linked SurrealFS workspace",
        },
    }


def register_publication_status(app: FastAPI) -> None:
    """Mount a browser-authenticated read adapter before the Workbench SPA fallback."""
    from casebible_index.identity import caller_with_matter

    @app.get("/api/derived-publication/native-chatgpt/{unit_id}", tags=["derived-publication"])
    async def read_status(
        unit_id: str,
        member_id: str = Query(min_length=1, max_length=512),
        generation_id: str = Query(pattern=r"^[a-f0-9]{64}$"),
        who: Any = Depends(caller_with_matter),
    ) -> dict[str, Any]:
        """Read existing workflow and retained headers for an authorized exact selection.

        The Platform's Intake dependency override supplies the signed-in subject/matter.
        Selection/auth failures propagate; a missing projection alone is unverified.
        This does not read originals, invoke a model, or prepare a workspace.
        """
        from casebible_index.investigation.native_chatgpt_api import (
            read_native_chatgpt,
            read_native_chatgpt_run,
        )

        selection = dict(who=who, unit_id=unit_id, member_id=member_id, generation_id=generation_id)
        run = await read_native_chatgpt_run(**selection)
        try:
            retained = await read_native_chatgpt(**selection)
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            retained = None
        return publication_status(unit_id, member_id, generation_id, run, retained)
