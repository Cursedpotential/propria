"""Inspect only the configured document collection schema, without querying case data.

Inputs: independently observed service URL and collection. Outputs: bounded property/vector names.
Effects: one schema GET; no credentials, provider calls, object reads or writes.
"""
import datetime
import json
import urllib.request
import urllib.error

url = "http://100.91.190.107:8082/v1/schema/DocEvents20261001"
receipt = {"checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "url": url,
           "object_reads": False, "writes": False, "credentials_read": False}
try:
    with urllib.request.urlopen(url, timeout=20) as response:
        body = response.read(2 * 1024 * 1024 + 1)
        if len(body) > 2 * 1024 * 1024:
            raise ValueError("schema exceeds bounded response")
        schema = json.loads(body)
        receipt.update(status=response.status, collection=schema.get("class"),
                       properties=[{"name": p.get("name"), "data_type": p.get("dataType")} for p in schema.get("properties", [])],
                       vector_names=sorted(schema.get("vectorConfig", {})),
                       vector_index_types={name: value.get("vectorIndexType") for name, value in schema.get("vectorConfig", {}).items()},
                       vectorizer_names={name: sorted(value.get("vectorizer", {})) for name, value in schema.get("vectorConfig", {}).items()})
except urllib.error.HTTPError as error:
    receipt.update(status=error.code, error_type=type(error).__name__)
except Exception as error:
    receipt.update(error_type=type(error).__name__)
print(json.dumps(receipt, indent=2))
