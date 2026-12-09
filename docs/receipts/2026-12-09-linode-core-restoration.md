# Current Platform data and core runtime restoration on Linode

Task: [TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308). This receipt covers the core-services lane; the shared restoration decision and handoff cover provider resources, public DNS approval, Logto, ContextForge, Dawarich and the other agents' services.

## Verified current state

The existing `ovh-files` host became reachable again through its existing Tailscale SSH identity. Restoration used its current December data. No November export was substituted.

The final Linode Platform API serves Workbench and Cell Studio together. Normal Windows HTTPS checks verified the actual workspace HTML, all 13 referenced JavaScript/CSS assets, and the existing owner's identity and permissions through both native Tailscale service names. See [normal client receipt](2026-12-09-linode-workbench-client.json). The native `https://workbench.tilapia-skilift.ts.net` entry supplies the actual user identity. Its real Holdings search returns an existing occurrence with the backend's truthful `partial` coverage; see [Holdings client receipt](2026-12-09-linode-holdings-workbench.json). The private `.int` alias uses the existing `tailnet-owner` identity path; Holdings correctly refuses that distinct, ungranted subject.

Current local-data reads passed: six Cells, the selected SMS Cell detail and index, the existing call package `pkg_d288ce51a92b0f4be1ea533ef26c2587`, 26 runs, and the Studio container listing. These checks used the recovered Linode Surreal and operational PostgreSQL data. They did not adopt source files, change review decisions, or start a new corpus job.

The existing Temporal namespace is registered and SERVING. The current running PackageProcess and ContainerStudioProposal workflows are visible. Worker startup and final Casebible acceptance are recorded in the completion section below.

## Deployment identities and storage

| Runtime | Image identity | Local service |
|---|---|---|
| Platform API, Workbench and Studio | `platform-api:ovh-20261209-29c52ba`, image `sha256:ccef56bfb8f478d400e4c12b58a7ea8bf711bf78740dbe775f3a50615ede27de` | `propria-platform-api`, alias `platform-api:8000` |
| SurrealDB | `surrealdb/surrealdb:v4.0.1`, image `sha256:408eb8e5c9436670525e2bc2634b1e50ba74ce1b447eaf0094c35f73b67f9cb6` | `propria-surreal-analysis`, alias `surreal-analysis:8000` |
| Temporal | `temporalio/auto-setup:1.29.7`, image `sha256:f14912b699cf73015ad5c4fc18d522d4b014db90e794039214dfb7c022c2644f` | `propria-temporal`, alias `temporal:7233` |
| One Go Proffer worker | `platform-proffer-worker:linode-20261209-litellm`, image `sha256:b2817d17f54f1ff6041f974bcb70bba7143e73ec13df85fcaf21629b797cdfa8`; original runtime plus the two existing Go consumers of the relocated model pin | `propria-proffer-worker` |

The four public manifests are under `modules/Probata/probata/deploy/linode/`. Live copies are under `/data/probata/deploy/linode/`. Private environment files remain under `/data/probata/secrets/platform-api/` and `/data/probata/secrets/linode-core/`; credentials are not in these manifests. The worker's shell entrypoint escapes dollar signs at the Compose layer so its original B2 environment values expand only inside the container. Inspection of the created container confirmed exact original entrypoint bytes, image identity and the presence of its existing B2 configuration.

The existing attached volume holds the one PostgreSQL cluster at `/data/probata/volumes/pgdata`. Surreal and Proffer files use the existing root disk at `/srv/propria/volumes/surreal-analysis` and `/srv/propria/volumes/proffer`. No new disk or instance was purchased. Both services retain the original container paths and numeric ownership. Selected mounted configuration entries were restored with the source UID/GID/mode, including UID 10001 worker secrets.

The cold Surreal directory contains **42,705,262,087 bytes**. A live baseline was followed by a clean source stop at **2026-12-09 17:52:25 UTC** and a full `rsync -aHc --numeric-ids --delete-delay` comparison/copy. The final copy exited zero. The exact source image opened the target data, and authenticated reads returned all 15 existing namespaces. Native `surreal`, `surreal-docs` and `surreal-intake` HTTPS services also returned authenticated `INFO FOR ROOT` successfully with 15 namespaces. Source data remains stopped and intact; the storage lane separately verified its off-host backup.

The Proffer file tree contains **36,029,821,979 apparent bytes**, with 90,310 regular files in 105,045 entries. Source worker stop completed at **17:52:22 UTC**. Final checksum comparison exited zero with no additional file transfers. Temporal stopped at **17:52:24 UTC** before its final logical snapshots.

## PostgreSQL restoration

Nine current operational databases were restored into the existing Linode PostgreSQL 18 service, `probata-db-1rwrhnojdeu8fze8b724zeze`, without replaying the earlier Logto/LiteLLM migration. The target connection name is `probata-db:5432`.

| Database | Final source snapshot, UTC | Dump bytes | Result |
|---|---|---:|---|
| contextforge | 17:44:22 | 14,686,652 | Restored, exit 0 |
| dawarich | 17:45:11 | 40,489,989 | Restored, exit 0 |
| platform | 17:52:57 | 45,505,326 | Restored, exit 0; exact compatibility exception below |
| temporal | 17:58:39 | 1,591,867 | Restored, exit 0 |
| temporal_visibility | 17:58:42 | 64,936 | Restored, exit 0 |
| archive | 17:58:45 | 203,646,403 | Restored, exit 0 |
| casebible_operational (source: operational casebible) | 18:00:22 | 44,226,070 | Restored, exit 0; distinct from the large Casebible cluster |
| traceiq | 18:00:39 | 14,187,787 | Restored, exit 0 |
| holdings_ducklake | 18:00:53 | 923,879 | Restored, exit 0 after the Holdings source stop |

Each dump was transferred server to server and SHA-256 checked. Exact hashes and logs are in `/data/probata/migration/linode-20261209/core-live/db/<database>-receipt.json` and the storage lane's private off-host backup receipt.

Operational role import created 39 missing roles; the existing `platform_duckdb` role matched the source attributes and password hash. Large Casebible role import created 19 missing roles; the existing `source_placement_writer` role also matched. Passwords, table owners, grants, role membership options and RLS were retained. Membership statements naming the source bootstrap grantor (`ai` or `postgres`) were mapped to the existing target bootstrap `propria_pg_admin`; their recipients and membership options did not change. Original globals SQL and import logs remain private in the migration directory.

Source PostGIS 3.6.4 supplied one obsolete extension-member ACL for `public.st_memcollect(public.geometry)`, which is absent from target PostGIS 3.7.0. Source `pg_depend` confirmed that it belongs to PostGIS. Only TOC entry `13945; 0 0 ACL public FUNCTION st_memcollect(public.geometry) ai` was excluded from the platform restore. No broad `--no-acl` or `--no-owner` was used, and no replacement function was invented. The exact excluded entry and compatible restore list are retained. The final restore exited zero, and both target PostGIS catalog views compiled successfully.

The separate source Casebible cluster also has a database named `casebible`. Its current **9,877,021,114-byte** custom dump was initially restored under the temporary collision-avoidance name `casebible_recovery`. Final reader acceptance found that the existing recovery and working catalogs deliberately require `current_database()='casebible'`. The target therefore preserves the original large database identity: **`casebible`**, OID **132930**, owner **postgres**. The small operational dataset is retained distinctly as **`casebible_operational`**, OID **112542**, owner **casebible**. No data was merged, copied over, or dropped.

This guarded name change completed at **19:53:13 UTC**, after the active Docker/config consumer audit found no reader of the small operational dataset. The native MCP/devbox/Holdings lane independently checked 54 active sources and found no Casebible PostgreSQL reference. Both target database OIDs, owners, ACLs and data survived unchanged; the source database names remain untouched. The existing `casebible_recovery` **schema** and credential filenames remain unchanged. Historical receipts retain their then-current temporary database name.

Final ACL completion applied the exact seven source database CONNECT grants and all 163 remaining object/default-ACL TOC entries. Three pg_duckdb extension relations regained their source owners. Fresh final-name verification matched all **181 relation definitions, owners, effective ACLs and RLS settings**, plus the database owner/ACL. An explicit owner-only `ops.secret` ACL and PostgreSQL's implicit owner ACL were compared using `acldefault`, rather than incorrectly treating NULL as absent access. All **1,405 retained post-data objects** match the 1,406-object source set; the sole omission is the expressly deferred HNSW index described below.

## Connection and identity adjustments

| Existing dependency | Linode connection |
|---|---|
| Operational PostgreSQL | `probata-db:5432`; only the small collision dataset is named `casebible_operational` |
| Current large Casebible data | `probata-db:5432/casebible`, preserving existing database-identity admission checks |
| Surreal endpoints previously at ports 8471/8472/8473/8479 | `surreal-analysis:8000`, preserving namespace, database and credentials |
| Temporal | `temporal:7233`, original namespace and queues |
| Worker Platform API and Intake context calls | `http://platform-api:8000` |
| Unity | `http://unitycatalog:8080` |
| Holdings catalog | `http://holdings:9495` |
| LiteLLM | `http://litellm:4000/v1` |

The deployed Studio `PlacementService.volume()` read the exact existing `casevault.placement.vault` registration and original `s3://salem-data/vault` destination through the new Unity alias. No registration or placement was performed.

Workbench now trusts only the verified, pinned Traefik peer `172.19.255.254/32` and the target Tailscale Serve peer `100.124.0.81/32`, replacing the source-specific peers. The existing identity rules and owner flags were preserved. Five existing Tailscale Services were advertised and approved on the existing Linode node: Workbench, Platform API and the three local Surreal service names. Old Platform API and Surreal advertisements were drained after target readiness. New certificate issuance caused a brief first-handshake delay; subsequent normal HTTPS and actual user-identity checks passed.

The source `CS_SCAN_ROOTS_JSON` eagerly expanded two large B2 `/*` globs while importing the API. Only the two trailing globs were changed to their exact base directories; root names, authorized storage scope and existing Cell locators remain. The direct B2, Drive and Chicago object mounts are supplied by the storage lane under `/srv/openlist`, propagated into the API/worker with `rslave`.

For the 8 GB host, the worker retains all existing step memory caps, uses one concurrent Activity per queue, a shared 3,584 MiB child-step budget, a 4 GiB container limit and two CPUs. The limit is not a reservation. This preserves the largest registered step while avoiding the original default of 16 concurrent Activities. Heavy indexing and simultaneous development jobs have limited headroom on this host; no new indexing workload was launched. Surreal's block cache is 512 MiB rather than the source 4 GiB, with a 2 GiB container limit.

## Existing incomplete capabilities

The exact deployed image still contains callers for the deleted starter's `/case-identity/scope` and `/reference-import/placement` paths, and the raw-source-preview callback. The live Platform API exposes Workbench wrapper routes but no equivalent old backend paths. Source ports 8091 and 8096 have no listener or corresponding starter/Brain container. Existing Brain/P3 readers still require their separate external Brain origin. These are existing application gaps, not a reason to create new services or redirect an old path to a nonexistent handler. They are outside the infrastructure restoration claim. OpenCode port 4096 is an active devbox bridge and is restored by the MCP/devbox lane. The configured toolkit Case MCP upstream at old port 9077 also has no source listener and returns connection refused; its upstream operation is not claimed restored merely because local validation registration now passes. Broken MemSearch/Milvus remain excluded as requested.

## Recovery incidents and minimum restoration scope

A host Python dependency installation in the MCP/devbox lane caused Ubuntu `needrestart` to restart the long-running Casebible wrapper at **18:18:51 UTC**. The original Docker `pg_restore` process continued, and the new wrapper refused the already-existing target database. Core captured original Docker exec ID `d7384d473a957cc698187a71de8f79acd8ef30119dc8c4103237a45d41e1a3b3` and observed its actual exit through the Docker API. No database was dropped or replayed.

That original restore exited **1 at 18:50:51 UTC**. PostgreSQL's exact failing statement was creation of `si.si_text_vector_nim_20261015_hnsw`: it could not enlarge a shared-memory segment to 64,000,128 bytes in Docker's default 64 MiB `/dev/shm`. The concurrent bucket primary-key build was canceled. Table data had already committed. A complete comparison of all **130 dumped tables** found identical source and target counts: **62,897,073 rows**, including **48,694,021 bucket rows** and **447,730 retained vector rows**. No table COPY was replayed.

Catalog comparison identified only three missing source DDL objects: the bucket primary key, the vector-table primary key and the HNSW index. The two required primary keys are completed through the exact original TOC entries **6357 and 6599**, with one restore job, session-level parallel maintenance disabled and a 512 MiB maintenance-memory limit. The original failed receipt and execution record remain intact beside the narrow-completion receipt.

Under the owner's minimum-restoration scope, only the retired HNSW derived index is explicitly deferred. Its source size is **3,667,812,352 bytes**, with zero recorded scans and no last-scan timestamp. Inspection of 889 source files in the exact deployed API image and the exact 68,461,136-byte worker binary found no reference to the legacy vector or chunk-text table names. The worker does reference the bucket table, whose primary key remains required. Exact index DDL and TOC6597, the original vector rows, the immutable source dump, and original provider data are preserved. This is not a claim of full source-index parity.

Three named toolkit CHECK constraints have equivalent expression text after restoration: PostgreSQL flattened nested AND grouping without changing operands, the outer `IS TRUE`, names or validation state. The final catalog comparison records these three exact differences rather than ignoring arbitrary SQL differences.

The shared PG service's supported Coolify configuration and canonical `postgres.yaml` first staged `shm_size: 512m` and `max_parallel_maintenance_workers=0` without an immediate deployment. During the coordinated restart window, the supported Coolify `service restart 1rwrhnojdeu8fze8b724zeze` activated both settings at **20:17:31 UTC**. The live container has **536,870,912 bytes** of shared memory and parallel maintenance set to **0**. Before/after guards proved the exact same image, data mount, cluster system identifier, database OIDs/names/owners/ACLs, role attributes/password hashes and all 498 large-database relation identities/files. Worker and Temporal stopped gracefully first, then resumed; Temporal returned SERVING. See [PG memory configuration receipt](2026-12-09-linode-postgres-memory.json) and the final core verification receipt.

The storage lane authenticated and fully read back the separate current Casebible source capture off-host at **18:57:31 UTC**. Its prefix is `main/backups/propria/linode-20261209/large-casebible-capture-20261209T185342Z`; the 9,877,021,114-byte dump SHA-256 is `a247cb9f8b9e4c3598e93f3cabb83bbfc94f94af61ae9f4f6dc4b4c5ce6f5a9e`. Original-attempt status and later repair evidence remain distinct.

## Current completion state

The required bucket and vector primary keys completed with actual Docker exec exit **0**. No core data import or index repair remains active. The three original private Casebible DSNs, API/worker discovery reader and `probata_registry` FDW now use the final local database identities. Recovery, working and discovery credentials read existing records; both registry foreign views compile and read through the preserved mapping. No role or schema scope was widened.

The source-placement role authenticates, but its optional `source_placement_api.read_unit(text)` function references the absent `si.si_source_placement_units` relation. An exact read-only source/target probe returned the same SQLSTATE **42P01**. This is a preexisting source gap, and that worker lane's `SOURCE_PLACEMENT_DATABASE_URL_FILE` was empty on both hosts. No substitute table or extra grant was created.

The worker runs with live Workflow and Activity pollers on the existing queue. Its exact source entrypoint requires a 1 MiB `/run/b2` tmpfs owned by UID/GID10001; this is now preserved in the canonical manifest. `TEMPORAL_HOST_PORT` and both platform-schema Surreal URLs were relocated to the actual local aliases. At **20:18:51 UTC**, fresh logs from the post-PG-recreation start showed platform-schema setup complete, no migration-specific toolkit skip warnings, zero automatic restarts and no OOM. At **20:18:54 UTC**, the three retained workflows remained RUNNING, with history lengths 47/684/29 and no pending Activities. One existing Studio reminder ran through its existing workflow during recovery; no new workflow, indexing workload or owner-review action was started by the migration.

Final acceptance identified one migration-specific constructor failure: library validation pins its model gateway to `model.DefaultBaseURL`, which was still the old OVH address. The narrowly scoped rebuild changes that one default to the restored `http://litellm:4000/v1` gateway while retaining the equality gate, original model ID and key. Both existing consumers, `proffer-worker` and `toolkit-currency-review`, were rebuilt from clean deployed commit `2ba5313004413aa8fd16f63b545b1b2d523ba326`, Go1.26.12/Bookworm, and the original CGO/fts5/trimpath profile. The complete original runtime image remains the base; one overlay layer contains only those two binaries. Focused model/library-validation tests and both builds passed. Every archived source file was checked, with only `extraction/model/client.go` changed. The original mounted key authenticated against the local gateway, and its configured `default` model was present; no inference was requested. The canonical overlay recipe pins the observed builder digest and records the exact source revision.

The remaining source startup warnings are preserved: the separate “send to surreal” lane reports its missing source identity file; analytical/approved context-graph lanes require their separate explicit propria/platform identity; the optional Brain lane has no BRAIN_API_KEY_FILE. These were present at the source's last startup. No broad namespace credentials or invented API origins were supplied to hide them.

The core lane was declared ready for the controlled HWE host reboot at **20:18:57 UTC**. Post-boot behavior is recorded separately in the final machine-readable core receipt and normal-client receipts; the statements above retain the actual pre-reboot acceptance times.

## Final post-boot acceptance

The controlled restart returned kernel **7.0.0-44-generic**, boot ID `64342255-e50d-4221-8225-3d694b39c316`. PostgreSQL again passed the cluster/image/volume/OID/ACL/role/relation-file guards, with 512 MiB shared memory and parallel maintenance disabled. Original database credentials, both foreign views, and the three existing workflow histories remained readable after boot.

The worker made three bounded startup retries while its dependencies became ready: PostgreSQL unavailable at 20:22:48 UTC, Temporal connection refused at 20:24:05, and Temporal frontend not healthy yet at 20:24:21. Its existing restart policy recovered; it registered at 20:24:52 and completed schema setup at 20:25:18. The restart counter remains **3**, without being cleared or hidden. Fresh Workflow and Activity pollers, unchanged counters and no OOM were verified again at **20:32:28 UTC**. All four remaining optional-lane warnings match the source configuration.

The reboot also revealed that the old low proxy address had been dynamically allocated to Surreal. The proxy owner moved only the proxy to the verified free address **172.19.255.254**. Core changed only `TRUSTED_AUTH_PROXY_CIDRS` to its exact **/32** peer and recreated the API. Both native Tailscale trust values, every other effective environment setting, the image, command and all mounts were verified unchanged. No database or network-wide restart was used for this repair.

Final normal Windows HTTPS acceptance passed at **20:32:23–20:32:36 UTC**: the private Workbench root and all 13 referenced assets, both native workspace roots with the actual Tailnet owner's identity/decision permissions, three native Surreal health endpoints, and all six current data reads. Those reads returned six Cells, 17 selected packages and their index, the existing package's 59 members, 26 runs and six Studio containers. The worker's original key also read the local LiteLLM model registry successfully with its configured `default` route present; no inference was requested.

The consolidated [final core receipt](2026-12-09-linode-core-final.json) joins the restoration, database identity/permission acceptance, limited binary rebuild, active PostgreSQL settings, documented cold-boot recovery and post-boot service checks. The two normal-client JSON receipts record the final user-facing results. No import, index repair or build job remains active in this lane.
