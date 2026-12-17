# ContextForge 1.1.3, Think cutover and hosted MCP acceptance

2026-12-17 · TASK-294, TASK-307, TASK-291 · Engram conv_wup_ZUA1lOnLWqiSVUgGZ

## DEAD

The retired B2 copy canary is not a current job status service. Disabled only its existing holdings-job-status registration using the ContextForge state API. The old record remains available for audit. MemSearch and Glide Data Grid were already disabled and remain so.

## PIVOTED

The Think writer moved from the standalone Linode application to the Hetzner Ubuntu runtime. Linode retains the stopped application and unchanged source storage. The permanent Think database remains in the hosted analysis instance under think/workspace. The Seafile MCP process in Linode now uses the private Hetzner HTTPS name. The People Discovery directory link uses the named private route that selects its app upstream.

## RULINGS

The owner requested ContextForge 1.1.3, Think in the Ubuntu runtime and real checks across custom MCPs. Git-backed releases ran through Coolify. No new parallel stack, widened access, direct Compose deployment or B2 reconnection.

## UNCOMMITTED

No source from this increment awaiting publication. The main working directory has unrelated changes and an older local HEAD. Commits for Propria used an isolated index based on origin/main. The service data, protected connection file and runtime secrets stay outside Git.

## BLOCKED ON OWNER

Google returned invalid_grant on the existing Salemnet and Salemnma native reader authorizations and Salemnma writer authorization. These require renewed Google consent. The separate Salemnet Filestash connection listed 723 entries. Do not substitute a broader write token for a reader. No verified replacement location was established for historical DuckLake objects. Preserve their original version and location references.

## Objective and verified releases

- Propria [463409b72](https://github.com/Cursedpotential/propria/commit/463409b72350e928906cc7c0f7911d6ca5f618f7) pins the [IBM v1.1.3](https://github.com/IBM/mcp-context-forge/releases/tag/v1.1.3) image by digest. Verified all 12 patch and catalog inputs against the running baseline. Coolify deployment zzj0wodw9wr2mb3ilcdf7a2r. The installed package reported 1.1.3. PostgreSQL migrated from f2c3d4e5a6b7 to 8edbbca3e19d with 24 server and 325 tool records before and after. Full pg_restore archive read passed for the 28,641,040-byte pre-upgrade backup. SHA-256 ed3427262a1595be2fcae2c8719140c54fe675f3900acdd37fc9d5d77625f3f9.
- [Runtime 93a72b3](https://github.com/Cursedpotential/propria-plugins/commit/93a72b3f6c628e1e62a454f23f5614060c32b7c4) and [directory b5565d0](https://github.com/Cursedpotential/propria-plugins/commit/b5565d07c2def71c884b322f30b5d9dd4fcdc248). Coolify deployments mdqc8rlacbznwa8brfjpkklf and pt2yru7qdutbqleggy9yuqcm. Both gateway and Ubuntu 24.04.5 runtime healthy with zero automatic restarts at final inspection. Think uses the existing svc:think tsnet identity, UID 10053, a read-only code mount, persistent data and a dedicated Python 3.12 environment. The Go binary, UI and skills were taken from the deployed e6b123011 release. Verified 105 files and 366 stored files including the 58 run directories. The first validation flagged locale-dependent ordering. Sorted full path, size and SHA-256 manifests matched. Private migration ledger operations da9a235c-d7eb-4275-a660-b5d535038a37, 48910a8e-764a-4b0a-b404-e33c96753495 and 2ae1d204-d7dc-4914-90db-64828430922a.
- Original run 64e92e02ab12488d85ccd9f7fa64badf read before and after with 12 entries and 11 edges. Started ReAct run 0542a924cd1a4768a0c8b231473252f6 and resumed the saved checkpoint after redeployment. Permanent export d8664cb836bdaab40b914c60fbc550e826d244d3409dec54e4691909c15ef9a4 read back five entries and three edges. ChatGPT rendered the run and export. In the ChatGPT Memory view the release record ad34d8f88d4b4fe0a4e1a3ebafcd6b90 gained the ChatGPT readback node with two evidence links. A separate owner tool call returned three entries and two edges.
- [Seafile endpoint 78572f857](https://github.com/Cursedpotential/propria/commit/78572f857137f922f4e46896e32ff94ae91985a1). Updated the existing protected runtime setting in place. Confirmed account and library API reads, then fresh Logto DCR, authorization code with PKCE, both tools and authenticated status through the named public route.
- Tested SurrealDB research, graph and developer variants, 33 skills, valid interception and rejection of stale and altered previews. The owner client applied a fresh reviewed merge to mcp_deployment_receipt:surreal_workspace_240 and read the gateway and runtime releases back. ContextForge returned eight skills.

## Route checks

The [read-only verifier](../../modules/Probata/probata/deploy/docker/contextforge/verify_live_fleet.py) ran on the Linode devbox. Feed the operator-selected routes and scoped credentials via stdin. Use the named People Discovery path from cf.connections(). Keep private tokens separate from the shared gateway credential. Owner checks below were separate. Every tested route challenged anonymous access. All 17 public addresses checked, including the Think alias, returned matching resource metadata and the Logto issuer.

| Route | Observed operation |
| --- | --- |
| agent-workers | Codex worker health |
| contextforge | Code Mode directory and app HTML |
| coolify-write | Server inventory |
| court-filing-system | MC 01 search and app HTML |
| dev-docs | ContextForge documentation search |
| docstore | Capabilities and picker HTML |
| propria-surreal-db | analysis/main query and app HTML |
| search | Documentation search |
| surreal-agent-memory | Scoped recall |
| surreal-cloud-db, surrealdb | Session queries |
| custom-runtime | Current time in America/New_York |
| drive-triage | Registered accounts |
| file-toolkit | Repair catalog |
| people-discovery | Launcher, app HTML, source list and watcher status. One model-facing tool is intentional |
| seafile-pro, think | Owner calls and readbacks above |
| storage-read, storage-write | Real listings. Salemnma empty and its grant failed refresh |
| holdings-read, holdings-write | Live file operations returned listings. Historical search failed with HTTP 503 |
| Holdings Personal | Owner DCR and PKCE succeeded. Both tools discovered. Search returned HTTP 503 |

The 15 updated registrations are recorded in the [metadata receipt](../receipts/2026-12-17-mcp-registration-updates.json). Compared access, OAuth, enabled state and tool/resource/prompt membership before and after each change. No rewrite of every upstream implementation is claimed. Live entry files for File Toolkit, Drive Triage, People Discovery Python storage and Seafile matched Git. Six directory entries currently have private routes only.

## Recovery and next work

- The two idle Desktop and Exchange workers recovered through their own supervisor after mount fingerprints matched. The previously failing DAV requests returned 207. All four storage and Holdings routes listed Desktop, Exchange and Salem85. The cause of the worker failure remains unproven. Check these again after uptime before treating recovery as durable.
- The historical catalog has a readable PostgreSQL metadata store and a local index but its data path is empty in the service. The metadata points to retired object storage. Do not point it at arbitrary live Drive folders. Locate and verify the original Parquet objects before reconnecting that historical catalog. The current filestash paths are independent.
- Reauthorize the failed native Drive profiles against their original account and root. Verify provider access with real nested listings. Repeat the verifier and the owner OAuth operations. Additional scope includes platform-generated Code Mode and local plus cloud acceptance per server. The service checks do not cover every write operation or client.
- Keep the old Think process stopped. Never run both copies with the same Tailscale identity. Before a reverse transfer, stop the Hetzner writer and reconcile changes made since the move. The database migration means an image-only rollback cannot be assumed safe.
