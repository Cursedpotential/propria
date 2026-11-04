"""Shape tree and search entries for the selection UI from live B2 listings and the Superindex
catalog.

Inputs: a B2 version listing page or rows from ``si.si_superindex_source_current``. Outputs:
entries {name, path, kind, size?, modified?, b2_version?, marks[]} with catalog marks joined.
Effects: none here except the DuckDB reads in the catalog helpers, which are read-only. The
catalog may lag the bucket, so a live listing is the tree and the catalog is search and a fallback.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import Any

import duckdb

from ..catalog_source import _attach
from ..object_store import VersionPage
from .container_models import ContainerRoot, archive_suffix

CATALOG_VIEW = "catalog.si.si_superindex_source_current"
# On the real catalog (PostgreSQL), tree and search run inside PostgreSQL against the byte-ordered
# copy and its folder walk (casebible/tools/si_catalog_current_20261104.sql). Reading the view
# through DuckDB and filtering afterwards pulled all 2.45M current rows per request (23-25 s).
PG_CATALOG = "si.si_catalog_current"
PG_CHILDREN = "si.si_catalog_children"


def _on_postgres(con: duckdb.DuckDBPyConnection) -> bool:
    """Whether ``catalog`` is the attached PostgreSQL catalog (False for an in-process stand-in)."""
    row = con.execute(
        "SELECT type FROM duckdb_databases() WHERE database_name = 'catalog'"
    ).fetchone()
    return bool(row) and row[0] == "postgres"


def _pg_text(value: str) -> str:
    """Quote a value as a PostgreSQL string literal (standard_conforming_strings is on)."""
    if "\x00" in value:
        raise ValueError("text must not contain NUL")
    return "'" + value.replace("'", "''") + "'"


def _pg_upper(prefix: str) -> str:
    """The first byte-order string past every key that starts with ``prefix`` (prefix non-empty)."""
    return prefix[:-1] + chr(ord(prefix[-1]) + 1)


def _pg_rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[tuple]:
    """Run ``sql`` inside the attached PostgreSQL catalog and return its rows."""
    return con.execute("SELECT * FROM postgres_query('catalog', ?)", [sql]).fetchall()


def entry_kind(path: str, folder: bool) -> str:
    """Classify an entry as folder, archive or file by name (an archive keeps its suffix)."""
    if folder:
        return "folder"
    return "archive" if archive_suffix(path) else "file"


def encode_cursor(key_marker: str | None, version_marker: str | None) -> str | None:
    """Pack B2 listing resume markers into one opaque cursor, or None at the end."""
    if not key_marker and not version_marker:
        return None
    raw = json.dumps({"k": key_marker, "v": version_marker}).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[str | None, str | None]:
    """Unpack a cursor made by encode_cursor; raises ValueError when it is not one."""
    if not cursor:
        return None, None
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        return data.get("k") or None, data.get("v") or None
    except (ValueError, TypeError):
        raise ValueError("cursor is not valid") from None


def ancestors(prefix: str) -> list[str]:
    """Return every ancestor path of a folder prefix, including itself (a/b -> [a, a/b])."""
    parts = [p for p in prefix.split("/") if p]
    return ["/".join(parts[: i + 1]) for i in range(len(parts))]


def shape_listing(root: ContainerRoot, prefix: str, page: VersionPage) -> list[dict[str, Any]]:
    """Turn a live B2 version page into tree entries (folders first, then files by name).

    Inputs: root, the listed folder (without trailing slash) and the page. Output: entries with
    root-relative paths and exact B2 versions, marks left empty for the caller to fill. Effects:
    none. A folder's own marker key and the root prefix are never listed as entries.
    """
    folder = prefix + "/" if prefix else ""
    entries: list[dict[str, Any]] = []
    for common in page.prefixes:
        relative = common[len(root.prefix) :].rstrip("/")
        if relative and relative != prefix:
            entries.append(
                {
                    "name": PurePosixPath(relative).name,
                    "path": relative,
                    "kind": "folder",
                    "marks": [],
                }
            )
    for version in page.versions:
        relative = version.key[len(root.prefix) :]
        if not relative or relative == folder or relative.endswith("/"):
            continue
        entries.append(
            {
                "name": PurePosixPath(relative).name,
                "path": relative,
                "kind": entry_kind(relative, False),
                "size": version.size,
                "modified": version.last_modified or None,
                "b2_version": version.version_id or None,
                "marks": [],
            }
        )
    return sorted(entries, key=lambda e: (e["kind"] != "folder", e["name"].lower()))


def connect_catalog(dsn: str) -> duckdb.DuckDBPyConnection:
    """Open a DuckDB connection with the Case Bible catalog attached read-only as ``catalog``."""
    connection = duckdb.connect()
    _attach(connection, dsn)
    return connection


def _like(text: str) -> str:
    """Escape LIKE wildcards in user text so it matches literally."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def catalog_tree(
    con: duckdb.DuckDBPyConnection,
    bucket: str,
    key_prefix: str,
    *,
    after: str = "",
    limit: int = 200,
) -> tuple[list[dict[str, Any]], str | None]:
    """List one folder level of the catalog (no bucket call) with a keyset cursor on the name.

    Inputs: connection, bucket, folder key prefix ending in ``/`` or empty, last name seen, page
    size. Output: entries and the next cursor. Effects: one read-only aggregate query. Choose it
    when the owner browses the catalog root; it can lag the live bucket and carries no versions.
    """
    start = len(key_prefix) + 1
    if _on_postgres(con):
        rows = _pg_rows(
            con,
            f"SELECT seg, has_children, size, modified FROM {PG_CHILDREN}("
            f"{_pg_text(bucket)}, {_pg_text(key_prefix)}, {_pg_text(after)}, {int(limit) + 1})",
        )
        return _tree_entries(rows, key_prefix, limit)
    rows = con.execute(
        f"""SELECT split_part(substr(key, ?), '/', 1) AS seg,
                   bool_or(strpos(substr(key, ?), '/') > 0) AS has_children,
                   min(size) AS size, min(CAST(modtime AS VARCHAR)) AS modified
            FROM {CATALOG_VIEW}
            WHERE bucket = ? AND starts_with(key, ?)
            GROUP BY seg HAVING seg > ? AND seg <> ''
            ORDER BY seg LIMIT ?""",
        [start, start, bucket, key_prefix, after, limit + 1],
    ).fetchall()
    return _tree_entries(rows, key_prefix, limit)


def _tree_entries(
    rows: list, key_prefix: str, limit: int
) -> tuple[list[dict[str, Any]], str | None]:
    """Shape (segment, has_children, size, modified) rows into tree entries and the next cursor."""
    entries = []
    for seg, has_children, size, modified in rows[:limit]:
        path = key_prefix + seg
        entries.append(
            {
                "name": seg,
                "path": path,
                "kind": entry_kind(path, bool(has_children)),
                "marks": [],
                **({} if has_children else {"size": int(size), "modified": modified}),
            }
        )
    return entries, (entries[-1]["name"] if len(rows) > limit and entries else None)


def catalog_search(
    con: duckdb.DuckDBPyConnection,
    buckets: list[str],
    key_prefix: str,
    query: str,
    *,
    after: str = "",
    limit: int = 100,
) -> tuple[list[dict[str, Any]], str | None]:
    """Search catalog object keys for a literal, case-insensitive substring, one page at a time.

    Inputs: connection, buckets to include, key prefix to stay inside, query text, the cursor of
    the previous page ("" for the first) and the page size. Output: (file entries keyed by bucket
    key, next cursor or None). Each entry also names the ``bucket`` it was found in (the caller
    uses it to map the key back to a configured root, then drops it). Effects: one read-only
    query; no wildcard in the user text is interpreted. A hit is a pointer, not an ingestion
    decision. A next cursor means more hits exist: the caller pages on until it is None, so no hit
    is silently dropped.
    """
    marks = ",".join("?" for _ in buckets)
    last_bucket, last_key = _decode_hit_cursor(after)
    if _on_postgres(con):
        if not buckets:
            return [], None
        span = (
            f" AND key >= {_pg_text(key_prefix)} AND key < {_pg_text(_pg_upper(key_prefix))}"
            if key_prefix
            else ""
        )
        rows = _pg_rows(
            con,
            f"SELECT key, size, modtime::text, bucket FROM {PG_CATALOG}"
            f" WHERE bucket IN ({', '.join(_pg_text(b) for b in buckets)}){span}"
            f' AND lower(key COLLATE "default") LIKE {_pg_text("%" + _like(query.lower()) + "%")}'
            " ESCAPE '\\'"
            f" AND (bucket, key) > ({_pg_text(last_bucket)}, {_pg_text(last_key)})"
            f" ORDER BY bucket, key LIMIT {int(limit) + 1}",
        )
        return _search_entries(rows, limit)
    rows = con.execute(
        f"""SELECT key, size, CAST(modtime AS VARCHAR), bucket FROM {CATALOG_VIEW}
            WHERE bucket IN ({marks}) AND starts_with(key, ?)
              AND lower(key) LIKE ? ESCAPE '\\'
              AND (bucket, key) > (?, ?)
            ORDER BY bucket, key LIMIT ?""",
        [*buckets, key_prefix, "%" + _like(query.lower()) + "%", last_bucket, last_key, limit + 1],
    ).fetchall()
    return _search_entries(rows, limit)


def _search_entries(rows: list, limit: int) -> tuple[list[dict[str, Any]], str | None]:
    """Shape (key, size, modified, bucket) rows into search entries and the next cursor."""
    entries = [
        {
            "name": PurePosixPath(key).name,
            "path": key,
            "kind": entry_kind(key, False),
            "size": int(size),
            "modified": modified,
            "marks": [],
            "bucket": bucket,
        }
        for key, size, modified, bucket in rows[:limit]
    ]
    more = len(rows) > limit and entries
    return entries, (
        _encode_hit_cursor(entries[-1]["bucket"], entries[-1]["path"]) if more else None
    )


def _encode_hit_cursor(bucket: str, key: str) -> str:
    """Pack the last hit's (bucket, key) into an opaque search cursor."""
    return base64.urlsafe_b64encode(json.dumps([bucket, key]).encode()).decode().rstrip("=")


def _decode_hit_cursor(cursor: str) -> tuple[str, str]:
    """Unpack a search cursor; the empty cursor sorts before every hit. Raises ValueError if bad."""
    if not cursor:
        return "", ""
    try:
        bucket, key = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        return str(bucket), str(key)
    except (ValueError, TypeError):
        raise ValueError("search cursor is not valid") from None


def locate_hit(
    roots: Iterable[ContainerRoot], bucket: str, key: str
) -> tuple[ContainerRoot, str] | None:
    """Map a catalog hit (bucket and full key) back to the configured root that holds it.

    Inputs: the configured roots, the hit's bucket and full bucket key. Output: (root, path
    relative to that root's prefix), or None when no configured root covers the key. Effects: none.
    When roots nest, the longest matching prefix wins, so the path is the one the tree and the
    Mark dialogs use for that root. A hit with no root cannot be marked.
    """
    covering = [
        r for r in roots if r.bucket == bucket and key.startswith(r.prefix) and key != r.prefix
    ]
    if not covering:
        return None
    best = max(covering, key=lambda r: len(r.prefix))
    return best, key[len(best.prefix) :]
