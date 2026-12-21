"""Synchronize authorized SurrealDB table metadata into the existing Marmot catalog."""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx

from server.analysis.surreal_client import AnalysisDBQueryError, load_analysis_db_config, query_sql_sync


IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ZONE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def origin(value):
    address = urlsplit(value)
    private_http = address.scheme == "http" and re.fullmatch(r"[A-Za-z0-9-]+", address.hostname or "")
    if (not (address.scheme == "https" or private_http) or not address.hostname or address.username is not None
            or address.path not in ("", "/") or address.query or address.fragment):
        raise ValueError("Use HTTPS or a private service address for the catalog connection")
    return value.rstrip("/")


def secret(path):
    value = Path(path).read_text(encoding="utf-8").strip()
    if not value:
        raise ValueError("A configured secret file is empty")
    return value


def surreal_info(connection, statements):
    replies = query_sql_sync(";\n".join(statements) + ";", config=connection)
    if len(replies) != len(statements) or any(not isinstance(reply, dict) for reply in replies):
        raise ValueError("SurrealDB did not return all requested schema metadata")
    return replies


def table_assets(scope):
    namespace, database, zone = (scope[key] for key in ("namespace", "database", "zone"))
    if not (IDENTIFIER.fullmatch(namespace) and IDENTIFIER.fullmatch(database) and ZONE.fullmatch(zone)):
        raise ValueError("Invalid configured SurrealDB scope or Marmot zone")
    connection = load_analysis_db_config(
        convention=scope.get("credential_convention"),
        default_namespace=namespace,
        default_database=database,
    )
    origin(connection.http_url)
    if (connection.namespace, connection.database) != (namespace, database):
        raise ValueError("The shared SurrealDB connection points to another scope")
    info, = surreal_info(connection, ["INFO FOR DB STRUCTURE"])
    tables = sorted(table["name"] for table in info["tables"])
    if any(not IDENTIFIER.fullmatch(name) for name in tables):
        raise ValueError("A discovered SurrealDB table name requires explicit identifier support")
    for start in range(0, len(tables), 20):
        names = tables[start:start + 20]
        descriptions = surreal_info(connection, [f"INFO FOR TABLE {name} STRUCTURE" for name in names])
        for name, description in zip(names, descriptions, strict=True):
            fields = {field["name"]: str(field.get("kind") or "any") for field in description["fields"]}
            qualified = f"{namespace}.{database}.{name}"
            asset = {
                "mrn": f"mrn://asset/table/surrealdb@{zone}/{qualified}",
                "name": qualified,
                "type": "table",
                "providers": ["surrealdb"],
                "metadata": {"namespace": namespace, "database": database, "table": name},
            }
            if fields:
                asset["schema"] = fields
            yield asset


def sync(config):
    marmot = config["marmot"]
    base = origin(marmot["url"])
    if marmot.get("api_key_file"):
        headers = {"X-API-Key": secret(marmot["api_key_file"])}
    else:
        headers = {"Authorization": "Bearer " + secret(marmot["access_token_file"])}
    with httpx.Client(follow_redirects=False, timeout=25, trust_env=False) as client:
        assets = [asset for scope in config["targets"] for asset in table_assets(scope)]
        if len({asset["mrn"] for asset in assets}) != len(assets):
            raise ValueError("The configured SurrealDB targets overlap")
        for asset in assets:
            response = client.get(base + "/api/v1/mrn/resolve", params={"mrn": asset["mrn"]}, headers=headers)
            if response.status_code != 404:
                response.raise_for_status()
                asset_id = quote(response.json()["id"], safe="")
                details = client.get(base + "/api/v1/assets/" + asset_id, headers=headers)
                details.raise_for_status()
                existing = details.json()
                asset["name"] = existing.get("name") or asset["name"]
                asset["metadata"] = {**(existing.get("metadata") or {}), **asset["metadata"]}
                if all(existing.get(key) == value for key, value in asset.items()):
                    continue
            response = client.put(base + "/api/v1/assets/by-mrn", headers=headers, json=asset)
            response.raise_for_status()
        return len(assets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    print(f"Published {sync(json.loads(args.config.read_text(encoding='utf-8')))} SurrealDB table assets")


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPStatusError as error:
        raise SystemExit(f"Catalog synchronization stopped at HTTP {error.response.status_code}") from None
    except httpx.RequestError as error:
        raise SystemExit(f"Catalog synchronization stopped: {type(error).__name__}") from None
    except AnalysisDBQueryError as error:
        raise SystemExit(f"SurrealDB schema read stopped (HTTP status {error.status_code})") from None
