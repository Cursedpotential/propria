"""Framework-neutral HTTP ingest and canonical knowledge-read routes.

Byline: Codex · GPT-5 · 2026-08-16
Byline amendment: Codex · GPT-5 · 2026-08-18 (third-party acquisition input)
"""

from __future__ import annotations

import asyncio
import json
from os import getenv
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import ValidationError

from server.api.uploads import safe_upload_name
from server.contracts.ingest import IngestLane, IngestRequest
from server.proffer.service import IngestError, PostgresReceiptJournal, ingest_file

_INGEST_TASKS: set[asyncio.Task[None]] = set()


def _staging_root() -> Path:
    root = Path(getenv("INGEST_STAGING_ROOT", "/tmp/horizon-ingest-staging")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


async def _stage_upload(upload: Any) -> Path:
    """Stream the upload into the staging root under a unique name and return its path."""
    root = _staging_root()
    destination = root / f"{uuid4()}-{safe_upload_name(getattr(upload, 'filename', None))}"
    with destination.open("xb") as stream:
        while chunk := await upload.read(1024 * 1024):
            stream.write(chunk)
    return destination


def _json_object(raw: Any, field: str) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        value = json.loads(str(raw))
    except (TypeError, ValueError):
        raise HTTPException(422, f"{field} must be valid JSON") from None
    if not isinstance(value, dict):
        raise HTTPException(422, f"{field} must be a JSON object")
    return value


async def _run_reserved_ingest(
    payload: IngestRequest,
    journal: PostgresReceiptJournal,
    receipt_id: str,
) -> None:
    """Run one reserved ingest in a thread; a failed ingest has already persisted its failed receipt."""
    try:
        await asyncio.to_thread(ingest_file, payload, journal=journal, receipt_id=receipt_id)
    except IngestError:
        # ingest_file already persisted the failed receipt.
        return


async def _submit_ingest(payload: IngestRequest) -> str:
    """Reserve a receipt, start the ingest in the background and return the receipt id."""
    journal = PostgresReceiptJournal()
    path = Path(payload.staged_path).resolve(strict=True)
    receipt_id = await asyncio.to_thread(journal.start, payload, path)
    task = asyncio.create_task(_run_reserved_ingest(payload, journal, receipt_id))
    _INGEST_TASKS.add(task)
    task.add_done_callback(_INGEST_TASKS.discard)
    return receipt_id


def register_ingest_routes(app: FastAPI) -> None:
    """Register the Workbench BFF ingest upload and canonical knowledge-read routes."""

    @app.post("/v1/ingest", status_code=202)
    async def ingest_upload(request: Request) -> dict[str, Any]:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(400, "file is required")
        staged_path = await _stage_upload(upload)
        source_identity = _json_object(form.get("source_identity"), "source_identity")
        source_identity.setdefault("original_name", safe_upload_name(getattr(upload, "filename", None)))
        acquisition = _json_object(form.get("acquisition"), "acquisition") if form.get("acquisition") else None
        if acquisition is not None:
            acquisition["asserted_by"] = "owner"
            acquisition["asserted_by_category"] = "human"
        try:
            payload = IngestRequest(
                staged_path=str(staged_path),
                source_identity=source_identity,
                message_corpus=form.get("message_corpus") or None,
                source_principal=form.get("source_principal") or None,
                caller_owns_conversation=str(form.get("caller_owns_conversation") or "false").lower()
                in {"1", "true", "yes"},
                acquisition=acquisition,
                coverage_hint=form.get("coverage_hint") or None,
                lane=str(form.get("lane") or "context"),
                matter_id=str(form.get("matter_id") or "primary"),
                engine=str(form.get("engine") or "auto"),
                allow_fallback=str(form.get("allow_fallback") or "false").lower() in {"1", "true", "yes"},
                custody_tier=str(form.get("custody_tier") or "light"),
            )
        except ValidationError as error:
            raise HTTPException(422, json.loads(error.json())) from None
        try:
            receipt_id = await _submit_ingest(payload)
        except Exception as error:
            raise HTTPException(503, f"cannot reserve ingest receipt: {error}") from None
        return {
            "run_id": receipt_id,
            "workflow": "framework-neutral-ingest",
            "mode": "auto",
            "status": "running",
        }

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
