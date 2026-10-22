---
title: Damaged files and recovery report
date: 2026-10-07
author: "Codex / GPT-6 / 2026-10-07"
---
# Damaged files and recovery report

**Snapshot: 2026-10-07T23:35:58.048520+00:00. This is a full list of the recorded damage population, not a claim that every file in every source has been checked. Recovery continues.**

## The full lists

- [All 20,017 damaged local file locations (CSV)](../assets/damage-report-20261007/damaged-files.csv)
- [Same complete list, including good-candidate references and prior repair evidence (JSONL)](../assets/damage-report-20261007/damaged-files.jsonl)
- [Separate 103 damaged B2 objects (CSV)](../assets/damage-report-20261007/damaged-b2-originals.csv)
- [B2 list with replacement proof (JSONL)](../assets/damage-report-20261007/damaged-b2-originals.jsonl)
- [Counts and exact snapshot time](../assets/damage-report-20261007/summary.json)
- [Input hashes, validation checkpoint hashes and inventory coverage receipts](../assets/damage-report-20261007/evidence.json)

## What the numbers mean

There are **20,017 recorded damaged local locations**: {"local/D-Backup": 10811, "local/F-case": 41, "local/F-Disk-Drill": 9165}. All are recorded as zero-filled and moved to quarantine in the manifest. **91 have prior verified local repair evidence**. The quarantine copies remain in the list because the original damage observation must survive a repair.

The separate B2 ledger contains **103 damaged object locations**, of which **43 have replacement readbacks in the retained repair runs**. This historical ledger can overlap the local population. Do not add 103 to 20,017 and call that unique files; historical software binaries in this ledger are outside the current user-data recovery scope.

**Distinct lost originals: not established. Permanently irreplaceable originals: not established.** The 11,410 path-and-size groups are only possible correspondence groups. A matching filename or size is insufficient proof, and unrelated zero-filled files of equal size have identical damaged-content hashes.

At this snapshot, 19,456 of 74,077 unique candidate copies have validation results: {"all_zero_body_rejected": 9082, "verified_good": 7191, "body_verified_format_unresolved": 3183}. A good candidate is not automatically a replacement: original identity, source context, export/package boundaries and placement readback must also pass. Source-qualified candidates are still pending placement unless a retained completed repair receipt says otherwise.

The original 60 held B2 keys had their available exact-key versions checked: 60 full payload bodies were all zero. That rules out those exact versions, not aliases, archives, other buckets or permanent recovery. Separately, an archive investigation found 88 format-good alternates and 14 video checks held by a runtime resource failure; none was source-qualified as a replacement in that batch. Runtime failure is not a corruption finding.

One previously reported F: scan location was not confirmed moved: `Disk Drill/Takeout/Google Photos/Fuck man\uF028/IMG_5605.PNG` (1,664,871 bytes). It is outside the 20,017 moved-location count and requires reconciliation; it must not silently disappear from the outstanding work.

## How to read each row

`source` plus `path` identifies the observed location. `quarantined_to` records the retained damaged copy. `integrity_reason` records the finding. `recovery_status` distinguishes a proven prior repair, a source-qualified candidate awaiting placement, a good alternate without proven identity, and unresolved search. CSV candidate counts describe checks completed at this snapshot. JSONL retains candidate version IDs, hashes and references; evidence.json pins the input and validation receipts. A zero-payload hash identifies damaged bytes, not the missing original.

## Catalog, lake, lakehouse: you were right

Think of a warehouse and its inventory ledger. The files are the stock; the catalog is the ledger describing what is there, where it came from and what has been verified. A data lake is storage holding data. A catalog describes that data. A lakehouse combines object storage, organized table data, catalog metadata and query/processing tools. Several buckets can participate in one logical lakehouse; they do not need duplicate independent catalogs.

Here are our actual pieces:

| Piece | Actual location | Job |
|---|---|---|
| Original/raw files | B2 `salem-data/consignatio/vault/v1/`, R2 source buckets, local drives | Holds document, photo, message, recording and archive bytes |
| Organized Case Vault | B2 `salem-data/consignatio/casevault/` | Holds organized corpus units and this wiki |
| Working catalog | PostgreSQL `casebible.raw_duck` on ovh-files | Stores inventory, provenance and integrity/recovery observations |
| Current bucket listing | `raw_duck.bucket_objects_current` with inventory coverage receipts | Selects the current recorded generation per bucket; a listing is not a byte/format check |
| Catalog registry | `raw_duck.catalog_registry` | Describes tables, producers, scope and replacements |
| Published lake tables | B2 `salem-data/consignatio/_system/lake/<generation>/` | Parquet snapshots of catalog tables, with publication metadata |
| Search projection | Weaviate, populated through the appropriate indexing pipelines | Finds indexed content; it is not the inventory authority |
| Query engine | DuckDB | Reads, joins, filters and presents table data; it need not create another saved catalog |

**The confusing part is our naming:** the folder called `lake` publishes catalog data as Parquet. Those Parquet files contain table rows describing the corpus; they do not contain another full copy of every PDF, photograph or archive. The working PostgreSQL catalog and its Parquet publication are two representations of catalog information, with different observation/publication times.

The `LATEST` pointer read during report generation was `refresh-01a1164b-f8f0-7688-9429-3d4895f03b2f`. This report does not certify that generation's entire publication or that it contains these newer recovery observations. The frozen recovery inputs include B2's complete whole-bucket listing at `2026-10-07T07:26:22.722468Z`; all joined listing receipts and their precise times/hashes are in evidence.json. A complete listing proves listing coverage, not that all listed bytes are healthy or that every D: original reached B2.

## What remains open

Finish candidate validation and source-qualified placement; retain copy/hash/format and catalog readbacks. Reconcile archive/member identity without merging separate export/account units. Reconcile the one unmoved F: observation. Establish original identities before giving a distinct-original loss count. Broader malformed, truncated or missing files require separate integrity observations: absence from this known-zero register is not proof of health. This report is a dated read-only projection of existing evidence, not another catalog or a corpus cleanup instruction.

_Byline: Codex / GPT-6 / 2026-10-07._
