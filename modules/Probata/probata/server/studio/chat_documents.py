"""Materialize one native conversation document per conversation in a placed bulk export."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import BinaryIO
from urllib.parse import quote, urlsplit, urlunsplit
from uuid import UUID

import httpx
from casebible_index.object_store import configured_credentials, open_object_store
from propria_containerkit.locations import accepted_storage_schemes
from temporalio.exceptions import ApplicationError

from server.studio.cell_bucket import CellBucket
from server.workspace_step import StudioWorkspaceReceipt


@dataclass(frozen=True)
class PlacedChatExport:
    bucket: CellBucket
    folder: PurePosixPath
    source: dict
    original: dict
    receipt: dict


def conversation_documents(archive: BinaryIO) -> Iterator[tuple[str, int, bytes]]:
    """Project an official Claude export's native objects to JSONL without source scratch files."""
    import duckdb

    with zipfile.ZipFile(archive) as export, os.fdopen(os.memfd_create("chat-conversations"), "w+b") as source:
        with export.open("conversations.json") as conversations:
            shutil.copyfileobj(conversations, source)
        source.flush()

        with duckdb.connect(config={"temp_directory": "", "threads": 1}) as db:
            result = db.execute(
                """SELECT json_extract_string(json, '$.uuid'),
                          CASE WHEN json_type(json, '$.chat_messages') = 'ARRAY'
                               THEN json_array_length(json, '$.chat_messages') END,
                          json::VARCHAR
                   FROM read_json_objects(?, format = 'array')""",
                [f"/proc/self/fd/{source.fileno()}"],
            )
            seen = set()
            while row := result.fetchone():
                native_id, turns, raw = row
                if not isinstance(native_id, str) or turns is None:
                    raise ValueError("Expected a native Claude conversation ID and chat_messages array")
                filename_id = str(UUID(native_id))
                if filename_id in seen:
                    raise ValueError("Claude export contains a repeated conversation ID")
                seen.add(filename_id)
                # Literal CR/LF are whitespace outside strings in valid JSON. Keep escape sequences and numeric lexemes.
                yield native_id, turns, (raw.replace("\r", "").replace("\n", "") + "\n").encode()


async def _put_verified(client: httpx.AsyncClient, url: str, data: bytes, content_type: str) -> None:
    """Keep an existing identical document; verify new publication with the native bucket endpoint."""
    digest = hashlib.sha256(data).digest()
    existing = await client.get(url)
    if existing.status_code != 404:
        existing.raise_for_status()
        if hashlib.sha256(existing.content).digest() != digest:
            raise ApplicationError("The derived file already has different bytes", non_retryable=True)
        return

    written = await client.put(url, content=data, headers={"Content-Type": content_type})
    written.raise_for_status()
    reopened = await client.get(url)
    reopened.raise_for_status()
    if hashlib.sha256(reopened.content).digest() != digest:
        raise RuntimeError("Derived file did not match its native bucket readback")


async def split_chat_export_step(request: dict) -> dict:
    """Read a finalized placement and publish its versioned conversation files and manifest."""
    async with httpx.AsyncClient(trust_env=False, timeout=60) as client:
        export = await resolve_chat_export(client, request)
        pin = export.original
        # Keep both the ZIP and its JSON member in anonymous memory. Only finished documents reach storage.
        with os.fdopen(os.memfd_create("bulk-chat-export"), "w+b") as archive:
            provider = pin.get("provider")
            creds = configured_credentials(None if provider == "s3" else provider)
            store = open_object_store(creds, pin["bucket"], client)
            async for chunk in store.stream(pin["key"], version_id=pin["provider_version_id"]):
                archive.write(chunk)
            if archive.tell() != export.source["byte_length"]:
                raise RuntimeError("Placed export byte count differs from its receipt")
            docs, total_turns = await _publish_documents(export.bucket, export.folder, archive)

    receipt = {**export.receipt, "conversation_count": len(docs), "turn_count": total_turns}
    manifest = export.folder / ".PACK" / "conversations.json"
    async with _bucket_client() as bucket:
        data = json.dumps({**receipt, "documents": docs}, ensure_ascii=False, sort_keys=True).encode()
        await _put_verified(bucket, _bucket_url(export.bucket, manifest), data, "application/json")
    return {**receipt, "manifest": str(manifest)}


async def resolve_chat_export(client: httpx.AsyncClient, request: dict) -> PlacedChatExport:
    """Bind an accepted export to its current Cell and original archive versions."""
    package_id = request["package_id"]
    plan_id = request["placement_plan_id"]
    revision = request["membership_revision"]
    snapshot = await StudioWorkspaceReceipt(plan_id).read_accepted_unit(package_id, revision)
    if len(snapshot["members"]) != 1 or len(snapshot["members"][0]["originals"]) != 1:
        raise ApplicationError("Choose a placed Package with one official export ZIP", non_retryable=True)
    member = snapshot["members"][0]
    pin = member["originals"][0]
    if pin["provider"] not in accepted_storage_schemes() or not pin["key"].lower().endswith(".zip"):
        raise ApplicationError("Expected a placed bulk export ZIP", non_retryable=True)

    cell_id = snapshot["unit_metadata"]["container_id"]
    platform = os.environ["INTAKE_CONTEXT_BACKEND_URL"].rstrip("/")
    response = await client.get(f"{platform}/v1/cells/{quote(cell_id, safe='')}")
    response.raise_for_status()
    cell = response.json()
    if cell["bucket"] != cell_id or str(cell["index_revision"]) != revision:
        raise ApplicationError("The export differs from the current native Cell placement", non_retryable=True)
    native, package_dir = chat_export_folder(cell_id, cell["b2_prefix"], pin["key"])
    if not native.head(native.prefix + str(package_dir / ".PACK" / "package.yaml")):
        raise ApplicationError("The placed export has no verified native Package metadata", non_retryable=True)

    receipt = {
        "package_id": package_id,
        "cell_id": cell_id,
        "membership_revision": revision,
        "placement_plan_id": plan_id,
        "source_occurrence_id": member["source_ref"],
        "source_version_id": member["source_version_ref"],
        "placed_version_id": pin["provider_version_id"],
        "archive_member": "conversations.json",
    }
    return PlacedChatExport(native, package_dir, member, pin, receipt)


def chat_export_folder(cell_id: str, prefix: str, key: str) -> tuple[CellBucket, PurePosixPath]:
    """Locate a placed archive's Package folder inside its native Cell bucket."""
    prefix = (prefix or "").rstrip("/") + "/"
    if not key.startswith(prefix):
        raise ApplicationError("The export differs from the current native Cell placement", non_retryable=True)
    return CellBucket(cell_id, prefix), PurePosixPath(key[len(prefix):]).parent


def _bucket_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        auth=(os.environ["SURREAL_ANALYSIS_USER"], os.environ["SURREAL_ANALYSIS_PASSWORD"]),
        trust_env=False,
        timeout=60,
    )


def _bucket_url(native: CellBucket, path: PurePosixPath) -> str:
    endpoint = urlsplit(native.url)
    ns, db = (quote(native.headers[name], safe="") for name in ("Surreal-NS", "Surreal-DB"))
    key = quote(str(path), safe="/")
    return urlunsplit((endpoint.scheme, endpoint.netloc, f"/ns/{ns}/db/{db}/bucket/{native.cell_id}/{key}", "", ""))


async def _publish_documents(native: CellBucket, root: PurePosixPath,
                             archive: BinaryIO) -> tuple[list[dict], int]:
    docs = []
    total_turns = 0
    async with _bucket_client() as bucket:
        for native_id, turns, body in conversation_documents(archive):
            path = root / "conversations" / f"{UUID(native_id)}.jsonl"
            await _put_verified(bucket, _bucket_url(native, path), body, "application/x-ndjson")
            docs.append({"conversation_id": native_id, "path": str(path), "turns": turns,
                         "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
            total_turns += turns
    return docs, total_turns
