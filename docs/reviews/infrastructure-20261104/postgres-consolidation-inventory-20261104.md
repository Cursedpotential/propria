# PostgreSQL consolidation inventory: ovh-files

Observed 2026-11-04, approximately 05:45–05:53 UTC. Read-only inventory; no database, deployment, network, credential, or service settings were changed. Queries used read-only sessions and short statement timeouts. No passwords, password hashes, tokens, or application row contents were retrieved.

## Architecture boundary

This is an inventory of the observed existing clusters, not approval to move or overwrite data. Current root `AGENTS.md` at `41c1f87a46fac3b1398689dadf5c003bcfc600ef` records PostgreSQL for process/metadata journaling and SurrealDB for actual/normalized platform data, with an explicit newer 2026-11-02/03 exception: the independent SuperIndex `si` catalog stays in PostgreSQL `casebible` on `casebible-pg`; the case index moves to SurrealDB. SuperIndex's existing Weaviate data/code are also left alone for the owner to handle later. DuckDB is a separate server.

Reconcile those current boundaries before choosing any cluster-consolidation option. Options below describe operational cost while preserving existing data; none is a newly approved target architecture. In particular, treating the larger `casebible` catalog as accidentally retained platform content would conflict with the SuperIndex exception.

Source: root `AGENTS.md`, sections Current handoff and reconciliation and Product ownership, independently read on 2026-11-04.

## Findings that determine the migration choice

1. These are two populated PostgreSQL clusters, not duplicate containers. Both are PostgreSQL **18.1**, but use different image digests.
2. Both contain a database named **casebible**, with different owners, sizes, schemas and clients: 117 MiB on probata-db versus about 52.19 GiB on casebible-pg. A consolidation needs an explicit name mapping, not an overwrite or a schema merge.
3. **n8n is on casebible-pg**, not probata-db. Its active Docker alias is `fgz1n7useplhk0t91uk7k1aw`.
4. casebible-pg links back to probata-db/platform through postgres_fdw. Intake Engine also uses the tailnet :5433 forwarding endpoint, which is not shown by Docker port listings.
5. **Moving probata-db into casebible-pg copies roughly 1.32 GiB, whereas the reverse copies roughly 52.24 GiB.** The smaller move affects more foundational applications.
6. Peer-reported removal of pg_duckdb from casebible-pg is planned work, not a completed condition in this inventory. Both clusters still loaded pg_duckdb at observation time. A pg_duckdb-free casebible target would conflict with the current platform and traceiq extension dependencies.
7. Logical replication is not configured: wal_level=replica, no slots, and no publications in the queried databases. In the large si schema, 70 of 152 ordinary tables lack primary keys. Do not promise an immediate near-zero-downtime move.

## Cluster identities and storage

| Item | probata-db | casebible-pg |
|---|---|---|
| Actual container | probata-db-w10gg3an43jvry4y79n6sxi1-20261016T124517 | casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167 |
| Image tag | probata-postgres:18-duckdb | ghcr.io/cursedpotential/agno-postgres:18-duckdb |
| Actual image ID | sha256:f4b3ef433dc23b5d07696015a77df58127afc8e7a932cb6e83d7beb627882a07 | sha256:b1f6f82bbda798476b3b63eb8c0362d255d7e26ad543fff11311d37201df5af2 |
| Server version | PostgreSQL 18.1, Debian 18.1-1.pgdg12+2, x86_64 | Same |
| Non-template databases | 20 | 5 |
| Non-template database total | 1,420,134,124 bytes, about 1.32 GiB | 56,090,726,843 bytes, about 52.24 GiB |
| Host data directory | /data/probata/volumes/pgdata | /data/probata/volumes/casebible-pg18 |
| Disk usage, du -sh | 1.5G | 54G |
| Container PGDATA | /var/lib/postgresql/18/docker | Same |
| Published port | 100.91.190.107:5432 | 127.0.0.1:5475 |
| Additional ingress | Docker alias probata-db on probata, project, project_pg networks | Docker alias casebible-pg on coolify/project networks; legacy alias fgz1n7useplhk0t91uk7k1aw; Tailscale Serve 100.91.190.107:5433 -> 127.0.0.1:5475 |
| Preload | pg_duckdb,pg_stat_statements | pg_duckdb,pg_stat_statements |
| DuckDB role setting | platform_duckdb | Empty |
| WAL / archiving | replica / archive_mode off | replica / archive_mode off |
| Limits | max_connections 100; max_replication_slots 10; max_wal_senders 10; max_worker_processes 8 | Same |

Both use UTF8 and en_US.utf8 libc collation. Database totals and filesystem sizes measure different things.

probata-db also mounts the schema initialization file read-only and /data/proffer/source-objects read-only. Those mounts must remain part of any replacement cluster that requires the same server-side file access.

Host /data: 492G total, 318G used, 171G available. RAM: 22 GiB total, approximately 12 GiB available at the first sample. All 8 GiB swap was allocated; a subsequent brief vmstat sample showed no active swap-in/out in that interval. This is not an I/O or restore-throughput benchmark. A 52 GiB migration must budget destination data, dump, index rebuilds and WAL in addition to retaining the rollback source.

## Database inventory

Sizes below are PostgreSQL pg_size_pretty outputs, which use binary units.

### probata-db

| Database | Size | Owner |
|---|---:|---|
| archive | 349 MB | platform_admin |
| backend_package_review_operator_contracts_20261015 | 8110 kB | platform_migrator |
| backend_package_review_operator_results_20261015 | 8150 kB | platform_migrator |
| casebible | 117 MB | casebible |
| cb_integrity_temporal_20261004 | 7974 kB | platform_migrator |
| contextforge | 97 MB | contextforge |
| dawarich | 135 MB | dawarich |
| infisical | 21 MB | infisical |
| investigation_test_advocatio_20261002 | 35 MB | platform_migrator |
| platform | 150 MB | platform_admin |
| platform_baseline_test | 33 MB | platform_migrator |
| platform_preburn_20260830 | 46 MB | platform_migrator |
| postgres | 7886 kB | ai |
| probata_placement_test_20261011_01a12983 | 8774 kB | placement_test_admin_20261028 |
| promotion_custody_test_20261007 | 38 MB | platform_migrator |
| temporal | 107 MB | temporal |
| temporal_visibility | 37 MB | temporal |
| traceiq | 134 MB | vestigia |
| wb_u10_20261021_d6aa0b912e | 8094 kB | platform_migrator |
| wb_u10_20261021_fd518dd8f8 | 7998 kB | platform_migrator |

template0 and template1 are also present. Test/review names are not evidence that their contents may be discarded.

### casebible-pg

| Database | Size | Owner |
|---|---:|---|
| casebible | 52 GB (56,042,395,327 bytes at first sample) | postgres |
| n8n | 23 MB | n8n |
| postgres | 7662 kB | postgres |
| superindex_proof_20261004 | 7846 kB | postgres |
| toolkit_working_catalog_proof_20261005 | 7966 kB | postgres |

template0 and template1 are also present.

The casebible si schema accounts for 55,895,810,048 bytes of relation storage, about 52.06 GiB. Its largest relation, si.si_bucket_objects, is 29,620,240,384 bytes (about 27.59 GiB) including indexes/toast. Other large relations include si_copy, reconciliation snapshots, intake catalog snapshots, si_source_occurrences and si_sort_decisions. No exact row counts were run; pg_stat_user_tables estimates of zero do not prove emptiness.

## Extensions and target-image compatibility

All databases include plpgsql 1.0. Installed extension union:

- btree_gin 1.3; btree_gist 1.8; citext 1.8; fuzzystrmatch 1.2; hstore 1.8; ltree 1.3.
- pg_duckdb 1.1.0; pg_stat_statements 1.12; pg_trgm 1.6; pgcrypto 1.4.
- postgis 3.6.4; postgres_fdw 1.2; unaccent 1.1; uuid-ossp 1.1; vector 0.8.6.

Key database requirements:
- probata-db/platform: the common text/index extensions above, pg_duckdb, pg_stat_statements, PostGIS, pgvector.
- probata-db/casebible: the common text/index extensions, pg_duckdb and pgvector; no PostGIS or postgres_fdw installed there.
- probata-db/dawarich: PostGIS and pgcrypto.
- probata-db/traceiq: pg_duckdb, PostGIS and pgcrypto.
- probata-db/temporal_visibility: btree_gin.
- casebible-pg/casebible: the common text/index extensions, pg_duckdb, pgvector and postgres_fdw.
- casebible-pg/n8n: uuid-ossp.

The probata-db image advertises vector default version 0.8.7 while installed databases use 0.8.6; casebible-pg advertises 0.8.6. Pin exact extension versions during rehearsal instead of silently using target defaults. Both images advertise PostGIS 3.6.4 and the other principal extension packages.

All inspected ordinary/materialized table access methods were heap. No large objects or unlogged tables were reported across the non-template databases. This does not eliminate dependencies on pg_duckdb SQL functions or configuration: platform has 95 DuckDB foreign-server entries, and test databases have additional entries. Their credential options were intentionally not read.

## Application and login dependencies

Verified from sanitized live container configuration unless marked as session or mount evidence.

### probata-db
- ovh-app/platform-api -> 100.91.190.107:5432/platform as platform_api.
- ovh-app/contextforge -> same host/port, database and role contextforge.
- ovh-files/proffer-starter and proffer-worker -> platform as platform_runtime.
- ovh-files/parser-activity-runtime -> platform as platform_runtime.
- ovh-files/dawarich_app -> probata-db:5432/dawarich. Live sessions identify role dawarich.
- ovh-files/temporal-server -> 100.91.190.107:5432 as temporal; temporal and temporal_visibility databases exist.
- ovh-files/infisical -> 100.91.190.107:5432/infisical as infisical. Its Dragonfly container inherits the same URI, which by itself is not proof Dragonfly uses PostgreSQL.
- ovh-files/llm-probe -> 100.91.190.107:5432/casebible as casebible. This is the smaller casebible database.
- casebible-pg/casebible -> foreign server probata_registry -> 100.91.190.107:5432/platform, PUBLIC user mapping with remote role registry_catalog_reader. The foreign tables are registry_fdw.vw_case_identifier and registry_fdw.vw_identifier_dismissed.

Active session sample: casebible 1, contextforge 13, dawarich 9, infisical 5, platform 1, temporal 10. Connections are a snapshot, not a complete dependency census; several clients appear behind a bridge gateway address.

Login roles: ai, casebible, contextforge, dawarich, infisical, infisical_dbadmin, matt, placement_fixture_writer_20261028, placement_test_admin_20261028, platform_api, platform_dba, platform_reader, platform_runtime, platform_worker, registry_catalog_reader, temporal, vestigia and workbench_reader.

- ai and matt are superusers; ai's password validity timestamp is 2026-10-02. Local socket authentication still permitted the inventory. That does not verify a remote password login.
- platform_dba sets role=platform_migrator; preserve the NOLOGIN owner/migrator/group-role model and memberships.
- platform_api and platform_runtime are members of platform_duckdb. platform_runtime also has pg_read_server_files and pg_write_server_files memberships. Those privileges and mounted source files are migration dependencies requiring deliberate review.

### casebible-pg
- ovh-files/superindex and superindex-worker -> casebible-pg:5432/casebible as metabase_ro.
- ovh-files/n8n -> fgz1n7useplhk0t91uk7k1aw:5432/n8n as n8n. One live session confirmed from 172.18.0.3.
- ovh-files/intake-engine -> 100.91.190.107:5433/casebible; read-only role metabase_ro and operations role cb_agent. Tailscale Serve forwarding was verified.
- casebible-inventory-refresh mounts the casebible PGDATA host path read-write and the Docker socket. This is an operational storage dependency that will not be fixed by changing a database URL. Its exact runtime use of that mount was not established.

Login roles: advocatio_desk, casebible_toolkit_recovery_service, casebible_toolkit_working_service, cb_agent, metabase_ro, n8n, postgres, source_placement_runtime and superindex_proof_ro_20261004. postgres is superuser. advocatio_desk defaults to read-only with a 30-second statement timeout.

The custom NOLOGIN role source_placement_writer exists in both clusters with different membership graphs. Global role restoration needs a deliberate collision policy; do not blindly replay both globals dumps.

Family Court Console's similarly named CUSTODY_CASE_DB setting points to SurrealDB, not PostgreSQL. It was not classified as a PG dependency.

## Lettered migration and downtime options

No restore rehearsal or workload benchmark was performed, so elapsed minutes/hours would be unsupported. The outage budgets below state what must fit inside the maintenance window.

**A. Retain two clusters and standardize operations.**
- No migration outage or data movement. Preserve the workload and extension separation.
- Can align backup/restore tests, image pinning, monitoring and documented endpoints in later authorized work.
- Does not reduce cluster count. Lowest immediate risk, especially while the separate pg_duckdb change is in progress.

**B. Move the small probata-db databases into the existing casebible-pg cluster.**
- About 1.32 GiB to migrate, with explicit rename of the smaller casebible database, preserving both datasets.
- Likely the least data-copy work; widest application impact: platform API, ContextForge, Temporal, Infisical, Dawarich, Proffer, parser and LLM probe.
- Per application outage = writer drain + final dump + restore/index creation + validation + endpoint/config switch + application restart. Non-template test databases can be handled separately after deciding retention, not silently omitted.
- Target must retain or support all platform/PostGIS/DuckDB requirements, reconcile roles, and preserve the source-object mount/privileges. This conflicts with an independent decision to make casebible-pg pg_duckdb-free.
- FDW target and 5432 exposure must be preserved or updated. Avoid introducing a self-loop that points at the retired cluster.

**C. Move casebible-pg databases into the existing probata-db cluster.**
- About 52.24 GiB to migrate. Keep the current foundational probata-db endpoint and consumers in place.
- Give the large casebible a new explicit database name, or rename the small one and repoint all its consumers before cutover.
- Outage for the large catalog = writer drain + final 52 GiB dump/restore and index creation + validation + alias/forwarding/config cutover. n8n can have a separate much smaller window.
- Intake Engine :5433, SuperIndex casebible-pg alias, n8n's legacy alias, FDW links and inventory-refresh storage assumptions must be addressed.
- Restore I/O can affect existing probata-db applications even when they are not offline. Budget WAL and rollback space before scheduling.

**D. Build a fresh pinned PostgreSQL 18 target and migrate both clusters in phases.**
- About 53.56 GiB of current database data in total. Best opportunity to define unambiguous names, image/extension versions, roles, network exposure and backups.
- Highest temporary storage and operational work, but avoids building the plan around mutable existing image tags.
- Per-database dump/restore windows remain as in B/C unless using E. Old clusters can remain intact for rollback, with only one designated writer for each database.

**E. Use logical replication into the selected consolidated target to shorten final cutover.**
- Initial bulk copy can run while sources remain online. Final downtime becomes write freeze + replication catch-up + sequence synchronization + validation + endpoint switch.
- Not immediately ready. Source wal_level must change from replica to logical, requiring a planned restart; capacity, publication/subscription permissions, slots and WAL retention must be designed.
- si has 152 tables but only 82 have primary keys. All inspected ordinary tables used default replica identity. Tables that receive UPDATE/DELETE need suitable identities; do not blindly set FULL without testing data types and workload cost.
- DDL, sequences, foreign tables, roles and extension/configuration objects need separate handling. Trial schemas also include tables without primary keys.
- This is an availability trade-off, not the simplest migration. Use only if a measured dump/restore window is unacceptable.

## Preconditions and rollback requirements

Before any option B–E:
1. Decide the target cluster, both casebible database names, role-name collisions, retained test databases, and pg_duckdb policy.
2. Capture approved backups and prove an isolated restore, including roles/ownership, ACLs/default privileges, extensions, foreign servers and user mappings. Protect credential-bearing dumps; do not print or circulate them.
3. Rehearse restoration with pinned binaries and extension versions, measure elapsed time and peak storage/WAL, and run representative application read/write tests.
4. Inventory remaining non-container clients, scheduled jobs and credential/config sources. This read-only audit covered running/stopped Docker metadata on ovh-files and ovh-app plus live DB sessions, not every desktop or external client.
5. Drain all writers, including background workers, job queues and scheduled refreshes. Avoid concurrent writes to both old and new copies.
6. Validate counts/checksums appropriate to the data, schema/role ownership, sequences, grants, foreign queries, n8n workflows, Temporal task processing, ContextForge, Infisical, platform and ingest paths.
7. Preserve source clusters and backups through a defined acceptance window. Endpoint rollback is simple only before accepting writes on the new target; afterward a reverse synchronization or explicitly approved recovery plan is necessary.

No migration, extension removal, restart, dump, backup upload, role change, or dependency repointing was attempted.

## Sources and evidence

- Direct read-only observations: Docker container/image/network/mount metadata, sanitized connection endpoints, PostgreSQL catalogs and pg_stat_activity, df/free/vmstat, ss, selected NAT rules and Tailscale Serve status.
- PostgreSQL 18 pg_dumpall: https://www.postgresql.org/docs/18/app-pg-dumpall.html
- PostgreSQL 18 logical replication: https://www.postgresql.org/docs/18/logical-replication.html
- PostgreSQL logical replication restrictions: https://www.postgresql.org/docs/current/logical-replication-restrictions.html
- Underlying read-only investigation retained separate database/extension catalogs and sanitized observation logs. They are not included in this documentation commit; this report contains the summarized observations and limitations, not a new runtime verification.


## Publication provenance

Prepared 2026-11-04 from the completed read-only investigation. Original report SHA-256: `677d5c8c44118f468bf14c88ef61ca7b5e8ce115d8c49ebe1e5b4c16b1919304`. This documentation copy preserves the dated findings; later live changes require new observations.
