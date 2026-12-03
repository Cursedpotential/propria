"""Recover native Claude artifact revisions from published conversations."""

from __future__ import annotations

import hashlib
import json
from uuid import UUID

import httpx
from temporalio.exceptions import ApplicationError

from server.studio.chat_documents import _bucket_client, _bucket_url, _put_verified, resolve_chat_export


def recover_revisions(conversation: dict) -> tuple[list[dict], int, int]:
    """Replay native revisions and retain how each result was confirmed."""
    blocks = [(turn.get("uuid"), offset, block)
              for turn in conversation["chat_messages"]
              for offset, block in enumerate(turn.get("content") or [])
              if isinstance(block, dict) and block.get("name") == "artifacts"]
    results = {block.get("tool_use_id"): not block.get("is_error", False)
               for _, _, block in blocks if block.get("type") == "tool_result" and block.get("tool_use_id")}
    adjacent = _unambiguous_results(blocks)
    current = {}
    revisions = []
    rejected = unresolved = 0
    for turn_id, offset, block in blocks:
        if block.get("type") != "tool_use":
            continue
        tool_use_id = block.get("id")
        source = block.get("input")
        if not isinstance(source, dict) or not isinstance(source.get("id"), str) or not turn_id:
            unresolved += 1
            continue
        artifact = source["id"]
        confirmed = results.get(tool_use_id, adjacent.get((turn_id, offset)))
        if confirmed is False:
            rejected += 1
            continue
        previous = current.get(artifact, {})
        command = source.get("command")
        if command in {"create", "rewrite"}:
            content = source.get("content")
        elif command == "update":
            content = _updated_content(previous.get("content"), source.get("old_str"), source.get("new_str"))
        else:
            continue
        if not isinstance(content, str):
            current.pop(artifact, None)
            unresolved += 1
            continue
        version = source.get("version_uuid")
        revision_ref = version or tool_use_id or f"{turn_id}:{offset}"
        revision = {
            "artifact_id": artifact,
            "artifact_version_id": version,
            "revision_ref": revision_ref,
            "previous_recovered_revision_ref": previous.get("revision_ref"),
            "turn_id": turn_id,
            "content_index": offset,
            "tool_use_id": tool_use_id,
            "command": command,
            "result_status": "confirmed" if confirmed else "exported_input",
            "title": source.get("title") or previous.get("title"),
            "native_type": source.get("type") or previous.get("native_type"),
            "content": content,
        }
        revisions.append(revision)
        current[artifact] = revision
    return revisions, rejected, unresolved


def _unambiguous_results(blocks: list[tuple]) -> dict[tuple, bool]:
    """Bind an ID-less result only when its own turn has one pending artifact call."""
    current_turn = None
    pending = []
    results = {}
    for turn, offset, block in blocks:
        if turn != current_turn:
            current_turn = turn
            pending = []
        if block["type"] == "tool_use":
            pending.append((offset, block.get("id")))
        elif block["type"] == "tool_result":
            result_id = block.get("tool_use_id")
            if result_id:
                pending = [(index, tool_id) for index, tool_id in pending if tool_id != result_id]
            else:
                if len(pending) == 1:
                    results[(turn, pending[0][0])] = not block.get("is_error", False)
                pending = []
    return results


def _updated_content(content: str | None, old: str | None, new: str | None) -> str | None:
    if isinstance(content, str) and isinstance(old, str) and isinstance(new, str) and old and content.count(old) == 1:
        return content.replace(old, new, 1)
    return None


def _file_id(native_id: str) -> str:
    return hashlib.sha256(native_id.encode()).hexdigest()[:32]


async def recover_chat_works_step(request: dict) -> dict:
    """Write exact recoverable work revisions with source and coverage in the Package manifest."""
    async with httpx.AsyncClient(trust_env=False, timeout=60) as client:
        export = await resolve_chat_export(client, request)
    async with _bucket_client() as bucket:
        conversation_manifest = export.folder / ".PACK" / "conversations.json"
        response = await bucket.get(_bucket_url(export.bucket, conversation_manifest))
        if response.status_code == 404:
            raise ApplicationError("Split the Package into conversation documents first", non_retryable=True)
        response.raise_for_status()
        source = response.json()
        if any(source.get(k) != v for k, v in export.receipt.items()):
            raise ApplicationError("Conversation manifest differs from the placed export", non_retryable=True)

        records = []
        rejected = unresolved = 0
        for entry in source["documents"]:
            conversation_id = entry["conversation_id"]
            path = export.folder / "conversations" / f"{UUID(conversation_id)}.jsonl"
            response = await bucket.get(_bucket_url(export.bucket, path))
            response.raise_for_status()
            if hashlib.sha256(response.content).hexdigest() != entry["sha256"]:
                raise ApplicationError("Conversation document differs from its manifest", non_retryable=True)
            conversation = response.json()
            versions, errors, gaps = recover_revisions(conversation)
            rejected += errors
            unresolved += gaps
            for version in versions:
                work_id = _file_id(version["artifact_id"])
                revision_id = _file_id(version["revision_ref"])
                body = version.pop("content").encode()
                filename = export.folder / "created-works" / str(UUID(conversation_id)) / work_id / (revision_id + ".txt")
                await _put_verified(bucket, _bucket_url(export.bucket, filename), body, "text/plain; charset=utf-8")
                records.append({**version, "conversation_id": conversation_id, "source_document": str(path),
                                "path": str(filename), "sha256": hashlib.sha256(body).hexdigest()})

        works = {(r["conversation_id"], r["artifact_id"]) for r in records}
        receipt = {**export.receipt, "work_count": len(works), "revision_count": len(records),
                   "confirmed_revisions": sum(r["result_status"] == "confirmed" for r in records),
                   "failed_source_calls": rejected, "unresolved_source_calls": unresolved}
        manifest = export.folder / ".PACK" / "created-works.json"
        data = json.dumps({**receipt, "revisions": records}, ensure_ascii=False, sort_keys=True).encode()
        await _put_verified(bucket, _bucket_url(export.bucket, manifest), data, "application/json")
    return {**receipt, "manifest": str(manifest)}
