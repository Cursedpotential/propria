# Propria external index recovery

November 27, 2026 · Continuation of [Configure Gemini Drive Librarian](https://chatgpt.com/c/6b079e7f-82a0-83e9-88b2-5db2fe20fccf)

Recover the existing index records for the file estate outside Propria before deduplicating files for Drive migration. Keep historical observations, source occurrences, package membership and candidate recovery links. This document is a source-reconciliation checkpoint.

## External index and provider plan

The librarian discussion settled the purpose of the external index, the direction for bulk storage, and the need for deduplication during migration. The current record leaves the index engine open.

| Layer | Direction from the librarian discussion | Proposed next decision |
| --- | --- | --- |
| Primary bulk files and development library | Move toward the cleaner Google Drive account and its existing capacity. Keep original structure and filenames. | Confirm account identity and permissions, then pilot cloud-to-cloud copies of a small corpus with known duplicates, damage, and linked items. Record exact destination IDs. |
| Operational storage and archive | Keep B2 for selected operational data and protected originals. Treat other B2 holdings, old Drive accounts, OneDrive, R2 history and local drives as sources to reconcile. | Record source coverage and recovery options before assigning migration batches. |
| Content discovery | Evaluate Drive search and Gemini first to avoid embedding the bulk corpus. Reuse existing vectors with known lineage. | Measure retrieval and locator accuracy against known files, plus ZIP, JSON, XML and unsupported exports. Add selective extraction or indexing for demonstrated misses. |
| External index backend | Unity/Delta is the existing baseline. Embedded SurrealDB with SurrealKV was the graph-oriented candidate discussed. An isolated database on the existing SurrealDB service, SQLite with graph traversal, DuckLake, and Iceberg remain comparison options. Community extensions and beta projects are eligible. | Evaluate managed SurrealDB and embedded SurrealKV on the same recovered records. Favor the existing service if isolation, footprint and backup reliability are adequate. Use embedded only if its single process model supports the actual access pattern and can be restored independently. Keep SQLite as the baseline for simpler workloads. Choose Iceberg or DuckLake only if catalog and bulk table operations outweigh the graph requirement. |
| Reconciliation and migration | DuckDB for batch SQL. Use existing cloud transfer tooling and existing orchestration. | Produce a dry-run receipt per batch before any migration. |

### What the index stores and serves

- **Occurrence** keeps the provider, account or drive, native item ID and revision where available, original and current location evidence and observation time. A path-derived identifier from an old projection remains an alias. Moving providers creates a new occurrence linked to the verified source.
- **Content identity** keeps byte length and compatible digests, each with algorithm and source. Comparable digests and size support identity; native hashes, exact locators and receipt evidence each retain their own provenance. Filename and size can suggest recovery candidates.
- **Package and member** keep original member paths, relative structure, nested archives and required members. Use typed relations for attachments, historical moves, equivalent complete representations and suspected replacements.
- **Quality observation** links the exact observed copy or version to the evidence and time. Keep unknown, empty, zero-filled, scrambled, suspect and verified good distinct. A new observation can supersede a prior finding without erasing its history.
- **Lookup** supports filename and path, provider and account, hash and size, member and attachment links, and recovery by historical locator. Default discovery surfaces a usable copy when supported by evidence. Recovery queries retain damaged copies and unresolved candidate links. Drive and Gemini hits resolve to an exact Drive occurrence before use in Container Studio. Adoption stays with the existing Container Studio flow.

### Cutover criteria

1. Replay the recovered sources into a candidate without changing Unity or the historical archives. Rerun imports to verify stable identities, retained provenance and deterministic results.
2. Test exact locator and digest lookup, multi-hop package and recovery queries, incremental moves, concurrent reads if needed, storage footprint and backup and restore. Compare results with DuckDB reconciliation. Include renamed files across providers, one corrupt copy with a good twin, and independent packages that share required bytes.
3. Pilot a transfer where Drive accounts and cloud-to-cloud routes are verified. Resolve duplicate candidates using verified identity and package checks. Copy or reuse verified destination content, preserve the source occurrence, and record the destination ID, validation evidence and member list.
4. Switch external lookup only after the new index proves equivalent coverage for the agreed scope. Keep Unity and the source observations available for readback and rollback. Confirm separately before retiring an index or cleaning up files.

## Backblaze B2 and Unity

Read the archive manifest from `b2:salem-data/server-archives/casebible-pg-si/_manifest/si-archive-20261112.tsv`. The line count returned 177, and the companion drop log returned 116. Selected manifest rows record matching source PostgreSQL and exported Parquet counts and SHA-256 values. These are historical manifest assertions. This pass read the manifest without rehashing the exported objects.

| Archived relation | Rows in manifest | Use in reconciliation |
| --- | ---: | --- |
| `si_copy` | 5,020,594 | Copy and location history. Preserve quality exclusions and original occurrence IDs. |
| `si_content` | 1,212,844 | Historical content identities. Retain original hash algorithm and conflicts. |
| `si_source_occurrences` | 1,577,233 | Source provenance and location evidence. |
| `si_atomic_units` | 610 | Historical package boundaries. |
| `si_atomic_unit_members` | 128,862 | Required package members and grouping. |
| `si_zero_hash` | 196,344 | Historical all-zero hash reference. Its rows describe hash references. |
| `si_chunk_text_20261015` | 482,261 | Historical source mapping for vector reconciliation. |
| `si_text_vector_nim_20261015` | 447,730 | Archived embeddings. Retain model and locator provenance. |

B2 currently lists Unity `files` Delta commit JSON files from v0 through v7. The [November 25 copy-quality handoff](https://github.com/Cursedpotential/propria/blob/main/docs/handoffs/HANDOFF-2026-11-25-copy-quality.md) records 3,204,376 v7 rows, of which 3,111,334 were unchecked, 56,057 empty, 18,791 zero-filled, 17,428 scrambled, 686 verified good, and 80 suspected scrambled. The v7 content and counts were not reread in this pass. A `good_copy_sha1` found by a unique filename-and-size candidate is a recovery lead requiring verification before transfer is skipped.

B2 lists `propria/unity/ref/zero_hash.parquet` (19,262,054 bytes). The handoff reports 249,682 size entries. Compare its schema, unique hash-and-size keys and coverage to the older PostgreSQL reference before treating one as a replacement. Neither reference count measures damaged file occurrences.

The [Unity port receipt](https://github.com/Cursedpotential/propria/blob/main/docs/receipts/2026-11-12-superindex-to-unity-port.md) records `files_r2` v0 at 1,618,692 rows and the `copies` projection v0 at 5,038,026 rows. `copies` was built before the R2 split and covers R2. These dates and scopes preclude using subtraction against either historical `si_copy` or v7 `files` as a missing-file count. D: and F: were historical inputs to that port. E: was outside its stated local provider coverage.

The [SurrealDB vector reshape receipt](https://github.com/Cursedpotential/propria/blob/main/docs/receipts/2026-11-12-vector-index-reshape.md) records 447,730 vectors and 479,886 locators. Its rerun against Unity v2 records 703 unresolved locators and 174 chunks with no resolved locator, all tied to four removed lake refresh prefixes. The archived vector count matches the SurrealDB receipt. A count match does not prove row or model parity. B2 confirmed the backup prefixes `server-staging/ovh-files/backups/surrealdb/surreal-case/` and `surreal-analysis/`. Their generations and live SurrealDB tables remain unchecked.

## Recovery and quarantine records

Paths are below `b2:salem-data/propria/repo-archive/run-output-20261112/modules/Consignatio/docs/receipts/`.

| Evidence | Observation | Reconciliation decision |
| --- | --- | --- |
| `2026-10-02-scrambled-files-all.csv` and `-no-twin.csv` | Both listed in B2 at 9,462,339 and 793,952 bytes. The later handoff records 16,812 rows in the full CSV and says the original tables are absent from the PostgreSQL archive. | Keep the full CSV as the surviving row-level source identified by that handoff. Establish the no-twin subset using its actual keys. |
| `corruption-hunt/quarantine/pg_catalog_quarantine.COMMIT.receipt.txt` and `duckdb_catalog_quarantine.COMMIT.receipt.txt` | Both read. They report identical counts for a 20,512-row hold input, 24,214 flags in `r2_files`, and 9,471 in `final_survivors`. Both record zero flagged rows retaining a matchable hash. | Treat as potentially mirrored audit results. Confirm row-level lineage before adding either pair of totals. Recover original hashes from preserved evidence where available. Maintain all-zero payload and empty-file categories separately. |
| `corruption-hunt/quarantine/b2_move_VERIFY.receipt.txt` | Read. Historical check records 6,362 planned quarantine moves and zero missing or mismatched results. | Use as evidence of historical moves within the recorded scope. Pair with dated keys or item-level move evidence. |
| `corruption-hunt/quarantine/gdrive_move_VERIFY.receipt.txt` | Read. Historical checks passed for a 102-item ID-based batch and a 64-item path-based batch. | Resolve Drive ID-based moves first, then dated path-based moves. Current status still needs readback. |
| `corruption-hunt/b2-presence/20260913-131458-summary.txt` | Read. Historical check listed 96,633 B2 objects and names a per-item survivor gap TSV. The B2 directory contains only the summary and the recorded E: parent did not resolve. | Locate the TSV in backups or relocated receipts. September gaps cannot establish current loss. |
| `d-preservation-native-20261006/` and `drive-inventory-refresh-20261006/native-scan01/` | Follow-through directories and the Drive `scan/` directory were located. The listed primary-finalize directory contained empty stderr files only. | Check other run directories and preserve original provider IDs, source paths and captured times. Empty stderr files do not establish copy success. |

## D:, E: and F: source coverage

- **D:** Reconfirmed `D:\casebible\` databases, raw hash lists, merge plan and backup-manifest CSV. Listed the June exports and `backups\pg\20260622\`, which contains `casebible.dump` plus enrichment, faces and other Parquet files. The June artifact coverage and exact overlap with the November archive remain unverified.
- **E:** The root listing confirmed `e.efu`, the Everything database and `recovery apps.xxh3`. The November 26 checkpoint also records an E: recovery DuckDB with estimated counts of 365,874 disk records and 38,035 index records. Its matched and missing tables each showed an estimated 28,609 rows. Use table counts or trusted file footers before interpreting estimates. The historical survivor gap TSV was not found at its recorded location.
- **F:** Reconfirmed `F:\_quarantine_zero_filled\case\` and `Disk Drill\`, including restored Takeout trees. The earlier checkpoint identified recovered tree maps, Duplicate Cleaner logs and move manifests. The quarantine directory's existence does not verify the condition of current individual files.

## Initial discovery and reconciliation sequence

1. Read the archived `si_copy`, `si_source_occurrences`, atomic membership and zero-hash Parquet schemas and counts on remote compute. Read the corresponding Unity v7 and R2 v0 schemas and project only join keys and quality fields. Keep the original row references and snapshot version on each observation.
2. Compare by provider/account and native ID or dated object key, then by recorded historical location. Compare content separately with compatible hash algorithms and size. Retain ambiguous matches, unverified aliases, historical moves, and repeated occurrences. Keep group membership even when individual files share bytes across packages.
3. Compare the paired PostgreSQL/DuckDB audit records, the two zero-hash references and the full scrambled CSV. Report overlap and unmatched rows by provider and evidence type. Label candidate good copies separately from byte-verified copies. Keep unreadable or missing occurrences traceable to their source and any surviving alternative.
4. Extend the same checks to E: recovery indexes, the D: June dump and exports, F: move evidence, archived SurrealDB generations, and current Drive and OneDrive provider coverage. Reuse existing vector locator mappings. Preserve the 703 unresolved locator cases as a separate comparison against later catalog generations.

The initial SSH route timed out. The tailnet route supplied by Matt reached `ovh-files`, and the comparison below ran there. B2 delivered index and receipt files directly to the VPS. The workstation handled command control and aggregate output.

## VPS comparison results

| Check | Result |
| --- | --- |
| Archived PostgreSQL inputs | Verified SHA-256 and read actual Parquet counts for all five staged inputs: copies, source occurrences, package headers, package members and zero-hash reference. |
| Unity snapshots | Replayed the Delta logs, read the active Parquet parts and confirmed 3,204,376 `files` v7 rows and 1,618,692 `files_r2` v0 rows. Reproduced all copy-quality counts, including 3,111,334 null quality values. |
| Zero-filled digest reference | The new file contains all 196,344 historical sizes with identical MD5 and SHA-1 values, plus 53,338 new sizes. Both references have unique size keys. |
| Historical package membership | The 610 headers and 128,862 member rows had no orphan unit IDs, member-count differences or repeated member keys within a unit. This check validates the historical structure recorded in the snapshots. |
| Archived B2 copies | Of 835,760 archived `b2:salem-data` copy rows, 2,389 matched exactly one current location, 626,028 matched exactly one original location, and 207,343 matched neither. Among the path matches, 628,363 also agreed on size and at least one comparable digest without a conflicting value in the other checked digest. This is catalog agreement across historical snapshots. The unmatched rows need a second pass for renamed copies, content equivalents and other surviving sources. |
| R2 and other providers | All 1,618,692 archived R2 copy rows had one path match in `files_r2` v0. Archived copy rows for local D:/F:, Drive and OneDrive also had one path match each in the compared Unity snapshot. These are historical catalog matches. Confirm present availability and exact versions independently. |
| Source occurrence B2 targets | Only 114 of the recorded target paths matched an original location in Unity v7 under the direct locator rule, with none at the exact current path. Compare historical prefix changes, native IDs, archived inventory generations and hashes before interpreting those gaps. |
| Scrambled CSV and no-twin subset | All 949 no-twin rows matched the 16,812-row full CSV on both keys, byte size and SHA-1. In v7, exact current or original locations matched 31 recorded B2 keys, 4,227 proposed quarantine keys and 12,731 recorded twin keys. These categories can overlap, and a locator match cannot validate the twin's bytes. |

The first reconciliation batch is complete. Remaining work includes B2 unmatched content and version matching, current provider coverage, D:/E:/F: evidence, Surreal backup and vector locator coverage, and a backend comparison using representative records. No source files moved, no production index was created, and no provider was cut over. The backend recommendation is a proposed evaluation order.

