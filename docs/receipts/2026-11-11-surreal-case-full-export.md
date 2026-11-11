# surreal-case full logical export to B2 — 2026-11-11

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (export run by Claude Code · Fable 5 the same day)_

**Why:** a verified backup of every database on surreal-case (SurrealDB 3.3.4, Coolify app `qkcbapa8ozh4ynda2u69055z`) before any schema or version change, including the pending v3 → v4 upgrade, which is one-way.

**Where:** `b2:salem-data/db_backups/surrealdb/surreal-case-full-20261111/`, one `<namespace>--<database>.surql` per database, from HTTP `/export` as `propria_admin`.

**Method:** the first run staged each export in ovh-files `/tmp`. That is a 12 GiB tmpfs, which the `propria.index` export filled ("No space left on device"). The partial file was removed. The second run streamed `/export` straight into `rclone rcat` with no local copy. Bytes were counted in flight and matched against the B2 listing for each file. Databases already verified by the first run were skipped.

| Database | Bytes | B2 |
| --- | ---: | --- |
| analysis.brain_system | 191,726 | OK |
| analysis.brain_tenant_propria | 191,433 | OK |
| analysis.geo | 48,089,554 | OK |
| consignatio.intake | 231,441,199 | OK |
| container_studio.workspace | 115,635,362 | OK |
| court_filing_system.documents | 40,489 | OK |
| intake.context | 5,857,158 | OK |
| probata.docs | 1,108,866,623 | OK |
| probata_memory.memory | 1,827,994 | OK |
| propria.index | 13,752,743,900 | OK |
| propria.platform | 527 | OK |
| **Total (11 databases)** | **15,264,885,965** | DONE |

**Not included:** surreal-analysis (`:8479`, v4.0.1) is a separate container.

**Note:** `container_studio.workspace` was exported before the tag DDL (`tag`, `tagged`) was applied the same day. The restore copy has the Doc-1 tables but not the tag tables.

**Server leftovers:** the run log and the streaming script were in `/home/ubuntu` on ovh-files. Their content is captured here, and they are removed after this receipt is committed.
