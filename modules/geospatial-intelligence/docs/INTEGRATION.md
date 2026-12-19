# Private Geo release 1.0.2 • 2026-12-18

## Using the live database

[Open Geo in ChatGPT](https://chatgpt.com/mcp-app/asdk_app_6b24ccffb7188191baa5d5695132eb28/geo_open_workspace). Use **Private deployments → Load deployments → analysis/geo_rebuild_20261218**. The SurrealQL editor accepts bound parameters. Writes persist under the dedicated database account. **Verify writes and roll back** creates a unique transaction, reads both versions, deletes the test row and verifies the test table disappeared. Discover the exact schemas using `geo_code_search`.

```python
db = geo.connect(name="geo_rebuild_20261218")
queries = geo.query(name=db.name, query="SELECT name, summary, sql FROM quality_template ORDER BY name;")
queries.statements
```

The private server uses one OAuth endpoint through ContextForge at https://geo.mcp.mitechconsult.com/mcp. It provides discovery, execution and an interactive workspace. The execution tool is annotated for writes and possible destructive operations. `query` supports parameterized SurrealQL, including data changes, relationships and schema operations. Always check the selected database and resulting records. Multiple calls do not form a transaction. Use explicit transactions to group statements and check the state after any error or timeout. OAuth, the private gateway credential and database account are separate. The generic stdio package does not carry private connection details. Dawarich is a separate unauthenticated profile. No data was imported from it.

## Runtime configuration

Set `GEO_RUNTIME_CONFIG` to the path of one private JSON file on the existing Geo host. Keep the file and the credentials it references outside Git and the portable package. Install `hosted/runtime_config.py` with the hosted adapter and server. The reparse command uses the same file.

- `gateway` contains `key_file`, `allowed_hosts` and `allowed_origins`.
- `deployments` maps operator-selected profile names to bindings. Every binding contains a `label` and an `engine`.
- A `surrealdb` binding contains `rpc_url`, `namespace`, `database`, `username` and `password_file`. Use `password_file_key` if that private file stores the value as a single NAME=value pair.
- A `dawarich` binding contains `places_url` and `token_file`. Use `token_file_key` for the same file format.
- Discover the available profile names through `deployments`. Pass the selected name to `connect`, `query` or `verify_writes`. SurrealDB access remains scoped to the selected profile's existing database account.

The release receipts above and below describe the December 18 deployment. Runtime configuration integration requires verification against the existing approved profiles before the next release.

## What was rebuilt

The independent parser verified one retained original against the digest recorded in the former export catalogs. Storage access to B2 returned HTTP 403. The local retained byte stream matched the consumed range exactly and was hashed again on both servers. The alternative file with a different digest was excluded. Raw provider objects are reserialized for querying. The original bytes remain the authority.

| Table | Rows | Meaning |
|---|---:|---|
| source_asset | 1 | Original digest, byte size, logical locator and expected counts |
| segment | 20,160 | One original semantic segment per ordinal |
| provider_event | 20,160 | One typed child per segment, including 7,236 visits, 6,375 activities, 6,545 paths and four separately classified timeline memories |
| path_point | 39,974 | Each original point, including 3,156 exact within-path repeats |
| provider_profile | 1 | Provider profile retained separately |
| path_quality | 6,545 | Original and chronological ordering, gap sensitivity, ties, repeated objects and span |
| quality_template | 5 | Executed and saved queries for two censuses, precision, path accounting and gap sensitivity |

Segment and child counts describe the same source objects at different levels. Do not add them to estimate the number of events. All 39,974 timestamps have three fractional digits. Source order and timestamp ties were preserved. Signed nanoseconds, timezone offsets and source precision are kept separately. The loader checks returned UTC values against the epoch before restoring display precision for the digest comparison. Zero rows were rejected by these parsing rules. This does not establish positional accuracy or continuous presence. Gap limits of 30, 60 and 300 seconds illustrate sampling sensitivity. The resulting sums are within paths and can overlap.

## Retirement and recovery

The owner superseded the earlier plan to keep geo2 online. Both old databases were removed in one transaction at 10:39:25 UTC. The before/after namespace check confirmed that only geo and geo2 disappeared. Both names fail validation in the plugin. The database account is scoped to the replacement. The Propria API was not reconfigured to use the replacement. Workbench sources and reports returned HTTP 500 after retirement. Those application routes, the old graph functions, report library, and review workflows have not been rebuilt. No legacy enrichment, annotations or review state were mixed into the reparse.

The two offline logical backups were restored independently using the deployed 4.0.1 image without a network. All 84 and 36 table counts, 336 and 200 function definitions and selected full-content checks across 14 and 11 tables matched. The geo2 restore required a four-row replay around a computed field. The exact recovery procedure and supplemental script are preserved with the backups. Fresh live exports matched the uncompressed original backups before deletion. These are protected copies on the same host. No off-site replica or physical media erasure is claimed.

## Release checks

Private [ChatGPT plugin](https://chatgpt.com/plugins/plugin_asdk_app_6b24ccffb7188191baa5d5695132eb28), user release splugrel_6b250c0a91208191a5ad23de2b78d65a. Coolify restart 0uynya9fqilslndfbdtsp40g completed at 10:33:05 UTC using shared image base 30f856b5fc92d6a57b624493ed564cb77fd0aae0 and the updated Geo operator mount. All six resource hashes verified. All 19 hosted examples, all 15 stdio examples and 34 package tests passed. A persistent template write through Codex was read back through the ChatGPT editor after retirement. The ChatGPT write test also completed with rollback. Claude previously completed OAuth and tool discovery. The updated write path has not been verified in Claude.

The portable ZIP SHA-256 is 773cf7b4fd370b1231069a2bcb676fadace29f4d07fbdae3d0358e17c28e1fd1. The private app binding SHA-256 is 0b27ced6d9fd9dfaadff515193639fc55ff9aac4a732fc4ce466cf8047e0c34c. Rebuild both using python3 pack.py from the module directory. See the QA register for historical counterexamples and deferred prototype capabilities.
