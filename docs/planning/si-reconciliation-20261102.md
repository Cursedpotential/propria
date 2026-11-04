# Superindex reconciliation: one schema, one index

> _Byline: Claude Code · Opus 5.5 · 2026-11-02. Proposal; nothing here has started._

Matt, 2026-11-02: nothing has gone through Intake yet. Take every agent's sources, reconcile them into a single schema, note and date where everything is, and keep the most valuable copy: richest metadata and oldest real date, one or two copies. One index, one set of data.

This matches the owner decision in `case-bible-architect/specs/consolidation_retention_policy.md` (2026-10-04), which this plan follows: up to two survivors per same-source set, chosen independently for oldest credible date and richest metadata, with damaged copies kept as recovery material and every copy's location preserved.

## What exists now (read 2026-11-02)

`casebible` on `casebible-pg` has 35 schemas; `raw_duck` alone has 74 tables and 17 views, 43 GB.

| Source | Rows | Holds |
|---|---|---|
| `raw_duck.bucket_objects_current` | 2,454,452 | Every B2 and R2 object, listed 2026-10-28. R2 rows have no SHA-1 |
| `raw_duck.source_occurrences` | 1,557,432 | Local, Drive and OneDrive copies, frozen 2026-09-14 |
| `raw_duck.drive_objects` | 1,982,637 | Drive files by observation |
| `raw_duck.reconcile_*_20260920` | Up to 1.5 million | Codex's reconciliation |
| `raw_duck.sort_decisions` | 5,153,245 | Earlier keep and junk decisions |
| `raw_duck.integrity_hold`, `corrupt_recovery` | About 100,000 | Zero-fill and damage findings |
| `raw_duck.atomic_units` and members | 608 units, 128,834 members | Export packages |
| `raw_duck.comm_events_20260918` | 551,877 | Messages after deduplicating |
| DuckDB files on ovh-files | 1,080,505 raw messages, plus six extraction attempts | Timeline and September 24 attempts |
| `si_backup_probata` | 36 tables | Faces, screenshots, enrichment, labels |
| `si.si_alias` | 5,795 | Names, numbers, handles |
| Facebook pilot Parquet | 101,365 kept messages | Packages from one export |
| Superindex Parquet | 482,261 chunks, 447,730 vectors | Documents indexed through 10-15 |

## Proposed schema: `si` in `casebible`

| Table | One row per | Holds |
|---|---|---|
| `si_location` | Place anything lives | Bucket, drive, server folder, database or file; listing date; complete or partial |
| `si_copy` | Copy of a file | Location, path, size, hashes, version, first and last seen, device, platform, app, kind |
| `si_content` | Distinct bytes | Hashes and size, where known |
| `si_unit` | Container or package | Parent, members, complete or partial |
| `si_date` | Date claim about a copy | Type, raw value, source, confidence, accepted or rejected and why |
| `si_integrity` | Check on a copy | `verified_good`, `zero_byte`, `all_zero`, `corrupt`, `truncated`, `partial`, `unknown`; how it was checked |
| `si_keep` | Decision on a same-source set | Date winner, metadata winner (one or two), reasons, or unresolved |
| `si_relevance` | Decision on a copy or unit | Case, personal, junk, unclear; who decided and why |
| `si_derived` | Piece of existing processed work | What was extracted from which copy, by whom, when, and where it is |
| `si_alias` | Alias and person | Already built |
| `si_hash_link` | MD5 known to be the same bytes as a SHA-1 | Bridges B2, which has SHA-1, to everywhere else, which has MD5 |

Rows carry the table and date they came from, so nothing loses its origin. Duplicates follow Matt's rule: same device, platform and app only.

## Order

1. **Load (no B2 reads):** fill `si_location`, `si_copy`, `si_content`, `si_unit`, `si_date`, `si_integrity` and `si_derived` from what's already recorded. Report the conflicts between agents.
2. **Pick from what's known:** apply date and metadata winners where the evidence is enough. Everything else stays unresolved, not guessed.
3. **Check bytes:** integrity scans only where selection depends on it, and only with the size and cost stated first.
4. **Retire:** once a source table is fully folded in and read back, move it to a backup schema and drop it from daily use. Matt deletes.
5. **One index:** rebuild search from the survivors only.

Reconciling the `si` schema doesn't move or delete anything; moving is Container Studio's job, below.

## Known problems to resolve

- R2 listing rows have no SHA-1, so matching R2 to B2 relies on MD5 from older tables, with coverage to measure.
- `modtime` runs from 1970 to 2106, so it needs quality flags.
- `source_occurrences` is from 2026-09-14 and may no longer match the desktop.
- Older tables use dropped names and paths, including desktop paths in `si_backup_probata`.
- 12 test schemas in `casebible` should be removed by Matt or quarantined.

## Container Studio (Matt, 2026-11-02)

Container Studio has an embedded version and a standalone version, both writing to the same place. It works between the catalogs:

1. Read the Superindex (`si` in `casebible`).
2. Classify containers and packages.
3. Write manifests.
4. Move them to the proper Case Vault location: a programmatic, server-side prefix change, verified before the old copy is removed (Matt, 2026-11-02). This is the cleanup, not an agent delete. Matt says anything deleted from B2 gets written to another bucket.
5. Migrate that data into the new Intake SurrealDB database and prepare it for processing.

   _Clarified 2026-11-04 (owner):_ accepted containers and packages go into the platform catalog in SurrealDB `intake/context`; processing writes the content there too. `si` only marks which copies became which package in which container, with the destination path, and its job is done. Plan: `docs/planning/container-studio-20261104/PLAN.html`.

Read until corrected: embedded means inside the Workbench, and standalone means the desktop app.

Today, at `E:/AI_Workspace/Projects/ContainerStudio`: classifying and manifests exist; reading `si`, moving within B2 and writing to the Intake SurrealDB don't. It writes only to its own local database. The cloud agent's plan at `docs/planning/container-studio-20261101/PLAN.html` exports accepted records to a PostgreSQL intake catalog, which differs from step 5.
