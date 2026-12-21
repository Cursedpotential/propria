"""Short-lived, reconstructible input for a pinned whole-chat extraction."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable

CACHE_ENV = "CHAT_EXTRACTION_CACHE_URL"
CONVERSATION_RUN_PREFIX = "chat-conversation-"
TTL_SECONDS = 6 * 60 * 60
MAX_SNAPSHOT_BYTES = 16 * 1024 * 1024


class SnapshotUnavailable(RuntimeError):
    """The private extraction cache could not serve a verified input."""


def snapshot_digest(value: object) -> str:
    content = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(content.encode()).hexdigest()


def cache_enabled() -> bool:
    return bool(os.environ.get(CACHE_ENV))


def _cache_key(run_id: str) -> str:
    if not re.fullmatch(CONVERSATION_RUN_PREFIX + "[0-9a-f]{64}", run_id):
        raise ValueError("Invalid chat conversation run")
    return f"probata:chat-extraction:v1:{run_id}"


def _client():
    from redis import Redis

    return Redis.from_url(os.environ[CACHE_ENV], socket_connect_timeout=5, socket_timeout=15)


def write_snapshot(run_id: str, windows: Iterable[tuple[dict, dict]]) -> None:
    from redis.exceptions import RedisError

    fields = {}
    size = 0
    for citation, opened in windows:
        field = snapshot_digest(citation)
        body = json.dumps(opened, ensure_ascii=False, separators=(",", ":")).encode()
        size += len(body)
        if size > MAX_SNAPSHOT_BYTES:
            raise SnapshotUnavailable("The pinned conversation exceeds the extraction cache limit")
        fields[field] = body
    if not fields:
        raise ValueError("The pinned chat conversation has no extraction windows")
    cache_key = _cache_key(run_id)
    try:
        with _client() as client, client.pipeline(transaction=True) as batch:
            batch.hset(cache_key, mapping=fields)
            batch.expire(cache_key, TTL_SECONDS)
            batch.execute()
    except (RedisError, ValueError):
        raise SnapshotUnavailable("The private extraction cache could not store the conversation") from None


def read_snapshot(run_id: str, citation: dict) -> dict | None:
    from redis.exceptions import RedisError

    cache_key = _cache_key(run_id)
    try:
        with _client() as client:
            payload = client.hget(cache_key, snapshot_digest(citation))
    except (RedisError, ValueError):
        raise SnapshotUnavailable("The private extraction cache could not read the conversation") from None
    if payload is None:
        return None
    opened = json.loads(payload)
    pin = {name: value for name, value in citation.items() if name not in {"chunk_id", "spans", "scope"}}
    if opened["source"] != pin or opened["chunk_id"] != citation["chunk_id"]:
        raise ValueError("The cached conversation does not match the extraction pin")
    return opened


def drop_chat_extraction_snapshot(params: dict) -> dict:
    if not cache_enabled():
        return {"removed": 0}

    from redis.exceptions import RedisError

    cache_key = _cache_key(params["run_id"])
    try:
        with _client() as client:
            return {"removed": client.delete(cache_key)}
    except (RedisError, ValueError):
        raise SnapshotUnavailable("The private extraction cache could not remove the conversation") from None
