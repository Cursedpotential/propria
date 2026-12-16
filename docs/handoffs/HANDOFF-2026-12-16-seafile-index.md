# Holdings and Seafile | 2026-12-16

## DEAD
Retired bucket reads for active search. No calls made to that store during this check.

## PIVOTED
SurrealDB owns working document content and revisions. Seafile holds associated files. The Seafile readback below proves file storage only. Raw sources remain in native storage. See PRP-003 §7 at 913c05999.

## RULINGS
One Holdings search, canonical provider versions, no second ingestion of internal blocks or mounted views.

## UNCOMMITTED
No pending tracked edits from this check. No live search configuration changed.

## BLOCKED ON OWNER
None identified for recovery inventory.

## Objective and evidence
TASK-24, TASK-68, TASK-327. Wrote a working decision report through the deployed Seafile integration and compared the current and commit-specific bytes (1,165 bytes). Workbench external name search returned 503. No automatic Seafile registration or end-to-end placement verified.

Tantivy reports 3,204,071 documents. The service's actual HOLDINGS_METADATA_SCHEMA is holdings_task69_canary_20261128. PostgreSQL lists 309 active occurrence_observations data files, 3,217,040 rows and 2,382,943,270 bytes, no active delete files. These are metadata counts only. The older TASK-24 schema with 65 files is a different snapshot. The December 9 frozen exchange tar listed 26,324 entries and zero Parquet files.

## Blocker and resumption
In modules/Probata/probata/deploy/duckdb-elt/server.py, holdings_catalog rejects the configured S3 path before attaching DuckLake when retired credentials are absent. Locate and verify the active data files against DuckLake metadata in approved storage, or rebuild from authorized native inventories with explicit coverage reconciliation. Remove the retired provider dependency via shared configuration. Register Seafile grant and exact-revision resolver. Verify search, authorization and reopen of both a native source and a derived document from Workbench. Preserve existing index until verified. Filestash S3 read returned 403 and has no verified pinned revision read.
