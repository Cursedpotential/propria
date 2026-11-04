"""Pluggable existing catalog/index readers; no implicit re-ingestion or new authority.

Adapters map *existing* PostgreSQL, Parquet, and SuperIndex rows to source-pinned
InventoryRow objects. This module does not connect to a live Propria deployment unless
explicitly configured by its operator.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Protocol

from .inventory import inventory_from_records
from .models import InventoryRow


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
    """Compatible read-only interface shared by PostgreSQL, Parquet and SuperIndex."""

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]: ...


def normalize_record(row: Mapping[str, Any], mapping: Mapping[str, str] | None = None) -> dict:
    """Map source-specific column names and parse explicitly supplied metadata JSON."""
    mapping = mapping or {}
    result = {field: row.get(mapping.get(field, field)) for field in (
        "uri", "path", "size", "sha256", "version_id", "kind", "archive_uri", "record_pointer", "metadata")}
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
    if query.only_unclassified and row.metadata.get("classification_status") not in (None, "", "unknown", "unclassified"):
        return False
    if query.terms and not all(term.lower() in (row.path + " " + str(row.metadata)).lower() for term in query.terms):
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
        if not clean.lower().startswith("select ") or ";" in clean or "--" in clean or "/*" in clean:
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
                            for row in inventory_from_records([normalize_record(rec, self.column_map)]):
                                if filter_row(row, query):
                                    yield row
                                    emitted += 1
                                    if emitted >= query.limit:
                                        return
            conn.rollback()


class SuperIndexAdapter:
    """User-supplied callable bridge to an existing SuperIndex MCP/HTTP lookup.

    The connector has no hidden credentials or assumed remote operation name.
    Its fetcher receives plain filter values and returns *observed* records using
    canonical mapping or a column_map. Integrate it later at the current gateway.
    """

    def __init__(self, fetcher: Callable[[dict[str, Any]], Iterable[Mapping[str, Any]]],
                 *, column_map: Mapping[str, str] | None = None):
        self.fetcher = fetcher
        self.column_map = column_map

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]:
        """Forward bounded filters; never claim the remote index is exhaustive."""
        request = {
            "path_prefix": query.path_prefix,
            "provider": query.provider,
            "only_unclassified": query.only_unclassified,
            "terms": list(query.terms),
            "limit": query.limit,
        }
        emitted = 0
        for record in self.fetcher(request):
            for row in inventory_from_records([normalize_record(record, self.column_map)]):
                if filter_row(row, query):
                    yield row
                    emitted += 1
                    if emitted >= query.limit:
                        return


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
    def __init__(self,parquet_path:str|Path):
        self.parquet_path=str(parquet_path)

    def scan(self,query:CatalogQuery)->Iterator[InventoryRow]:
        try:import duckdb
        except ImportError as exc:raise RuntimeError('Install container-studio[analytics]') from exc
        con=duckdb.connect(':memory:')
        try:
            cursor=con.execute("SELECT uri, path, size, sha256, version_id, kind, archive_uri, record_pointer, metadata_json FROM read_parquet(?)",[self.parquet_path])
            count=0
            while batch:=cursor.fetchmany(1000):
                for values in batch:
                    d=dict(zip(['uri','path','size','sha256','version_id','kind','archive_uri','record_pointer','metadata_json'],values))
                    d['metadata']=json.loads(d.pop('metadata_json') or '{}')
                    for row in inventory_from_records([d]):
                        if filter_row(row,query):
                            yield row
                            count+=1
                            if count>=query.limit:return
        finally:con.close()
