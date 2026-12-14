"""A local, read-only DuckDB copy of the Unity catalog tables that search reads, rebuilt when their Delta version moves.

Why: every search used to read the whole ``casevault.index.files`` Delta table from B2 (3.1M+ rows, 2.5 s on ovh-files
and more from ovh-app). This module keeps the columns search needs in one DuckDB file on the container's disk
(``settings.search_cache_dir``), keyed by the Delta versions of ``files``, ``content`` and ``copies``. It is a cache,
not a second store: it is rebuilt from Unity whenever a version changes and can be deleted at any time.

Behaviour: ``cursor(locate)`` returns a cursor on the ready cache, or None while there is none yet. Every call at most
once per ``_CHECK_EVERY`` seconds starts a background thread that reads the three Delta versions and, when they moved,
builds a new file beside the old one (streamed in 50k-row batches, DuckDB capped at 512 MB) and swaps it in. Callers
fall back to reading Delta directly while the cache is cold, so search never waits for a build. Memory: the read
connection is capped at 256 MB; the file itself is read through the OS page cache.

Byline: Claude Code · Opus 5.5 · 2026-11-12
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.config import settings

_LOG = logging.getLogger(__name__)
_CHECK_EVERY = 60.0
_FILES_COLUMNS = [
    "file_id",
    "provider",
    "bucket",
    "key",
    "original_location",
    "current_location",
    "sha1",
    "sha256",
    "md5",
    "size",
    "media_type",
    # Copy quality (unity_files_refresh_b2.py via casebible/tools/copy_quality.py, Matt 2026-11-23): 'empty',
    # 'scrambled', 'zero_filled', 'scrambled_suspect', 'verified_good' or NULL (unchecked, not proven good).
    "copy_quality",
    "quality_basis",
    "good_copy_sha1",
]
_LOCK = threading.Lock()
_STATE: dict[str, Any] = {
    "key": None,
    "path": None,
    "con": None,
    "checked": 0.0,
    "building": False,
    "error": None,
    "built_at": None,
    "rows": None,
    "seconds": None,
}

# (location of a casevault.index table or None, delta storage options) for a table name
Locate = Callable[[str], tuple[str | None, dict[str, str]]]


def _cache_dir() -> Path:
    if not settings.search_cache_dir.strip():
        raise RuntimeError("SEARCH_CACHE_DIR is required when building the search cache")
    path = Path(settings.search_cache_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def status() -> dict[str, Any]:
    """The cache's state for health checks: version key, file, rows, build time and the last error."""
    return {k: (str(v) if k == "path" and v else v) for k, v in _STATE.items() if k != "con"}


def cursor(locate: Locate) -> Any | None:
    """Return a DuckDB cursor on the ready cache (tables ``files``, ``content``, ``copies``), or None if not built yet.

    Side effect: schedules a background version check (and rebuild when a version moved) at most once a minute.
    Returns None without building anything while ``settings.search_cache_build`` is false.
    """
    if not getattr(settings, "search_cache_build", False):
        return None  # cache switched off (settings.search_cache_build): callers read Delta directly
    now = time.monotonic()
    with _LOCK:
        due = not _STATE["building"] and now - _STATE["checked"] >= _CHECK_EVERY
        if due:
            _STATE["checked"] = now
            _STATE["building"] = True
        con = _STATE["con"]
    if due:
        threading.Thread(target=_refresh, args=(locate,), name="search-cache", daemon=True).start()
    return con.cursor() if con is not None else None


def _versions(locate: Locate) -> tuple[tuple[str, int | None], ...]:
    from deltalake import DeltaTable

    out = []
    for name in ("files", "content", "copies"):
        location, options = locate(name)
        out.append((name, DeltaTable(location, storage_options=options).version() if location else None))
    return tuple(out)


def _copy_table(con: Any, name: str, location: str, options: dict[str, str], columns: list[str], extra: str = "") -> int:
    """Stream one Delta table into DuckDB table *name* with *columns* (missing ones become NULL)."""
    import pyarrow as pa
    from deltalake import DeltaTable

    dataset = DeltaTable(location, storage_options=options).to_pyarrow_dataset()
    present = [c for c in columns if c in dataset.schema.names]
    rows = 0
    created = False
    scanner = dataset.scanner(
        columns=present, batch_size=50_000, batch_readahead=1, fragment_readahead=1, use_threads=False
    )
    for batch in scanner.to_batches():
        part = pa.Table.from_batches([batch])
        for column in columns:
            if column not in part.column_names:
                part = part.append_column(column, pa.nulls(part.num_rows, pa.string()))
        con.register("part", part.select(columns))
        con.execute(
            f"INSERT INTO {name} SELECT *{extra} FROM part" if created else f"CREATE TABLE {name} AS SELECT *{extra} FROM part"
        )
        con.unregister("part")
        created = True
        rows += part.num_rows
    if not created:
        cols = ", ".join(f"CAST(NULL AS VARCHAR) {c}" for c in columns)
        con.execute(f"CREATE TABLE {name} AS SELECT {cols} WHERE false")
    return rows


def _refresh(locate: Locate) -> None:
    import duckdb

    started = time.monotonic()
    try:
        key = _versions(locate)
        if key == _STATE["key"]:
            return
        folder = _cache_dir()
        tag = "-".join(f"{name}{version}" for name, version in key)
        final = folder / f"catalog-{tag}.duckdb"
        building = folder / f"catalog-{tag}.building"
        building.unlink(missing_ok=True)
        con = duckdb.connect(
            str(building),
            config={
                "memory_limit": "512MB",
                "threads": 2,
                "preserve_insertion_order": False,
                "temp_directory": str(folder / "spill"),
            },
        )
        try:
            files_location, options = locate("files")
            # The lowered name and key are computed per batch, so the build never holds the whole table in memory.
            rows = _copy_table(con, "files", files_location, options, _FILES_COLUMNS,
                               ", lower(regexp_extract(key, '[^/]+$')) name_lower, lower(key) key_lower")
            for name, columns in (("content", ["content_id", "sha1", "md5"]), ("copies", ["file_id", "content_id"])):
                location, options = locate(name)
                if location:
                    _copy_table(con, name, location, options, columns)
                else:
                    cols = ", ".join(f"CAST(NULL AS VARCHAR) {c}" for c in columns)
                    con.execute(f"CREATE TABLE {name} AS SELECT {cols} WHERE false")
            con.execute("CHECKPOINT")
        finally:
            con.close()
        building.replace(final)
        reader = duckdb.connect(str(final), read_only=True, config={"memory_limit": "256MB", "threads": 4})
        with _LOCK:
            old = _STATE["con"]
            _STATE.update(
                key=key,
                path=final,
                con=reader,
                error=None,
                rows=rows,
                built_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                seconds=round(time.monotonic() - started, 1),
            )
        # The old connection is not closed here: a search may still hold a cursor on it. Dropping the reference
        # lets it close when the last cursor is gone; its file is unlinked below (Linux keeps it until then).
        del old
        for stale in folder.glob("catalog-*.duckdb"):
            if stale != final:
                stale.unlink(missing_ok=True)
        _LOG.info("search cache built: %s rows, key %s, %.1fs", rows, key, time.monotonic() - started)
    except Exception as error:  # noqa: BLE001 - a failed build keeps the previous cache; status() reports it
        _STATE["error"] = f"{type(error).__name__}: {error}"
        _LOG.warning("search cache build failed: %s", _STATE["error"])
    finally:
        with _LOCK:
            _STATE["building"] = False


_ITEM = ("file_id, provider, bucket, key, original_location, current_location, sha1, md5, size, media_type, "
         "copy_quality, quality_basis, good_copy_sha1")


def _items(cur: Any, sql: str, params: list[Any]) -> list[dict[str, Any]]:
    result = cur.execute(sql, params)
    names = [d[0] for d in result.description]
    return [dict(zip(names, row)) for row in result.fetchall()]


def quality_clause(view: str, excluded: list[str]) -> tuple[str, list[Any]]:
    """SQL (``AND ...``) and its parameter for a copy-quality view: ``good`` leaves the excluded qualities out (NULL,
    unchecked, stays), ``bad`` keeps only them, ``all`` adds nothing. *excluded* is the registry's list."""
    if view == "all":
        return "", []
    if view == "bad":
        return " AND copy_quality IN (SELECT unnest(?::VARCHAR[]))", [excluded]
    return " AND (copy_quality IS NULL OR copy_quality NOT IN (SELECT unnest(?::VARCHAR[])))", [excluded]


def names(cur: Any, words: str, limit: int, view: str = "all", excluded: list[str] | None = None) -> list[dict[str, Any]]:
    """Exact file-name matches (``exact`` True) first, then keys containing *words*, ignoring case; at most *limit*.

    ``view``/``excluded``: the copy-quality filter (``quality_clause``), applied before the limit."""
    clause, extra = quality_clause(view, excluded or [])
    wanted = words.strip().lower()
    last = wanted.rsplit("/", 1)[-1]
    exact = _items(cur, f"SELECT {_ITEM}, true exact FROM files WHERE name_lower = ? "
                        f"AND (key_lower = ? OR ends_with(key_lower, ?)){clause} LIMIT ?",
                   [last, wanted, "/" + wanted, *extra, limit])
    seen = {item["file_id"] for item in exact}
    rest = _items(cur, f"SELECT {_ITEM}, false exact FROM files WHERE contains(key_lower, ?){clause} LIMIT ?",
                  [wanted, *extra, limit + len(exact)])
    return (exact + [item for item in rest if item["file_id"] not in seen])[:limit]


def copies(cur: Any, sha1: str | None, md5: str | None, limit: int) -> list[dict[str, Any]]:
    """Every catalog file whose content matches *sha1*/*md5* (through content and copies), plus direct hash hits.

    Rows carry ``copy_quality``, ``quality_basis`` and ``good_copy_sha1``; nothing is left out here (the caller,
    ``search_copies.copies_sync``, decides what to show).
    """
    ids = [f"sha1:{sha1.lower()}"] if sha1 else []
    ids += [f"md5:{md5.lower()}"] if md5 else []
    sql = f"""WITH c AS (SELECT content_id FROM content WHERE sha1 = ? OR md5 = ? UNION SELECT unnest(?::VARCHAR[])),
                   f AS (SELECT p.file_id, p.content_id FROM copies p JOIN c USING (content_id))
              SELECT {_ITEM}, f.content_id FROM files JOIN f USING (file_id)
              UNION SELECT {_ITEM}, NULL FROM files WHERE sha1 = ? OR md5 = ?
              LIMIT ?"""
    s, m = (sha1 or "").lower() or None, (md5 or "").lower() or None
    rows = _items(cur, sql, [s, m, ids, s, m, limit * 2])
    best: dict[str, dict[str, Any]] = {}
    for row in rows:  # a file found both ways keeps its content_id
        if row["file_id"] not in best or row.get("content_id"):
            best[row["file_id"]] = row
    return list(best.values())[:limit]


def quality_by_key(cur: Any, bucket: str, keys: list[str]) -> list[dict[str, Any]]:
    """``key, copy_quality, quality_basis, good_copy_sha1`` of every B2 catalog row in *bucket* whose key is in *keys*.

    Byline: Claude Code · Opus 5.5 · 2026-11-24 (copy quality, mount-scan marks)
    """
    return _items(cur, "SELECT key, copy_quality, quality_basis, good_copy_sha1 FROM files WHERE provider = 'b2' "
                       "AND bucket = ? AND key IN (SELECT unnest(?::VARCHAR[]))", [bucket, keys])


def by_location(cur: Any, locations: list[str], hashes: list[str]) -> list[dict[str, Any]]:
    """Catalog rows whose current_location is in *locations* or whose sha1 is in *hashes* (Platform search scope).

    Byline: Claude Code · Opus 5.5 · 2026-11-16
    """
    return _items(cur, f"SELECT {_ITEM} FROM files WHERE current_location IN (SELECT unnest(?::VARCHAR[])) "
                       "OR sha1 IN (SELECT unnest(?::VARCHAR[]))", [locations, hashes])


def current_locations(cur: Any, originals: list[str], hashes: list[str]) -> list[dict[str, Any]]:
    """Catalog rows whose original_location is in *originals* or whose sha1 is in *hashes*."""
    return _items(cur, f"SELECT {_ITEM} FROM files WHERE original_location IN (SELECT unnest(?::VARCHAR[])) "
                       "OR sha1 IN (SELECT unnest(?::VARCHAR[]))", [originals, hashes])
