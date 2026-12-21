"""Import native inventory and publish a replacement Holdings Elasticsearch generation."""

import argparse
import gzip
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from itertools import batched
from pathlib import Path

from .catalog import HoldingsCatalog, _json, _rows, attach
from .elastic import Elasticsearch, _index_name
from .elastic_projection import project_batch
from holdings_http import SearchError, recorded_filestash_binding
from holdings_provider import resolve_current


def read_inventory(path):
    open_inventory = gzip.open if path.suffix == ".gz" else open
    with open_inventory(path, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("kind") == "summary":
                if source.read(1):
                    raise ValueError("Unexpected data after the inventory summary")
                return
            if row.get("kind") != "file" or not all(row.get(key) for key in (
                "provider", "account", "root", "native_id", "native_version", "locator", "observed_at"
            )):
                raise ValueError("Inventory contains a file without an exact locator and version")
            yield row
    raise ValueError("The inventory is missing its completion or partial-scan summary")


def rows_for_import(catalog, path):
    for page in batched(read_inventory(path), 500):
        current_sql = catalog.current_sql.format(restriction="WHERE native_id IN (SELECT unnest(?::VARCHAR[]))")
        current = {}
        for row in _rows(catalog.connection.execute(current_sql, [[item["native_id"] for item in page]])):
            key = tuple(row[k] for k in ("provider", "account", "root", "native_id"))
            if key in current:
                raise ValueError("The catalog has multiple current occurrences for one native identity")
            current[key] = row
        for item in page:
            key = tuple(item[k] for k in ("provider", "account", "root", "native_id"))
            prior = current.get(key)
            if prior and all(prior[k] == item[k] for k in ("native_version", "locator", "size", "digests")):
                continue
            occurrence = prior["occurrence_id"] if prior else hashlib.sha256(_json(key).encode()).hexdigest()
            snapshot = item["observed_at"]
            yield {**item, "occurrence_id": occurrence, "availability": "available",
                   "source_dataset": "native_holdings_inventory", "source_version": snapshot,
                   "source_row": item["native_id"], "source_ref": {
                       "provider": item["provider"], "account": item["account"], "root": item["root"],
                       "native_id": item["native_id"], "version": item["native_version"],
                       "locator": item["locator"], "observed_at": snapshot,
                   }}


def unavailable_observation(catalog, item):
    """Record a fresh provider miss against the same authorized occurrence version."""
    scope = tuple(item[key] for key in ("provider", "account", "root"))
    prior = catalog.resolve_native(*scope, item["native_id"], roots=[scope])
    if (prior["native_version"] != item["native_version"] or prior["locator"] != item["locator"]
            or prior["availability"] != "available"):
        return None
    try:
        resolve_current(prior, roots=[scope])
    except SearchError as error:
        if error.code != "not_found":
            raise
    else:
        return None
    observed_at = datetime.now(timezone.utc).isoformat()
    return {**prior, "availability": "unavailable", "observed_at": observed_at,
            "source_dataset": "native_holdings_availability", "source_version": observed_at,
            "source_row": prior["observation_id"],
            "source_ref": {"observation_id": prior["observation_id"], "provider_status": "not_found"}}


def stage(catalog, index, bindings_file):
    reader = Elasticsearch.from_env()
    previous = reader.resolve_alias()
    sql = catalog.current_sql.format(restriction="")
    cursor = catalog.connection.execute(f"""
        SELECT occurrence_id, observation_id, provider, account, root, native_id, availability, locator, quality
        FROM ({sql}) AS current WHERE native_id IS NOT NULL AND native_version IS NOT NULL
        AND locator IS NOT NULL AND locator != '' AND availability = 'available'
        AND 1 = (SELECT count(DISTINCT lower(d.value->>'value')) FROM json_each(current.digests) AS d
                 WHERE d.value->>'algorithm' = 'sha256' AND d.value->>'scope' = 'full'
                 AND regexp_full_match(d.value->>'value', '[A-Fa-f0-9]{{64}}')) ORDER BY occurrence_id
    """)
    columns = [field[0] for field in cursor.description]
    expected = 0
    indexed_scopes = Counter()
    omitted_scopes = Counter()
    while values := cursor.fetchmany(250):
        rows = [dict(zip(columns, value, strict=True)) for value in values]
        openable = []
        for row in rows:
            binding = recorded_filestash_binding(row, bindings_file)
            scope = "/".join(row[key] for key in ("provider", "account", "root"))
            if binding.get("profile") and binding.get("key"):
                openable.append(row)
                indexed_scopes[scope] += 1
            else:
                omitted_scopes[scope] += 1
        rows = openable
        if not rows:
            continue
        existing = reader.request("POST", f"/{previous}/_mget", {"docs": [
            {"_id": row["occurrence_id"], "_source": ["observation_id", "body", "coordinates"]} for row in rows
        ]})["docs"]
        if [item.get("_id") for item in existing] != [row["occurrence_id"] for row in rows] or any(
            "error" in item or type(item.get("found")) is not bool for item in existing
        ):
            raise ValueError("The active generation did not account for the requested documents")
        documents = []
        for row, hit in zip(rows, existing, strict=True):
            old = hit.get("_source", {})
            body = old.get("body") if old.get("observation_id") == row["observation_id"] else None
            documents.append((row, body, old.get("coordinates") if body is not None else None))
        project_batch(index, documents)
        expected += len(rows)
    actual = Elasticsearch.from_env(writer=True).request("GET", f"/{index}/_count")["count"]
    if expected != actual:
        raise ValueError(f"Staged generation count differs from current catalog ({actual} versus {expected})")
    return {"candidate": index, "current": previous, "current_occurrences": expected,
            "indexed_scopes": dict(indexed_scopes), "omitted_scopes": dict(omitted_scopes)}


def main():
    import duckdb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, action="append", default=[])
    parser.add_argument("--recheck-unavailable", type=Path, help="Recheck exact missing pins against their registered provider")
    parser.add_argument("--candidate", required=True)
    args = parser.parse_args()
    candidate = _index_name(args.candidate)
    connection = duckdb.connect(config={"memory_limit": os.environ["DUCKDB_ELT_MEMORY_LIMIT"], "threads": 1})
    attach(connection, Path(os.environ["HOLDINGS_POSTGRES_WRITER_DSN_FILE"]).read_text().strip(),
           data_path=os.environ["HOLDINGS_CURRENT_DATA_PATH"], metadata_schema=os.environ["HOLDINGS_METADATA_SCHEMA"],
           override_data_path=True, read_only=False)
    catalog = HoldingsCatalog(connection, os.environ["HOLDINGS_INDEX_PATH"], excluded_qualities=(),
                              relation=os.environ["HOLDINGS_CURRENT_RELATION"])
    for path in args.inventory:
        # Read the final receipt before starting any catalog writes from this file.
        total = sum(1 for _ in read_inventory(path))
        inserted = sum(catalog.import_observations(batch)["inserted"]
                       for batch in batched(rows_for_import(catalog, path), 500))
        print(json.dumps({"inventory_files": total, "new_observations": inserted}), flush=True)
    if args.recheck_unavailable:
        items = list(read_inventory(args.recheck_unavailable))
        observations = [row for item in items if (row := unavailable_observation(catalog, item))]
        if observations:
            inserted = catalog.import_observations(observations)["inserted"]
            print(json.dumps({"confirmed_unavailable": inserted}), flush=True)
    print(json.dumps(stage(catalog, candidate, os.environ["HOLDINGS_RESOLVER_BINDINGS_FILE"])), flush=True)


if __name__ == "__main__":
    main()
