# Propria pivot: real SurrealFS runtime readback — 28 October 2026

Byline: Codex / GPT-6. Coordinator chat 01a18259-689b-7812-a006-f688a238ed7e.
Status: one implemented and tested runtime increment. Full Intake/Probata rebuild, migration and production deployment remain incomplete.

## Ownership and source
Four existing chats received the same owner request; no new chats or subagents were created here. The owner archived 6899. Sibling 68a5 released its duplicate audit; sibling 68a7 completed the donor/integration inventory and released ownership. Existing Workbench coordinator retains its active release work. No shared Workbench packet or dirty main files changed.

Parent tracker: https://github.com/Cursedpotential/propria/issues/31. H04: https://github.com/Cursedpotential/propria/issues/35.
Implementation worktree: E:/AI_Workspace/Projects/Propria/_worktrees/pivot-surrealfs-runtime-20261028
Branch: codex/pivot-surrealfs-runtime-20261028
Base: e66f83600445e30f21eb86c88e5795c8822e8944 (retained H04 continuation).
Donor: https://github.com/surrealdb/surrealfs/tree/0b031af1d26248117a9776d37e0702f33fb61684
Donor metadata declares MIT; no standalone LICENSE found in this checkout. Distribution review remains open.

## Implemented
Added projections/surrealfs_runtime.py: validated explicit intake/analysis namespace, database, actor and credential-free RPC URL; root actor forbidden; DB-scoped authentication; private /home/{actor}/units; owned connection closes on context exit. Read-only facade reuses existing PG-authority/persisted-manifest comparison and exact member-pointer return. Credentials are excluded from binding repr. No schema provisioning, acceptance, B2 GET, filesystem mutation tools or publisher exposed by this runtime reader.
Added pinned isolated requirements and an opt-in actual SurrealDB/SurrealFS process-restart test.
This accepted-placement adapter is not a context-ingestion gate. Context availability must remain independent of placement acceptance, hashing and evidence promotion.

## Actual verification
Host: ovh-files, 100.91.190.107. Isolated root filesystem path /var/tmp/propria-pivot-20261028; no production namespaces used.
Actual SurrealDB binary copied read-only from production image, version 3.2.4; actual donor SurrealFS 0.2.0 at pinned commit; SDK 3.0.0b8, Python 3.14. Isolated synthetic intake/runtime_fixture DB with generated test credentials.
Final run: propria-pivot-proof-r5 transient test cgroup, MemoryMax=2G, CPUQuota=100%, TasksMax=128, LimitNOFILE=1024, RuntimeMaxSec=120. 33 passed in 15.29 seconds; process exit 0; peak resident memory 317.7 MB, swap 0. Temporary server processes terminated by test finally. Database files and logs retained.
Verified real disk persistence across test server termination/start, fresh client/database login, exact five-member pointers, changed accepted-version rejection, working draft and derived note persistence, DB-reader write denial and other-actor private-file denial.
PG authority is a synthetic injected fixture. No actual B2 source-byte GET, complete parser execution, production route, UI journey, or end-to-end migration is proven.
Targeted Ruff E,F,I,UP,B,SIM and git diff --check pass.
Exact local/VPS source readback:
- surrealfs_runtime.py SHA256 990152b92a12f970de0bb9f2ecd86034ae40b4a34920b9c3d58be67ea4e7d7a1
- test_surrealfs_runtime_integration.py SHA256 3f5e666787cd4c59aafe702c7fd8110b547df4890b4f3365b93440eebafcf22d

Failed attempts retained: first server aborted under an overly restrictive virtual-address-space limit; an unrelated inherited placement test lacked its shared_placement source in the bounded test payload. Second runtime attempt exposed DEFINE USER grammar rejecting a password parameter; test setup now uses a JSON-quoted generated test credential. A later assertion expected QueryError but actual donor raised PermissionDenied; corrected to that precise class. The final 33-check selection excludes the incompletely transported placement suite. No passing result is claimed for that inherited omitted test.

## Inventories, backup and readback
Private runtime receipts: E:/AI_Workspace/Projects/Propria/.local/pivot-runtime-20261028/
Includes LIVE-INVENTORY.json, every test-r1 through test-r5 log, requirements-tested.txt, initial and final source archives.
Final source archive SHA256 de716e4df7ddc054f9c7c43111e893aa73dace79f60b620140fb1f8c410a5d31.
Sibling donor packet: E:/AI_Workspace/Projects/Propria/.local/pivot-source-integration-audit-20261028-68a7/
All 127 original donor rows preserved; 29 inspected files pinned and reread. README SHA256 929277da55973b71c7d885b7405512f097ba288df4f3954ab6177347b00db7dd. This is a bounded inventory, not proof every source/corpus/donor has been migrated.
Fresh Coolify history reports Workbench latest finished deployment c85bb43507f103eb257eed95a67b0c4afe0ea7cf and Intake engine 957d2efd74a4406e132a2ea0b849f44f8abf0aa5. Host /data had 46 GB available. Production SurrealDB remains 3.2.4 and healthy. Raw host/Coolify observations retained; summary health is not application acceptance.
B2 backup manifest independently reread using existing ubuntu rclone config:
b2:salem-data/db_backups/surrealdb/propria-consolidated/20261027T121313Z-2e5b8907-pre-v3.3.4/manifest.json
SHA256 a883f051b618f9cd1f63f4976a6a6b7cc3feae8761b11e20b469d3c6f02b04fd matches local retained manifest and prior tracker. Initial attempt under root had no b2 remote and failed; corrected explicit config succeeded. Only manifest reverified this turn; earlier all-object verification and failed full Intake restore remain dated evidence. A full restore is still unproven.

## Remaining integration and migration gates
Existing Intake pins surrealdb==2.0.0; donor requires 3.0.0b8. Isolated requirements do not silently alter its production environment. SDK compatibility and legacy codec behavior need a coordinated migration before linking this reader into live Intake.
Publishing still requires same-unit/revision serialization across workers; existing H04 writes have no CAS. This reader does not add a concurrent publisher.
Actual placement authority, database principal/actor binding, B2 exact-version byte return and Workbench selected-unit navigation need application integration and live validation.
Portable master native/compose/crossformat/reopen paths preserve AI components; active-path text extraction cannot substitute for complete export inventory. Created-work-to-editable-legal-draft adoption needs persisted target revision and source/version/span readback.
Synapse user-filter fallback and memory-only checkpoints, Taro fallback to in-memory checkpoints, Brain domain pack mapping, standalone DuckDB migration and all five complete source-format journeys remain outstanding.
No corpus migration, production schema change, production deployment, original move, purge or cutover occurred. Legacy worktrees and services preserved. Rollback of this increment is exclusion of this isolated branch; no production rollback is necessary. Production cutover remains explicitly owner-approved only.
