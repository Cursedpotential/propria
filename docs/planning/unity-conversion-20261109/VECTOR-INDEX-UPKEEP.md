# Vector index upkeep: keeping `propria.index` current as files arrive

> _Byline: Claude Code · Opus 5.5 · 2026-11-12. **Design only. Nothing here is built.** Written for Matt on the vector-index reshape brief (Matt's "Go", 2026-11-12 13:02). Facts were measured live on 2026-11-12. The design choices are Claude's and are marked as such; Matt decides them, and he alone decides any re-embed._

## Where it stands (measured 2026-11-12)

| Item | Value | How it was checked |
|---|---|---|
| Vectors | 447,730 in SurrealDB `propria.index.chunk` (surreal-case 3.3.4), 2048-d, HNSW `chunk_hnsw` | `chunk_count` count index, 1–3 ms |
| Model of every stored vector | `nvidia/nemotron-3-embed-1b`, embedded without `input_type` (2026-10-14 12:44 to 10-15 10:56 UTC) | PostgreSQL `si.si_text_vector_nim_20261015` `GROUP BY model`: one value |
| Files covered | 5,797 distinct file sha1s; 479,886 locators | `si.si_chunk_text_20261015` |
| Chunk text | 534,826,487 characters (average 1,195, max 2,400), about 134M tokens at 4 characters per token | same table |
| Locator to catalog map | `propria.index.chunk_file`: 479,886 rows on catalog version 2; 390,421 matched by `original_location`, 88,762 by sha1, 703 not matched (four deleted lake refresh folders) | `docs/receipts/2026-11-12-vector-index-reshape.md` |
| Nothing writes `chunk` | It is a one-time copy of the Superindex vectors (B4, 2026-11-09) | schema has no events; no writer in the repo |

### The stored model is not Matt's primary embedder

- Matt's primary text embedder is `nvidia/nemotron-3.5-embed-1b` (LiteLLM route `embedding/nvidia/nvidia/nemotron-3.5-embed-1b`).
- Probed live on 2026-11-12 from ovh-app:
  - 2048-d.
  - It **requires** `input_type`: without it, LiteLLM answers 400 "input_type parameter is required for asymmetric models".
  - It batches: 4 texts in 0.33 s, 32 in 1.02 s, 64 in 1.63 s, with texts of about 1,200 characters.
- The stored vectors come from a different model, embedded without `input_type`. Vectors from the two models cannot share one index or one query: a query embedded with one model is not comparable with vectors from the other.
- So new files cannot simply be added with the primary embedder. Either everything stays on `nemotron-3-embed-1b` (option A below), or everything is re-embedded once (option B).

## The identity rule this design rests on

- The catalog's `file_id` is `sha256("<provider>:<bucket>/<current key>")` (`unity_files_refresh_b2.py`). It **changes every time a file moves**: checked on a live row, the id matches the `archive/` key and not the `consignatio/` key.
- So `file_id` cannot be the identity of a vector or of a file across renames. The rename-stable keys are:
  - **content**: the file `sha1` (and later `sha256` / `quickxor`, which unity-port is adding as nullable columns);
  - **lineage**: `original_location`, which the catalog refresh carries across known renames.
- `propria.index.chunk_file` stores exactly those (`catalog_original_location`, `sha1`). It keeps `file_id` only as "as of `catalog_version`".
- A rename therefore changes nothing in `propria.index`. The Workbench resolves the current path from the catalog at query time (`search_catalog.current_locations_sync`).

## Upkeep flow (Claude's design; one Temporal Activity per step)

Each step is one Activity under the standing ATOMICITY rule (`modules/Probata/probata/AGENTS.md`):
- bounded input and output;
- references passed, never payloads;
- safe to run twice.

The workflow (proposed name `VectorIndexUpkeep`) runs after each catalog refresh writes a new Delta version of `casevault.index.files`.

| # | Activity | Input → output | Idempotency |
|---|---|---|---|
| 1 | `catalog_diff` | Two Delta versions of `casevault.index.files` (time travel) → a worklist file on B2 (`propria/unity/_work/vector-upkeep/<version>.parquet`) with three lists: **new content** (a sha1 not seen before), **moved** (same sha1 or original_location, new current location) and **gone** | Pure function of the two versions |
| 2 | `refresh_chunk_file` | The new catalog version → `chunk_file` rows updated (`catalog_version`, `file_id`, `match`). Today this is `modules/Consignatio/casebible/tools/vector_index/chunk_file_map.py`: 4.5 to 6 minutes for all 479,886 rows, 1,000 rows per upsert, memory-gated. **It reads its locators from PostgreSQL `si.si_chunk_text_20261015`, which belongs to the retired Superindex and is marked for clearing.** Before that table goes, the script must read its input (chunk, locator_path, sha1) from `chunk_file` itself, by full-id or indexed reads, never from `chunk` | `INSERT … ON DUPLICATE KEY UPDATE` keyed by locator `chunk_id` |
| 3 | `select_for_embedding` | The new-content list → the files to embed. Usable files only, each unique content once (Find-8). Never excluded by folder or prefix (owner hard rule 2026-11-05) | Keyed by sha1 |
| 4 | `extract_text` | One file reference (B2 key, streamed) → a text reference. Uses the existing parser for that type (Go engine first, Python for uncovered formats, coverage-based routing) | Keyed by sha1 and parser version |
| 5 | `chunk_text` | Text reference → chunk list reference. Uses Chonkie, the current chunking rule (neural chunking only where a task justifies it). `content_hash` = sha256 of the chunk text, the same construction as the stored ids (checked 2026-11-12: sha256 of the UTF-8 `text` equals `content_hash` on 20 of 20 PostgreSQL rows), so new chunks dedupe against existing ones | Deterministic for the same text and chunker version |
| 6 | `embed_chunks` | Up to 64 chunks → vectors. Calls the LiteLLM route of the chosen model, with `input_type="passage"` where the model needs it. Skips every `content_hash` that already has a vector under the same model, checked by point lookup `chunk:<hash>` only | Keyed by content_hash and model |
| 7 | `write_vectors` | Vectors and locators → `chunk` and `chunk_file`. At most 1,000 records or 3 MB per statement, `TIMEOUT 30s`. Locators are merged, not replaced. Memory gates: pause above 6 GiB container and abort above 8 GiB; host MemAvailable floor 6 GiB | Upsert keyed by content_hash and chunk_id |
| 8 | `verify_batch` | The batch ids → count delta via `chunk_count`, point reads of a sample, and `INFO FOR INDEX chunk_hnsw` until `compacting` is false | Read-only |

**Gone files** keep their vectors: the same content can exist elsewhere, and history is not erased. Their `chunk_file` rows simply stop resolving; the Workbench shows the recorded path with `resolved: "unresolved"`.

### Rules learned the hard way on 2026-11-12

- **Never read `chunk` with an open-ended record range** (`chunk:x..`, even with `LIMIT`). On 3.3.4 it materialises the whole range, and it OOM-killed surreal-case twice on 2026-11-12.
- **Scope:** this is about bulk-reading the raw table, not about search.
  - Search never walks the table. A query by meaning uses the HNSW index (`fn::vector_search`, top-k). Names, paths and hashes go through the catalog.
- **Walking every record** (maintenance, re-embedding, mapping):
  - use ranges bounded at both ends (`chunk:\`a\`..\`b\``, small slices), or
  - use exact-id lookups, or
  - read the small side table `chunk_file` / the source table.
- Every statement carries `TIMEOUT`.
- (Claude Code · Opus 5.5 · 2026-11-12, after Matt asked how search works under this rule.)
- After a large write, `chunk_hnsw` merges in the background (B4: about 2 hours at 3 to 4.5 cores for 447,730 records). Searches are slow until `compacting` is false.
- Write in small batches and let the merge finish before the next large batch.
- A `$parent.id` subquery inside the KNN SELECT is planned as a full TableScan of `chunk_file` (24.8 s). `fn::vector_search` therefore looks up `chunk_file` per hit with a bound value (about 16 ms).

## The re-embed question (Matt decides)

| Option | What it means | Cost |
|---|---|---|
| **A. Stay on `nemotron-3-embed-1b`** | New files are embedded with the old model, with no `input_type`, the same as the stored vectors. The search keeps using the same model. | No re-embed. The index stays off Matt's primary embedder. The old route still answers: 32 texts in 1.72 s on 2026-11-12. NIM retires endpoints without notice, which is a risk. |
| **B. Re-embed everything once with `nemotron-3.5-embed-1b`** | Embed all 447,730 chunks into a versioned table (proposed `chunk_v35` with its own HNSW index), then switch `fn::vector_search` and the search's query embedding (`input_type="query"`) in one step. | Detailed below. |

The cost of option B:
- **Tokens:** about 134M tokens.
- **Time:** at the measured rate (64 chunks in 1.63 s), about 3.2 hours of calls in one stream. That assumes NIM's sustained rate limit allows it, which was not measured. The original run took about 22 hours.
- **Money:** not checked. The NIM account's billing or credit terms were not looked up.
- **Disk:** about +21 GB on ovh-files while both tables exist (rows about 13.4 GB, index about 7.5 GB). `/data` has 157 GB free.
- **Index build:** an HNSW build of about 14 minutes plus about 2 hours of merge (B4), with surreal-case RSS rising by several GB. That instance is shared with Docstore, the Brain and the case store, so it needs a quiet window and the memory gates above.
- **Text source:** the chunk text is only in PostgreSQL `si.si_chunk_text_20261015` (the Superindex, retired). Option B must run before that text is cleared (PLAN-v2 WP 3.3), or the files must be parsed again from B2.

**Recommendation (Claude's):** decide A or B before Find-8 (vectors for the other files). Embedding the rest of the corpus with the old model and re-embedding later would double the work.

## Not part of this

- Image vectors (28,733 rows, 39 images, `jina-embeddings-v4`, 128-d, not moved).
- Search after intake.
- The SurrealFS convergence (SEARCH.md, "Where this converges").
