"""Read canonical knowledge through the existing Platform API."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, HTTPException, Request

from server.contracts.ingest import IngestLane


def evidence_search_not_enabled() -> Any:
    """Answer an evidence search request with a clear 501 until a SurrealDB-backed search exists."""
    raise HTTPException(501, "evidence search is not enabled: the evidence phase has not started")


def register_knowledge_routes(app: FastAPI) -> None:
    """Register the existing canonical knowledge list and detail reads."""

    @app.get("/v1/knowledge/items")
    async def knowledge_items(
        request: Request, matter_id: str = "primary", lane: IngestLane | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        if limit < 1:
            raise HTTPException(422, "limit must be at least 1")
        from server.proffer.query import list_items

        return await asyncio.to_thread(list_items, matter_id=matter_id, lane=lane, limit=limit)

    @app.get("/v1/knowledge/items/{artifact_id}")
    async def knowledge_item(artifact_id: str, request: Request, matter_id: str = "primary") -> dict[str, Any]:
        from server.proffer.query import get_item

        item = await asyncio.to_thread(get_item, artifact_id, matter_id=matter_id)
        if item is None:
            raise HTTPException(404, "knowledge item not found")
        return item
