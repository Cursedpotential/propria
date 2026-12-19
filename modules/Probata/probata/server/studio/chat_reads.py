"""Read split bulk chat exports through the private Platform API."""

from __future__ import annotations

import hashlib
from pathlib import PurePosixPath
from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from temporalio.exceptions import ApplicationError

from server.studio.chat_decoders import claude_text_fields
from server.studio.cell_bucket import CellBucket, CellBucketError
from server.studio.chat_documents import _bucket_client, _bucket_url, chat_export_folder
from server.studio.processing_input import ProcessingInput


class ChatSource(BaseModel):
    package_id: str
    cell_id: str
    source_occurrence_id: str
    source_version_id: str
    placed_version_id: str
    archive_member: str


class Conversation(BaseModel):
    conversation_id: str
    title: str
    turns: int
    first_at: str | None
    last_at: str | None
    document_sha256: str


class Turn(BaseModel):
    turn: int
    role: str
    text: str
    at: str | None
    native_id: str


class ConversationPage(BaseModel):
    source: ChatSource
    items: list[Conversation]
    next_cursor: str | None


class TurnPage(BaseModel):
    source: ChatSource
    conversation: Conversation
    items: list[Turn]
    next_cursor: str | None


def next_cursor(end: int, size: int) -> str | None:
    return str(end) if end < size else None


class ChatReads:
    def __init__(self, studio: Any):
        self.placements = ProcessingInput(studio)

    async def manifest(
        self, client: httpx.AsyncClient, package_id: str,
    ) -> tuple[ChatSource, CellBucket, PurePosixPath, list[dict]]:
        from propria_containerkit.locations import primary_storage_home_prefix

        placement = await self.placements.read(package_id)
        members = placement["members"]
        if len(members) != 1:
            raise HTTPException(404, "This Package has no split chat export")
        member = members[0]
        location = member["location_receipt"] or {}
        key = location.get("destination", "")
        if not key.lower().endswith(".zip"):
            raise HTTPException(404, "This Package has no split chat export")
        cell_id = placement["container_id"]
        try:
            bucket, folder = chat_export_folder(cell_id, f"{primary_storage_home_prefix()}{placement['home_folder']}", key)
            response = await client.get(_bucket_url(bucket, folder / ".PACK" / "conversations.json"))
            if response.status_code == 404:
                raise HTTPException(404, "This Package has no conversation manifest")
            response.raise_for_status()
            manifest = response.json()
        except (ApplicationError, CellBucketError, httpx.HTTPError, ValueError):
            raise HTTPException(502, "The Package conversation manifest could not be read") from None

        association = member["membership_source"]
        source = ChatSource(
            package_id=package_id,
            cell_id=cell_id,
            source_occurrence_id=association["source_occurrence_id"],
            source_version_id=association.get("source_version_id") or location["b2_version"],
            placed_version_id=member["b2_version"],
            archive_member="conversations.json",
        )
        if not isinstance(manifest, dict) or any(
            manifest.get(key) != value for key, value in source.model_dump().items()
        ):
            raise HTTPException(409, "The conversation manifest differs from the placed export")
        documents = manifest.get("documents")
        if not isinstance(documents, list) or len(documents) != manifest.get("conversation_count"):
            raise HTTPException(502, "The Package conversation manifest has an invalid document list")
        return source, bucket, folder, documents


async def conversation_document(
    client: httpx.AsyncClient, bucket: CellBucket, folder: PurePosixPath, entry: dict,
) -> tuple[Conversation, list[dict]]:
    """Read the selected native conversation and check its content against the manifest."""
    try:
        conversation_id = entry["conversation_id"]
        path = folder / "conversations" / f"{UUID(conversation_id)}.jsonl"
        response = await client.get(_bucket_url(bucket, path))
        response.raise_for_status()
        digest = hashlib.sha256(response.content).hexdigest()
        if digest != entry["sha256"] or len(response.content) != entry["bytes"]:
            raise ValueError("Conversation bytes differ from the manifest")
        document = response.json()
        messages = document["chat_messages"]
        if document.get("uuid") != conversation_id or not isinstance(messages, list) or len(messages) != entry["turns"]:
            raise ValueError("Native turn count or conversation ID differs from the manifest")
        dates = [message["created_at"] for message in messages if message.get("created_at")]
        summary = Conversation(
            conversation_id=conversation_id, title=document.get("name") or "", turns=len(messages),
            first_at=dates[0] if dates else None, last_at=dates[-1] if dates else None, document_sha256=digest,
        )
    except (AttributeError, KeyError, TypeError, ValueError, httpx.HTTPError):
        raise HTTPException(502, "The native conversation does not match its Package manifest") from None
    return summary, messages


def chat_router(studio: Any) -> APIRouter:
    router = APIRouter(prefix="/v1/ai-chats", tags=["ai-chats"])
    reads = ChatReads(studio)

    @router.get("/{package_id}/conversations", operation_id="listAiConversations")
    async def conversations(
        package_id: str,
        cursor: str = Query("0", pattern=r"^[0-9]{1,20}$"),
        limit: int = Query(20, ge=1, le=1000),
    ) -> ConversationPage:
        async with _bucket_client() as client:
            source, bucket, folder, documents = await reads.manifest(client, package_id)
            start = int(cursor)
            items = []
            for entry in documents[start : start + limit]:
                summary, _ = await conversation_document(client, bucket, folder, entry)
                items.append(summary)
        return ConversationPage(source=source, items=items, next_cursor=next_cursor(start + limit, len(documents)))

    @router.get("/{package_id}/conversations/{conversation_id}/turns", operation_id="listAiTurns")
    async def turns(
        package_id: str,
        conversation_id: str,
        cursor: str = Query("0", pattern=r"^[0-9]{1,20}$"),
        limit: int = Query(20, ge=1, le=1000),
    ) -> TurnPage:
        async with _bucket_client() as client:
            source, bucket, folder, documents = await reads.manifest(client, package_id)
            entry = next((row for row in documents if row.get("conversation_id") == conversation_id), None)
            if entry is None:
                raise HTTPException(404, "Conversation not found in this Package")
            summary, messages = await conversation_document(client, bucket, folder, entry)
        start = int(cursor)
        items = [
            Turn(
                turn=number,
                role=message.get("sender") or "",
                native_id=message.get("uuid") or message.get("id") or "",
                at=message.get("created_at"),
                text="\n".join(body for _, body in claude_text_fields(message, f"/chat_messages/{number}")),
            )
            for number, message in enumerate(messages[start : start + limit], start=start)
        ]
        return TurnPage(
            source=source, conversation=summary, items=items, next_cursor=next_cursor(start + limit, len(messages)),
        )

    return router
