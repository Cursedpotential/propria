"""The one search function: vector search and file-name search behind a single call and a single row shape.

``search(words, kind, limit)`` answers "where is this?" over the whole index. The vector side embeds the words
through the LiteLLM proxy and asks SurrealDB's ``fn::vector_search``; the name side scans the Unity Catalog table
``casevault.index.files`` (a Delta table on B2) for a case-insensitive substring of the file key. Settings are the
``search_*`` fields in ``app.config.settings`` plus the LiteLLM fields; secret files are re-read on every call.

Since 2026-11-16 it is the platform-wide search module (Matt: "Everybody can call it"): ``scope`` picks the stage
(``app.service.search_scopes``), and the Platform API serves it to every module and agent at ``GET /v1/search``.

Byline: Claude Code · Sonnet 5.5 · 2026-11-10; Claude Code · Opus 5.5 · 2026-11-12 (exact names first, content-backed copies);
Claude Code · Opus 5.5 · 2026-11-16 (stage scopes)
"""

from __future__ import annotations

import asyncio
import base64
import json
import posixpath
from typing import Any

import httpx

from app.config import settings
from app.service import search_cache, search_code, search_scopes
from app.service.search_catalog import (
    _TIMEOUT,
    _delta_options,
    _read_secret,
    _required,
    _table_location,
    catalog_configured,
    keeps,
    name_rows_sync,
)
from app.service.search_copies import copies_sync, quality_by_key_sync
from app.service.search_vector_paths import current_locations_sync

_KINDS = ("vectors", "names", "both")


def catalog_available() -> bool:
    """File names and current locations require a registered catalog or a ready cache."""
    return catalog_configured() or bool(settings.search_cache_build and search_cache.status().get("key"))


async def _vector_rows(words: str, limit: int, within: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Embed *words* via LiteLLM, run ``fn::vector_search`` in SurrealDB and return rows in the one result shape.

    Inputs: the query words, a row cap and optionally ``within`` (platform members from
    ``search_scopes.platform_members``): then only those files' vectors are ranked, exactly, instead of the
    approximate nearest neighbours over the whole index (2026-11-16). Output: rows with match="vector" and score=distance, built from each hit's
    first locator; ``path`` is where the file is now (resolved through the catalog by the rename-stable keys
    ``fn::vector_search`` returns), ``recorded_path`` is the key recorded at embed time, ``resolved`` says how
    (original_location, sha1, or unresolved, which keeps the recorded path). Side effects: one embeddings call, one
    SurrealDB SQL call and one filtered catalog read. The words are embedded as a query (``input_type`` from the
    embedding registry): the registered model is asymmetric and refuses a request without it (2026-11-24); its
    passage side reproduces the stored vectors. Raises RuntimeError naming the failing step.
    Byline: Claude Code · Sonnet 5.5 · 2026-11-10; current paths via chunk_file: Claude Code · Opus 5.5 · 2026-11-12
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
                f"{base}/embeddings", headers=headers, json={
                    "model": settings.search_embed_model,
                    "input": [words],
                    "input_type": settings.search_embed_input_type,
                },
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

        sql = (f"RETURN fn::vector_search({json.dumps(embedding)}, {int(limit)});" if within is None
               else search_scopes.member_vector_sql(embedding, within, limit))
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
        statement = answer.json()[-1]  # the member query sets variables first; its answer is the last statement
    except (ValueError, IndexError, KeyError, TypeError):
        raise RuntimeError(f"{label}: SurrealDB body is not a statement list: {answer.text[:200]}") from None
    if statement.get("status") != "OK":
        raise RuntimeError(f"{label}: fn::vector_search failed: {str(statement.get('result'))[:300]}")

    # Each hit's first locator is the path recorded at embed time; files have moved since. `files` (from
    # propria.index.chunk_file) carries rename-stable catalog keys, resolved here to where the file is now.
    picks: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    for hit in (statement.get("result") or [])[:limit]:
        locators = hit.get("locators") or []
        first = locators[0] if locators else {}
        files = hit.get("files") or []
        file = next((f for f in files if f.get("locator_path") == first.get("path")), files[0] if files else {})
        picks.append((hit, first, file))
    found = await asyncio.to_thread(
        current_locations_sync,
        [file.get("catalog_original_location") for _, _, file in picks],
        [file.get("sha1") or first.get("sha1") for _, first, file in picks],
    )
    rows: list[dict[str, Any]] = []
    for hit, first, file in picks:
        recorded = first.get("path") or file.get("locator_path") or ""
        sha1 = file.get("sha1") or first.get("sha1")
        now, resolved = found["original"].get(file.get("catalog_original_location") or ""), "original_location"
        if now is None and sha1:
            now, resolved = found["sha1"].get(sha1.lower()), "sha1"
        if now is None:
            resolved = "unresolved"
        rows.append(
            {
                "match": "vector",
                "score": hit.get("distance"),
                "path": now["path"] if now else recorded,
                "filename": first.get("filename") or posixpath.basename(recorded),
                "sha1": sha1,
                "size": now.get("size") if now else first.get("size"),
                "media_type": now.get("media_type") if now else first.get("media_type"),
                "source": now.get("source") if now else first.get("source_id"),
                "recorded_path": recorded,
                "file_id": now.get("file_id") if now else None,
                "resolved": resolved,
                # Copy quality of the catalog row the hit resolved to; None when unresolved (unchecked).
                "copy_quality": now.get("copy_quality") if now else None,
                "quality_basis": now.get("quality_basis") if now else None,
                "good_copy_sha1": now.get("good_copy_sha1") if now else None,
            }
        )
    return rows


async def copies(sha1: str | None = None, md5: str | None = None, limit: int = 200,
                 include_bad: bool = False) -> dict[str, Any]:
    """Return every recorded copy of one content (by sha1 and/or md5) from the Unity file list.

    Inputs: at least one hash, a cap and ``include_bad``. Output: ``search_copies.copies_sync``'s answer
    ``{items, omitted_bad, copy_quality, good_copy_sha1}``: known-bad copies (scrambled, zero_filled, empty) left out
    unless ``include_bad``, an intact twin's copies first. Side effects: one Unity lookup and a cache or Delta read,
    run in a thread. Pick this over ``search`` when the inspector needs "every copy of this file" rather than a name
    match.
    """
    return await asyncio.to_thread(copies_sync, sha1, md5, limit, include_bad)


async def quality_by_key(bucket: str, keys: list[str]) -> list[dict[str, Any]]:
    """Copy quality of the B2 catalog rows at these keys (``search_catalog.quality_by_key_sync``), in a thread."""
    return await asyncio.to_thread(quality_by_key_sync, bucket, keys)


def _code_rows_sync(words: str, limit: int) -> list[dict[str, Any]]:
    """scope=code: rows of the platform code index (Unity platform_bldr.code.entries) in the one search shape.

    Inputs: the words (every word must match) and the row cap. Output: rows ``{match: "code", score, path
    (repo:path#line), filename (the entry's name), sha1/size/media_type None, source}`` with the code fields kept
    (``code_kind``, ``qualified_name``, ``summary``, ``signature``, ``task_queue``, ``route_path``, ``commit``,
    ``match_count``). Side effects: one Unity GET and a read of the Delta table on B2 (search_code.code_rows_sync).
    Raises RuntimeError naming the setting when Unity or the table is missing. Byline: Claude Code · Opus 5.5 · 2026-11-16
    """
    unity = _required(settings.search_unity_url, "code side", "search_unity_url")
    location = _table_location(unity, "entries", "code side", schema="platform_bldr.code")
    if location is None:
        raise RuntimeError("code side: Unity table platform_bldr.code.entries is not registered; run "
                           "modules/Consignatio/casebible/tools/platform_bldr_refresh_20261116.sh on ovh-files")
    rows = search_code.code_rows_sync(words, limit, location, _delta_options())
    return [{"match": "code", "score": None, "path": f"{r['repo']}:{r['path']}#{r['line']}", "filename": r["name"],
             "sha1": None, "size": None, "media_type": None, "source": "platform_bldr.code.entries",
             "code_kind": r["kind"], **{k: r[k] for k in ("qualified_name", "language", "module", "summary", "signature",
                                                          "task_queue", "http_method", "route_path", "path_label",
                                                          "commit", "indexed_at", "match_count")}} for r in rows]


async def _code_rows(words: str, limit: int) -> list[dict[str, Any]]:
    """Run ``_code_rows_sync`` in a thread (deltalake reads block)."""
    return await asyncio.to_thread(_code_rows_sync, words, limit)


async def _platform_rows(words: str, kind: str, limit: int, keep=lambda row: True) -> list[dict[str, Any]]:
    """Platform search: the same two sides, restricted to files container placement registered.

    Names match *words* inside the placed members' catalog paths; vectors rank only the placed files' stored chunks
    (exact distance, no cut-off; a placed file without vectors simply has no vector rows). Rows carry ``container_id``.
    Side effects: one read of Container Studio's placement publications (``search_scopes.platform_members``) plus the
    calls of the sides asked for. No placement yet returns no rows. Byline: Claude Code · Opus 5.5 · 2026-11-16
    """
    members = await search_scopes.platform_members()
    if not members["locations"] and not members["sha1"]:
        return []
    exact: list[dict[str, Any]] = []
    partial: list[dict[str, Any]] = []
    if kind in ("names", "both"):
        for row in await asyncio.to_thread(search_scopes.member_rows_sync, members):
            if not keep(row):
                continue
            flag = search_scopes.name_match(row, words)
            if flag is not None:
                (exact if flag else partial).append({**row, "exact": flag})
    vectors: list[dict[str, Any]] = []
    if kind in ("vectors", "both"):
        vectors = [search_scopes.with_container(row, members) for row in await _vector_rows(words, limit, members)
                   if keep(row)]
    return [*exact[:limit], *vectors, *partial[: max(0, limit - len(exact))]]


async def search(words: str, kind: str = "both", limit: int = 20, scope: str = "file_system",
                 quality: str = "good") -> list[dict[str, Any]]:
    """Search the index for *words* by meaning, by file name, or both, and return one uniform list of rows.

    Inputs: free text, ``kind`` in {"vectors", "names", "both"} (anything else raises ValueError), a per-side row
    cap and ``scope`` in ``search_scopes.SCOPES`` (Matt 2026-11-16: file_system = every file, the default; platform =
    files container placement registered; analysis and evidence raise ``search_scopes.ScopeNotAvailable`` until their stage
    records exist). Output: rows ``{match, score, path, filename, sha1, size, media_type, source}`` (name rows also
    carry ``exact``). Order: exact file-name matches first, then vector rows (score = distance, lower is closer), then
    the other name rows (score None). Side effects: HTTP calls to LiteLLM,
    SurrealDB and Unity, and a read of the Delta table on B2; secret files are re-read each call. Raises RuntimeError
    naming the failing side and the setting to fix. Pick this over the stores' own APIs whenever a caller just needs
    "find this" without knowing which store holds the answer. ``quality`` is the copy-quality view (Matt 2026-11-24
    16:05): ``good`` (default) hides the copies the registry's policy excludes (scrambled, zero-filled, empty),
    ``bad`` shows only those, ``all`` shows everything; ValueError for anything else. Name rows are filtered before
    their limit; vector rows after theirs, so a view can return fewer vector rows than ``limit``. The code scope has
    no files and ignores it.
    Byline: scope added by Claude Code · Opus 5.5 · 2026-11-16; quality view 2026-11-24
    """
    if kind not in _KINDS:
        raise ValueError(f"kind must be one of {_KINDS}, got {kind!r}")
    keep = keeps(quality)
    search_scopes.check(scope)
    if scope == "code":
        return await _code_rows(words, limit)
    if kind != "vectors" and not catalog_available():
        if kind == "names":
            raise search_scopes.ScopeNotAvailable("The filename catalog is unavailable. Search by meaning instead.")
        kind = "vectors"
    if scope == "platform":
        return await _platform_rows(words, kind, limit, keep)
    if kind == "vectors":
        return [row for row in await _vector_rows(words, limit) if keep(row)]
    if kind == "names":
        return await asyncio.to_thread(name_rows_sync, words, limit, quality)
    vectors, names = await asyncio.gather(
        _vector_rows(words, limit), asyncio.to_thread(name_rows_sync, words, limit, quality), return_exceptions=True
    )
    for outcome in (vectors, names):
        if isinstance(outcome, BaseException):
            raise outcome
    vectors = [row for row in vectors if keep(row)]
    exact = [row for row in names if row.get("exact")]
    partial = [row for row in names if not row.get("exact")]
    return [*exact, *vectors, *partial]
