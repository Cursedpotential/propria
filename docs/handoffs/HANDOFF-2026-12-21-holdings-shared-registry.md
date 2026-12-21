# Holdings source registry and current search publication

Session `01a22d7b-ddf9-7e92-aa5f-d2c962b8573b` · [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330)

## DEAD

The Platform-only `HOLDINGS_FILESTASH_PROFILES_JSON` account map was removed from the checked-in deployment. The old Holdings Elasticsearch generation and retained Tantivy files are available for recovery.

## PIVOTED

The existing Holdings mount registry supplies both the Studio mount and its exact read profile. The scoped Holdings metadata route resolves the registered provider path. The existing Workbench reader and Hetzner Filestash worker read the exact native revision with existing credentials. Search continues to use the existing DuckLake catalog and Elasticsearch alias.

## RULINGS

Use shared libraries, scopes, auth, and registration. Keep DuckLake, Marmot, and Elasticsearch in their current roles. Recover older metadata where it can be linked to real files. Use provider-supplied checksums when available. The inventory reads metadata without downloading files to calculate a digest.

## UNCOMMITTED

Unrelated changes in the shared checkout belong to their existing owners. The scoped source change is `477fdd5bc`. The Platform release is `4089106c0652346c8cb50f87fd76cdcf6a155e89`, Coolify `dc7cpmprmscavstlig05xovj`. Subsequent Platform release `47594f0b6` includes the reader by ancestry and both signed-in checks passed after it became healthy. Holdings deployment `xcd1tps3xqfbfnfunjfklbhq` uses `propria-holdings:registered-reader-20261221`.

## BLOCKED ON OWNER

No owner decision is required for the two active Drive scopes. Salemnma's current read and write grants failed. OneDrive, desktop, and other visible Files locations still need exact registered search locators. Finding a historical record is separate from establishing that its original revision remains readable.

## Verified

- The existing `propria-holdings-current` alias switched from one file to 1,200 names and paths, 600 per Drive account. The index has zero extracted bodies. Both actual results appeared in the signed-in Workbench search dialog and the returned exact file links completed downloads. Studio retained its current view.
- The old index has 3,204,071 live indexed documents, including 60 stored text bodies. None of those 60 exact observation IDs matched the current catalog sample. The identity reconciliation recorded 495 same-scope Drive file IDs from Salem85 in the historic index. Those matches do not establish a historical revision. The interrupted Salemnet traversal yielded 18,285 candidate Drive IDs.
- The December 9 PostgreSQL export contains six DuckLake metadata schemas. The v7 schema records 65 active parts and 3,204,376 rows. The later canary schema records 309 active parts and 3,217,040 rows. These are backup metadata counts. PostgreSQL's file entries do not contain the external Parquet data.
- All 2,434 verified Cell vault member keys have filename records in the native Seafile index. Two metadata sizes differ and only six library documents have indexed text. Live Workbench showed both a real XML and pinned `.PACK/threads.json` results. Follow-through to the vault file did not complete in this browser check.
- The ingested-record path has a previously verified exact message open. This pass counted 97,217 messages, 63 chat passages, 200 file records, one claim, 395 people and one assessment in the live database. Those table counts do not establish published full-text coverage.
- The SurrealDB-to-Marmot REST import accepted 135 technical assets from `analysis/main`. Existing names for the three previously registered tables were restored and reopened with the exact same asset IDs, schemas, and metadata after the first import replaced their display names. The connector now preserves existing names and metadata and skips exact replays. It has no recurring schedule.

## Resumption

The live receipt, two 600-file inputs, older IDs, and staged artifacts are private on the Linode block mount under `/data/probata/run/TASK-330-current-index`. A metadata-only scan for both registered Drive roots uses the existing inventory lock, Salem85 first. Use only files with the final inventory receipt. Validate registered roots and exact Workbench reopening before switching to a later generation. Restore historical text only with original revision and anchor evidence. No original file or legacy index was deleted.
