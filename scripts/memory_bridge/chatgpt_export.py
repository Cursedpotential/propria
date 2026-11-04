"""Index an ORIGINAL ChatGPT account export into the existing Memsearch collection.

Do not use an analysis summary or test fixture as proof of hosted-history coverage.
The original package remains in Propria's source layer; this stores only search chunks.
Native conversation/node IDs, branches, tool messages and attachment references remain.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

from bridge import Entry, MemsearchWriter


def _part_text(part: Any) -> str:
    if isinstance(part, str):
        return part
    if not isinstance(part, dict):
        return ""
    # Only searchable references, never opaque media/binary payloads.
    fields = ("text", "asset_pointer", "file_id", "name", "filename",
              "content_type", "mime_type", "url", "type", "id")
    found: list[str] = []
    for field in fields:
        value = part.get(field)
        if isinstance(value, (str, int, float)):
            found.append(f"{field}: {str(value)[:1600]}")
    return "\n".join(found) if found else "[Nontext content; see preserved original]"


def project(path: Path) -> tuple[list[list[Entry]], dict[str, Any]]:
    # Stream hash once; never rewrite or move the original package.
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1048576):
            hasher.update(block)
    digest = hasher.hexdigest()
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            matches = [n for n in archive.namelist() if n.replace("\\", "/").split("/")[-1] == "conversations.json"]
            if len(matches) != 1:
                raise ValueError("Expected exactly one original conversations.json inside ZIP")
            raw_json = archive.read(matches[0])
    else:
        raw_json = path.read_bytes()
    data = json.loads(raw_json.decode("utf-8-sig"))
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("Expected official ChatGPT conversation array")
    batches: list[list[Entry]] = []
    identifiers: set[str] = set()
    stats = {"source_sha256": digest, "conversations": 0,
             "messages": 0, "structural_only_nodes": 0,
             "scope": "original-export-snapshot-only"}
    for conv in data:
        if not isinstance(conv, dict):
            raise ValueError("Unexpected conversation data")
        cid = conv.get("id") or conv.get("conversation_id")
        mapping = conv.get("mapping")
        if not isinstance(cid, str) or not cid or not isinstance(mapping, dict):
            raise ValueError("Original ChatGPT conversation ID/mapping missing")
        stats["conversations"] += 1
        entries: list[Entry] = []
        for node_id, node in mapping.items():
            if not isinstance(node_id, str) or not isinstance(node, dict):
                raise ValueError("Malformed ChatGPT mapping node")
            message = node.get("message")
            if not isinstance(message, dict):
                stats["structural_only_nodes"] += 1
                continue
            author = message.get("author") or {}
            if not isinstance(author, dict):
                author = {}
            content = message.get("content") or {}
            metadata = message.get("metadata") or {}
            if not isinstance(metadata, dict):
                metadata = {}
            raw_parts = content.get("parts", []) if isinstance(content, dict) else []
            parts = [_part_text(v) for v in raw_parts] if isinstance(raw_parts, list) else []
            if isinstance(content, dict) and not parts:
                if isinstance(content.get("text"), str):
                    parts = [content["text"]]
            source = f"chatgpt://{cid}/{node_id}"
            if source in identifiers:
                raise ValueError("Duplicate original ChatGPT node ID")
            identifiers.add(source)
            lines = [
                f"# {conv.get('title') or 'ChatGPT conversation'}",
                f"Native source: {source}",
                f"Original package: {path.resolve()}",
                f"Package SHA256: {digest}",
                f"Native message ID: {message.get('id') or node_id}",
                f"Role: {author.get('role') or 'unknown'}",
                f"Author/tool: {author.get('name') or ''}",
                f"Recipient: {message.get('recipient') or ''}",
                f"Created Unix time: {message.get('create_time') or ''}",
                f"Updated Unix time: {message.get('update_time') or ''}",
                f"Parent: {node.get('parent') or ''}",
                f"Children: {json.dumps(node.get('children') or [])}",
                f"Current branch node: {conv.get('current_node') or ''}",
                f"Content type: {content.get('content_type') if isinstance(content, dict) else 'unknown'}",
            ]
            for key in ("attachments", "citations", "gizmo_id", "model_slug"):
                value = metadata.get(key)
                if isinstance(value, list):
                    for record in value:
                        if isinstance(record, dict):
                            limited = {k: record.get(k) for k in
                                       ("id", "name", "file_id", "mime_type",
                                        "title", "url", "asset_pointer")
                                       if isinstance(record.get(k), (str, int, float))}
                            lines.append(f"{key}: {json.dumps(limited, ensure_ascii=False)}")
                elif isinstance(value, str):
                    lines.append(f"{key}: {value[:900]}")
            text = "\n".join(lines) + "\n\n" + "\n\n".join(parts)
            entries.append(Entry(source, text))
            stats["messages"] += 1
        batches.append(entries)
    return batches, stats


async def index_export(path: Path, dry_run: bool) -> dict[str, Any]:
    batches, stats = project(path)
    if dry_run:
        return {**stats, "indexed": False}
    writer = MemsearchWriter()
    try:
        for entries in batches:
            await writer.upsert_many(entries)
        return {**stats, **writer.stats, "indexed": True}
    finally:
        writer.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_source", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        result = asyncio.run(index_export(args.original_source, args.dry_run))
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        print(f"chatgpt importer failed: {type(error).__name__}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()

