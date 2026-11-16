"""The catalog side of search: file names and copies, read from Unity Catalog's Delta tables on B2.

``name_rows_sync`` finds file names (exact names first); ``copies_sync`` resolves a hash through
``casevault.index.content`` and ``casevault.index.copies`` to every copy of the same bytes; ``current_locations_sync``
maps rename-stable locations to current ones. All three answer from ``app.service.search_cache`` (a local DuckDB copy
of the tables, rebuilt when their Delta version moves) and read the Delta tables on B2 directly only while that cache
is cold. They are synchronous, so ``app.service.search_core`` runs them in threads. Settings are the ``search_*``
fields in ``app.config.settings``; secret files are re-read on every call.

Byline: Claude Code · Sonnet 5.5 · 2026-11-10; split out of search_core.py by Claude Code · Opus 5.5 · 2026-11-12
"""

from __future__ import annotations

import json
import posixpath
import re
from pathlib import Path
from typing import Any

import httpx

from app.config import settings
from app.service import search_cache

_TIMEOUT = httpx.Timeout(120.0, connect=15.0)
_B2_ENDPOINT = "https://s3.us-west-004.backblazeb2.com"
_B2_REGION = "us-west-004"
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


def _table_location(unity: str, name: str, label: str, schema: str = "casevault.index") -> str | None:
    """Return the storage location of Unity table ``<schema>.<name>`` (default ``casevault.index``), or None when it
    is not registered. ``schema="platform_bldr.code"`` serves the code index (scope=code; bldrindex 2026-11-16)."""
    full = f"{schema}.{name}"
    try:
        reply = httpx.get(f"{unity}/tables/{full}", timeout=_TIMEOUT)
    except httpx.HTTPError as error:
        raise RuntimeError(f"{label}: Unity table {full} lookup failed at {unity}: {error}") from error
    if reply.status_code == 404:
        return None
    try:
        reply.raise_for_status()
        return reply.json()["storage_location"]
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise RuntimeError(f"{label}: Unity table {full} lookup failed at {unity}: {error}") from error


def _delta_options() -> dict[str, str]:
    """S3 options for the Delta tables on B2, from the b2 key file."""
    account, key = _b2_credentials()
    return {"AWS_ACCESS_KEY_ID": account, "AWS_SECRET_ACCESS_KEY": key,
            "AWS_ENDPOINT_URL": _B2_ENDPOINT, "AWS_REGION": _B2_REGION}


def _locator(unity: str) -> search_cache.Locate:
    """For the cache's background build: (location or None, Delta options) of a casevault.index table."""
    return lambda name: (_table_location(unity, name, "search cache"), _delta_options())


def _file_row(item: dict[str, Any], exact: bool | None = None) -> dict[str, Any]:
    """One catalog row of casevault.index.files in the one search shape."""
    row = {
        "match": "name",
        "score": None,
        "path": f"{item['provider']}:{item['bucket']}/{item['key']}",
        "filename": posixpath.basename(item["key"] or ""),
        "sha1": item.get("sha1"),
        "size": item.get("size"),
        "media_type": item.get("media_type"),
        "source": item.get("provider"),
    }
    if exact is not None:
        row["exact"] = exact
    return row


def name_rows_sync(words: str, limit: int) -> list[dict[str, Any]]:
    """Scan casevault.index.files for keys containing *words* (case-insensitive); exact file-name matches first.

    Synchronous and heavy: it reads the Delta table's key column in batches, so callers run it in a thread. A row is
    an exact match when its file name (the last key segment) equals *words*, ignoring case; those rows carry
    ``exact: True`` and come first. From the cache, exact matches are searched over the whole table; without it the
    Delta scan stops at the first *limit* hits (exact first among those), because a full scan took 22-43 s
    (2026-11-13). At most *limit* rows are returned. Raises
    RuntimeError naming the failing step (Unity lookup, credentials, Delta read).
    """
    label = "names side"
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    cached = search_cache.cursor(_locator(unity))
    if cached is not None:
        return [_file_row(item, item["exact"]) for item in search_cache.names(cached, words, limit)]
    try:
        import pyarrow.compute as pc
        from deltalake import DeltaTable  # lazy: the vectors side needs neither deltalake nor pyarrow
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    location = _table_location(unity, "files", label)
    if location is None:
        raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
    options = _delta_options()
    wanted = words.strip().lower()
    try:
        table = DeltaTable(location, storage_options=options)
        dataset = table.to_pyarrow_dataset()
        scanner = dataset.scanner(columns=_NAME_COLUMNS, batch_size=65536)
        pattern = "(?i)" + re.escape(words)
        exact: list[dict[str, Any]] = []
        partial: list[dict[str, Any]] = []
        for batch in scanner.to_batches():
            mask = pc.fill_null(pc.match_substring_regex(batch.column("key"), pattern), False)
            if not pc.any(mask).as_py():
                continue
            hits = batch.filter(mask)
            lowered = pc.utf8_lower(hits.column("key"))
            is_exact = pc.or_(pc.equal(lowered, wanted), pc.ends_with(lowered, "/" + wanted))
            for item, flag in zip(hits.to_pylist(), is_exact.to_pylist()):
                if flag and len(exact) < limit:
                    exact.append(_file_row(item, True))
                elif not flag and len(partial) < limit:
                    partial.append(_file_row(item, False))
            if len(exact) + len(partial) >= limit:  # uncached: stop at the first *limit* hits, as before the cache
                break
    except Exception as error:  # deltalake raises its own error types; name the table in the message
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return (exact + partial)[:limit]


def copies_sync(sha1: str | None, md5: str | None, limit: int) -> list[dict[str, Any]]:
    """Return every copy of one content (by sha1 and/or md5) in the one row shape.

    Inputs: a sha1 and/or md5 (at least one required) and a row cap. Output: one row per copy, same shape as
    name-search rows plus ``md5`` and ``content_id``. From the cache it resolves through casevault.index.content and
    .copies, so copies recorded under a different hash of the same bytes are found too (a B2 object listed with sha1
    and an R2 object listed with md5); while the cache is cold it scans the file list for the hash directly.
    A missing hash is never treated as a match. Raises RuntimeError naming the failing step.
    """
    label = "copies lookup"
    if not sha1 and not md5:
        raise RuntimeError(f"{label}: pass sha1 or md5")
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    cached = search_cache.cursor(_locator(unity))
    if cached is not None:
        return [{**_file_row(item), "md5": item["md5"], "content_id": item.get("content_id")}
                for item in search_cache.copies(cached, sha1, md5, limit)]
    try:
        import pyarrow.compute as pc
        from deltalake import DeltaTable  # lazy, as in name_rows_sync
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    location = _table_location(unity, "files", label)
    if location is None:
        raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
    options = _delta_options()
    columns = ["provider", "bucket", "key", "size", "sha1", "md5", "media_type"]
    rows: list[dict[str, Any]] = []
    try:
        scanner = DeltaTable(location, storage_options=options).to_pyarrow_dataset().scanner(
            columns=columns, batch_size=65536
        )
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
                row = _file_row(item)
                row["md5"] = item.get("md5")
                rows.append(row)
            if len(rows) >= limit:
                break
    except Exception as error:
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return rows[:limit]
