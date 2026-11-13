# Docstore row cleanup — 2026-11-13

> _Byline: Claude Code · Opus 5.5 · 2026-11-13. Owner: "YES" (02:23 EST) to deleting these rows directly in the database._

The Docstore API has no delete operation, so these 27 rows in `surreal-case` `probata/docs` were removed with SurrealQL `DELETE` by exact record id.

| Rows | What | Why |
|---|---|---|
| 26 | `document` rows whose `source_path` is under `propria/docs/.docstore-control/pytest-*`, all `retracted`, 0 chunks | pytest temp files that were indexed; test data |
| 1 | `document:ja9kflaj0583tnumk9hp`, `consignatio/docs/receipts/catalog-reconciliation-2026-09-20/SPEC.md`, `active`, 0 chunks | hand-registered copy of the pipeline row `document:consignatio_docs_receipts_catalog_reconciliation_2026_09_20_spec_md` (same content hash, 11 chunks), which stays |

- Every deleted row, in full: `deleted-rows.json` (sha256 `e0dccafc99da3a30750a2dc334f7c2c68c8228e7735bc12a525d9e50d536e68c`).
- Read back after the delete: 0 rows match; `SPEC.md` keeps the pipeline row and its two superseded versions.
- The other 9 duplicate-hash groups are intended copies (handoff record and its file, wiki receipt bundles); `document_hash` is not UNIQUE by design (`83d1d50ec`).
