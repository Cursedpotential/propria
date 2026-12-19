"""DuckLake occurrence observations and scoped DuckDB reconciliation."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

TABLE = "holdings.main.occurrence_observations"
COLUMNS = {
    "observation_id": "VARCHAR NOT NULL", "occurrence_id": "VARCHAR NOT NULL",
    "provider": "VARCHAR", "account": "VARCHAR", "root": "VARCHAR",
    "native_id": "VARCHAR", "native_version": "VARCHAR", "locator": "VARCHAR",
    "observed_at": "TIMESTAMPTZ NOT NULL", "availability": "VARCHAR NOT NULL",
    "content_id": "VARCHAR", "size": "UBIGINT", "quality": "VARCHAR",
    "source_dataset": "VARCHAR NOT NULL", "source_version": "VARCHAR NOT NULL",
    "source_row": "VARCHAR NOT NULL", "source_ref": "JSON NOT NULL",
    "digests": "JSON NOT NULL", "aliases": "JSON NOT NULL", "memberships": "JSON NOT NULL",
    "quality_evidence": "JSON",
}
JSON_FIELDS = tuple(field for field, definition in COLUMNS.items() if definition.startswith("JSON"))
STRONG_DIGESTS = {"sha256": 64, "sha512": 128, "blake3": 64}


class HoldingsError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _literal(value):
    return "'" + value.replace("'", "''") + "'"


def attach(connection, postgres_dsn, *, data_path=None, metadata_schema=None, read_only=True,
           override_data_path=False):
    """Attach managed PostgreSQL metadata with an optional connection-only data path."""
    if not postgres_dsn:
        raise ValueError("Holdings PostgreSQL connection is required")
    if override_data_path and not data_path:
        raise ValueError("A data path is required when overriding the catalog path")
    options = ["AUTOMATIC_MIGRATION false"]
    if read_only or override_data_path:
        options.append("CREATE_IF_NOT_EXISTS false")
    options.append("READ_ONLY" if read_only else "DATA_INLINING_ROW_LIMIT 0")
    if data_path:
        options.append("DATA_PATH " + _literal(data_path))
        options.append("OVERRIDE_DATA_PATH " + ("true" if override_data_path else "false"))
    if metadata_schema:
        options.append("METADATA_SCHEMA " + _literal(metadata_schema))
    try:
        connection.execute("LOAD ducklake")
        connection.execute("LOAD postgres")
        connection.execute(
            "ATTACH " + _literal("ducklake:postgres:" + postgres_dsn)
            + " AS holdings (" + ", ".join(options) + ")"
        )
    except Exception:
        raise HoldingsError("unavailable", "Holdings DuckLake attachment failed") from None


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _observation(row):
    required = ("occurrence_id", "source_dataset", "source_version", "source_row", "observed_at")
    if any(not isinstance(row.get(key), str) or not row[key] for key in required):
        raise ValueError("Occurrence and immutable source provenance are required")
    if not isinstance(row.get("source_ref"), dict) or not row["source_ref"]:
        raise ValueError("The original source reference is required")
    observed = datetime.fromisoformat(row["observed_at"])
    if observed.utcoffset() is None:
        raise ValueError("Occurrence observation time requires an explicit offset")
    size = row.get("size")
    if size is not None and (type(size) is not int or not 0 <= size < 2**64):
        raise ValueError("Byte length must be a nonnegative integer")
    result = {field: row.get(field) for field in COLUMNS}
    for field in ("digests", "aliases", "memberships"):
        result[field] = row.get(field, [])
        if not isinstance(result[field], list):
            raise ValueError(f"{field} requires an array")
    result["observed_at"] = observed.astimezone(timezone.utc).isoformat()
    result["availability"] = row.get("availability", "unknown")
    if any(
        result[field] is not None and not isinstance(result[field], str)
        for field, definition in COLUMNS.items() if definition.startswith("VARCHAR")
    ) or not result["availability"]:
        raise ValueError("Occurrence identifiers and labels must be strings")
    result["observation_id"] = hashlib.sha256(
        _json([result[key] for key in required[:4]]).encode()
    ).hexdigest()
    return result


def _scope(roots):
    values = [tuple(root) for root in roots]
    if any(len(root) != 3 or not all(isinstance(value, str) and value for value in root) for root in values):
        raise ValueError("Authorized roots require provider, account and root registration keys")
    values = sorted(set(values))
    if not values:
        return "false", []
    clauses = ["(provider = ? AND account = ? AND root = ?)"] * len(values)
    return "(" + " OR ".join(clauses) + ")", [value for root in values for value in root]


def _rows(result):
    names = [column[0] for column in result.description]
    rows = []
    for values in result.fetchall():
        row = dict(zip(names, values))
        for field in JSON_FIELDS:
            if row.get(field) is not None:
                row[field] = json.loads(row[field])
        if isinstance(row.get("observed_at"), datetime):
            row["observed_at"] = row["observed_at"].astimezone(timezone.utc).isoformat()
        rows.append(row)
    return rows


def _current(relation):
    return f"""
        SELECT * FROM {relation} {{restriction}}
        QUALIFY row_number() OVER (
            PARTITION BY occurrence_id ORDER BY observed_at DESC, observation_id DESC
        ) = 1
    """


CURRENT = _current(TABLE)


class HoldingsCatalog:
    """Use one owner instance per runtime. The transport supplies authorized registered roots."""

    def __init__(self, connection, index_path, *, excluded_qualities, relation=TABLE):
        if not isinstance(relation, str) or not re.fullmatch(r"holdings\.main\.[a-z_][a-z0-9_]*", relation):
            raise ValueError("Holdings relation must name a table in the attached catalog's main schema")
        self.connection = connection
        self.relation = relation
        self.current_sql = _current(relation)
        self.index_path = Path(index_path)
        self.excluded_qualities = frozenset(excluded_qualities)
        self.lock = RLock()

    def initialize(self):
        """Provision only in the assigned DuckLake catalog, by the catalog writer."""
        definition = ", ".join(f"{field} {sql_type}" for field, sql_type in COLUMNS.items())
        with self.lock:
            self.connection.execute(f"CREATE TABLE IF NOT EXISTS {self.relation} ({definition})")

    def import_observations(self, observations):
        """Append bounded source observations. Exact replay is a no-op; changed source rows conflict."""
        records = {}
        for item in observations:
            row = _observation(item)
            key = row["observation_id"]
            if key in records and _json(records[key]) != _json(row):
                raise HoldingsError("conflict", "Conflicting evidence for the same source observation")
            records[key] = row
        if not records:
            return {"inserted": 0, "replayed": 0, "observation_ids": []}
        keys = list(records)
        with self.lock:
            self.connection.execute("BEGIN")
            try:
                existing = _rows(self.connection.execute(
                    f"SELECT * FROM {self.relation} WHERE observation_id IN (SELECT unnest(?::VARCHAR[]))",
                    [keys],
                ))
                for item in existing:
                    if _json(item) != _json(records.pop(item["observation_id"])):
                        raise HoldingsError("conflict", "Stored evidence differs from the immutable source row")
                if records:
                    fields = ", ".join(COLUMNS)
                    structure = [{field: sql_type.split()[0] for field, sql_type in COLUMNS.items()}]
                    self.connection.execute(
                        f"INSERT INTO {self.relation} ({fields}) "
                        "SELECT unnest(from_json_strict(?::JSON, ?), recursive := true)",
                        [_json(list(records.values())), json.dumps(structure)],
                    )
                self.connection.execute("COMMIT")
            except Exception:
                self.connection.execute("ROLLBACK")
                raise
        return {"inserted": len(records), "replayed": len(existing), "observation_ids": keys}

    def metadata(self, occurrence_id, *, roots, observation_id=None):
        allowed, params = _scope(roots)
        source = self.relation if observation_id is not None else f"({self.current_sql.format(restriction='')})"
        exact = " AND observation_id = ?" if observation_id is not None else ""
        values = [occurrence_id, *([observation_id] if observation_id is not None else []), *params]
        with self.lock:
            rows = _rows(self.connection.execute(
                f"SELECT * FROM {source} WHERE occurrence_id = ?{exact} AND {allowed}", values
            ))
        if not rows:
            raise HoldingsError("not_found", "Occurrence is unavailable in this scope")
        return rows[0]

    def resolve_native(self, provider, account, root, native_id, *, roots, version=None):
        """Resolve a provider identity without falling back to a same-name object."""
        allowed, params = _scope(roots)
        source = f"({self.current_sql.format(restriction='')})" if version is None else self.relation
        exact = " AND native_version = ?" if version is not None else ""
        version_params = [] if version is None else [version]
        with self.lock:
            rows = _rows(self.connection.execute(f"""
                SELECT * FROM {source}
                WHERE provider = ? AND account = ? AND root = ? AND native_id = ?{exact} AND {allowed}
                QUALIFY row_number() OVER (
                    PARTITION BY occurrence_id ORDER BY observed_at DESC, observation_id DESC
                ) = 1
                LIMIT 2
            """, [provider, account, root, native_id, *version_params, *params]))
        if not rows:
            raise HoldingsError("not_found", "Native reference is unavailable in this scope")
        if len(rows) > 1:
            raise HoldingsError("ambiguous_identity", "Native reference has multiple catalog occurrences")
        return rows[0]

    def history(self, occurrence_id, *, roots):
        roots = tuple(roots)
        self.metadata(occurrence_id, roots=roots)
        allowed, params = _scope(roots)
        with self.lock:
            return _rows(self.connection.execute(
                f"SELECT * FROM {self.relation} WHERE occurrence_id = ? AND {allowed}"
                " ORDER BY observed_at DESC, observation_id DESC",
                [occurrence_id, *params],
            ))

    def duplicates(self, occurrence_id, *, roots):
        roots = tuple(roots)
        allowed, params = _scope(roots)
        with self.lock:
            target = self.metadata(occurrence_id, roots=roots)
            digest_rows = self.connection.execute(f"""
                WITH visible AS (
                    SELECT * FROM ({self.current_sql.format(restriction='')}) WHERE {allowed}
                ), evidence AS (
                    SELECT occurrence_id, size, lower(d.value->>'algorithm') AS algorithm,
                           lower(d.value->>'value') AS digest, d.value->>'scope' AS digest_scope,
                           d.value->>'sample_scheme' AS sample_scheme,
                           d.value->>'source' AS digest_source,
                           coalesce(try_cast(d.value->>'verified' AS BOOLEAN), false)
                               AND coalesce(d.value->>'source', '') <> '' AS verified
                    FROM visible, LATERAL json_each(visible.digests) AS d
                    WHERE size IS NOT NULL
                ), contradicted AS (
                    SELECT DISTINCT b.occurrence_id
                    FROM evidence a JOIN evidence b USING (size, algorithm, digest_scope)
                    WHERE a.occurrence_id = ? AND a.digest <> b.digest
                      AND a.digest_scope = 'full' AND a.verified AND b.verified
                      AND a.algorithm IN (SELECT unnest(?::VARCHAR[]))
                )
                SELECT DISTINCT b.occurrence_id, a.algorithm, a.digest_scope, a.digest,
                                a.verified AND b.verified, a.digest_source, b.digest_source
                FROM evidence a JOIN evidence b USING (size, algorithm, digest_scope, digest)
                WHERE a.occurrence_id = ? AND b.occurrence_id <> a.occurrence_id
                  AND a.digest_scope IN ('full', 'sampled') AND a.digest <> ''
                  AND (a.digest_scope = 'full' OR a.sample_scheme = b.sample_scheme)
                  AND b.occurrence_id NOT IN (SELECT occurrence_id FROM contradicted)
                ORDER BY b.occurrence_id, a.algorithm, a.digest_scope, a.digest
            """, [*params, target["occurrence_id"], list(STRONG_DIGESTS), target["occurrence_id"]]).fetchall()
            matches = {}
            for other, algorithm, scope, digest, verified, origin, comparison_origin in digest_rows:
                full_match = (
                    verified and scope == "full" and algorithm in STRONG_DIGESTS
                    and re.fullmatch(r"[0-9a-f]+", digest) is not None
                    and len(digest) == STRONG_DIGESTS[algorithm]
                )
                if other not in matches:
                    matches[other] = {
                        "occurrence": self.metadata(other, roots=roots),
                        "evidence": [],
                        "verified": False,
                    }
                match = matches[other]
                match["verified"] |= full_match
                match["evidence"].append({
                    "algorithm": algorithm, "scope": scope, "value": digest,
                    "source": origin, "comparison_source": comparison_origin, "verified": full_match,
                })
        return {
            "verified": [match for match in matches.values() if match["verified"]],
            "candidates": [match for match in matches.values() if not match["verified"]],
        }

    def copies(self, occurrence_id, *, roots):
        return [hit["occurrence"] for hit in self.duplicates(occurrence_id, roots=roots)["verified"]]

    def package_members(self, occurrence_id, *, observation_id, roots):
        """Read observed package members in the current exact anchor's authorized root."""
        with self.lock:
            anchor = self.metadata(occurrence_id, roots=roots)
            if anchor["observation_id"] != observation_id:
                raise HoldingsError("stale_version", "The package anchor is no longer current")
            packages = {item["package_id"] for item in anchor["memberships"] if item.get("package_id")}
            if len(packages) != 1:
                raise HoldingsError("invalid_package", "The anchor must identify one cataloged package")
            package_id = packages.pop()
            members = _rows(self.connection.execute(
                f"SELECT * FROM ({self.current_sql.format(restriction='')}) AS observed"
                " WHERE provider = ? AND account = ? AND root = ?"
                " AND EXISTS (SELECT 1 FROM json_each(observed.memberships) AS membership"
                " WHERE membership.value->>'package_id' = ?) ORDER BY occurrence_id LIMIT 257",
                [anchor["provider"], anchor["account"], anchor["root"], package_id],
            ))
        if len(members) > 256:
            raise HoldingsError("invalid_package", "The preview exceeds the placement workflow's member limit")
        return {"package_id": package_id, "members": members}

    def search(self, query, *, roots, mode="both", quality="good", limit=50, cursor=None):
        from .lexical import search

        with self.lock:
            return search(self, query, roots=roots, mode=mode, quality=quality, limit=limit, cursor=cursor)

    def project(self, occurrence_id, *, roots, body=None, observation_id=None, source_coordinates=None):
        return self.project_batch([{
            "occurrence_id": occurrence_id, "observation_id": observation_id,
            "body": body, "source_coordinates": source_coordinates,
        }], roots=roots)

    def project_batch(self, results, *, roots):
        from .lexical import project_batch

        roots = tuple(roots)
        with self.lock:
            def documents():
                for result in results:
                    row = self.metadata(result["occurrence_id"], roots=roots)
                    if result["observation_id"] != row["observation_id"]:
                        raise HoldingsError("stale_version", "Index input must name the current exact observation")
                    yield row, result.get("body"), result.get("source_coordinates")

            return project_batch(self.index_path, documents())
