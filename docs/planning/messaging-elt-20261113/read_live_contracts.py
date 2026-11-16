"""Read bounded live messaging metadata through the current Unity and Studio HTTP APIs.

Inputs: existing tailnet service addresses. Outputs: a JSON metadata receipt on stdout.
Effects: HTTP GET only, with no source content reads, scans, writes or processing starts.
Run inside the existing VPS devbox when verifying the messaging planning handoff.
"""

import json
import time
from urllib.error import HTTPError
from urllib.request import urlopen


def get_json(url):
    """Read one bounded JSON response and retain the HTTP status and elapsed time."""
    start = time.monotonic()
    try:
        with urlopen(url, timeout=20) as response:
            body = response.read(8 * 1024 * 1024 + 1)
            if len(body) > 8 * 1024 * 1024:
                raise ValueError("Metadata response exceeded the 8 MiB limit")
            return response.status, json.loads(body), round(time.monotonic() - start, 3)
    except HTTPError as error:
        return error.code, {"error": error.reason}, round(time.monotonic() - start, 3)
    except Exception as error:
        return None, {"error": str(error)}, round(time.monotonic() - start, 3)


def main():
    """Print API/schema availability and identities without emitting case-source payloads."""
    base = "http://100.72.169.40:8000"
    result = {}
    url = "http://100.91.190.107:8078/api/2.1/unity-catalog/tables/casevault.index.files"
    status, table, elapsed = get_json(url)
    result["unity_files"] = {
        "status": status, "elapsed_s": elapsed,
        **{key: table.get(key) for key in ("table_id", "name", "table_type", "data_source_format", "storage_location")},
        "columns": [{key: column.get(key) for key in ("name", "type_name", "nullable")}
                    for column in table.get("columns", [])],
        "error": table.get("error"),
    }
    status, schema, elapsed = get_json(base + "/v1/studio/openapi.json")
    result["studio_contract"] = {"status": status, "elapsed_s": elapsed,
                                 "paths": sorted(schema.get("paths", {})), "error": schema.get("error")}
    status, health, elapsed = get_json("http://100.91.190.107:9495/health")
    result["duckdb_elt"] = {"status": status, "elapsed_s": elapsed,
                             **{key: health.get(key) for key in
                                ("version", "templates", "operations", "result_destination", "error")}}
    for collection in ("containers", "packages"):
        status, page, elapsed = get_json(base + "/v1/studio/documents/" + collection + "?limit=10")
        rows = page.get(collection, [])
        result[collection] = {
            "status": status, "elapsed_s": elapsed, "rows": len(rows),
            "next_cursor": page.get("next_cursor"), "error": page.get("error"),
            "items": [{key: row.get(key) for key in
                       ("container_id", "package_id", "label", "kind", "member_count", "membership_revision",
                        "owner", "accepted_revision_id", "brain_processed_at", "brain_document_ids")}
                      for row in rows],
        }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
