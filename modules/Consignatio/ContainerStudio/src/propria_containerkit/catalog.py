"""Pluggable existing catalog/index readers; no implicit re-ingestion or new authority.

Adapters map *existing* PostgreSQL and Parquet rows to source-pinned
InventoryRow objects. This module does not connect to a live Propria deployment unless
explicitly configured by its operator.

Byline: Claude Code · Opus 5.5 · 2026-11-12 (B2 prefix consignatio/ -> archive/); Claude Code · Sonnet 5.5 · 2026-11-16
(Superindex readers removed: the Superindex is dead and Matt's flow is scan a directory, not query a catalog; the file list is
``mount_listing.VaultListing``, lookups elsewhere go through ``WorkbenchSearchClient``).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Protocol

from .inventory import inventory_from_records
from .models import InventoryRow
from .locations import primary_storage_bucket  # the one bucket declaration (TASK-263)


PLATFORM_API_ENV = "PLATFORM_API_URL"
QUALITY_BATCH = 5000  # keys per quality call (the /v1/search/quality route's cap)


def _workbench_api_base() -> str:
    """The Platform API's internal address, from ``PLATFORM_API_URL`` only (loopback inside the API, the tailnet
    address on the worker). No default: the public front door is never used (Matt 2026-11-24 08:27: one source, read
    as a variable). Raises RuntimeError when unset."""
    base = os.environ.get(PLATFORM_API_ENV, "").strip()
    if not base:
        raise RuntimeError(f"{PLATFORM_API_ENV} is not set: the Container Studio kit needs the Platform API's internal "
                           "address")
    return base.rstrip("/")


_client_factory = None


def use_search_client(factory) -> None:
    """Register the host's search client factory (the Platform API registers its in-process client at mount)."""
    global _client_factory
    _client_factory = factory


def search_client() -> "WorkbenchSearchClient":
    """The search module client: the host's registered one (in-process inside the Platform API), else HTTP to
    ``PLATFORM_API_URL`` (the worker, the desktop)."""
    return _client_factory() if _client_factory is not None else WorkbenchSearchClient()


class WorkbenchSearchClient:
    """Call the platform's one search module (Unity index) at the Platform API's ``/v1/search`` routes.

    Matt, 2026-11-16: one search module, shared ("Everybody can call it"). ``/v1/*`` is the Platform API's tailnet
    surface with no identity check, so Container Studio needs no Workbench login (the ``/api/intake/discovery/*``
    routes it called before answered 403 without one). Base URL: ``PLATFORM_API_URL``. Get one with
    ``search_client()``, which inside the Platform API answers in-process.
    Byline: Claude Code · Opus 5.5 · 2026-11-16 (moved to /v1, rows unwrapped from the response)
    """

    def __init__(self, *, base_url: str | None = None, timeout: float = 120.0):
        self.base_url = (base_url or _workbench_api_base()).rstrip("/")
        self.timeout = timeout

    def _get(self, path: str, params: dict) -> dict:
        """GET one Platform API route and return its JSON body; raises httpx errors on a non-2xx answer."""
        import httpx

        url = f"{self.base_url}{path}"
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()

    def search(
        self, query: str, kind: str = "both", limit: int = 100, scope: str = "file_system"
    ) -> list[dict]:
        """Search the Unity index by meaning, by file name, or both, in one stage scope.

        Inputs: words, kind (vectors|names|both), per-side cap, scope (file_system|platform|analysis|evidence).
        Output: the rows (``items``) in the one search shape {match, score, path, filename, sha1, size,
        media_type, source, ...}. Side effects: one GET /v1/search. Raises httpx errors (501 for a scope whose stage
        record does not exist yet, 502 naming the failing store).
        """
        body = self._get("/v1/search", {"q": query, "kind": kind, "limit": limit, "scope": scope})
        return list(body.get("items") or [])

    def copies(
        self, sha1: str | None = None, md5: str | None = None, limit: int = 200, include_bad: bool = False
    ) -> list[dict]:
        """Return every recorded copy of one content by hash (the rows of GET /v1/search/copies).

        Rows carry ``copy_quality``, ``quality_basis`` and ``good_copy_sha1`` (absent from an API deployed before
        2026-11-24: treat absent as unchecked). Scrambled, zero-filled and empty copies come back only with
        ``include_bad``. The intact twin of a scrambled content is in ``copies_answer``, never in these rows.
        """
        return list(self.copies_answer(sha1, md5, limit, include_bad).get("items") or [])

    def copies_answer(
        self, sha1: str | None = None, md5: str | None = None, limit: int = 200, include_bad: bool = False
    ) -> dict:
        """The whole GET /v1/search/copies answer: ``{items, count, omitted_bad, copy_quality, good_copy_sha1,
        intact_twin: {sha1, items} | None}`` (only ``items`` and ``count`` from an API deployed before 2026-11-24)."""
        if not sha1 and not md5:
            raise ValueError("Pass sha1 or md5")
        params: dict = {"limit": limit}
        if sha1:
            params["sha1"] = sha1
        if md5:
            params["md5"] = md5
        if include_bad:
            params["include_bad"] = "true"
        return self._get("/v1/search/copies", params)

    def quality(self, keys: list[str], bucket: str | None = None) -> dict[str, dict]:
        """Copy quality of the catalog files at these B2 keys (POST /v1/search/quality), keyed by key.

        Output: ``{key: {copy_quality, quality_basis, good_copy_sha1}}``; a key the catalog does not hold is absent.
        Sends at most 5,000 keys per call. Raises httpx errors. Byline: Claude Code · Opus 5.5 · 2026-11-24
        """
        import httpx

        out: dict[str, dict] = {}
        keys = sorted(set(keys))
        with httpx.Client(timeout=self.timeout) as client:
            for start in range(0, len(keys), QUALITY_BATCH):
                resp = client.post(f"{self.base_url}/v1/search/quality",
                                   json={"bucket": bucket or primary_storage_bucket(), "keys": keys[start:start + QUALITY_BATCH]})
                resp.raise_for_status()
                for row in resp.json().get("items") or []:
                    out[row["key"]] = {k: row.get(k) for k in ("copy_quality", "quality_basis", "good_copy_sha1")}
        return out

    def capabilities(self) -> dict:
        """Report the search module's scopes and kinds (GET /v1/search/status); probes no store."""
        return self._get("/v1/search/status", {})


@dataclass(frozen=True)
class CatalogQuery:
    """Read-only subset for catalog or index discovery; filters are never SQL fragments."""

    path_prefix: str | None = None
    provider: str | None = None
    only_unclassified: bool = False
    limit: int = 100_000
    terms: tuple[str, ...] = ()

    def __post_init__(self):
        if not 1 <= self.limit <= 10_000_000:
            raise ValueError("Query limit out of bounds")


class CatalogIndex(Protocol):
    """Compatible read-only interface shared by PostgreSQL and Parquet inventories."""

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]: ...


def normalize_record(row: Mapping[str, Any], mapping: Mapping[str, str] | None = None) -> dict:
    """Map source-specific column names and parse explicitly supplied metadata JSON."""
    mapping = mapping or {}
    result = {
        field: row.get(mapping.get(field, field))
        for field in (
            "uri",
            "path",
            "size",
            "sha256",
            "version_id",
            "kind",
            "archive_uri",
            "record_pointer",
            "metadata",
        )
    }
    if isinstance(result["metadata"], str):
        result["metadata"] = json.loads(result["metadata"])
    if result["metadata"] is None:
        result["metadata"] = {}
    return result


def filter_row(row: InventoryRow, query: CatalogQuery) -> bool:
    """Apply generic filters consistently when remote index cannot push them down."""
    if query.path_prefix and not row.path.startswith(query.path_prefix):
        return False
    if query.provider and row.metadata.get("provider") != query.provider:
        return False
    if query.only_unclassified and row.metadata.get("classification_status") not in (
        None,
        "",
        "unknown",
        "unclassified",
    ):
        return False
    if query.terms and not all(
        term.lower() in (row.path + " " + str(row.metadata)).lower() for term in query.terms
    ):
        return False
    return True


class MemoryIndex:
    """Test/sample connector over already indexed normalized source occurrences."""

    def __init__(self, rows: Iterable[InventoryRow]):
        self.rows = list(rows)

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]:
        """Yield source occurrences without erasing duplicates or changing provenance."""
        count = 0
        for row in self.rows:
            if filter_row(row, query):
                yield row
                count += 1
                if count >= query.limit:
                    break


class ParquetIndex:
    """Read an existing Parquet inventory (or directory) via PyArrow dataset."""

    def __init__(self, path: str | Path, *, column_map: Mapping[str, str] | None = None):
        self.path = Path(path)
        self.column_map = column_map

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]:
        """Read metadata; does not open the underlying source files."""
        try:
            import pyarrow.dataset as ds
        except ImportError as exc:
            raise RuntimeError("Install the required pyarrow dependency to read Parquet") from exc
        dataset = ds.dataset(str(self.path), format="parquet")
        fields = set(dataset.schema.names)
        required = {self.column_map.get(k, k) if self.column_map else k for k in ("uri", "path")}
        if not required <= fields:
            raise ValueError("Parquet index lacks URI and path columns; configure column_map")
        count = 0
        for batch in dataset.to_batches(batch_size=1024):
            records = [normalize_record(rec, self.column_map) for rec in batch.to_pylist()]
            for row in inventory_from_records(records):
                if filter_row(row, query):
                    yield row
                    count += 1
                    if count >= query.limit:
                        return


class PostgresIndex:
    """Execute one preapproved, read-only query over the existing PG catalog.

    Configure SQL to SELECT aliases uri,path,size,sha256,version_id,metadata,
    and optionally kind/archive_uri/record_pointer. This avoids assuming the
    active/raw historical table column names match a new integration.
    """

    def __init__(self, *, dsn: str, sql: str, column_map: Mapping[str, str] | None = None):
        clean = sql.strip()
        if (
            not clean.lower().startswith("select ")
            or ";" in clean
            or "--" in clean
            or "/*" in clean
        ):
            raise ValueError("SQL must be a single read-only SELECT without comments/semicolons")
        self.dsn = dsn
        self.sql = clean
        self.column_map = column_map

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]:
        """Use a PostgreSQL read-only transaction; filter bounded normalized results."""
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("Install container-studio-buildkit[pg]") from exc
        # Query already bounded at caller, but use a cursor for streaming. SQL must be trusted.
        emitted = 0
        with psycopg.connect(self.dsn, autocommit=False, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL statement_timeout = '60s'")
                with conn.cursor(name="vault_discovery") as records:
                    records.execute(self.sql)
                    while chunk := records.fetchmany(1024):
                        for rec in chunk:
                            for row in inventory_from_records(
                                [normalize_record(rec, self.column_map)]
                            ):
                                if filter_row(row, query):
                                    yield row
                                    emitted += 1
                                    if emitted >= query.limit:
                                        return
            conn.rollback()


class CombinedIndex:
    """Union read-only connectors while retaining every distinct occurrence."""

    def __init__(self, *indexes: CatalogIndex):
        self.indexes = indexes

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]:
        """Retain source/version identity; avoid only exact repeated discovery rows."""
        seen: set[tuple[str, str, str | None, str | None]] = set()
        count = 0
        for index in self.indexes:
            for row in index.scan(query):
                ident = (row.uri, row.path, row.version_id, row.record_pointer)
                if ident in seen:
                    continue
                seen.add(ident)
                yield row
                count += 1
                if count >= query.limit:
                    return


class DuckDBIndex:
    """Read an existing Parquet inventory through DuckDB (optional dependency).

    All SQL identifiers are static; file path is parameter bound. Does not create
    a separate catalog or write to PG, SurrealDB, or the source directory.
    """

    def __init__(self, parquet_path: str | Path):
        self.parquet_path = str(parquet_path)

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]:
        try:
            import duckdb
        except ImportError as exc:
            raise RuntimeError("Install container-studio[analytics]") from exc
        con = duckdb.connect(":memory:")
        try:
            cursor = con.execute(
                "SELECT uri, path, size, sha256, version_id, kind, archive_uri, record_pointer, metadata_json FROM read_parquet(?)",
                [self.parquet_path],
            )
            count = 0
            while batch := cursor.fetchmany(1000):
                for values in batch:
                    d = dict(
                        zip(
                            [
                                "uri",
                                "path",
                                "size",
                                "sha256",
                                "version_id",
                                "kind",
                                "archive_uri",
                                "record_pointer",
                                "metadata_json",
                            ],
                            values,
                        )
                    )
                    d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
                    for row in inventory_from_records([d]):
                        if filter_row(row, query):
                            yield row
                            count += 1
                            if count >= query.limit:
                                return
        finally:
            con.close()
