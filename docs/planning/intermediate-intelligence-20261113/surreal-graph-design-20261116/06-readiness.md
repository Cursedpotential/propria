# Deployment readiness: what must be true before any analysis-graph DDL is applied

> Byline: Claude Code · Opus 5.5 (surreal-orchestrator) · 2026-11-16. Review only; nothing applied.
> Inputs: `03-graph-adviser.md`, `04-specialist.md` §E, `05-graph-adviser-rev.md`, the live reads in `02-orchestrator-live-read.md`, the owner rules.

## Verdict

**Not ready to apply.** The design is complete enough to build from, but five things must happen first, and two of them are Matt's alone:

1. **Matt's decisions** (lettered in the final report): D1 home database, D2 geo-move source, D6 reference home, D3 device side, D5 file table, D10 created-works home, D12 S8 index location. Q26b (what his tick means) does **not** block DDL: it is one projector rule over stored decisions.
2. **Matt's go-ahead to apply DDL at all** (owner rule: confirm before new design, config or schema changes). This design is advice; it is not that approval.
3. **The 11:22 hold** ("nothing moves yet") blocks the geo move, the reference copies into analysis and the Brain → analysis copies. Defining empty tables is not a move, but it is still item 2.
4. **Four data facts nobody has yet:** the SMS Backup & Restore attribute census on one real XML (it generates the typed raw fields); which initial hash the Unity catalog holds per file (sha1 or sha256; it fixes `source_file`'s key); the registry export (2 people, 31 phone aliases) that seeds reference; per-device message volumes.
5. **The applying user:** `analysis/main` has no users; `propria_admin` is a root-level user whose role was not read (`INFO FOR ROOT` was outside the allowed statements). Name the user and confirm its role first.

## Preconditions checklist

| # | Precondition | How it is checked | Owner |
|---|---|---|---|
| P1 | Matt answers D1, D2, D3, D5, D6, D10, D12 (defaults in the final report) | His written answer | Matt |
| P2 | Matt approves applying the DDL | His written answer | Matt |
| P3 | The 11:22 hold is lifted for the specific moves (geo move; reference copy; Brain → analysis copy) | His written answer, per move | Matt |
| P4 | A verified backup exists. The nightly `surreal-intake-backup` already exports every `surreal-analysis` database to `b2:salem-data/server-staging/ovh-files/backups/surrealdb/surreal-analysis/<UTC>/<ns>.<db>.surql` with a `.sha256` (commit `ddb352370`). Confirm the latest run holds `analysis.geo`, `analysis.geo2`, `analysis.main` and `propria.platform` and that the sha256 reads back. No new copy is made, so the hold is not touched; an extra on-demand export needs Matt's go | `rclone lsl` on that prefix plus a sha256 read-back, from the VPS | geo owner / ops |
| P5 | The applying user is named and its role confirmed (`INFO FOR ROOT` or `INFO FOR USER`); `vestigia_geo` is re-created on any geo-move target | INFO read | ops |
| P6 | `DEFINE NAMESPACE reference` / `DEFINE DATABASE case` (or the D6 choice) are explicit statements, never an implicit `USE`: `USE` silently creates a misspelled database for an EDITOR/OWNER | `INFO FOR NS` after | implementer |
| P7 | The S2 attribute census on one real SMS XML is done, and the raw tables' typed fields are generated from it plus the format registry | Census output: distinct attributes per element | implementer |
| P8 | Unity's per-file hash column is known (sha1 vs sha256) and the `source_file` ID rule fixed to it | Unity column read | implementer |
| P9 | The registry (PostgreSQL `registry.*`) is exported to a file (Matt 21:29 said it was dumped; no path found tonight) | File path plus counts by person and identifier kind | Matt / main |
| P10 | The DDL lives in the repo as dated, tracked `.surql` files, split per layer under the 1 MiB `POST /sql` body cap | `git ls-files` | implementer |
| P11 | Each layer file is wrapped in `BEGIN … COMMIT`; `OVERWRITE` for tables, fields, indexes, events; `IF NOT EXISTS` for types and analyzers; `MIGRATE EXISTING ROWS` or option types for fields added to populated tables (compatibility level 4) | Specialist §E2–E3 | implementer |
| P12 | Code coupling points are listed for repoint at the geo move: `server/geo/__init__.py:75,82` defaults, the 24 `vestigia/db/graph/*.surql` `USE … DB geo2` lines, `ops/build_graph.py` and loaders, the Workbench Geo card; and D9 (geo loaders stop writing `person`) | Grep list in the implementer's plan | implementer |

## Build order, each step with a read-back on real data

Testing is live (owner policy): the real empty target is the test bed; test rows are marked and purged after read-back. No new database, container or instance is created for testing. Each forms the specialist marked UNTESTED is settled by the step that first applies it, with an `INFO FOR TABLE` read-back; if it fails, the specialist's fallback form is applied in place.

| Step | Builds | Read-back that passes it |
|---|---|---|
| 0 | P1–P12 | All answered or verified |
| 1 | Reference home DDL (`reference/case` or D6 choice): shared types, `person`, `identifier`, `identifies`, `device`, `holder_of`, `behavior_definition`, `issue_definition`, `parse_key`, `draft_work`, `draft_revision`, `reference_revision`; seed from the registry export | `INFO FOR DB` key sets equal the script; counts equal the registry export by person and identifier kind; `person:katrina_kinzel` is the key geo uses |
| 2 | Analysis home core DDL (D1 target): types, analyzer, `source_file`, reference copy tables; copier run | INFO compare; copy `(id, ref_rev)` pairs equal reference |
| 3 | Messaging: per-format raw tables (from P7), `source_provenance`, `thread`, `message`, `call`, `same_message`; one real SMS XML, Matt's chosen threads only | Distinct attributes per element in the XML = typed fields + `extra` keys, **0 missing**; every message has a sender and receivers as identifiers; a second run writes **0** new rows; query (b) returns in time order |
| 4 | Knowledge tables, `item_revision`, `review_decision`, `review`, said_by / mentions / describes / participated_in / occurred_before, `chat_turn` | One kept item end to end; the §6 replay (correct speaker, re-extract) leaves the correction intact and writes no duplicate (checks I07, I03); the lock event refuses an UPDATE on `review_decision`; test rows purged |
| 5 | Geo move (D1/D2), after the hold is lifted for it: fingerprint compare of geo vs geo2, export/import into the target, repoint P12, re-create `vestigia_geo` | Per-table counts before = after; the geo plan's 87-read baseline passes; Workbench Geo card checked live |
| 6 | `timeline_entry`, `lane_mismatch`, and the geo-endpoint parts of `evidence_relation` (need geo in the same database) | Query (c) on one real week returns all three lanes |
| 7 | `evidence_relation` and the 15 predicate tables, defined empty | One marked test row; query (g) traverses it; purged |
| 8 | Indexes under load | `EXPLAIN` (plain) for queries (b), (c), (d), (e), (g) names the intended index; FULLTEXT built after bulk load (`REBUILD INDEX`) |
| 9 | Vectors (only when an embedder is chosen for analysis items) | `INFO FOR INDEX` build status; memory headroom against the live 447,730-row 2048-d HNSW in `propria/index` on the same 14 GB container |

## Risks to watch at apply time

- `/import` is not atomic (commits per statement, 422 on any failure): import into an empty target and switch only after counts match.
- Events and ENFORCED checks are deferred during import: re-check edges after a geo import.
- A non-`CONCURRENTLY` `DEFINE INDEX` inside a transaction that already wrote that table is refused; on populated tables define indexes in their own statement or `CONCURRENTLY`.
- Locks by event stop accidents only: any database EDITOR or OWNER can `REMOVE EVENT`. A recurring `INFO FOR TABLE` check on the lock events, and the nightly B2 export, are the real guards until writers are record users with table PERMISSIONS.
- Inside `DEFINE FUNCTION`, blocks or `FOR`, 4.0.1 reads the whole table for array parameters, `IN` and compound indexes: keep the deliverable queries top-level.
