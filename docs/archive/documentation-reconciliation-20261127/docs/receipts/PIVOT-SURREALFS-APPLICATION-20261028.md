# SurrealFS application slice — 2026-10-28

Byline: Codex, implementation coordinator, chat 01a18259-689b-7812-a006-f688a238ed7e.

This is an implementation checkpoint, not deployment or owner acceptance. Source is
committed at `b27111c328b5cfc851eaaf6fc43d8628a814790b`. It continues
the real-donor runtime in 5b976de7b. Dependency/infra commits a9a0b491b and 7fc5201d3
were integrated as 381523204 and 8cf586d22. The owner's current fresh-build request
and governed document `document:h3ertoc04xh46h1of7gv` supersede older architecture
assumptions. U02 owns the compact/expanded dashboard composition; this slice adds
only source-backed workspace operations to the existing package selection.

## Implemented

- Existing Superindex API: dedicated service authentication before subject use;
  server-derived private actor home; exact unit/revision/receipt selection; GET
  verifies every persisted pointer against a fresh existing placement authority read.
- Preparation/retry: a separate Go `PrepareUnitWorkspaceWorkflow` and registered
  Python `superindex_prepare_unit_workspace_activity`. Credentials and source bodies
  stay out of workflow history. Repeated requests join a running exact-selection
  workflow; completed requests may recheck the same immutable projection. HTTP
  disconnect/timeout does not cancel the durable operation.
- Actual SurrealFS publishing: add-only deterministic pointers, database-wide kernel
  lock on the shared persistent volume, manifest written last and read back. Lock
  ownership releases with the file descriptor/process. All publishers must use the
  same endpoint spelling and same-host lock volume; multi-host publishers are not
  supported by this lock implementation.
- Workbench BFF: derives subject only from existing authenticated request state,
  relays to Superindex, verifies exact manifest selection, rechecks the PG placement
  receipt and provider pins before source return. Originals use the existing
  allowlisted, version/ETag/length/range-verified stream. No original is copied into
  SurrealFS.
- Sources package panel: explicit prepare/retry and open/reopen, native member
  selection, original preview and download, unresolved-member visibility. Unsafe
  JavaScript numeric revisions fail closed instead of being rounded into a pointer.
  Full string-revision migration of the older placement UI is still outstanding.
- DEV preparation fails before dispatch. Context ingestion and evidence admission
  are not invoked by this package-workspace operation. This accepted-placement
  adapter is not a general prerequisite for context access.

## Verification and limits

All jobs ran on VPSs; no desktop browser was launched. Retained runtime artifacts
are in `/var/tmp/propria-pivot-20261028` on ovh-files, with separate per-run state.

| Check | Observed result |
|---|---|
| Mapping/auth/lock regression | 46 passed; actual cross-process kernel lock, synthetic catalog fixtures. |
| Real SurrealDB 3.2.4 / SurrealFS runtime and API | 54 passed, 32.89 seconds; 364.7 MB peak, no swap. Includes persistent process restart, concurrent prepare/retry, cold reopen, actor separation and drift refusal. |
| Real SurrealDB 3.3.4, after Temporal source integration | 56 passed; 56.549 seconds total service runtime, 265.6 MB peak, no swap. Two additional worker registration/name checks included. API dispatch is substituted with the actual projection operation in this component test; it does not establish a running Go/Temporal workflow or actual PG/B2 integration. |
| Go superindex workflow package | `go test -p 2 ./superindex` passed; Temporal test environment verifies exact large revisions, retry and wrong-receipt rejection. |
| Workbench BFF | 2 passed in an isolated, network-disabled container using the existing Workbench image and current source. Synthetic authority/provider seams; exact-version mismatch and unconfigured source root refused before HEAD. |
| Workbench web | lint: zero errors/25 existing warnings; build passed; smoke: 318 total, 307 passed, 11 skipped, zero failed; Storybook passed. No live browser acceptance claimed. |
| Source lint | Focused Ruff E/F/I/UP/B/SIM and Git whitespace checks passed. |
| Final dispatch bounds / replay contract | 3 focused service checks passed after bounding Temporal connect/start/result waits. The client is a test double here; no live queue claim. |
| Actual PostgreSQL 18 placement repository | `TestSourcePlacementDisposable` passed in 0.39 seconds, without skip or cleanup. Actual SQL applied twice in a retained isolated DB; actual restricted-role, identity, optional/missing membership, receipt and boundary-race checks executed. |

Retained setup failures: initial BFF test had no writable temporary directory and
failed before collection; corrected run used its own retained temporary bind. The
first Go command named a host binary absent outside devbox; the corrected command
used the existing devbox Go installation and isolated caches. No failed assertion
was hidden or turned into acceptance.

## Actual release prerequisites

The authenticated existing Go endpoint on `100.91.190.107:8091` returned plain 404
for `/reference-import/placement/units/unit-synthetic-pivot-probe-nonexistent`.
Current live Workbench also lacks `app.service.placement`. Independent read-only
casebible PostgreSQL inspection found no `source_placement_api`, no
`raw_duck.source_placement_*` tables, and no `source_placement_writer` role.
The October 11 placement development handoff recorded real PostgreSQL tests skipped;
syntax checks and synthetic adapters were never a production deployment.

The existing placement SQL and actual Go repository test passed retained isolated
PostgreSQL verification. No production placement DDL is authorized
by this checkpoint. The current Workbench parent owns review and coordinated release
of the missing Go/PG dependency, workflow registration and BFF configuration. New
Go workflow source alone does not register it in the running worker.

Infra sibling 01a18259-68a7 reports the consolidated SurrealDB upgrade to 3.3.4 live
and healthy, with native backup/readback and before/after equality for the 16 existing
databases, 300 tables and 849441 rows. Its source-traced infrastructure receipt is
separate; this application checkpoint does not independently recertify that backup.
The new private `intake/workspaces` DB, DB-scoped editor, service credential and
shared lock directory are prepared on existing infrastructure.

## Retained PostgreSQL verification

Infra sibling provisioned only the guarded test DB
`probata_placement_test_20261011_01a12983` on existing probata-db18, using the documented
DBA/migrator path, with a test-only owner login and nonprivileged NOLOGIN
`source_placement_writer`. The historical fixed guard names are test compatibility
identifiers, not case identities. Case Bible canonical tables were not changed.

The parent ran the exact existing Go test through devbox with a private DSN file.
Independent infrastructure readback found 12 placement tables, 11 functions,
6 units, 3 operations and 2 receipts, with zero direct table grants to the writer.
All test rows remain. Source SHA-256 pins:

- SQL: `032f832a2aa3efb09823e414da973c7a97cf0fc9a7996100ec7cb68150745bc5`
- Go repository: `ea3e840ad6705aeae57b9070987c60877adcb6877460e4f25590ca5251fa061d`
- Go test: `c328a23c578eae7fc0cbf9afed69b5dc4908a283107e7c1509938a06970dc60a`

Infrastructure also reports a retained custom pg_dump (72327 bytes), readable
pg_restore TOC and matching B2 download:
`b2:salem-data/db_backups/postgresql/propria-pivot/20261028-retained-placement-test/placement.dump`,
SHA-256 `b477c789629cc81de70defe4c6f50469e0484a8e6a6386c50732868ccfe144d0`.
This is archive readback, not a full restore test. Its source receipt is
`/data/probata/backups/surreal-upgrade-final-20261028/placement-test-readback.json`.

## Parent-owned integration proposals

Neither shared file was edited. Exact proposals are retained locally under
`.local/pivot-runtime-20261028/`:

- `parent-worker-registration-r2.patch`, against b27111c32: register the new
  workflow after SuperIndexCycleWorkflow and update the count/name expectation.
  SHA-256 `64041e195f0f7d3a4d35d8c846cce5bca1d11832fdc8dbaab807d0b60bd0850f`.
- `parent-workbench-config.patch`, against live c85bb435: set the existing
  Superindex URL, dedicated service-token path and read-only token bind.
  SHA-256 `554f7ebd4bdd149c03b1bdee8668c022ae699232f20298ebcc0d704b0b597fa9`.

Both pass `git apply --check --cached`; neither was applied here. The earlier
registration proposal had a Windows decoding error in a comment; it is retained
as failed history and must not be used. The r2 proposal explicitly decodes UTF-8.
The Workbench parent retains sole release/config/shared-registration ownership.

## Remaining acceptance

Reviewed production Go placement and workflow
registration release; actual Temporal worker retry/reopen; coordinated existing
Superindex and Workbench deployment; one retained synthetic package with real
provider versions; original-byte readback; actual browser open/preview/retry/reload;
then the larger extraction/investigation/legal-adoption slices. The buildkit visual
composition, complete donor adoption and full corpus migration remain separate work.

Legacy sources, source packages, evidence and prior worktrees remain preserved. No
purge, destructive move, evidence promotion or production case cutover was performed
by this implementation chat. No credential or private case body is in this receipt.
