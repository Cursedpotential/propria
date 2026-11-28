---
title: Case Bible catalog and lake guide
type: reference
status: source-verified
date: 2026-10-06
byline: Codex / GPT-6; GPT-6 Luna
revision: 3
source_path: modules/Consignatio/docs/CASE-BIBLE-CATALOG-GUIDE.md
source_sha256: 47455dc3bf77b8c35bb623e328fa14159c14f437efc0b857799a286e6b9c2ba3
---

# Case Bible catalog and B2 lake: one system, different generations

Byline: Codex / GPT-6 Luna, 2026-10-06. Live verification: casebible-pg on ovh-files, retained Temporal inventory receipts, PostgreSQL current-receipt readback, Temporal schedule receipt, Coolify worker health and B2 LATEST readback. This guide is the owner-requested usage guide; dataset descriptions remain in catalog_registry, not a second manually maintained registry.

## Start here

The files live on B2. PostgreSQL holds the working inventory and provenance. Parquet files under consignatio/_system/lake/ are published snapshots of selected PostgreSQL tables. They are copies for portable SQL and reporting, not independently maintained inventories. Weaviate is a separate search projection of file contents.

A Parquet file is a table saved as a file. DuckDB can query that file directly. Publishing the table does not make it fresher than its source, synchronize it automatically, or copy the underlying documents.

## Which surface to use

| Need | Use | Meaning |
|---|---|---|
| What objects are currently recorded in a bucket? | raw_duck.bucket_objects_current | Latest recorded generation per provider and bucket; check the timestamp and coverage |
| What older listings exist? | raw_duck.bucket_objects | Historical generations; do not count all generations as current objects |
| Where did a file come from? | raw_duck.source_occurrences and related lineage tables | Source observations and provenance, not proof of current physical placement |
| What does a table cover? | raw_duck.catalog_registry | Status, scope, replacement and producer; descriptions can lag and need verification |
| Portable SQL over a published generation | B2 consignatio/_system/lake/<generation>/ | Parquet snapshot plus manifest/schema; use exact generation |
| Find words, topics or events inside files | `/cb-vsearch "query"` | One content-search tool; meaning/keyword retrieval, DuckDB filters and source-linked output |
| Historical cleanup/repair proof | Dated proof tables and docs/receipts | Bounded analysis, not a replacement global catalog |
| R2 Iceberg tables | R2 Data Catalog | Separate table service; enabling it does not inventory arbitrary bucket files |

Do not create another catalog, local persistent DuckDB copy, bucket inventory, or manually maintained dataset registry to answer a question these surfaces already answer. Query the existing surface and record the generation. A missing field or stale projection is a repair to this system.

## Current verified publication — October 6, 2026

`b2:salem-data/consignatio/_system/lake/LATEST` points to `refresh-01a1142e-b398-7d7a-b1e4-bfdfaa42ff0a`. The publication finalized October 6 at 22:50:08 EDT. All 94 relations matched PostgreSQL-before, Parquet and PostgreSQL-after row counts; all 96 uploaded artifacts passed SHA-256 and count readback; all 98 publication-ledger records matched. The final source fingerprints were unchanged. Workflow: `casebible-lake-20261006-inventory-v2`, run `01a1142e-b398-7d7a-b1e4-bfdfaa42ff0a`.

The published current bucket inventory has 2,191,270 object rows. Its coverage receipts describe ten provider/bucket scopes: B2 salem-data and nine account-visible R2 buckets, including two verified-empty scopes. B2 was observed at `2026-10-07T01:15:56.566185Z` (October 6, 21:15:56 EDT): 572,578 objects, 2,240,434,797,548 bytes. The retained R2 observations are from October 6 EDT, not October 2. Publication time is separate from these observation times.

The snapshot includes provider version IDs, the version-bound hash-pass metadata and preservation ledger, and the 33-row classification audit. It preserves the explicit source dates: the recorded D inventory is still October 2 EDT. Later D upload progress and the separately verified PNG are distinct observations and do not retroactively change the retained B2 listing. Use the receipt for the status of those ongoing repairs.

Proof: `modules/Consignatio/docs/receipts/lake-publication-final-readback-20261006.json`, `lake-publication-temporal-20261006.json`, and the server run directory `/data/consignatio/inventory-refresh-20261006/runs/01a1142e-b398-7d7a-b1e4-bfdfaa42ff0a/`. Manifest SHA-256: `3cb383e9d1d23c2108505fed475041165e4f3aea1c81c09f6c5abfaae3f7bf74`; LATEST SHA-256: `729e411a24b078839863d8b50e464be10b86950aeea31efdf14024fd76f3e6bc`.

## Historical verified publication on 2026-10-04

B2 LATEST at that checkpoint contained 2026-10-04. That verified publication contained 90 Parquet tables plus schema.json and the explicitly historical corrupt_missing.csv receipt. All 92 uploaded artifacts were downloaded from B2 and matched SHA-256 and row counts before the pointer advanced. Its ledger had 94 records, including manifest.csv and LATEST.

The published bucket_objects_current has 2,186,822 rows across eight recorded provider/bucket combinations. B2 salem-data contributes 568,130 rows from the 2026-10-04 04:38:00.50128 UTC observation; the R2 observations remain October 2. Publishing today does not refresh those underlying observations.

The current publication includes bucket_objects_current, catalog_registry, drive_objects_current, source_occurrences, the MD5/SHA-1 bridge and R2/B2 proof table. The September publication remains historical. Registry labels in any snapshot describe its own classification and never certify full inventory coverage.

Catalog registry readback: 152 current, 117 historical, 44 superseded, 4 intermediate, 33 unknown. These labels are discovery aids, not integrity or completeness certificates.

## Why there are overlapping tables

Older folder listings, raw imports, reconciliation generations, hash bridges and repair receipts preserve different observations. Their overlap is expected when lineage is retained. They must be labelled and routed, not blindly merged or deleted.

### A missing listing hash is not a missing file

B2 can list a large object with a valid key, size and provider version ID while its native SHA-1 field is empty. The file exists; the listing alone has not supplied its byte identity. The October 6 reader repair preserves `object_version_id` in `bucket_objects_current` and accepts a separately observed full-stream hash only when its key, size and version ID match that current object. It never fills a missing provider hash with a guess.

The independent hash observations remain in the existing preservation ledger or `hash_pass_20261001`, with the verification workflow and retained artifact reference. Historical source hashes can establish recorded byte identity through those bridges; they do not constitute a fresh read of a local file. An upload receipt establishes transport observations; independent destination readback is recorded separately. Source: `modules/Consignatio/casebible/tools/d_drive_hash_compare_20261006.sql` and `r2_preservation_reconcile_20261006.py`, reviewed source commit `3e0206fd`; loader commit `886ec667` and version replay `casebible-inventory-version-replay-20261006-v1` / `01a11400-7c0d-7d36-8944-de14122b467b`.

The old raw_duck.b2_objects was renamed to raw_duck_superseded.b2_intake_objects_20260914. The pre-dedupe vault listing became raw_duck_superseded.vault_objects_20260916_0810_prededupe. These are historical observations. An old Parquet file can retain its old filename after the PostgreSQL table is renamed; that does not recreate an active table.

## Search for content

Byline: Codex, GPT-6, 2026-10-04. Search contracts checked against source, live collection schemas and live queries; presentation verified with source-retention tests.

Use `/cb-vsearch` to search what files say. Use `cbcat` to search the inventory of files. Finding a file in the inventory does not mean its text has been indexed, and a search hit does not independently prove its recorded source key is still the current physical location.

### Start with a question

```text
/cb-vsearch "arranging school pickup"
```

This searches existing indexed documents, messages and AI chats, combines meaning with keywords, and returns up to eight readable results. You do not choose a database or collection.

| What you want | Example |
|---|---|
| Messages and calls | `/cb-vsearch "arranging school pickup" --corpus messages` |
| Indexed file text/chunks | `/cb-vsearch "parenting schedule" --corpus documents` |
| AI-chat context | `/cb-vsearch "budget planning" --corpus chats` |
| Keyword matching without a query embedding | `/cb-vsearch "school pickup" --mode keyword` |
| Require a literal word in retrieved text | `/cb-vsearch "school pickup" --corpus messages --contains pickup` |
| Narrow to a recorded source path | `/cb-vsearch "budget" --source Takeout` |
| Narrow to dates | `/cb-vsearch "school" --corpus messages --from 2024-01-01 --to 2024-12-31` |
| More candidates to filter | `/cb-vsearch "school" --fetch 200 --k 12` |
| Machine-efficient output | `/cb-vsearch "school" --presentation compact` |
| Expanded JSON | `/cb-vsearch "school" --presentation json` |
| Revisit a result | `/cb-vsearch --corpus messages --id <result-id>` |

In a terminal the same tool is `python <plugin-root>/tools/cb_vsearch.py` with the arguments shown after `/cb-vsearch`. Agents resolve plugin-root from their installed plugin environment.

### Read a result

The human view shows a numbered result, its content category, title, recorded source path, available date, result ID and excerpt. It also shows the available source hash and locator (such as a message index, conversation ID, document/chunk ID or archive member). AI-chat results provide context; verify substantive claims against their source records.

`--excerpt-chars 1200` expands the displayed excerpt. Default600, maximum4000; shortened text is marked `[excerpt]`. Opening a result ID retrieves the same indexed record without generating another query embedding; the excerpt limit still applies. It does not open or download the underlying source file.

The compact view is JSON with `format: compact-columns-v1`: hit field names appear once in `columns`, values appear in the corresponding `rows`. The expanded JSON view uses named fields for each hit. Both retain citation objects, available hashes, source/record/chunk locators and truncation status. Duplicate identities retain all distinct source citations. A missing source hash is reported as `not_indexed`, never fabricated.

### How the tool works

```text
Your query -> matching query embedding (hybrid mode only)
           -> existing content indexes -> bounded candidate results
           -> in-memory DuckDB filters and duplicate-identity removal
           -> readable text or compact/expanded JSON with citations
```

CocoIndex and the search tool have different jobs. CocoIndex is the owning Intake discovery pipeline's framework for processing source changes and maintaining derived index data. Weaviate stores/searches the derived content. DuckDB shapes the returned candidates. The search tool uses the established named-vector/query-model contracts; it does not create another index or persistent result database. It runs its embedding, retrieval and DuckDB work on ovh-files through the existing SSH route.

A search does not run an indexing refresh. This tool reads the existing Intake content index and the existing message/chat indexes. The retrieval repair does not establish that all historical message/chat producers use CocoIndex or that automatic synchronization is complete. The October2 message-flow audit is the dated evidence for those producer gaps; it is not a current deployment proof.

### Coverage and filter behavior

Live metadata readback on October4: documents37,857 indexed objects, messages366,912, chats446. These are chunks/events, not counts of unique source files. They do not establish coverage of all568,130 recorded B2 objects. Each query reports its current scope counts, candidates retrieved, results returned and unavailable scopes.

Default candidate window:80 per requested category; `--fetch` increases it up to500. `--source`, `--contains` and dates are literal DuckDB filters over those retrieved candidates. They are not an exhaustive scan of every indexed object. An empty filtered result means no match in that window; widen the window, adjust the question or query the file inventory. Date filters exclude results whose date was not indexed. Ranking is relevance ordering, not a confidence percentage.

For guides, decisions and project documentation use Propria Docstore search. For repository code use CCC. Those CocoIndex-backed systems remain separate from the Case Bible source corpus; shared technology does not make them interchangeable search scopes.

### Verification and ownership

Working implementation: plugin tools/cb_vsearch.py and tools/cb_search_server.py; command instructions commands/cb-vsearch.md. Retrieval siblings: Consignatio Intake/backend/src/casebible_index/filesystem_search.py and casebible/tools/comm_timeline_mvp/search.py. Producer distinction: Probata docs/reference/2026-10-02-message-flow-as-built.md. The plugin guide is a distributed copy of this owning document, not another catalog.

Checks: live keyword and hybrid queries, all three categories, exact-ID retrieval, readable/compact/expanded JSON output, literal source/text/date filters; five synthetic presentation tests covering literal SQL-looking filters, citation retention on deduplication, excerpt markers, column packing and request boundaries. Those prove the reader/presentation behavior, not complete indexing or relevance for every question.

## Read-only PostgreSQL examples

Connect to database casebible in the Coolify casebible-pg container on ovh-files using the established approved connection. Do not use probata-db on port 5432 as a substitute; it is another database service. Discover the current container rather than copying a dated name.

    SELECT provider, bucket, listed_at, count(*) AS objects
    FROM raw_duck.bucket_objects_current
    GROUP BY provider, bucket, listed_at;

    SELECT key, size, sha1, listed_at
    FROM raw_duck.bucket_objects_current
    WHERE provider = 'b2' AND bucket = 'salem-data'
      AND key LIKE 'consignatio/casevault/%'
    LIMIT 100;

    SELECT * FROM raw_duck.catalog_registry
    WHERE object_name IN ('bucket_objects_current', 'source_occurrences');

These shapes were checked against the live schema; aggregate inventory and registry queries were executed. Name and size alone do not establish byte equivalence. Hash identity does not establish usable content or complete exports.

## Reading the Parquet publication

The maintained plugin launcher provides two distinct readers:

    cbcat query "SELECT provider,bucket,listed_at,count(*) FROM raw_duck.bucket_objects_current GROUP BY 1,2,3"
    cbcat lake
    cbcat lake bucket_objects_current "SELECT provider,bucket,count(*) FROM lake_table GROUP BY 1,2"
    cbcat lake catalog_registry "SELECT * FROM lake_table LIMIT 20"

The first reads the live PostgreSQL catalog. The lake commands resolve B2 LATEST and manifest.csv, download the selected Parquet artifact into a derived cache on ovh-files, verify its SHA-256 and size, then run one SELECT in a read-only database session. Every result reports the generation, table, digest and manifest row count. This does not create another persistent database. The default preview is 20 rows.

The reader was exercised against the published bucket_objects_current and returned the same eight provider/bucket counts as the export. It requires the existing SSH route and server helper lake_read.py at /data/consignatio/lake-publish-20261004/. Record the generation whenever reusing a result; consult schema.json for exported numeric casts.

## Refresh and publication

Inventory observation, catalog loading and lake publication are separate stages. A whole-bucket listing receipt records the provider, bucket, observation time (`listed_at`), generation ID, status, object and byte counts, raw-listing SHA-256, and command validation evidence. Treat `listed_at` as the time of that observation only when its receipt validates; a timestamp by itself does not certify coverage. Historical timestamps remain attached to historical generations and do not make them fresh.

### Receipts and current inventory selection

`raw_duck.bucket_listing_receipts` is the receipt ledger. A validated, successful recursive listing of an entire bucket is `complete` when it contains objects and `empty` when it contains none. A successful zero-object result is an explicit observation, not an inference from missing object rows. `partial` records a listing that returned some objects but did not pass the full command/scope/identity checks; `failed` records a listing that could not be validated. Neither status replaces a current verified generation. Rows imported from earlier inventory history without a completion receipt are `legacy_unverified`; they remain visible as historical evidence and may serve only as the fallback until a verified generation exists.

For each provider/bucket, `raw_duck.bucket_inventory_current_receipts` selects the newest verified `complete` or `empty` whole-bucket receipt by `listed_at`, ahead of any legacy fallback. `raw_duck.bucket_objects_current` joins the selected receipt to object rows. An `empty` receipt therefore appears in the receipt view while correctly contributing zero rows to the object view. `partial` and `failed` generations never supersede a verified complete or empty observation. Read the receipt view as well as the object view when checking whether a bucket was observed and found empty.

**Verified observation on 2026-10-06 (America/New_York):** run `casebible-inventory-initial-20261006-v3`, Temporal run `01a113b6-ec9d-73b1-afb9-8c5183ee5d97`, completed with verified coverage for B2 `salem-data` and all nine account-visible R2 buckets. B2 `salem-data` was `complete` (572,511 objects); seven R2 buckets were `complete`, and `milvus-memsearch` plus `r2-explorer-bucket` were explicitly `empty`. All ten readbacks matched receipt object/byte counts and reported `is_current: true`; `previously_known_but_not_discovered` was empty. The observations finished at 2026-10-06 20:34 EDT; their `listed_at` values are on 2026-10-07 UTC. This is the latest verified inventory evidence recorded here, not a promise that later scheduled runs completed.

The receipt files are retained on ovh-files under `/data/consignatio/inventory-refresh-20261006/`: `runs/01a113b6-ec9d-73b1-afb9-8c5183ee5d97/coverage.json` (SHA-256 `2c668c1948b17b7faf045b9973d514d0234f626b97af432d0e0b2275df5c08f5`) and `runs/01a113b6-ec9d-73b1-afb9-8c5183ee5d97/temporal-receipt.json` (SHA-256 `f24702c863c32a39f48c78eb0ef8adb7d0efdcf91305a97d3749a6379b62fbb8`). The schedule receipt `schedule-created.json` (SHA-256 `6f133b7fed7201b9bed84003d6767ad671c6b330e6865220178a1a2467935ece`) records schedule `casebible-inventory-refresh-daily-v1`, timezone `America/New_York`, and `SKIP` overlap policy. At verification the Coolify worker `casebible-inventory-refresh-5kwlmmqairdvimt0f6j8omqr` was healthy; the Coolify project ID is `5kwlmmqairdvimt0f6j8omqr`.

The worker's Temporal schedule starts the refresh daily at 03:15 `America/New_York`, including daylight-saving changes. Each run discovers all account-visible R2 buckets, lists each bucket plus B2 `salem-data`, validates and loads receipts, then checks current-receipt and row/byte readbacks. The worker and schedule establish recurring orchestration; only a completed run's retained receipts establish that run's coverage.

### Parquet lake freshness and physical location

The B2 lake is a snapshot of selected PostgreSQL catalog tables, not the inventory receipt ledger itself and not the source documents. Its physical prefix is `b2:salem-data/consignatio/_system/lake/<generation>/`; each generation carries Parquet and manifest/schema evidence. Publication must export an identified source generation, record schema/counts/fingerprints/coverage, verify uploaded readback, and advance `LATEST` only after verification. Current `LATEST` readback is `refresh-01a1142e-b398-7d7a-b1e4-bfdfaa42ff0a`, finalized October 6 at 22:50:08 EDT after all 96 artifact readbacks and unchanged-source checks passed. The initial October 6 inventory-only checkpoint did not publish; the later completed publication described above supersedes that checkpoint. Do not call a lake snapshot fresh based on its path, upload time, or a newer inventory timestamp; record the generation and its source-coverage evidence.

Under the October 6 implementation, the recurring worker uses separately tracked Temporal Activities and permits publication only after verified inventory coverage and the parent release file is ready. The initial listing run does not itself publish the lake. Do not rerun the September standalone publisher as today's orchestrator.

The historical lake_publish_20260927.sh hard-codes the September generation and defaults to an obsolete container. It is evidence of the old publication procedure, not a safe current refresh command.

## Operational limits and remaining gaps

The October 4 publication used a one-shot Temporal worker with five independently tracked Activities (export, schema, upload, readback, finalize). Workflow `casebible-lake-20261004`, successful run `01a1094f-5f6f-757c-96ca-881c61914897`. That remains the current published lake generation. The October 6 inventory worker is a separate recurring Temporal worker and schedule; it does not retroactively refresh that Parquet generation.

The initial attempt skipped views and failed its export; the old publisher also returned a success exit code after failed phase markers. Both defects were repaired, the failed run retained, and LATEST stayed at September until the corrected run passed.

Receipt status proves the scope and completion of the recorded listing command, not byte equivalence, content readability, source-history completeness, or coverage of a different provider/bucket scope. Consult the exact generation receipt and its retained raw-listing hash before making those separate claims.

The October 6 registry repair resolved all 33 previously unknown classifications through three guarded Temporal batches (19, 9 and 5 rows), with exact before/after payload readbacks. The registry has zero unknown classifications: 158 current, 133 historical, 15 intermediate, 44 superseded and one unverified audit relation. `ops.secret_access` has an evidenced audit-log shape but unverified origin and active writer; classification does not invent missing provenance. Repair proof is retained in `raw_duck.catalog_registry_classification_audit_20261006` and `modules/Consignatio/casebible/tools/catalog_registry_classify_20261006_receipt.json`. The catalog/publication readers were repaired and installed in both desktop apps; the content-search repair described below is verified separately; already running chats may hold earlier instructions in their conversation context. The Probata whole-bucket readers were already repaired October 2; this pass also fixed four still-active loader/source-resolution joins that referenced the renamed intake-only table. Those loader patches were syntax-checked, not rerun against source data.

The publication itself does not prove every D: file reached B2, promote source data into evidence, complete R2 migration, or synchronize Weaviate search collections. Use the existing drive comparison and proof tables for those questions and preserve their bounded claims.

## Evidence and authority

- Inventory implementation: `modules/Consignatio/casebible/tools/inventory_refresh_20261006.py`, SHA-256 `f260dce1833db8a187bc10964a256c9e7ddcb3bb11f5fef3232a073f1d3d972c`; schedule declaration at lines 491–495. Worker deployment contract: `modules/Consignatio/casebible/tools/inventory_refresh_20261006.compose.yaml` (Coolify-managed service; no host cron).
- Receipt validation and selection: `modules/Consignatio/casebible/tools/bucket_objects_load.py`, SHA-256 `4a69cfdb63b717e51f01a1190e534f65153e6021cc85d2c67b6e13c7153b762`; status assignment at lines 193–235 and current-receipt DDL at lines 33–60. Lake destination and publisher: `modules/Consignatio/casebible/tools/lake_publish_20261004.sh`, SHA-256 `e09150ef39c46a162affc188f44530805cf556010eaf95350545ca0b6ad32879`; refresh SQL: `modules/Consignatio/casebible/tools/lake_publish_refresh_v1.sql`, SHA-256 `d0085d61a3cdeb5d17865c5c4d12bd2965f209e49bce8385cb8d6cd9d7801ce`.
- Oct 6 inventory and schedule evidence: retained `coverage.json`, `temporal-receipt.json` and `schedule-created.json` at the ovh-files paths and SHA-256 values listed above. Coolify worker identity and health were read from the running container labels/status on ovh-files on 2026-10-06 EDT.
- Live PostgreSQL: bucket_objects_current, catalog_registry and lake_publish_20260927 queries on ovh-files, 2026-10-04.
- Live B2: depth-one lake-prefix listing and LATEST readback, 2026-10-04.
- Producers: ../casebible/tools/bucket_objects_load.py and ../casebible/tools/lake_publish_20260927.sh (paths relative to docs).
- Historical publication: receipts/lake-publish-20260927/README.md, retrieved through Docstore; its reader snippet explicitly reports it was not executed.
- Current retention/execution authority: active owner policies casebible_consolidation_retention_20261004 revision 3 and casebible_temporal_atomicity_20261004 revision 1, as referenced by the installed retention policy. Source policy requires local copies unchanged, intact units, server execution and verified scoped projections.

- October 4 execution proof: docs/receipts/lake-publish-20261004/; B2 manifest.csv and raw_duck.lake_publish_20261004; all five success markers and Temporal run recorded above.
