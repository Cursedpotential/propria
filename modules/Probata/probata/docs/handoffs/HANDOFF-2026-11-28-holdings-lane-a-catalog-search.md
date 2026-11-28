# Holdings Lane A catalog and search

- **DEAD** — SuperIndex remains retired.
- **PIVOTED** — External Holdings uses DuckLake with existing PostgreSQL metadata, DuckDB reconciliation and a persistent Tantivy projection. Unity remains the legacy read path pending verified cutover.
- **RULINGS** — Lane A owns `deploy/duckdb-elt/holdings/`. Lane D owns the service wrapper, gateway and release. Work uses the canonical main checkout and the existing ovh-files VPS. Keep the public test package and existing inventory sources intact. TASK-66 remains in progress under TASK-24.
- **UNCOMMITTED** — Backend code is in `089204cec1be0552216fc59c7fc2db838aa625e8`, verified on GitHub main after push. The shared checkout contains concurrent work from other lanes.
- **BLOCKED ON OWNER** — Automatic approval review rejected the command to persist the bounded inventory and provider metadata payload to `s3://salem-data/holdings/operational/task69-canary-20261128/`. The command did not execute. Exact payload and destination authorization was requested.

## Objective and references

Implement and verify historical inventory replay, scoped occurrence and exact native version resolution, content reconciliation, and external lexical search for the integrated Holdings release. Governing sources are the pinned [development plan](../../../../../docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md) at `ab0137ebd`, [TASK-66](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-66), and integration [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69). The [implementation and historical crosswalk](../../deploy/duckdb-elt/holdings/README.md) identifies the remaining legacy joins and consumer parity checks.

## Actual VPS results

| Gate | Evidence |
| --- | --- |
| G2 historical replay | From the retained Delta v7 active Parquet part ending `394dee334a8d-6.parquet`, imported 1,000 real source IDs into `holdings_task66_parquet_20261128` in the existing `holdings_ducklake` PostgreSQL database. First pass took 0.737 s. Second pass took 0.599 s and inserted zero rows. Snapshot remained 2. The read-only reattach returned 1,000 distinct IDs and 701,044 physical Parquet bytes. Peak process RSS was 347,328 KiB. These Parquet files reside on the VPS. |
| G3 native identity and copies | Re-read all six exact native versions of the three retained public package members through B2 and Drive. Streamed 38,909,386 bytes and independently matched each retained SHA-256. DuckDB returned three cross-provider pairs with independent membership edges and no matches outside each caller grant. Real legacy rows verified same-size/different-digest nonmatches, weak SHA-1 candidate classification and original locator history. Two B2 rows with the same basename under one root resolved to two distinct exact versions. |
| G4 search | Tantivy 0.27.0 returned both public README occurrences for body-only `indexing` and phrase `"metadata extraction"`. Filename, native-ID lookup, exact observation/native version resolution, pagination and one-root filtering passed. A caller with no grant retrieved no hits. Twelve quality-view checks used real historical rows. The 1,000-row historical sample contained 968 unknown and 28 excluded-quality rows. |
| G7 replay and recovery | After catalog reopen, snapshot 3 held the 1,000 historical and six native observations. Replaying the six native records inserted zero rows. Projection replay wrote zero documents and reopening a copied Tantivy directory returned both body hits. The projector rejected a mismatched exact-version request. The public index occupied 41,657 bytes. Peak native-check process RSS was 159,968 KiB. |

## Runtime handoff

- The separate public-only release canary uses the existing PostgreSQL database `holdings_ducklake`, metadata schema `holdings_task69_public_20261128`, snapshot 2 and exactly six observations from one public fixture dataset. `DATA_PATH=/data/duckdb-elt/holdings-canary-20261128/parquet` and `HOLDINGS_INDEX_PATH=/data/duckdb-elt/holdings-canary-20261128/index` resolve through existing host bind `/data/probata/volumes/duckdb-elt/holdings-canary-20261128`. The managed ELT uid 10001 read the staged Parquet and Tantivy metadata. SHA-256 matched the devbox on both. Physical sizes were 11,481 bytes for Parquet and 41,657 bytes for Tantivy. The devbox independently reopened the new PostgreSQL catalog and returned two body hits plus exact metadata and verified copies. Lane D owns the service DSN and authenticated client readback.
- Local-Parquet VPS pilot schema `holdings_task66_parquet_20261128` in the existing PostgreSQL database `holdings_ducklake`. The pilot index is at `/home/kasm-user/work/holdings-task66-parquet-20261128/public-index` inside the existing devbox. The previous pilot schema `ducklake_smoke` reopened with its original 1,000 rows.
- Use provider root grants `("b2", "salem-data", "holdings-evaluation-task24-20261128-51cebd16bb")` and `("gdrive", "matt.salem85", "holdings-evaluation-task24-20261128-51cebd16bb")` for the approved public scratch package only. Historical records were exercised with internal replay roots.
- The canary uses one lexical document per occurrence to preserve distinct filenames, read grants and exact-version resolution. A corpus-wide content projection and inventory joins remain open. No historical whole-corpus rehash or copy was run.
- DuckDB httpfs read the authorized public B2 manifest from the existing VPS and independently matched its 177 bytes and SHA-256. The historical B2 write remains pending. With exact authorization and a working managed mount, initialize `holdings_task69_canary_20261128` at the allocated B2 prefix, replay the bounded source data, reattach using a fresh read-only catalog session, and verify physical B2 Parquet. Keep TASK-66 open until B2 and integrated client acceptance pass.

Engram handoff index `conv_7LvwMAOTdT2Ne40M51Qia`.
