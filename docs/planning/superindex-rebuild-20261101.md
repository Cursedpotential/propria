# Superindex rebuild plan

> _Byline: Claude Code · Opus 5.5 · 2026-11-01. Proposal; nothing here has started. All counts read live on ovh-files on 2026-11-01._

## What exists

| Item | Count | State |
|---|---|---|
| Catalog, current listing | 2,454,452 objects, 5.66 TB, 738,773 distinct SHA-1 | Kept; listed 2026-10-28 |
| Documents indexed | 6,051 | Parquet survives on `/data/consignatio/volumes/superindex` |
| Chunks | 482,261 rows, 447,730 distinct | Parquet survives, indexed 09-22 to 10-15 |
| Vectors, `text_nim` (2048-d) | 447,730, about 4 GB | Parquet survives, all status `ok` |
| Publish ledger | 135,873 chunks | Rows the ledger says reached Weaviate; those objects were cleared 10-30 |
| Message collections | 0 | Not in these Parquet files; all surviving chunks are `document` kind or unlabelled |

- The index never covered the whole drive: about 6,000 of 2.45 million objects.
- 363,515 chunk rows (75%) come from `consignatio/_quarantine/scrambled-20261002`.

## Step 1: restore search from the surviving files (no re-embedding, no B2 reads)

| Option | What | Trade-off |
|---|---|---|
| **A (default)** | Republish the 135,873 ledger chunks to Weaviate with the existing publish stage. Move the ledger aside first, because it would otherwise skip them | Fastest, no new code beyond limiting to that set. About 1.1 GB of raw vectors in Weaviate's 4 GiB cap. Keeps Superindex on a store that is retiring |
| B | Republish all 447,730 | About 3.7 GB of raw vectors, so the cap must rise. Mostly the scrambled quarantine |
| C | Load into SurrealDB instead | Matches the store direction, but needs new write and read code and has no proof at this size |

Milvus is possible but shares the host and store with agent memory, and case search is kept separate from development material.

## Step 2: extend coverage by level, each one approved separately

Distinct files, excluding the hash ledger:

| Level | Covers | Distinct files |
|---|---|---|
| 0 | File names, through the catalog trigram index | All |
| 1 | Text documents: txt, md, html, docx, pdf, csv | About 55,000 |
| 2 | Containers and exports: json, gz, zip | About 220,000, including 3.2 TB of zip copies |
| 3 | Images: OCR and embedding | About 197,000 |
| 4 | Audio and video | About 18,000 |

Code and build files (class, pyc, py, js and similar) are left out by default. Size and cost for levels 1 to 4 need a measured pilot on one folder first; none are estimated here.

## Step 3: messages

Message search needs its own rebuild, from the originals through the message parsers, not from these files. Separate plan.

## Decisions for the owner

1. Store for step 1: A (default), B or C.
2. 10-29 rule: legacy processing output must not appear as search results. Restoring this index conflicts unless these hits count as reference and are labelled with their 10-15 date (default).
3. The cloud branch's 10-31 rule says to leave Superindex's Weaviate data and code alone until the owner handles it. Choosing A or B is that handling; the cloud agent needs telling.
4. Keep the 15-minute cycle off until the cloud plan's rescan-loop issue is settled (default).

## Proof for step 1

Object count in Weaviate matches the set; a known query returns hits through `/chunks/search` and through the `propria-search` plugin; each hit's `vault_key` opens its original.
