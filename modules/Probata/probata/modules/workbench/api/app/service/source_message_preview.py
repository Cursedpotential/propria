"""Actor-bound first pages produced by the existing SBV Temporal Activity."""

from __future__ import annotations

import asyncio
import os
import re
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.repo.object_store_client import get_source_root
from app.service.proffer_errors import ProfferError
from app.service.source_inspection import _metadata
from app.types.proffer import ProfferDecisionActor
from app.types.source_message_preview import (
    SourceMessagePreviewPending,
    SourceMessagePreviewReady,
    SourceMessagePreviewRequest,
    SourceMessagePreviewResponse,
)
from server import temporal_bridge

MAX_PAGE_BYTES = 512 * 1024
MAX_ENTRIES = (8 * 1024 * 1024) // MAX_PAGE_BYTES
POLL_PATH = "/api/proffer/source-preview"
CALLBACK_PATH = "/reference-import/source-preview"
_ERRORS = {
    "source_preview_invalid": (422, "This file cannot be previewed as SMS XML"),
    "source_preview_source_changed": (409, "The selected source changed; reopen the file"),
    "source_preview_unavailable": (503, "Message preview is unavailable"),
}


@dataclass
class Preview:
    actor: str
    pins: dict[str, str | int]
    size: int
    created: float
    filestash: dict[str, str | int] | None = None
    completion: SourceMessagePreviewReady | str | None = None
    wait: asyncio.Task[None] | None = None

    def finished(self) -> bool:
        return self.wait is not None and self.wait.done()


# The existing API runs one process. Message text stays in this bounded ephemeral
# cache; only the page ID goes to Temporal and only counts return in its receipt.
_pages: dict[str, Preview] = {}


def _expire() -> None:
    now = time.monotonic()
    for key, entry in tuple(_pages.items()):
        if now - entry.created > 300:
            del _pages[key]


def _get(page_id: str) -> Preview:
    _expire()
    entry = _pages.get(page_id)
    if entry is None:
        raise ProfferError("This preview expired; reopen the file", 410)
    return entry


def _pending(page_id: str) -> SourceMessagePreviewPending:
    return SourceMessagePreviewPending(page_id=page_id, status="pending", poll_url=f"{POLL_PATH}/{page_id}")


async def _finish(page_id: str, entry: Preview, handle: Any) -> None:
    try:
        receipt = await asyncio.wait_for(handle.result(), timeout=28)
        if not isinstance(receipt, dict) or receipt.get("page_id") != page_id or entry.completion is None:
            raise ValueError("The worker did not return the matching preview receipt")
        if isinstance(entry.completion, SourceMessagePreviewReady) and (
            receipt.get("rows") != len(entry.completion.messages)
            or receipt.get("scanned_bytes") != entry.completion.scanned_bytes
        ):
            raise ValueError("The worker receipt did not match the returned page")
    except Exception:
        entry.completion = "source_preview_unavailable"


async def start_page(
    request: SourceMessagePreviewRequest, actor: ProfferDecisionActor,
) -> tuple[SourceMessagePreviewResponse, int]:
    """Pin a selected original and start the existing read-only SBV workflow."""
    if request.cursor:
        raise ProfferError("This first-page preview has no continuation; reopen the file", 410)
    key, head = await run_in_threadpool(_metadata, request)
    root = get_source_root(request.root_id)
    version = head.get("VersionId")
    pins = {"source_ref": request.source_ref, "expected_etag": str(head["ETag"]), "limit": request.limit}
    if isinstance(version, str) and version and version.lower() != "null":
        pins["version_id"] = version

    size = int(head["ContentLength"])
    queue = temporal_bridge.queue()
    filestash = None
    if root.scheme == "gdrive":
        profile = os.environ.get("PROPRIA_SOURCE_PREVIEW_FILESTASH_PROFILE", "").strip()
        queue = os.environ.get("PROPRIA_VAULT_WORKER_QUEUE", "").strip()
        if not profile or not queue:
            raise ProfferError("Message preview storage is unavailable", 503)
        sha256 = head.get("ChecksumSHA256") or ""
        if "version_id" not in pins or not re.fullmatch("[0-9a-f]{64}", sha256):
            raise ProfferError("The selected Drive revision cannot be verified by Filestash", 409)
        filestash = {"profile": profile, "key": root.key_prefix + key, "sha256": sha256, "byte_length": size}

    _expire()
    if len(_pages) >= MAX_ENTRIES:
        reclaim = next((key for key, entry in _pages.items() if entry.finished()), None)
        if reclaim is None:
            raise ProfferError("Message preview is busy; try again", 429)
        del _pages[reclaim]
    page_id = secrets.token_urlsafe(32)
    entry = Preview(actor.subject_uid, pins, size, time.monotonic(), filestash)
    _pages[page_id] = entry

    handle = None
    try:
        client = await asyncio.wait_for(temporal_bridge.connect(), timeout=6)
        handle = await client.start_workflow(
            "SourceReadPreviewWorkflow",
            page_id,
            id=f"source-preview-{page_id}",
            task_queue=queue,
            execution_timeout=timedelta(seconds=25),
            rpc_timeout=timedelta(seconds=6),
        )
        entry.wait = asyncio.create_task(_finish(page_id, entry, handle))
        await asyncio.wait({entry.wait}, timeout=2)
    except asyncio.CancelledError:
        _pages.pop(page_id, None)
        if entry.wait is not None:
            entry.wait.cancel()
        if handle is not None:
            try:
                await asyncio.wait_for(handle.cancel(), timeout=2)
            except Exception:
                pass
        raise
    except Exception:
        _pages.pop(page_id, None)
        raise ProfferError("Message preview is unavailable", 503) from None
    return await poll_page(page_id, actor)


async def poll_page(page_id: str, actor: ProfferDecisionActor) -> tuple[SourceMessagePreviewResponse, int]:
    """Read this actor's existing page without starting another workflow."""
    entry = _get(page_id)
    if entry.actor != actor.subject_uid:
        raise ProfferError("This preview expired; reopen the file", 410)
    if not entry.finished():
        return _pending(page_id), 202
    if isinstance(entry.completion, SourceMessagePreviewReady):
        return entry.completion, 200
    status, detail = _ERRORS.get(entry.completion or "", _ERRORS["source_preview_unavailable"])
    raise ProfferError(detail, status)


def worker_task(page_id: str) -> dict[str, dict[str, str | int]]:
    """Return only the source pins to the existing Proffer Activity."""
    entry = _get(page_id)
    if entry.completion is not None or entry.finished():
        raise ProfferError("This preview expired; reopen the file", 410)
    task = {"request": entry.pins}
    if entry.filestash is not None:
        task["filestash"] = entry.filestash
    return task


def worker_result(page_id: str, payload: object) -> dict[str, str]:
    """Correlate one bounded SBV callback before the workflow can publish its page."""
    entry = _get(page_id)
    if entry.completion is not None or entry.finished():
        raise ProfferError("The preview has already received a result", 409)
    if not isinstance(payload, dict) or payload.keys() - {"error_code", "page"}:
        raise ProfferError("Invalid preview result", 400)
    error = payload.get("error_code")
    if error:
        if not isinstance(error, str) or error not in _ERRORS:
            raise ProfferError("Invalid preview error", 400)
        entry.completion = error
    else:
        try:
            page = SourceMessagePreviewReady.model_validate(payload.get("page"))
        except ValidationError:
            raise ProfferError("Invalid preview page", 422) from None
        source = page.source
        if (
            page.page_id != page_id
            or source.source_ref != entry.pins["source_ref"]
            or source.etag != entry.pins["expected_etag"]
            or ("version_id" in entry.pins and source.version_id != entry.pins["version_id"])
            or source.byte_length != entry.size
            or page.scanned_bytes > entry.size
            or len(page.messages) > int(entry.pins["limit"])
            or page.next_cursor
            or page.truncation_reason not in (None, "", "row_limit", "scan_byte_limit")
            or len(page.model_dump_json().encode()) > MAX_PAGE_BYTES - 1024
        ):
            raise ProfferError("Message preview source correlation failed", 422)
        entry.completion = page
    return {"status": "accepted"}
