"""Index Engram conversations into the existing Memsearch Milvus collection.

Engram stays authoritative. No Markdown mirror, separate vector store, or daemon.
Credentials: ENGRAM_API_KEY or existing ~/.engram/config.json (from Engram CLI).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

DEFAULT_URL = "https://mcp.getengram.app/mcp"
EXPECTED_COLLECTION = "agent_session_memory_nemotron3"


@dataclass(frozen=True)
class Entry:
    source: str
    text: str


def extract_engram(payload: dict[str, Any], *, allow_partial: bool = False) -> tuple[str, list[Entry], bool]:
    conv, messages = payload.get("conversation"), payload.get("messages")
    if not isinstance(conv, dict) or not isinstance(messages, list):
        raise ValueError("Expected get_conversation JSON with conversation and messages")
    cid = conv.get("id")
    if not isinstance(cid, str) or not cid.startswith("conv_"):
        raise ValueError("Engram conversation ID is missing")
    count = conv.get("message_count")
    complete = count is not None and int(count) == len(messages)
    if not complete and not allow_partial:
        raise ValueError("Partial conversation response; refuse to reconcile deletions")
    seen: set[str] = set()
    entries: list[Entry] = []
    # An explicit Engram correction supersedes the previous search projection,
    # while the original remains intact in Engram for historical retrieval.
    superseded = {
        m.get("metadata", {}).get("supersedes_message_id")
        for m in messages if isinstance(m, dict)
        and isinstance(m.get("metadata"), dict)
        and isinstance(m["metadata"].get("supersedes_message_id"), str)
    }

    for msg in messages:
        if not isinstance(msg, dict):
            raise ValueError("Non-object Engram message")
        mid = msg.get("id")
        if not isinstance(mid, str) or not mid.startswith("msg_") or mid in seen:
            raise ValueError("Invalid or repeated Engram message ID")
        seen.add(mid)
        if mid in superseded:
            continue
        body = msg.get("content")
        if body is None:
            body = ""
        if not isinstance(body, str):
            raise ValueError(f"Non-string Engram content for {mid}")
        source = f"engram://{cid}/{mid}"
        meta = [f"# {conv.get('title') or cid}", f"Source: {source}",
                f"Role: {msg.get('role') or 'unknown'}",
                f"Created: {msg.get('created_at') or 'unknown'}"]
        if msg.get("tool_name"):
            meta.append(f"Tool: {msg['tool_name']}")
        if msg.get("tool_call_id"):
            meta.append(f"Tool call ID: {msg['tool_call_id']}")
        if isinstance(msg.get("metadata"), dict) and msg["metadata"].get("supersedes_message_id"):
            meta.append("Supersedes Engram message: " + str(msg["metadata"]["supersedes_message_id"]))
        # If text is removed, indexer deletes the previous revision.
        entries.append(Entry(source=source, text="\n".join(meta) + "\n\n" + body if body else ""))
    if complete and len(seen) != int(count):
        raise ValueError("Engram message count mismatch")
    return cid, entries, complete


def load_key() -> str:
    """Reuse existing Windows Codex Engram MCP authentication, no second credential."""
    if os.environ.get("ENGRAM_API_KEY"):
        return os.environ["ENGRAM_API_KEY"]
    import tomllib
    cfg_path = Path.home() / ".codex" / "config.toml"
    if cfg_path.is_file():
        config = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
        mcp = config.get("mcp_servers", {}).get("engram", {})
        auth = mcp.get("http_headers", {}).get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:]
    cli_path = Path.home() / ".engram" / "config.json"
    if cli_path.is_file():
        cli_config = json.loads(cli_path.read_text(encoding="utf-8"))
        return cli_config.get("apiKey", "") or cli_config.get("api_key", "")
    return ""


class EngramReader:
    """Use the existing Engram Streamable HTTP MCP registration (POST, not SSE GET)."""

    def __init__(self, key: str, base_url: str = DEFAULT_URL):
        if not key:
            raise ValueError("Existing Codex Engram MCP authentication not found")
        import tomllib
        config_path = Path.home() / ".codex" / "config.toml"
        if config_path.is_file():
            config = tomllib.loads(config_path.read_text(encoding="utf-8"))
            registered_url = config.get("mcp_servers", {}).get("engram", {}).get("url")
            if registered_url:
                base_url = registered_url
        if not base_url.startswith("https://"):
            raise ValueError("Engram MCP URL must use HTTPS")
        self.key = key
        self.url = base_url

    def get(self, endpoint: str, **params: Any) -> dict[str, Any]:
        if endpoint == "conversations":
            tool, arguments = "list_conversations", params
        elif endpoint.startswith("conversations/"):
            tool = "get_conversation"
            arguments = {"conversation_id": endpoint.split("/", 1)[1], **params}
        else:
            raise ValueError("Unsupported Engram MCP operation")
        payload = {
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": arguments}
        }
        import httpx
        headers = {
            "Authorization": "Bearer " + self.key,
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": "2025-03-26",
        }
        with httpx.Client(timeout=45) as client:
            response = client.post(self.url, headers=headers, json=payload)
            response.raise_for_status()
            body = response.text
            content_type = response.headers.get("Content-Type", "")
        if "text/event-stream" in content_type:
            events = [json.loads(line[5:].strip()) for line in body.splitlines()
                      if line.startswith("data:")]
            if not events:
                raise ValueError("Engram MCP returned no JSON-RPC response")
            rpc = events[-1]
        else:
            rpc = json.loads(body)
        if "error" in rpc:
            raise ValueError("Engram MCP tool returned a protocol error")
        result = rpc.get("result", {})
        if result.get("isError"):
            raise ValueError("Engram MCP tool reported a failure")
        data = result.get("structuredContent")
        if not isinstance(data, dict):
            content = result.get("content", [])
            if not content or not isinstance(content[0].get("text"), str):
                raise ValueError("Engram MCP response has no structured content")
            data = json.loads(content[0]["text"])
        if not isinstance(data, dict):
            raise ValueError("Unexpected Engram MCP result")
        return data

    def list_all(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        offset = 0
        while True:
            page = self.get("conversations", limit=100, offset=offset, sort="updated_at", order="desc")
            batch = page.get("conversations")
            if not isinstance(batch, list) or page.get("total") is None:
                raise ValueError("Engram conversation pagination malformed")
            found.extend(batch)
            offset += len(batch)
            total = int(page["total"])
            if offset >= total:
                if offset != total:
                    raise ValueError("Engram conversation enumeration changed during paging")
                break
            if not batch:
                raise ValueError("Engram conversation enumeration stalled")
        ids = [entry.get("id") for entry in found]
        if any(not isinstance(cid, str) for cid in ids) or len(ids) != len(set(ids)):
            raise ValueError("Engram returned invalid or duplicate conversation IDs")
        return found

    def get_full(self, cid: str) -> dict[str, Any]:
        offset = 0
        messages: list[dict[str, Any]] = []
        metadata: dict[str, Any] | None = None
        while True:
            page = self.get("conversations/" + cid,
                            message_limit=500, message_offset=offset)
            metadata, batch = page.get("conversation"), page.get("messages")
            if not isinstance(metadata, dict) or not isinstance(batch, list):
                raise ValueError("Engram conversation page malformed")
            if metadata.get("id") != cid:
                raise ValueError("Engram conversation identity changed")
            messages.extend(batch)
            offset += len(batch)
            count = metadata.get("message_count")
            if count is None:
                raise ValueError("Engram conversation count missing")
            if offset >= int(count):
                break
            if not batch:
                raise ValueError("Engram conversation retrieval stalled")
        if len(messages) != int(metadata["message_count"]):
            raise ValueError("Engram conversation incomplete; refuse deletion reconciliation")
        return {"conversation": metadata, "messages": messages}


class MemsearchWriter:
    """Direct incremental index through existing Memsearch, without source-file copies."""
    def __init__(self):
        from memsearch.config import resolve_config
        from memsearch.core import MemSearch
        cfg = resolve_config()
        if cfg.milvus.collection != EXPECTED_COLLECTION:
            raise ValueError(f"Refusing unexpected Milvus collection {cfg.milvus.collection}")
        self.ms = MemSearch(
            paths=[], embedding_provider=cfg.embedding.provider,
            embedding_model=cfg.embedding.model or None,
            embedding_batch_size=cfg.embedding.batch_size,
            embedding_base_url=cfg.embedding.base_url or None,
            embedding_api_key=cfg.embedding.api_key or None,
            milvus_uri=cfg.milvus.uri, milvus_token=cfg.milvus.token or None,
            collection=cfg.milvus.collection,
            max_chunk_size=cfg.chunking.max_chunk_size,
            overlap_lines=cfg.chunking.overlap_lines, create_collection=False)
        self.stats = {"inserted_chunks": 0, "removed_chunks": 0, "unchanged_messages": 0}

    async def upsert(self, item: Entry) -> None:
        await self.upsert_many([item])

    async def upsert_many(self, items: list[Entry]) -> None:
        """One Memsearch embedding batch per source conversation, not per message."""
        from memsearch.chunker import chunk_markdown, compute_chunk_id
        from memsearch.core import _unique_by_id
        from memsearch.ingest_filter import filter_chunks
        model = self.ms._embedder.model_name
        new_chunks = []
        stale_sets = []
        for item in items:
            chunks = _unique_by_id(filter_chunks(chunk_markdown(
                item.text, source=item.source,
                max_chunk_size=self.ms._max_chunk_size,
                overlap_lines=self.ms._overlap_lines)), model) if item.text else []
            old = self.ms.store.hashes_by_source(item.source)
            def key(chunk: Any) -> str:
                return compute_chunk_id(chunk.source, chunk.start_line, chunk.end_line,
                                        chunk.content_hash, model)
            current = {key(chunk) for chunk in chunks}
            additions = [chunk for chunk in chunks if key(chunk) not in old]
            stale = old - current
            new_chunks.extend(additions)
            if stale:
                stale_sets.append(stale)
            if not additions and not stale:
                self.stats["unchanged_messages"] += 1
        if new_chunks:
            # Preserve last-good versions if embedding or upsert fails.
            self.stats["inserted_chunks"] += await self.ms._embed_and_store(new_chunks)
        for stale in stale_sets:
            self.ms.store.delete_by_hashes(list(stale))
            self.stats["removed_chunks"] += len(stale)

    def reconcile(self, prefix: str, keep: set[str]) -> int:
        """Called only after the authoritative source was read completely."""
        removed = 0
        for source in self.ms.store.indexed_sources():
            if source.startswith(prefix) and source not in keep:
                self.ms.store.delete_by_source(source)
                removed += 1
        return removed

    def close(self) -> None:
        self.ms.close()


async def apply_payload(writer: MemsearchWriter, payload: dict[str, Any],
                        allow_partial: bool = False) -> dict[str, Any]:
    cid, items, complete = extract_engram(payload, allow_partial=allow_partial)
    await writer.upsert_many(items)
    deleted = writer.reconcile(f"engram://{cid}/", {m.source for m in items}) if complete else 0
    return {"conversation_id": cid, "messages": len(items), "complete": complete,
            "deleted_message_sources": deleted}


def _state_path() -> Path:
    return Path.home() / ".memsearch" / ".engram-sync-state.json"


def _load_sync_state() -> dict[str, str]:
    p = _state_path()
    if not p.exists():
        return {}
    value = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("schema") != "engram-memsearch/v1":
        raise ValueError("Invalid incremental checkpoint; refusing to overwrite")
    stamps = value.get("conversations")
    if not isinstance(stamps, dict):
        raise ValueError("Invalid Engram sync checkpoint entries")
    return stamps


def _save_sync_state(stamps: dict[str, str]) -> None:
    p = _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    pending = p.with_name(p.name + f".{os.getpid()}.tmp")
    try:
        pending.write_text(json.dumps({"schema": "engram-memsearch/v1",
                                       "conversations": stamps}, sort_keys=True), encoding="utf-8")
        os.replace(pending, p)
    finally:
        if pending.exists():
            pending.unlink()


async def execute(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "import-engram":
        if args.input == "-":
            obj = json.load(sys.stdin)
        else:
            obj = json.loads(Path(args.input).read_text(encoding="utf-8"))
        cid, items, complete = extract_engram(obj, allow_partial=args.partial)
        if args.dry_run:
            return {"conversation_id": cid, "messages": len(items), "complete": complete, "indexed": False}
        writer = MemsearchWriter()
        try:
            result = await apply_payload(writer, obj, allow_partial=args.partial)
            return {**result, **writer.stats}
        finally:
            writer.close()
    if args.command == "sync":
        reader = EngramReader(load_key(), os.environ.get("ENGRAM_BASE_URL", DEFAULT_URL))
        summaries = ([{"id": args.conversation_id}] if args.conversation_id else reader.list_all())
        if args.conversation_id and args.reconcile_deleted_conversations:
            raise ValueError("Global deletion reconciliation requires complete enumeration")
        stamps = _load_sync_state()
        def version(entry: dict[str, Any]) -> str | None:
            updated = entry.get("updated_at")
            count = entry.get("message_count")
            if updated is None or count is None:
                return None
            return str(updated) + "/" + str(count)
        changed = [entry for entry in summaries if args.conversation_id or args.force
                   or version(entry) is None or stamps.get(entry["id"]) != version(entry)]
        if args.dry_run:
            return {"conversations": len(summaries), "changed_conversations": len(changed),
                    "indexed": False}
        writer = MemsearchWriter()
        try:
            seen: set[str] = {entry["id"] for entry in summaries}
            completed = 0
            for summary in changed:
                cid = summary["id"]
                payload = reader.get_full(cid)
                await apply_payload(writer, payload)
                completed += 1
                if not args.conversation_id:
                    stamp = version(summary)
                    if stamp is not None:
                        stamps[cid] = stamp
                        _save_sync_state(stamps)
            # Global prune explicitly opt-in, only after complete successful enumeration.
            deleted = writer.reconcile("engram://", {
                source for source in writer.ms.store.indexed_sources()
                if not source.startswith("engram://") or source.split("/")[2] in seen
            }) if args.reconcile_deleted_conversations else 0
            return {"conversations": len(seen), "synced_conversations": completed,
                    "unchanged_conversations": len(summaries) - completed,
                    "deleted_message_sources": deleted, **writer.stats}
        finally:
            writer.close()
    raise ValueError("Unknown command")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import-engram", help="Index a real Engram get_conversation JSON response")
    imp.add_argument("input", help="File path or - for stdin")
    imp.add_argument("--dry-run", action="store_true")
    imp.add_argument("--partial", action="store_true", help="Allow partial page without deleting unseen messages")
    sync = sub.add_parser("sync", help="Pull Engram and update existing Memsearch directly")
    sync.add_argument("--dry-run", action="store_true")
    sync.add_argument("--conversation-id", help="Sync only one existing Engram conversation")
    sync.add_argument("--force", action="store_true", help="Ignore incremental checkpoint")
    sync.add_argument("--reconcile-deleted-conversations", action="store_true")
    args = p.parse_args()
    try:
        print(json.dumps(asyncio.run(execute(args)), sort_keys=True))
        return 0
    except Exception as exc:
        # Never include URLs, headers or key in errors: urllib errors may contain details.
        print(f"memory_bridge failed: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
