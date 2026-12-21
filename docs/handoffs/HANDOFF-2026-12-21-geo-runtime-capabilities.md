# Hosted Geo and SurrealDB fixes

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

## Source change receipt

Operation geo-timeline-core-20261221 at 2026-12-21T09:59:36+00:00, actor Codex. Extract the pure Google Timeline decoder and row generator from `modules/geospatial-intelligence/reparse/timeline.py` into `modules/geospatial-intelligence/release/google_timeline.py` for reuse by the existing operator CLI and the hosted registry. Source before changes: 21245 bytes, SHA-256 `0f89e33e07688b4c3b330e06783f5273d73be2962f14ccb3fb49c732a5f281c6`. The existing CLI path will retain its writer, verifier and arguments.

Readback: destination 10334 bytes, SHA-256 `86cdaf2cc887d8cf1f2bc5b109ec6d19414e0485a7be866357c2916f6ddc1b80`. Source CLI still exists with 10865 bytes and SHA-256 `f7d4691dc95dbe2ede2405ba4228bdc6ef27e2f4d3a00cb85eec7508867d7029`. The shared module owns the extracted code.

## DEAD

The retired Geo databases and archive patch remain outside the deployed workflow.

## PIVOTED

The SurrealDB installation now accepts the short launcher spelling within the same three-tool catalog. The operator Timeline CLI and Geo Code Mode reuse one parser.

## RULINGS

Carry out the hosted SurrealDB and Geo fixes in the existing runtime. Geo acceptance centers on skills, conversion and execution. The owner set aside Court Filing, Docstore, File Toolkit and Agent Workers and left shared search to its rebuild.

## UNCOMMITTED

No implementation changes remain in this lane. The release and the changed files were committed on their source repositories. Unrelated local edits belong to other work.

## BLOCKED ON OWNER

No owner action is needed for the workflows verified in this receipt.

## Release and live acceptance

- SurrealDB source `ece495e9fee575bd772d4c41c793381835210325` in propria-plugins. The installed `open-workspace` call accepted `target=cloud`. The ChatGPT app rendered the Cloud graph and the exact verification node. The query editor returned marker `surreal-cloud-connector-audit-2026-12-21`. The graph editor previewed and saved `graph_ui_verified=true` to that node. A separate installed Code Mode invocation reopened the row and returned both the saved field and the original marker.
- Geo source `7d0bbfc0e5b1dc8b6c4a1e5b3cfcb3c532b64a43` in Propria. Code Mode now serves `timeline_extract` and `geojson_tile`, and reads the new Timeline conversion, XYZ tile and database interoperability guides. The installed connector opened Geo version 1.0.4 and returned a GeoJSON tile containing the selected public feature. The actual hosted Timeline endpoint parsed a 15-point original-source segment. Its receipt omitted raw input and returned a next offset.
- The exact full source passed the staged Code Mode parser and matched its preserved ledger: 20,160 segments, 20,160 children and 39,974 path points. The first occurrence identity, pointer, parent, ordinal and normalized value matched the existing receipt. The existing operator CLI verified the full manifest and artifacts after the parser extraction. The full JSON-in-MCP attempt returned HTTP 413. File-based verification covers the full source. Hosted text ingestion was verified on a real segment.
- The two changes shipped through existing Coolify application `propria-mcp-runtime-hetzner`, deployment `7eoizdiodlxtk7je5c8mtabm`. Coolify reported finished, the replacement container was healthy, and both installed connectors were checked after activation. The Geo runtime receipt records ten exact file copies, their SHA-256 readbacks and backed-up prior versions.
- This release did not install archived H3/Surrealism or Studio query variants. The preceding [archive coverage comparison](../../modules/geospatial-intelligence/docs/handoffs/HANDOFF-2026-12-21-geo-archive-coverage.md) records their current placement and compatibility evidence.

## References

[TASK-291](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291), [TASK-341](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-341). Engram `conv_ZZ42y0UAF8jKYvoCiNhZh`.
