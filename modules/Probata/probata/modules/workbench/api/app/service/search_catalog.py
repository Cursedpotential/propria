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
# Copy qualities that mean the bytes are not the file (copy_quality.py, Matt 2026-11-23 17:53: "you should get not the
# fucking scrambled fucking copies"). NULL is unchecked and 'scrambled_suspect' is flagged only: neither is ever left out.
BAD_QUALITY = frozenset({"scrambled", "zero_filled", "empty"})
_QUALITY_COLUMNS = ["copy_quality", "quality_basis", "good_copy_sha1"]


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
        # Copy quality (Matt 2026-11-23): NULL = unchecked, not proven good. Byline: Claude Code · Opus 5.5 · 2026-11-24
        "copy_quality": item.get("copy_quality"),
        "quality_basis": item.get("quality_basis"),
        "good_copy_sha1": item.get("good_copy_sha1"),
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
        columns = _NAME_COLUMNS + [c for c in _QUALITY_COLUMNS if c in dataset.schema.names]
        scanner = dataset.scanner(columns=columns, batch_size=65536)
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


def _copy_row(item: dict[str, Any]) -> dict[str, Any]:
    """One copies-lookup row: the search shape plus ``md5``, ``content_id`` and the three copy-quality fields."""
    return {**_file_row(item), "md5": item.get("md5"), "content_id": item.get("content_id")}


def _raw_copies(sha1s: list[str], md5: str | None, limit: int, label: str, unity: str) -> list[dict[str, Any]]:
    """Every catalog row holding one of *sha1s* (or *md5*): from the cache through content/copies, else a Delta scan."""
    cached = search_cache.cursor(_locator(unity))
    if cached is not None:
        rows: list[dict[str, Any]] = []
        for index, sha1 in enumerate(sha1s or [None]):
            rows += search_cache.copies(cached, sha1, md5 if index == 0 else None, limit)
        return rows
    try:
        import pyarrow.compute as pc
        from deltalake import DeltaTable  # lazy, as in name_rows_sync
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    location = _table_location(unity, "files", label)
    if location is None:
        raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
    rows = []
    try:
        dataset = DeltaTable(location, storage_options=_delta_options()).to_pyarrow_dataset()
        columns = ["provider", "bucket", "key", "size", "sha1", "md5", "media_type"]
        columns += [c for c in _QUALITY_COLUMNS if c in dataset.schema.names]
        wanted = [h.lower() for h in sha1s if h]
        for batch in dataset.scanner(columns=columns, batch_size=65536).to_batches():
            mask = None
            if wanted:
                mask = pc.is_in(batch.column("sha1"), value_set=_pa_array(wanted))
            if md5:
                md5_mask = pc.equal(batch.column("md5"), md5)
                mask = md5_mask if mask is None else pc.or_kleene(mask, md5_mask)
            mask = pc.fill_null(mask, False)
            if pc.any(mask).as_py():
                rows += batch.filter(mask).to_pylist()
            if len(rows) >= limit * len(sha1s or [None]):
                break
    except Exception as error:
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return rows


def _pa_array(values: list[str]) -> Any:
    """A pyarrow string array (lazy import, as the Delta readers)."""
    import pyarrow as pa

    return pa.array(values, pa.string())


def copies_sync(sha1: str | None, md5: str | None, limit: int, include_bad: bool = False) -> dict[str, Any]:
    """Every copy of one content (by sha1 and/or md5), known-bad copies left out unless asked, intact twin first.

    Inputs: a sha1 and/or md5 (at least one required), a row cap and ``include_bad``. Output: ``{items, omitted_bad,
    copy_quality, good_copy_sha1}``. ``items`` are rows in the one search shape plus ``md5``, ``content_id``,
    ``copy_quality``, ``quality_basis`` and ``good_copy_sha1``. When the content is scrambled and the 2026-10-02 survey
    found its intact twin (``good_copy_sha1``), the twin's copies come first, each marked ``twin_of`` (the asked hash):
    they are different bytes, a replacement to look at, never the same file. Copies whose ``copy_quality`` is
    scrambled, zero_filled or empty (``BAD_QUALITY``) are counted in ``omitted_bad`` and left out unless
    ``include_bad``; unchecked (NULL) and scrambled_suspect copies are always returned. ``copy_quality`` is the asked
    content's quality (one value: quality is keyed by content). From the cache it resolves through
    casevault.index.content and .copies, so copies recorded under a different hash of the same bytes are found too;
    while the cache is cold it scans the file list for the hashes directly. A missing hash is never treated as a match.
    Raises RuntimeError naming the failing step. Copy quality: Claude Code · Opus 5.5 · 2026-11-24.
    """
    label = "copies lookup"
    if not sha1 and not md5:
        raise RuntimeError(f"{label}: pass sha1 or md5")
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    sha1 = (sha1 or "").lower() or None
    md5 = (md5 or "").lower() or None
    best: dict[str, dict[str, Any]] = {}
    for item in _raw_copies([sha1] if sha1 else [], md5, limit, label, unity):
        key = item.get("file_id") or f"{item.get('provider')}:{item.get('bucket')}/{item.get('key')}"
        if key not in best or item.get("content_id"):  # a file found both ways keeps its content_id
            best[key] = item
    own = list(best.values())
    quality = next((r.get("copy_quality") for r in own if r.get("copy_quality")), None)
    twins = sorted({r["good_copy_sha1"].lower() for r in own if r.get("good_copy_sha1")})
    first: list[dict[str, Any]] = []
    if twins:
        seen = set(best)
        for item in _raw_copies(twins, None, limit, label, unity):
            key = item.get("file_id") or f"{item.get('provider')}:{item.get('bucket')}/{item.get('key')}"
            if key in seen or item.get("copy_quality") in BAD_QUALITY:
                continue
            seen.add(key)
            first.append({**_copy_row(item), "twin_of": sha1 or md5})
    kept = [_copy_row(r) for r in own if include_bad or r.get("copy_quality") not in BAD_QUALITY]
    return {"items": (first + kept)[:limit], "omitted_bad": len(own) - len(kept), "copy_quality": quality,
            "good_copy_sha1": twins[0] if twins else None}


def quality_by_key_sync(bucket: str, keys: list[str]) -> list[dict[str, Any]]:
    """Copy quality of the B2 catalog rows at *keys* in *bucket*: ``[{key, copy_quality, quality_basis, good_copy_sha1}]``.

    For callers that know a file's B2 key but not its hash (Container Studio's mount scan marks its members with it).
    Keys not in the catalog are absent from the answer; a present row with ``copy_quality`` None is unchecked, not
    proven good. Reads the cache when built, else a filtered read of the Delta table. Raises RuntimeError naming the
    step. Byline: Claude Code · Opus 5.5 · 2026-11-24
    """
    label = "quality lookup"
    keys = sorted(set(keys))
    if not keys:
        return []
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    cached = search_cache.cursor(_locator(unity))
    if cached is not None:
        return search_cache.quality_by_key(cached, bucket, keys)
    try:
        import pyarrow.dataset as ds
        from deltalake import DeltaTable
    except ImportError as error:
        raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
    location = _table_location(unity, "files", label)
    if location is None:
        raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
    try:
        dataset = DeltaTable(location, storage_options=_delta_options()).to_pyarrow_dataset()
        present = [c for c in _QUALITY_COLUMNS if c in dataset.schema.names]
        expression = (ds.field("provider") == "b2") & (ds.field("bucket") == bucket) & ds.field("key").isin(keys)
        rows = dataset.to_table(columns=["key", *present], filter=expression).to_pylist()
    except Exception as error:  # deltalake raises its own error types
        raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return [{"key": r["key"], **{c: r.get(c) for c in _QUALITY_COLUMNS}} for r in rows]
