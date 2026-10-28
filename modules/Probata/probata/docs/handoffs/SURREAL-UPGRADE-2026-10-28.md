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

## Actual API journey and independent persistence proof — 28 October, 16:00 UTC

The second real-component API run passed using the retained synthetic fixture.
It exercised the compiled Go placement API and Temporal workflow, actual PostgreSQL,
B2, Python workspace Activity, SurrealFS, and the authenticated Workbench BFF.
The existing Workbench image ran with reviewed candidate API and built UI files
mounted read-only. This was an isolated execution of actual components, not a new
production application image or a browser-acceptance result.

The first attempt failed before the BFF started because a nested static mount was
under a read-only API mount. Independent readback confirmed all twelve PG table
counts unchanged, one Surreal home seed, zero B2 objects and zero Temporal
executions. Recovery preserved the same eight sealed original/credential inputs,
used separate attempt receipts, and corrected the mount. Eight focused Linux
recovery/shutdown tests passed. No fixture was deleted or silently reseeded.

The Go build history also remains preserved: the first command bypassed the
committed vendor tree; the corrected offline build then hit its 180-second limit.
The final build reused that compilation cache and finished in 23 seconds within
its 600-second bound. All 95 required dependency versions matched the committed
vendor manifest, including SBV. Binary size: 53,638,184 bytes; SHA-256:
`2cf70b525b9388879c0759324183d4a2a6b7f3189f6f068c4bb177f948e8ddb5`.

The successful journey registered and placed unit `pivot-fixture-689b-source-v1`,
revision `1`, with receipt `receipt:pivot-fixture-689b-operation-v1`. Preparation,
GET reopen and repeated POST returned equal workspace results. Both originals
and their first-ten-byte range responses matched. DEV write requests returned 409.
The source correction used the preserved Go/API implementation from `9afc74868`
with the subsequent `e5341a54cd97a669d5cfdd4537e3c5e9371c1e0c` recovery composition; exact source manifests are owned
by implementation chat `01a18259-689b-7812-a006-f688a238ed7e`.

Independent verification after runtime shutdown read the complete PG unit/receipt,
the actual three persisted SurrealFS files, and each exact B2 file version through
the native download API. PG matched the API after only the documented revision
string conversion; every persisted pointer named the PG receipt's exact version.

| Original | Bytes | Independently downloaded SHA-256 |
|---|---:|---|
| `conversation.json` | 348 | `8439299e1eb67a8f4be5f9bba3d86dcc2b7da82bc0f6ecae405a26eb645c32a4` |
| `draft.md` | 88 | `908d996ced99cefdff2d7d585d14499b87e0b267d226cb6a8342b55c9147c20b` |

The API receipt SHA-256 is
`f717eefb8a20c45967ff546142596a1f382502c624b511f2ab59c883e0d31215`.
Independent PG state SHA-256 is
`b6da760f87af0e74689180f916ab0efdd52cc8cfd34ed811e9b1560901901415`.
The comparison first held raw values in memory; a subsequent read-only extraction
retained the raw PG JSON and exact SurrealFS text, all matching the prior hashes.

Actual Temporal histories were independently captured from the unique fixture
queue. All three executions completed: placement (41 events), first workspace
preparation (11 events), and repeated preparation (11 events). Their run IDs are
`01a1833b-b2ed-757f-90fd-a0ab1777187c`,
`01a1833b-cc36-78e7-9969-d0d45b6f7e56`, and
`01a1833c-0080-7330-881b-38859bad8472`. Full bounded history files remain private.
At 16:00:44 UTC, independent inspection found all four owned process groups absent,
the exact test container stopped, and all three test listener ports absent.

The retained backup is `/data/probata/backups/workspace-first-api-20261028`.
Eleven safe artifacts, including both failed/successful launcher receipts, the
actual PG dump, SurrealQL export, API/readback/closure receipts and full Temporal
histories, were copied to
`b2:salem-data/db_backups/propria-pivot/20261028-first-workspace-api/` and each was
independently downloaded and hash-matched. Four subsequently captured raw readback
files were also copied and byte-matched. Credential directories were excluded.
The backup manifest itself was uploaded and byte-matched, SHA-256
`bc125d89f6c1f05fc17bbe97e8ac731ac8ce10b87c705b8bc0be3ca7739c52b0`.
This new fixture backup has not yet undergone a full restoration drill.

The actual browser journey, production application release, extraction of complete
AI branches and created works, investigation/legal adoption, and broad data
migration remain separate work. The live SurrealDB upgrade is complete; this API
proof does not substitute for those remaining outcomes or authorize a cutover.

## Browser image prerequisite — 16:34 UTC

One assigned no-network probe completed in 5.416 seconds using the existing exact
devbox image `sha256:0c2aa34d674197af334af48d7eb4bdb6d051b3a986cbef711d8eee8037ddc21b`.
The image itself contains the reviewed Node 22.23.3 and Chrome 154.0.8037.97 binary
bytes. All resolved dynamic libraries were hashed; none were missing. This checks
image contents independently of the existing devbox's writable container layer.

The probe ran as UID/GID 1000 with no network, a read-only root, 512 MiB memory,
0.5 CPU and 128 PIDs. Its exact retained container
`97afd472323e6deff6f3ba2cae144322fe25c1bfbef1c6addf1f05ede9a964e1`
was independently confirmed exited with code zero. No browser, application request,
installation or image pull occurred. Actual Chrome sandbox/mount compatibility
and browser acceptance remain pending the separate real browser composition.

Host receipt: `/var/tmp/propria-browser-image-probe-20261028-r1/result.json`.
The locally retrieved 27,391-byte receipt matched SHA-256
`97f918e0c05fb2b59c24e8c4df44bc2c78b6378b514bbcd737ce1f22e0adc83a`.

## Current continuation — use existing services

Later on 28 October, the release coordinator applied the owner's direct instruction in
chat `01a17251-d7d0-7210-94c0-3e418ef896fc`, message
`01a18372-3054-70b2-a898-169acc73faff`, to simplify verification around existing
infrastructure. This infrastructure lane independently read that human message.
The owner's immediate correction stopped an extra database/two-container helper
approach for eight SQL tests in another lane. The coordinator also directed H04
to preserve its prepared browser stack without executing it and move to minimal
integration into existing Workbench, Go, Superindex and Temporal services.

H04 browser source `e38f11f8e` and its handoff `fb44435d0` remain preserved,
unexecuted. No additional test stack is being prepared or started by this lane.
The completed real API/store proofs, native upgrade restore drills, backups and
closed image prerequisite remain valid within their stated scope. Actual browser
acceptance and production activation of the SurrealFS application routes remain
open; the continuation is existing-service integration, not the extra composition.
