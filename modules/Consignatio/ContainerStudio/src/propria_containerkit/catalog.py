"""Pluggable existing catalog/index readers; no implicit re-ingestion or new authority.

Adapters map *existing* PostgreSQL, Parquet, and SuperIndex rows to source-pinned
InventoryRow objects. This module does not connect to a live Propria deployment unless
explicitly configured by its operator.

Byline: Claude Code · Opus 5.5 · 2026-11-12 (B2 prefix consignatio/ -> archive/).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping, Protocol

from .inventory import inventory_from_records
from .models import InventoryRow


def _workbench_api_base() -> str:
    """Return the Workbench API base URL. Defaults to the tailnet deployment."""
    return os.environ.get("WORKBENCH_API_BASE", "https://workbench.tilapia-skilift.ts.net").rstrip(
        "/"
    )


class WorkbenchSearchClient:
    """Call the platform's one search module (Unity index) at the Platform API's ``/v1/search`` routes.

    Matt, 2026-11-16: one search module, shared ("Everybody can call it"). ``/v1/*`` is the Platform API's tailnet
    surface with no identity check, so Container Studio needs no Workbench login (the ``/api/intake/discovery/*``
    routes it called before answered 403 without one). Base URL: ``WORKBENCH_API_BASE`` (the same app).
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
        self, sha1: str | None = None, md5: str | None = None, limit: int = 200
    ) -> list[dict]:
        """Return every recorded copy of one content by hash (the rows of GET /v1/search/copies)."""
        if not sha1 and not md5:
            raise ValueError("Pass sha1 or md5")
        params = {"limit": limit}
        if sha1:
            params["sha1"] = sha1
        if md5:
            params["md5"] = md5
        return list(self._get("/v1/search/copies", params).get("items") or [])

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
    """Compatible read-only interface shared by PostgreSQL, Parquet and SuperIndex."""

    def find_name_prefix(self, prefix: str, *, limit: int = 500) -> list[dict]:
        """Every current object in the bucket whose file name starts with ``prefix`` (case-insensitive).

        Used to find all parts of a Takeout multipart export (``takeout-<timestamp>-``) wherever they
        sit. Output: [{key, size, object_version_id, sha1}]. One read-only query over the whole bucket.
        """
        import psycopg
        from psycopg.rows import dict_row

        if not prefix or "/" in prefix:
            raise ValueError("a bare file name prefix is required")
        pattern = "%/" + self._like(prefix.lower()) + "%"
        with psycopg.connect(self.dsn, autocommit=True, row_factory=dict_row) as conn:
            rows = list(
                conn.execute(
                    self.NAME_SQL, {"bucket": self.bucket, "pattern": pattern, "limit": limit}
                )
            )
        return [
            r
            for r in rows
            if "/" not in r["key"].rsplit("/", 1)[-1]
            and r["key"].rsplit("/", 1)[-1].lower().startswith(prefix.lower())
        ]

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


class SuperIndexAdapter:
    """User-supplied callable bridge to an existing SuperIndex MCP/HTTP lookup.

    The connector has no hidden credentials or assumed remote operation name.
    Its fetcher receives plain filter values and returns *observed* records using
    canonical mapping or a column_map. Integrate it later at the current gateway.
    """

    def __init__(
        self,
        fetcher: Callable[[dict[str, Any]], Iterable[Mapping[str, Any]]],
        *,
        column_map: Mapping[str, str] | None = None,
    ):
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


class SuperindexCatalog:
    """Read one prefix of the live Superindex (``si.si_catalog_current`` on casebible-pg), read only.

    Inputs: a read-only DSN, the bucket and the key prefix to scan (default: the ``vault/v1``
    origin, plan D3), and a page size. Output: one InventoryRow per current object, with its
    path relative to the prefix, ``b2://bucket/key`` URI, pinned B2 version ID, and the catalog's
    own SHA-1/MD5, size and modtime in metadata. Effects: keyset-paged SELECTs in a read-only
    transaction; no object bytes are read. Choose it for catalog-first discovery (plan C2): it
    proposes containers from what the Superindex already knows before any B2 read.
    The table keeps keys in byte order, so the prefix range and paging are exact.
    """

    SQL = (
        "SELECT key, size, modtime::text AS modtime, sha1, md5, object_version_id"
        " FROM si.si_catalog_current"
        " WHERE bucket = %(bucket)s AND key >= %(lo)s AND key < %(hi)s AND key > %(after)s"
        " ORDER BY key LIMIT %(page)s"
    )

    def __init__(
        self,
        *,
        dsn: str,
        bucket: str = "salem-data",
        key_prefix: str = "archive/vault/v1/",
        page: int = 5000,
    ):
        if not key_prefix.endswith("/"):
            raise ValueError("key_prefix must end with /")
        if not 1 <= page <= 50_000:
            raise ValueError("page out of bounds")
        self.dsn, self.bucket, self.key_prefix, self.page = dsn, bucket, key_prefix, page

    @staticmethod
    def upper_bound(prefix: str) -> str:
        """The first byte-order string past every key starting with ``prefix``."""
        return prefix[:-1] + chr(ord(prefix[-1]) + 1)

    def records(self, rows: Iterable[Mapping[str, Any]]) -> list[dict]:
        """Map Superindex rows to inventory records (relative path, b2 URI, pinned version)."""
        out = []
        for r in rows:
            key = r["key"]
            out.append(
                {
                    "uri": f"b2://{self.bucket}/{key}",
                    "path": key[len(self.key_prefix) :],
                    "size": r.get("size"),
                    "sha256": None,
                    "version_id": r.get("object_version_id"),
                    "kind": "file",
                    "metadata": {
                        "source": "superindex",
                        "provider": "b2",
                        "bucket": self.bucket,
                        "key": key,
                        "sha1": r.get("sha1"),
                        "md5": r.get("md5"),
                        "modtime": r.get("modtime"),
                    },
                }
            )
        return out

    NAME_SQL = (
        "SELECT key, size, object_version_id, sha1 FROM si.si_catalog_current"
        " WHERE bucket = %(bucket)s AND lower(key COLLATE \"default\") LIKE %(pattern)s ESCAPE '\\'"
        " ORDER BY key LIMIT %(limit)s"
    )

    @staticmethod
    def _like(text: str) -> str:
        return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    def find_name(self, name: str, *, limit: int = 20) -> list[dict]:
        """Every current object in the bucket whose file name is ``name`` (case-insensitive).

        Inputs: a bare file name. Output: [{key, size, object_version_id, sha1}], at most
        ``limit``. Effects: one indexed read-only query; the whole bucket is searched, not just
        this reader's prefix, so pieces moved elsewhere (including into the Case Vault) are found.
        """
        import psycopg
        from psycopg.rows import dict_row

        if not name or "/" in name:
            raise ValueError("a bare file name is required")
        pattern = "%/" + self._like(name.lower())
        with psycopg.connect(self.dsn, autocommit=True, row_factory=dict_row) as conn:
            return list(
                conn.execute(
                    self.NAME_SQL, {"bucket": self.bucket, "pattern": pattern, "limit": limit}
                )
            )

    TAKEOUT_SQL = (
        "SELECT key, size, modtime::text AS modtime, sha1, md5, object_version_id FROM si.si_catalog_current"
        " WHERE bucket = %(bucket)s AND key >= %(lo)s AND key < %(hi)s"
        " AND lower(key COLLATE \"default\") LIKE '%%/takeout-%%' ORDER BY key LIMIT %(limit)s"
    )

    def takeout_parts(self, *, limit: int = 20_000) -> list[dict]:
        """Every current object under this reader's prefix whose file name starts with ``takeout-``.

        Output: [{key, size, modtime, sha1, md5, object_version_id}]; the caller keeps the names that match
        the Takeout part pattern. One read-only query over the prefix range; no object bytes are read.
        Raises RuntimeError when the limit is reached, so a census is never silently partial.
        """
        import psycopg
        from psycopg.rows import dict_row

        params = {
            "bucket": self.bucket,
            "lo": self.key_prefix,
            "hi": self.upper_bound(self.key_prefix),
            "limit": limit,
        }
        with psycopg.connect(self.dsn, autocommit=True, row_factory=dict_row) as conn:
            rows = list(conn.execute(self.TAKEOUT_SQL, params))
        if len(rows) >= limit:
            raise RuntimeError(
                f"More than {limit} takeout-* objects under {self.key_prefix}; raise the limit"
            )
        return rows

    SMS_BACKUP_SQL = (
        "SELECT key, size, modtime::text AS modtime, sha1, md5, object_version_id FROM si.si_catalog_current"
        " WHERE bucket = %(bucket)s AND key >= %(lo)s AND key < %(hi)s"
        " AND lower(key COLLATE \"default\") ~ ('(^|/)(sms|calls)-[0-9]{8,}[^/]*\\.xml(\\.derived/.*|-drive-comments\\.html)?$'"
        " || '|(^|/)(sms|calls)(_[a-z0-9]+)*\\.(js|css|xsl)$')"
        " ORDER BY key LIMIT %(limit)s"
    )
    # The second alternative and ``-drive-comments.html`` (task studio, Claude Code · Opus 5.5 · 2026-11-16): the
    # backup app's resource files and each backup's Drive comments export, so the person-set route can flag them
    # (``sms_sets.propose_person``, ``resources.py``). The census reads only names matching ``sms_sets.NAME``.

    def sms_backups(self, *, limit: int = 50_000) -> list[dict]:
        """Every SMS Backup & Restore file (``sms-<stamp>*.xml``, ``calls-<stamp>*.xml``) under this reader's prefix,
        plus the engine's ``<xml>.derived/`` output beside each one.

        Output: [{key, size, modtime, sha1, md5, object_version_id}]. One read-only query over the prefix range; no
        object bytes are read. Raises RuntimeError when the limit is reached, so a census is never silently partial.
        Byline: Claude Code · Opus 5.5 · 2026-11-05 (owner 22:21 EST: one SMS container per person).
        """
        import psycopg
        from psycopg.rows import dict_row

        params = {
            "bucket": self.bucket,
            "lo": self.key_prefix,
            "hi": self.upper_bound(self.key_prefix),
            "limit": limit,
        }
        with psycopg.connect(self.dsn, autocommit=True, row_factory=dict_row) as conn:
            rows = list(conn.execute(self.SMS_BACKUP_SQL, params))
        if len(rows) >= limit:
            raise RuntimeError(
                f"More than {limit} SMS Backup & Restore objects under {self.key_prefix}; raise the limit"
            )
        return rows

    def scan(self, query: CatalogQuery) -> Iterator[InventoryRow]:
        """Page through the prefix by key; never claims the listing is newer than its inventory."""
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("Install container-studio-buildkit[pg]") from exc
        params = {
            "bucket": self.bucket,
            "lo": self.key_prefix,
            "hi": self.upper_bound(self.key_prefix),
            "after": "",
            "page": self.page,
        }
        emitted = 0
        with psycopg.connect(self.dsn, autocommit=False, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL statement_timeout = '60s'")
                while True:
                    cur.execute(self.SQL, params)
                    chunk = cur.fetchall()
                    if not chunk:
                        break
                    for row in inventory_from_records(self.records(chunk)):
                        if row.path and filter_row(row, query):
                            yield row
                            emitted += 1
                            if emitted >= query.limit:
                                conn.rollback()
                                return
                    params["after"] = chunk[-1]["key"]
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
