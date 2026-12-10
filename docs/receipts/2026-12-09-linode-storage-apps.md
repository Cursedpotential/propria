# Unity Catalog and Docstore restored to Linode

Completed December 9, 2026. [Machine-readable acceptance](2026-12-09-linode-storage-apps.json).

## Existing applications and data

The current source applications and their mounted state were copied directly from `ovh-files` to Linode. Exact source images were loaded without an upgrade. The source applications were stopped before the final mounted-file copy; the final rsync checksum dry runs were empty for both applications. Numeric ownership and existing secrets were preserved.

| Service | Exact image | Source stop |
| --- | --- | --- |
| Docstore 0.9.0 | `sha256:c9671ea1c1be2ecfec43107945c52cd9f577440671ea973c6ec59fdaad5feaa1` | 18:15:34.966704314 UTC |
| Unity Catalog 0.7.0 | `sha256:cdacdc5e7624795e7b2a18ece0d7357c5a1ec640db17fccb4d0fb208dd0d335b` | 18:16:19.480172345 UTC |

The source containers remain stopped and retained. Existing Coolify applications `ywo2qvc5catoa79zgdur5o2j` and `qf6nxovmoarcrxaytbxykhk5` both had auto-deployment disabled; readback verified and preserved that setting.

## Unity Catalog

The [deployment](../../modules/Probata/probata/deploy/linode/unitycatalog.yaml) retains the existing server and its local **H2 metastore**, including the original configuration and secret mounts. It does not introduce a new PostgreSQL database or UI.

Target container: `propria-unitycatalog-unitycatalog-1`. Private Docker endpoint: `http://unitycatalog:8080`; host bindings: `127.0.0.1:8078` and `100.124.0.81:8078`. Memory limit: 768 MiB.

Authenticated `GET /api/2.1/unity-catalog/catalogs` returned HTTP 200 with **two existing catalogs**. The deployed Platform API's actual placement reader resolved the existing `casevault.placement.vault` volume and its original `s3://salem-data/vault` locator. No catalog registration, volume adoption or placement write was performed.

The server's `/health` path returns 404 because it is not that API's health endpoint. The preserved container health check uses the catalog route and passes.

## Docstore

The [deployment](../../modules/Probata/probata/deploy/linode/docstore.yaml) keeps the existing API and authenticated control MCP in **one container**. It retains the staged source documents, private extras, quarantine, control state and worker state. It uses the restored shared SurrealDB through its private Docker endpoint.

Target container: `propria-docstore-docstore-1`. Private API: `http://docstore:8000`; protected control MCP: internal port 8084. Host bindings are limited to localhost and the target Tailscale address. Memory limit: 1.5 GiB; existing inflight component concurrency is set to one for this host.

The current database contains **2,529 documents and 31,746 chunks**, with the existing relationships preserved. The restored vector-index status remains inactive; no reindex, corpus sync or enrichment job was launched as part of this recovery.

| Live read | Result |
| --- | --- |
| API `/health`, `/ready`, `/stats` | HTTP 200; ready reports true |
| API recall for `Propria`, limit 1, rerank false | HTTP 200, one existing result |
| Protected MCP initialize without a token | HTTP 401 |
| Protected MCP initialize with original control token | HTTP 200 |
| MCP tools/list | Six original tools, including search/get and the picker launcher |
| MCP `coco_docstore_search`, domain probata, limit 1, rerank false | HTTP 200, no JSON-RPC or tool error |
| Existing scoped native Surreal client | `governance.list_flags(Config.from_env(), 'probata')` returned 20 flags in the existing probata/docs scope |
| Existing ContextForge Docstore virtual server | Six tools; a real search passed using its stored upstream credential, with no authentication, ID or schema changes |
| Normal Windows HTTPS client to Docstore API health | HTTP 200 |

The Docstore control process already uses `ControlTokenVerifier(DOCSTORE_CONTROL_TOKEN)` in the exact restored `hosted.py`, whose SHA-256 is `fd7c0725906f1af8e6cd44fece818c6cc116f9f16c7b993d3a1cc892d448f3a3`. It was not replaced with an unauthenticated MCP listener.

## Existing private names

At **18:44:29 UTC**, the two existing Tailscale services moved to Linode:

| Existing name | Target |
| --- | --- |
| https://docstore-api.tilapia-skilift.ts.net | `http://127.0.0.1:8072` |
| https://docstore-mcp.tilapia-skilift.ts.net | `http://127.0.0.1:8175` |

The old port 8188 belonged to the previous paired Docstore/MemSearch runtime, which was absent on the source. The current Docstore 0.9.0 container already runs the same protected hosted control implementation on 8175. Using that existing process avoids an additional runtime and leaves MemSearch deferred as the owner requested.

Linode node `nq8HmnQAmF11CNTRL` received only the two exact service-host approvals. The target advertisements were enabled and the source advertisements drained. Existing credentials, names and ACL policy were preserved. Public ContextForge DNS remains under its separate unresolved approval gate.

## Configuration and recovery material

The public manifests reference root-owned private environment files under `/data/probata/secrets`; no credentials were committed. Detailed private copies, hashes and API acceptance are under `/data/probata/migration-20261209/storage-apps/`.

The source data, exact source images and source application configuration remain available. The current shared Surreal store is included in the separately verified Chicago core backup. No source object, source application or original mounted directory was deleted.
