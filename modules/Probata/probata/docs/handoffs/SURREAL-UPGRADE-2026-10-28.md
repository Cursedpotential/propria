# SurrealDB 3.3.4 deployment and workspace infrastructure receipt

Byline: Codex, 2026-10-28. Owner explicitly directed the Surreal pin upgrade and
the first real SurrealFS-backed Intake/Probata slice. This receipt records the
database increment; it does not claim the complete application journey is live.

## Verified live

- Existing consolidated Coolify application `qkcbapa8ozh4ynda2u69055z` on ovh-files
  now runs `surrealdb/surrealdb:v3.3.4`, healthy. Deployment
  `dzte0o2lpm3ix32ruikv2ntl` finished. Ports 8471, 8472 and 8473 independently
  returned `surrealdb-3.3.4`.
- Image digest: `sha256:649a60a3b9c0177d9923c938e1c2563e48cde2a9d06ac2c0519714be719b02af`.
- Source pin: commit `a9a0b491b5c6b3acd2f9f48e7c0576b32d1521ac`, branch
  `codex/surreal-upgrade-20261028`. Coolify retained an old commit metadata field
  after branch repointing; it was explicitly reconciled and read back to this SHA.
- Existing Surreal environment values, including credentials and cache settings,
  port bindings and both data bind mounts matched the pre-upgrade snapshot.
  The image's anonymous `/logs` volume rotated during deployment; prior volumes
  were not purged. No legacy namespace was retired or moved.
- Before creating the new workspace database, post-upgrade readback matched the
  restored pre-upgrade inventory exactly: 16 databases, 300 tables, 849,441 rows.

## Backup, restore and rollback

Private receipts are retained on ovh-files under
`/data/probata/backups/surreal-upgrade-20261028` and
`/data/probata/backups/surreal-upgrade-final-20261028`.

The first cold copy matched all 37 source files (1,872,726,920 bytes), including
a second source read after copying. Separate restored copies opened under 3.2.4
and 3.3.4 and returned identical per-database/per-table counts. The official
3.3.4 binary archive matched the GitHub release SHA-256
`6593071833ad9c85cf533cf70b1643eb08966c868f8624001e30839ea29a2689`.

A fresh final cold copy immediately preceded the upgrade: 34 files,
1,233,768,859 bytes. All files again matched source and copy. Its compressed
archive was uploaded to
`b2:salem-data/db_backups/surrealdb/propria-consolidated/20261028-native-final-pre-v3.3.4/cold-copy.tar.gz`
and downloaded through rclone for independent hashing. Both hashes were
`a9015743dfdf2272ad3c166ed0c1b38491df82d902b96d7ea96163476e0b6f6b`.

The earlier 27 October logical-export restore failure is not represented as
fixed: this upgrade used a newly verified native backup/restore instead.

Rollback preserves the current upgraded database first, stops its writers through
their owners, stops the database through Coolify, restores a retained native copy
to a new path, and restores the previous 3.2.4 source/configuration. Never downgrade
the current RocksDB directory in place or overwrite it with an older snapshot.
Any post-upgrade writes, including new workspaces, must be reconciled before a
rollback cutover; this receipt grants no destructive cutover authority.

## Implemented and tested source

- Python SDK pin upgraded from 2.0.0 to 3.0.0b8; SurrealFS 0.2.0 pinned to donor
  commit `0b031af1d26248117a9776d37e0702f33fb61684`. Lockfile regenerated on VPS.
- Existing graph adapter now unwraps SDK 3 statement results and translates its
  explicit NULL sentinel while retaining the adapter's Python None semantics.
- Final focused compatibility suite: 56 passed, including a real 3.3.4 process
  test of explicit NULL, compare-and-set and exact replay. Actual SurrealFS
  persistence/restart suite against 3.3.4: 8 passed. These tests use synthetic
  data and do not establish PG/B2/UI journey acceptance.
- Retained failed attempts: a nonexistent test filename and a missing pyarrow in
  the small test environment; both corrected by the full locked environment.
  The initial real SDK test used an unsupported DDL password parameter; corrected
  to a generated, quote-free literal and rerun. Initial bootstrap checks wrongly
  assumed zero donor seed rows and allowed database switching outside the denial
  handler; corrected read-only verification confirms the expected `/home` seed
  and the cross-database denial. Logs remain retained.

## Workspace infrastructure and remaining application release

The new namespace/database is `intake/workspaces`; the existing namespaces remain
separate. Pinned donor schema SHA-256:
`abdd119915f5feee18247b336893bbfd01b704d390a49091323c816a9ba43f6f`.
The new `propria_workspace` database editor can read its one initial `/home` seed
and cannot select `probata/docs`. Credentials are private host files, not source.

Commit `7fc5201d3` configures the existing Superindex API/worker with scoped
credentials, a dedicated BFF service token, persistent same-host lock directory,
the existing placement relay and Temporal queue `proffer-v1`. It also installs
git for the pinned donor dependency. This application configuration is prepared,
not yet deployed in this receipt.

Implementation owner: chat `01a18259-689b-7812-a006-f688a238ed7e`. Infrastructure
and independent review: chat `01a18259-68a7-7621-8356-c86b7ed29fce`. Existing
Workbench release owner coordinates the missing Go placement API and workflow
registration. The running placement endpoint returned route-level 404; the
real PG-to-workspace-to-original browser journey remains pending that reviewed
release. No original case package, evidence promotion or production app cutover
is claimed here.

## Subsequent real PostgreSQL prerequisite, 28 October

Read-only production inventory confirmed that Case Bible had no placement API
schema, tables or writer role. A separate retained database was therefore created
on the existing PostgreSQL 18 service using `platform_dba` / `platform_migrator`:
`probata_placement_test_20261011_01a12983`. The fixture has a restricted login,
the required non-login writer role, and the test's exact guard. No canonical
Case Bible schema or data was changed.

The implementation owner ran the existing `TestSourcePlacementDisposable` with
the actual migration: PASS in 0.39 seconds. Independent readback confirmed 12
placement tables, 11 functions, 6 units, 3 operations, 2 receipts, and zero direct
table privileges for `source_placement_writer`. All synthetic rows are retained.
SQL source SHA-256:
`032f832a2aa3efb09823e414da973c7a97cf0fc9a7996100ec7cb68150745bc5`.

A custom-format `pg_dump` (72,327 bytes) was read through `pg_restore --list`,
uploaded to B2 and independently downloaded for hashing:
`b2:salem-data/db_backups/postgresql/propria-pivot/20261028-retained-placement-test/placement.dump`.
SHA-256: `b477c789629cc81de70defe4c6f50469e0484a8e6a6386c50732868ccfe144d0`.
This verifies the archive readback, not a full dump restoration. The original
test database remains available. The production placement API, Go registration,
application deployment and full browser journey remain separate pending gates.

## Retained coexistence infrastructure and exact image transport

The additive application fixture uses the same retained PostgreSQL test database,
with login `placement_fixture_writer_20261028` inheriting only the existing
function-based writer role and no direct placement-table privileges. Its separate
Surreal database is `intake/workspaces_fixture_20261028`, with database-scoped
editor `workspace_fixture`. Private credential files and a persistent same-host
lock directory are provisioned; no production case schema or identity changes.

The existing Workbench image was exported by exact image ID on ovh-app, streamed
to ovh-files, independently hashed there, imported and inspected by exact ID:
`sha256:fe6c3254ccd1b7fec58993ed1fc0fbd015f3a1bd962675dc3bbf833d8ab70d09`.
Both hosts retain `/var/tmp/propria-workbench-image-20261028/workbench-fe6c3254.tar`.
Archive size is 306,214,912 bytes; SHA-256 is
`985312066cde91077e98a5782f87f748ba4e9a43223c157d996b87055804042d`.
This operation started or stopped no container and changed no production route.

A bounded read-only, version-inclusive listing of
`b2:salem-data/validation/propria-pivot-20261028/SourceCorpus/` returned an empty
array with exit zero before the proposed fixture run. No original object or
source-return proof existed under that prefix at that observation. The
implementation owner is responsible for the real synthetic seed and API run.

The first offline Go build subsequently failed on an omitted local SBV replacement
directory and missing pinned module-cache entries, as reported by its execution
owner. Its failed log and process-closure receipt are retained. Source/dependency
repair and the actual API/browser journeys remain in progress; the image transfer,
fixture provisioning and prepared independent store/Temporal readers do not
establish end-to-end acceptance or a production application deployment.
