"""Catalog-backed object source for the Intake discovery index.

> Byline: Claude Code · Opus 5 · 2026-09-18 (Build 1 of docs/transcripts/
> 2026-09-18-codex-route-from-tonight-to-architecture.md; owner go 22:44 EDT); B2 prefix consignatio/ -> archive/, Claude Code · Opus 5.5 · 2026-11-12

The object list comes straight from the Case Bible catalog (PostgreSQL ``casebible``,
schema ``si`` on ovh-files) instead of a directory walk, and not through any
viewer or explorer: owner decision 2026-09-16
(``Consignatio/docs/decisions/2026-09-16-catalog-source-of-truth.md``).

The query must return ``key``, ``size`` and ``sha1``. Every other column it returns
(dates, original names and paths, sources, hashes, metadata) is kept unchanged in
``CatalogObject.fields``; widening what the index knows is an edit to the SQL file,
not to this code. Dates pass through as recorded, keyed by their column name as their
basis; nothing here invents, merges or normalizes a date.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

import duckdb

REQUIRED_COLUMNS = ("key", "size", "sha1")
_BATCH_ROWS = 10_000


@dataclass(frozen=True)
class CatalogObject:
    key: str
    """Object key relative to the mounted bucket root (e.g. ``archive/vault/v1/...``)."""
    byte_size: int
    sha1: str | None
    """B2 content SHA-1. B2 large files uploaded in parts have none."""
    fields: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))


def safe_relative_key(key: str) -> PurePosixPath | None:
    """Return the key as a relative path, or None if it could escape the mount root."""
    path = PurePosixPath(key)
    if not key or path.is_absolute() or ".." in path.parts:
        return None
    return path


def catalog_dsn() -> str:
    """Return the Case Bible catalog DSN, its password read from a mounted file when one is set.

    Inputs: ``INTAKE_CATALOG_DSN`` (a postgres URL, password optional) and optional
    ``INTAKE_CATALOG_PASSWORD_FILE``. Output: the DSN to attach, or "" when none is configured.
    Side effects: reads the password file. The password never needs to sit in an environment value.
    """
    from .secrets import get_secret

    dsn = (get_secret("INTAKE_CATALOG_DSN") or "").strip()
    password_file = os.environ.get("INTAKE_CATALOG_PASSWORD_FILE", "").strip()
    if not dsn or not password_file:
        return dsn
    password = Path(password_file).read_text(encoding="utf-8").strip()
    parts = urlsplit(dsn)
    user = (parts.username or "").strip()
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    netloc = f"{quote(user, safe='')}:{quote(password, safe='')}@{host}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def _attach(con: duckdb.DuckDBPyConnection, dsn: str) -> None:
    con.execute("INSTALL postgres")
    con.execute("LOAD postgres")
    quoted = dsn.replace("'", "''")
    try:
        con.execute(f"ATTACH '{quoted}' AS catalog (TYPE postgres, READ_ONLY)")
    except duckdb.Error:
        # The DSN carries a password; never let it reach a log through the error text.
        raise ValueError(
            "Could not attach the catalog; check INTAKE_CATALOG_DSN host, role and network"
        ) from None


async def iter_catalog_objects(
    dsn: str, query: str, *, batch_rows: int = _BATCH_ROWS
) -> AsyncIterator[CatalogObject]:
    """Stream catalog objects through bounded Arrow batches and finish cleanly at EOF.

    Inputs: catalog DSN, SQL query and batch row cap. Outputs: an async stream of catalog objects.
    Side effects: opens and closes a read-only catalog connection; never materializes the listing.
    Pick this for catalog-backed discovery instead of filesystem or object-store enumeration.
    """
    con = duckdb.connect()
    try:
        await asyncio.to_thread(_attach, con, dsn)
        reader = await asyncio.to_thread(lambda: con.execute(query).to_arrow_reader(batch_rows))
        missing = [name for name in REQUIRED_COLUMNS if name not in reader.schema.names]
        if missing:
            raise ValueError(f"Catalog query is missing required columns: {missing}")
        while True:
            # Convert EOF inside the thread: StopIteration cannot cross an asyncio Future.
            batch = await asyncio.to_thread(next, reader, None)
            if batch is None:
                break
            for row in batch.to_pylist():
                key = row.pop("key")
                size = row.pop("size")
                sha1 = row.pop("sha1")
                yield CatalogObject(
                    key=key,
                    byte_size=int(size),
                    sha1=sha1 or None,
                    fields=MappingProxyType(row),
                )
    finally:
        con.close()
