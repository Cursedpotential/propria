# B4 receipt: text vectors copied into SurrealDB `propria.index.chunk`

> _Byline: Claude Code · Sonnet · 2026-11-09_

Copy and verify only. Nothing was deleted from PostgreSQL, the Parquet files or B2. Search still reads PostgreSQL.

## Result

- 447,730 vectors (`nvidia/nemotron-3-embed-1b`, 2048-d, from `si.si_text_vector_nim_20261015` in PostgreSQL `casebible` on ovh-files) are in SurrealDB `surreal-case`, namespace `propria`, database `index`, table `chunk`, with HNSW index `chunk_hnsw`. Nothing re-embedded.
- Row count equals PostgreSQL (447,730, read twice: before and after the index build). No failed rows (the loader's failures file was never created).
- A random 300-record sample was identical value-for-value to PostgreSQL: 614,400 numbers equal as 64-bit floats and as 32-bit floats, same model, same locators. The earlier 200-record sample (409,600 numbers) and 79 deliberately heavy rows (most locators, longest paths) also matched.
- A nearest-neighbour query through the index returns sensible locators (below), but only after the index finished its background merge. Query time is 0.35 to 1.4 s, not tens of milliseconds. See "Open points".

## What was created (all in `surreal-case`, ovh-files)

| Item | Detail |
|---|---|
| Namespace `propria`, database `index` | Did not exist before. No other namespace touched. |
| Table `chunk` | Schemaless table with typed fields `model` (string), `embedding` (`array<float, 2048>`), `locators` (`array<object>`). Record id is the 64-hex `content_hash`. |
| Index `chunk_hnsw` | `HNSW DIMENSION 2048 DIST COSINE TYPE F32 EFC 200 M 16 M0 32`, defined `CONCURRENTLY`. |
| Locators | One record per vector, `locators` is an array: 479,886 locator objects across 447,730 records (1 to 171 per record). Keys: `chunk_id, document_id, version_id, artifact_id, path, filename, chunk_ordinal, char_start, char_end, chunk_kind, resolution, sha1, source_id, snapshot`. `path` is `relative_path`; `vault_key` was identical in every row and is not repeated. |
| Left out | `text`, `title`, `short_summary` (parsed text), `document_type`, `document_date` (derived classification), `indexed_at`. No parsed text is carried. |
| Paths carried as they are | Some paths contain `_quarantine/scrambled-…`. Not filtered or changed. |

The 2,375 rows of `si_chunk_text_20261015` whose `content_hash` is NULL have no vector. They are file locators with `chunk_kind = ''` and `resolution = content_on_b2`, and stay only in PostgreSQL.

## Proof run (before the full load; all proof data removed)

Same code and same host, real vectors from the first hashes in order, in table `b4_proof_chunk` (removed; disk went back to 1.31 GB).

| Measure | 5,000 vectors | 20,000 vectors |
|---|---|---|
| Load time | 48 s (104 rows/s; PostgreSQL read 14 s, SurrealDB write 33 s) | 132 s (152 rows/s) |
| SurrealDB RSS | 246 MB before, 645 MB after load | 1.03 GB to 1.36 GB (15,000 added rows) |
| Disk for the rows | +111 MB (22 KB/row) | +449 MB for 15,000 rows (30 KB/row) |
| `DEFINE INDEX` in one transaction | 7.8 s; RSS +144 MB; disk +232 MB | **Failed after 50 s**: `TransactionConflict` (RocksDB memtable), RSS peak 3.2 GB. Do not use for large tables. |
| `DEFINE INDEX … CONCURRENTLY` | not run | worked: about 20 s; RSS +120 MB (about 6 KB per vector); disk +221 MB (about 11 KB per vector) |
| Nearest-neighbour query | about 62 ms | about 65 ms |
| recall@10 vs brute force (20k) | | 0.92 (EF 40), 0.965 (EF 100), 0.975 (EF 200) |

Estimate made from this, before starting: rows about 13 GB and 70 min; index 5 to 8 GB; process RSS 7 to 9 GB; host had 12.6 GB available on top of SurrealDB's 4.7 GB RSS; abort line 3 GB available during the load and 2 GB during the index build.

Two defects found and fixed during the proof: a folder emoji in one path was sent as a JSON surrogate pair that SurrealDB rejects with HTTP 400 (now sent as raw UTF-8); a request carrying many long-path rows could exceed the body size (requests are now capped at 3 MB, retried, then split to single rows).

## Load (detached on ovh-files, `nohup`, reading PostgreSQL and writing SurrealDB on the same host)

- 447,730 rows in 4,638 s (77 min, 97 rows/s): PostgreSQL read 1,309 s, SurrealDB write 3,327 s. Batches of 100 rows, `INSERT … ON DUPLICATE KEY UPDATE` (a batch sent twice leaves one copy), keyset resume on `content_hash` with a state file.
- Disk for `/data/probata/volumes/surreal-consolidated`: 1.31 GB before, 14.72 GB after the load (+13.4 GB, 30 KB/row). SurrealDB RSS 4.18 GB after the load (peak 5.03 GB). Host available memory never fell below 10.4 GB during the load.

## Index build

- The `DEFINE INDEX … CONCURRENTLY` initial scan reported `ready` after 822 s. SurrealDB 3.3.4 then merges the records into the graph in the background (`INFO FOR INDEX` field `building.compacting`, true until merged). That merge ran about two hours at roughly 3 to 4.5 CPU cores and finished at 06:29 UTC (watcher log). Until then a query reads the un-merged records one by one: 155 to 190 s per query, and the query's own vector was often missing from its top 5.
- Peak disk during merging was about 32 GB (RocksDB compaction cycles); settled disk is 22.2 GB total, so the table plus index take about 20.9 GB (rows 13.4 GB, index about 7.5 GB).
- SurrealDB RSS 6.1 GB (peak 7.5 GB). Host available memory stayed above 10.7 GB. Host swap rose from 0 at boot to 4.5 GB (shared with the other services on the host).

## Verification, each run after the merge finished (all against the live data)

| Check | Result |
|---|---|
| Row count | 447,730 in SurrealDB, 447,730 expected: OK (also OK before the index). |
| Sample of 300 random records vs PostgreSQL | 614,400 numbers, 0 mismatches (64-bit and 32-bit), 0 model, 0 locator, 0 missing. |
| Nearest-neighbour, query vector = a stored vector, K 5, EF 40, 6 queries | 342 to 632 ms. Top hit was the record itself at distance 0.000 in 3 of 6; in the other 3 the record was not in the top 5. Neighbours are near-duplicate chunks of the same kinds of files: `MyActivity.html`, `message_N.json`, `Records-….json`, `timeline_….csv`. |
| Same, K 10, EF 100, 12 queries, vs PostgreSQL's own HNSW | The record itself was in SurrealDB's top 10 in 12 of 12 (PostgreSQL: 10 of 12). Top-10 overlap with PostgreSQL's top 10: 111 of 120 (0.93). SurrealDB median 962 ms, max 1,436 ms. |
| Not run | Brute-force recall at full scale (a full read of every vector). Recall figures at 20k are in the proof table. |

Example result row shape (`SELECT meta::id(id), vector::distance::knn(), locators[0].filename, locators[0].path FROM chunk WHERE embedding <|10, 100|> $q`): hash, distance, filename, and the vault path.

## Sign-off figures for deleting the old copy (not done; Matt's yes needed)

| Old copy | Rows | Bytes | Note |
|---|---|---|---|
| PostgreSQL `si.si_text_vector_nim_20261015` (with its PostgreSQL HNSW index) | 447,730 | 7,629,045,760 (7.1 GiB) | Backup is in B2: `b2:salem-data/superindex/_backup/20261109/si-vectors-messages.dump` (see `2026-11-09-b0-superindex-backup.md`). |
| Parquet vector files | not identified | | The B0 receipt found no `si_datasets` objects in the catalog. |
| PostgreSQL `si.si_chunk_text_20261015` | 482,261 | 2,911,944,704 | Holds the text. Not part of this move; it is the parsed-text clearing step (PLAN-v2 WP 3.3). |

Do not delete the PostgreSQL vectors before the search is repointed (B5): the search service still reads them.

## Open points

- **Query speed.** 0.35 to 1.4 s per nearest-neighbour query at 447,730 vectors, against about 65 ms at 20,000. The documented default for `SURREAL_HNSW_CACHE_SIZE` is 256 MiB, while the F32 vectors alone are about 3.7 GB; the graph itself is held in RAM outside that budget. A larger cache is a plausible fix and also plausible for the slow build, but I did not test it: it needs a restart of `surreal-case`, which Docstore, Container Studio and the Brain share, so it is Matt's call. B5 should measure it before relying on the latency.
- **Merge after writes.** Any large later write to `chunk` makes queries slow again until the background merge finishes (`INFO FOR INDEX chunk_hnsw ON chunk` shows `compacting`).
- **Recall.** At K 5, EF 40 a stored vector missed itself in 3 of 6 queries on this data (many near-identical chunks); at EF 100 it did not miss in 12. B5 should use EF 100 or more.
- **`fct`.** The `fct` namespace exists again on `surreal-case` (44 tables, 15 rows, not the 533 archived rows). `proffer-worker` re-applies its schema at boot. Not touched.
- **Host swap** is 4.5 GB in use on ovh-files; not caused only by B4, but B4 raised SurrealDB's RSS to 6 GB.

## Image vectors (`si.si_image_vector_jina_v4_20261015`, not moved)

- 28,733 rows, 21 MB, model `jina-embeddings-v4`, **128-d**, one row per image patch: key `(identity, patch)`, `embedded_at` 2026-10-14 to 10-15.
- Only 39 distinct images (165 to 779 patches each, 737 on average). `identity` is a file SHA-1: all 39 match `si.si_copy.sha1`; none match the text chunks.
- Different shape from the text vectors: many vectors per image (late-interaction multi-vector), 128 not 2048 dimensions. It fits the same loader pattern and an HNSW index would be cheap at that size, but a result needs per-image scoring (best patch per query patch), not one nearest vector per file. PLAN-v2 §4 already names a separate `image_vec` table. PostgreSQL holds only 39 images; the 10-29 export named in PLAN-v2 (`b2:salem-data/superindex/_migration/weaviate-image-vectors-v1-20261029`) may hold more and was not read.

## What was removed

- All proof tables; `/home/ubuntu/b4_run` and `/tmp/b4` on ovh-files (scripts, logs, state files). Copies of the scripts are in the shared notes folder `side-session-notes/local_501220fb-d9f4-42c0-b966-167aa261176f/b4/`, outside the repo.
- No secrets were printed or written; credentials were read from the containers' environment inside the scripts.

## Choices I made that nobody specified

HNSW parameters (M 16, M0 32, EFC 200, cosine, F32); one record per `content_hash` with a locator array; which fields count as locators and which as parsed text; the 3 MB request cap and the abort lines; building the index `CONCURRENTLY` after the load; searching with K 10 and EF 100 in the checks.
