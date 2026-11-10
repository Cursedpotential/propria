"""The one search function: vector search and file-name search behind a single call and a single row shape.

``search(words, kind, limit)`` answers "where is this?" over the whole index. The vector side embeds the words
through the LiteLLM proxy and asks SurrealDB's ``fn::vector_search``; the name side scans the Unity Catalog table
``casevault.index.files`` (a Delta table on B2) for a case-insensitive substring of the file key. Settings are the
``search_*`` fields in ``app.config.settings`` plus the LiteLLM fields; secret files are re-read on every call.

Byline: Claude Code · Sonnet 5.5 · 2026-11-10
"""

from __future__ import annotations

import asyncio
import base64
import json
import posixpath
import re
from pathlib import Path
from typing import Any

import httpx

from app.config import settings

_TIMEOUT = httpx.Timeout(120.0, connect=15.0)
_B2_ENDPOINT = "https://s3.us-west-004.backblazeb2.com"
_B2_REGION = "us-west-004"
_KINDS = ("vectors", "names", "both")
_NAME_COLUMNS = ["provider", "bucket", "key", "size", "sha1", "media_type"]


def _read_secret(path_value: str, label: str, setting_name: str) -> str:
    """Read a one-line secret file now; raise a RuntimeError naming the setting when it is unset or unreadable."""
    path = (path_value or "").strip()
    if not path:
        raise RuntimeError(f"{label}: {setting_name} is not set; point it at the secret file")
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError as error:
        raise RuntimeError(f"{label}: {setting_name} {path!r} cannot be read: {error}") from None


def _required(value: str, label: str, setting_name: str) -> str:
    """Return a stripped setting value or raise a RuntimeError naming the missing setting."""
    value = (value or "").strip().rstrip("/")
    if not value:
        raise RuntimeError(f"{label}: {setting_name} is not set")
    return value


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


def _b2_credentials() -> tuple[str, str]:
    """Return (account, key) from the b2 key file: a JSON object, two ``account=``/``key=`` lines, or an rclone ini."""
    text = _read_secret(settings.search_b2_key_file, "names side", "search_b2_key_file")
    if text.lstrip().startswith("{"):
        try:
            blob = json.loads(text)
            return blob["access_key_id"], blob["secret_access_key"]
        except (ValueError, KeyError) as error:
            raise RuntimeError(f"names side: search_b2_key_file JSON lacks access_key_id/secret_access_key: {error}") from None
    section = text
    match = re.search(r"^\[b2\]\s*$(.*?)(?=^\[|\Z)", text, re.MULTILINE | re.DOTALL)
    if match:
        section = match.group(1)
    account = re.search(r"^\s*account\s*=\s*(\S+)\s*$", section, re.MULTILINE)
    key = re.search(r"^\s*key\s*=\s*(\S+)\s*$", section, re.MULTILINE)
    if not account or not key:
        raise RuntimeError(
            f"names side: search_b2_key_file {settings.search_b2_key_file!r} has no account=/key= pair "
            "(expected two lines or an rclone [b2] section)"
        )
    return account.group(1), key.group(1)


def _name_rows_sync(words: str, limit: int) -> list[dict[str, Any]]:
    """Scan casevault.index.files for keys containing *words* (case-insensitive) and return rows in the one shape.

    Synchronous and heavy: it reads the Delta table's key column in batches, so callers run it in a thread.
    Stops collecting rows at *limit* but keeps scanning only until then; the total is not returned. Raises
    RuntimeError naming the failing step (Unity lookup, credentials, Delta read).
    """
    label = "names side"
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    try:
        from deltalake import DeltaTable  # lazy: the vectors side needs neither deltalake nor pyarrow
        import pyarrow.compute as pc
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    try:
        reply = httpx.get(f"{unity}/tables/casevault.index.files", timeout=_TIMEOUT)
        reply.raise_for_status()
        location = reply.json()["storage_location"]
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise RuntimeError(f"{label}: Unity table casevault.index.files lookup failed at {unity}: {error}") from error
    account, key = _b2_credentials()
    options = {
        "AWS_ACCESS_KEY_ID": account,
        "AWS_SECRET_ACCESS_KEY": key,
        "AWS_ENDPOINT_URL": _B2_ENDPOINT,
        "AWS_REGION": _B2_REGION,
    }
    try:
        table = DeltaTable(location, storage_options=options)
        dataset = table.to_pyarrow_dataset()
        scanner = dataset.scanner(columns=_NAME_COLUMNS, batch_size=65536)
        pattern = "(?i)" + re.escape(words)
        rows: list[dict[str, Any]] = []
        for batch in scanner.to_batches():
            mask = pc.match_substring_regex(batch.column("key"), pattern)
            if not pc.any(mask).as_py():
                continue
            for item in batch.filter(mask).to_pylist():
                rows.append(
                    {
                        "match": "name",
                        "score": None,
                        "path": f"{item['provider']}:{item['bucket']}/{item['key']}",
                        "filename": posixpath.basename(item["key"] or ""),
                        "sha1": item.get("sha1"),
                        "size": item.get("size"),
                        "media_type": item.get("media_type"),
                        "source": item.get("provider"),
                    }
                )
            if len(rows) >= limit:
                break
    except Exception as error:  # deltalake raises its own error types; name the table in the message
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return rows[:limit]


def _copies_sync(sha1: str | None, md5: str | None, limit: int) -> list[dict[str, Any]]:
    """Scan casevault.index.files for every copy carrying this hash and return rows in the one shape.

    Inputs: a sha1 and/or md5 (at least one required) and a row cap. Output: one row per copy, same shape as
    name-search rows. Side effects: a full read of the hash columns of the Delta table. A missing hash is never
    treated as a match (rows with empty hashes are skipped). Raises RuntimeError naming the failing step.
    """
    label = "copies lookup"
    if not sha1 and not md5:
        raise RuntimeError(f"{label}: pass sha1 or md5")
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    try:
        from deltalake import DeltaTable  # lazy, as in _name_rows_sync
        import pyarrow.compute as pc
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    try:
        reply = httpx.get(f"{unity}/tables/casevault.index.files", timeout=_TIMEOUT)
        reply.raise_for_status()
        location = reply.json()["storage_location"]
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise RuntimeError(f"{label}: Unity table casevault.index.files lookup failed at {unity}: {error}") from error
    account, key = _b2_credentials()
    options = {"AWS_ACCESS_KEY_ID": account, "AWS_SECRET_ACCESS_KEY": key,
               "AWS_ENDPOINT_URL": _B2_ENDPOINT, "AWS_REGION": _B2_REGION}
    columns = ["provider", "bucket", "key", "size", "sha1", "md5", "media_type"]
    rows: list[dict[str, Any]] = []
    try:
        scanner = DeltaTable(location, storage_options=options).to_pyarrow_dataset().scanner(
            columns=columns, batch_size=65536)
        for batch in scanner.to_batches():
            mask = None
            if sha1:
                mask = pc.equal(batch.column("sha1"), sha1)
            if md5:
                md5_mask = pc.equal(batch.column("md5"), md5)
                mask = md5_mask if mask is None else pc.or_kleene(mask, md5_mask)
            mask = pc.fill_null(mask, False)
            if not pc.any(mask).as_py():
                continue
            for item in batch.filter(mask).to_pylist():
                rows.append({"match": "name", "score": None,
                             "path": f"{item['provider']}:{item['bucket']}/{item['key']}",
                             "filename": posixpath.basename(item["key"] or ""),
                             "sha1": item.get("sha1"), "md5": item.get("md5"), "size": item.get("size"),
                             "media_type": item.get("media_type"), "source": item.get("provider")})
            if len(rows) >= limit:
                break
    except Exception as error:
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return rows[:limit]


async def copies(sha1: str | None = None, md5: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
    """Return every recorded copy of one content (by sha1 and/or md5) from the Unity file list.

    Inputs: at least one hash and a cap. Output: rows in the one search shape, score None. Side effects: one
    Unity lookup and a Delta scan, run in a thread. Pick this over ``search`` when the inspector needs "every
    copy of this file" rather than a name match.
    """
    return await asyncio.to_thread(_copies_sync, sha1, md5, limit)


async def search(words: str, kind: str = "both", limit: int = 20) -> list[dict[str, Any]]:
    """Search the index for *words* by meaning, by file name, or both, and return one uniform list of rows.

    Inputs: free text, ``kind`` in {"vectors", "names", "both"} (anything else raises ValueError) and a per-side row
    cap. Output: rows ``{match, score, path, filename, sha1, size, media_type, source}``; vector rows (score =
    distance, lower is closer) come first, then name rows (score None). Side effects: HTTP calls to LiteLLM,
    SurrealDB and Unity, and a read of the Delta table on B2; secret files are re-read each call. Raises RuntimeError
    naming the failing side and the setting to fix. Pick this over the stores' own APIs whenever a caller just needs
    "find this" without knowing which store holds the answer.
    """
    if kind not in _KINDS:
        raise ValueError(f"kind must be one of {_KINDS}, got {kind!r}")
    if kind == "vectors":
        return await _vector_rows(words, limit)
    if kind == "names":
        return await asyncio.to_thread(_name_rows_sync, words, limit)
    vectors, names = await asyncio.gather(
        _vector_rows(words, limit), asyncio.to_thread(_name_rows_sync, words, limit), return_exceptions=True
    )
    for outcome in (vectors, names):
        if isinstance(outcome, BaseException):
            raise outcome
    return [*vectors, *names]
