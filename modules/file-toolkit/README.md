# File toolkit MCP

A private child of the existing `mcp-runtime` on Linode for on-demand file repair. Connect to [File Toolkit through ContextForge](https://contextforge.int.mitechconsult.com/file-toolkit/mcp) on Hetzner. Use `repair_catalog` to discover operations, installed libraries, and candidate output checks. Call `repair_inspect` or `repair_derive` from your MCP client or its code mode. `pdf_inspect`, `xml_lint`, `pdf_repair` and `xml_record_salvage` also have direct calls.

| Input | Inspect | Derive |
| --- | --- | --- |
| PDF | `pdf_inspect` | `pdf_repair` |
| XML | `xml_lint`, `xml_preview` | `xml_record_salvage` |
| JSON document | `json_inspect`, `json_records_preview` | `json_repair` |
| JSON Lines / NDJSON | `ndjson_preview` | `ndjson_repair` |
| CSV | `csv_preview` | `csv_repair` |
| HTML | `html_preview` | The canonical record writer emits XML, so only preview is exposed |

The [prior repair inventory](../../docs/planning/intermediate-intelligence-20261113/REPAIR-TOOLS-INVENTORY.md) also lists alternate PDF text extraction, image OCR, SMS-specific salvage and decoding, alternate source lookup, damage flags, quarantine and audit verification. These still need callable routes. General Markdown formatting and conversion, SQL/SurrealQL tooling and a separate HTML document repair also remain open. The Markdown-to-HTML operation in `server/geo/reports.py` takes a saved Geo report object.

## Runtime install

Place `toolkit.py` and `requirements.txt` under `/srv/mcp/file-toolkit` on the existing runtime's persistent volume. Mount or sync the canonical Probata source at `/srv/mcp/file-toolkit/probata-source`. That directory must contain `server/tools/repair`, `server/tools/registry.py` and their package initializers from the same revision. Use a dedicated Python 3.12 environment on the volume.

```sh
uv venv --python 3.12 /srv/mcp/file-toolkit/.venv
uv pip install --python /srv/mcp/file-toolkit/.venv/bin/python -r /srv/mcp/file-toolkit/requirements.txt
```

Add an HTTP child through the existing runtime configuration. Give only the owner-private ContextForge upstream the bearer credential from the toolkit's protected token file. The server uses the directory containing `toolkit.py` for its workspace unless `FILE_TOOLKIT_WORKSPACE` is set in its process environment.

```json
{
  "name": "file-toolkit",
  "transport": "http",
  "port": 3098,
  "path": "/mcp",
  "dir": "/srv/mcp/file-toolkit",
  "command": "env",
  "args": [
    "PYTHONPATH=/srv/mcp/file-toolkit/probata-source",
    "FILE_TOOLKIT_TOKEN_FILE=/srv/mcp/file-toolkit/upstream.token",
    "/srv/mcp/file-toolkit/.venv/bin/python",
    "toolkit.py"
  ]
}
```

## Repair a staged file

1. Stage the authorized input in the private workspace's `inputs/` directory under a single filename. Use an immutable staged copy and make that directory read-only to the toolkit process. The input stays available there for source readback. Use a workspace whose runtime audience can access all staged inputs and artifacts. The operator controls staging and retention.
2. Call `repair_inspect(operation, input_name)` and keep `source_sha256`. Use `detect` for format and encoding. XML lint checks well-formedness. The preview operations summarize canonical record recovery without returning source values. `json_inspect` reports the standalone engine's changes for a single document.
3. With explicit user approval for this operation and source, call `repair_derive(operation, input_name, source_sha256, approved=true)`. The server writes under its private `artifacts/` directory and returns source and output SHA-256, output name and media type, output size, the engine's result and an artifact ID. XML record salvage may discard or restructure content. Single-document JSON repair uses the canonical 64 MiB limit. NDJSON and CSV rewrites can be lossy and report recovery counts. A row-count mismatch prevents publication. The canonical NDJSON writer omits top-level `null` records and the count check rejects those candidates. The canonical CSV reader normalizes headers and can collapse duplicate header names.
4. Call `repair_read_artifact(artifact_id)` to recompute the output hash and retrieve the receipt. Pass `offset=0` and use each `next_offset` to retrieve bytes in 64 KiB base64 pages. Save the assembled bytes using `output_name` and compare their SHA-256 to `output_sha256` before opening the file locally.
