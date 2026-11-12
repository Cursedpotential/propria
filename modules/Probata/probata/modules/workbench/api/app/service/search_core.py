"""The one search function: vector search and file-name search behind a single call and a single row shape.

``search(words, kind, limit)`` answers "where is this?" over the whole index. The vector side embeds the words
through the LiteLLM proxy and asks SurrealDB's ``fn::vector_search``; the name side scans the Unity Catalog table
``casevault.index.files`` (a Delta table on B2) for a case-insensitive substring of the file key. Settings are the
``search_*`` fields in ``app.config.settings`` plus the LiteLLM fields; secret files are re-read on every call.

Byline: Claude Code · Sonnet 5.5 · 2026-11-10; Claude Code · Opus 5.5 · 2026-11-12 (exact names first, content-backed copies)
"""

from __future__ import annotations

import asyncio
import base64
import json
import posixpath
from typing import Any

import httpx

from app.config import settings
from app.service.search_catalog import _TIMEOUT, _read_secret, _required, copies_sync, name_rows_sync

_KINDS = ("vectors", "names", "both")


async def _vector_rows(words: str, limit: int) -> list[dict[str, Any]]:
    """Embed *words* via LiteLLM, run ``fn::vector_search`` in SurrealDB and return rows in the one result shape.

    Inputs: the query words and a row cap. Output: rows with match="vector" and score=distance, built from each hit's
    first locator. Side effects: one embeddings call and one SurrealDB SQL call. No ``input_type`` is sent, because
    the stored vectors were embedded without it. Raises RuntimeError naming the failing step.
    """
    label = "vectors side"
    base = _required(settings.litellm_base_url, label, "litellm_base_url")
    headers = {"Content-Type": "application/json"}
    key = ""
    if settings.litellm_api_key_file.strip():
        key = _read_secret(settings.litellm_api_key_file, label, "litellm_api_key_file")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    surreal = _required(settings.search_surreal_url, label, "search_surreal_url")
    password = _read_secret(settings.search_surreal_pass_file, label, "search_surreal_pass_file")
    basic = base64.b64encode(f"{settings.search_surreal_user}:{password}".encode()).decode()

    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        try:
            response = await client.post(
                f"{base}/embeddings", headers=headers, json={"model": settings.search_embed_model, "input": [words]}
            )
        except httpx.HTTPError as error:
            raise RuntimeError(
                f"{label}: LiteLLM embeddings unreachable at {base}/embeddings: {error or type(error).__name__}; "
                "check litellm_base_url and the tailnet route"
            ) from error
        if response.status_code >= 400:
            raise RuntimeError(
                f"{label}: LiteLLM embeddings answered {response.status_code} for model "
                f"{settings.search_embed_model!r}: {response.text[:300]}"
            )
        try:
            embedding = response.json()["data"][0]["embedding"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise RuntimeError(f"{label}: embeddings body is not an OpenAI embedding: {response.text[:200]}") from None

        sql = f"RETURN fn::vector_search({json.dumps(embedding)}, {int(limit)});"
        try:
            answer = await client.post(
                f"{surreal}/sql",
                headers={
                    "Authorization": f"Basic {basic}",
                    "Accept": "application/json",
                    "Surreal-NS": settings.search_surreal_ns,
                    "Surreal-DB": settings.search_surreal_db,
                },
                content=sql,
            )
        except httpx.HTTPError as error:
            raise RuntimeError(
                f"{label}: SurrealDB unreachable at {surreal}/sql: {error or type(error).__name__}; "
                "check search_surreal_url"
            ) from error
    if answer.status_code >= 400:
        raise RuntimeError(f"{label}: SurrealDB answered {answer.status_code}: {answer.text[:300]}")
    try:
        statement = answer.json()[0]
    except (ValueError, IndexError, KeyError, TypeError):
        raise RuntimeError(f"{label}: SurrealDB body is not a statement list: {answer.text[:200]}") from None
    if statement.get("status") != "OK":
        raise RuntimeError(f"{label}: fn::vector_search failed: {str(statement.get('result'))[:300]}")

    rows: list[dict[str, Any]] = []
    for hit in statement.get("result") or []:
        locators = hit.get("locators") or []
        first = locators[0] if locators else {}
        rows.append(
            {
                "match": "vector",
                "score": hit.get("distance"),
                "path": first.get("path") or "",
                "filename": first.get("filename") or posixpath.basename(first.get("path") or ""),
                "sha1": first.get("sha1"),
                "size": first.get("size"),
                "media_type": first.get("media_type"),
                "source": first.get("source_id"),
            }
        )
    return rows[:limit]


async def copies(sha1: str | None = None, md5: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
    """Return every recorded copy of one content (by sha1 and/or md5) from the Unity file list.

    Inputs: at least one hash and a cap. Output: rows in the one search shape, score None. Side effects: one
    Unity lookup and a Delta scan, run in a thread. Pick this over ``search`` when the inspector needs "every
    copy of this file" rather than a name match.
    """
    return await asyncio.to_thread(copies_sync, sha1, md5, limit)


async def search(words: str, kind: str = "both", limit: int = 20) -> list[dict[str, Any]]:
    """Search the index for *words* by meaning, by file name, or both, and return one uniform list of rows.

    Inputs: free text, ``kind`` in {"vectors", "names", "both"} (anything else raises ValueError) and a per-side row
    cap. Output: rows ``{match, score, path, filename, sha1, size, media_type, source}`` (name rows also carry
    ``exact``). Order: exact file-name matches first, then vector rows (score = distance, lower is closer), then the
    other name rows (score None). Side effects: HTTP calls to LiteLLM,
    SurrealDB and Unity, and a read of the Delta table on B2; secret files are re-read each call. Raises RuntimeError
    naming the failing side and the setting to fix. Pick this over the stores' own APIs whenever a caller just needs
    "find this" without knowing which store holds the answer.
    """
    if kind not in _KINDS:
        raise ValueError(f"kind must be one of {_KINDS}, got {kind!r}")
    if kind == "vectors":
        return await _vector_rows(words, limit)
    if kind == "names":
        return await asyncio.to_thread(name_rows_sync, words, limit)
    vectors, names = await asyncio.gather(
        _vector_rows(words, limit), asyncio.to_thread(name_rows_sync, words, limit), return_exceptions=True
    )
    for outcome in (vectors, names):
        if isinstance(outcome, BaseException):
            raise outcome
    exact = [row for row in names if row.get("exact")]
    partial = [row for row in names if not row.get("exact")]
    return [*exact, *vectors, *partial]
