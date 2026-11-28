---
title: Corpus inventory and preservation repair
type: verification-receipt
status: PARTIAL
date: 2026-10-06
byline: Codex / GPT-6
revision: 1
source_path: modules/Consignatio/docs/receipts/2026-10-06-corpus-inventory-preservation-repair.md
source_sha256: 104aada921cd3eee965c6a87c2c764422a60260628456f9396a5f79001ead640
---

# Case Bible corpus inventory and preservation repair — October 6, 2026

Byline: Codex · GPT-6 · 2026-10-06. Status: PARTIAL. The R2 preservation, registry repair, four large B2 version proofs, reader-corrected whole-recorded-D comparison and lake publication are verified. Remaining local preservation and fresh drive-inventory proof are incomplete.

## Verified R2 preservation

Frozen scope: 21,648 R2 occurrences. The original comparison linked 17,965 to recorded B2 SHA-1 evidence; it selected 3,683 for preservation. All selected copies, totaling 165,996,744 bytes, are now independently read back from B2 and match source-observation size, SHA-1, SHA-256 and MD5. This proves preserved bytes, not format usability or complete export-package validity.

Destination: `b2native-full:salem-data/consignatio/casevault/Recovered/_Incoming/r2-preservation-20261006/<bucket>/<original-key>`.

Temporal verification and catalog readback: `r2-preservation-20261006-resume05`, run `01a113cf-f427-7002-aa5d-3ca5761a1629`, two completed Activities. Local receipt: `r2-preservation-temporal-20261006.json`. Server retained manifests, source hashes, downloaded readback files, verified hashes and catalog readback: `/data/consignatio/r2-preservation-resume-20261006/`; original source/hash/copy receipts remain in `/data/consignatio/r2-preservation-20261006/`. Earlier failed/interrupted runs are retained in Temporal; they are not counted as completed verification.

Verified catalog target: `raw_duck.r2_candidate_preservation_20260920`, occurrence IDs beginning `r2-preservation-20261006:`, action `preserved_immutable_verified`. All 3,683 destination/hash mappings independently matched after insertion.

### Katrina version-bound preservation

One additional Katrina object, 7,139,777,051 bytes, has source-hash, copy, destination readback and catalog verification receipts. Workflow `r2-katrina-preservation-20261006-run01`, run `01a113e6-0cf4-71c1-b90f-10f74d5052f2`, completed all four Activities and verified one copy. The separate version-bound proof `r2-katrina-version-hash-20261006-run01`, run `01a113fc-c010-7804-989d-ee20881d123c`, verified one B2 source version and its catalog record. This proves the recorded object/version and destination readback; it does not certify the broader local D corpus.

## Fresh inventories and automatic refresh

Workflow `casebible-inventory-initial-20261006-v3`, run `01a113b6-ec9d-73b1-afb9-8c5183ee5d97`, completed 22 Activities. Eight complete and two verified-empty receipts cover B2 salem-data and nine account-visible R2 buckets. Receipt counts and byte totals independently match selected current generations. Coverage finished October 6 at 20:34:12 EDT. B2 listing began 20:23:37 EDT, after preservation-copy completion.

| Provider/bucket | State | Objects | Bytes |
|---|---|---:|---:|
| B2/salem-data (verified generation at checkpoint) | complete | 572511 | 2233242948513 |
| B2/salem-data (verified newer generation `343801ed68ebbc6cdaddba5563fb0d93e11a4389ef13f362fa24b13d760b36ec`) | complete | 572578 | 2240434797548 |
| R2/casebible-hash-ledger | complete | 338845 | 411460963 |
| R2/casebible-lakehouse | complete | 67 | 54526254 |
| R2/casebible-quarantine | complete | 441984 | 1264721565313 |
| R2/casebible-raw | complete | 492317 | 659706010728 |
| R2/casebible-sorted | complete | 345416 | 1183027867533 |
| R2/milvus-memsearch | empty | 0 | 0 |
| R2/nexus | complete | 14 | 1335893567 |
| R2/photos | complete | 49 | 1521600 |
| R2/r2-explorer-bucket | empty | 0 | 0 |

Coolify resident service `5kwlmmqairdvimt0f6j8omqr` is healthy and polls `casebible-inventory-refresh-v1`. Native Temporal schedule `casebible-inventory-refresh-daily-v1` is active at 03:15 America/New_York, overlap SKIP. Next scheduled run at verification: October 7, 03:15 EDT. The listing loader selects current generations from verified receipts; partial or failed observations cannot supersede complete ones, and verified empty receipts supersede older nonempty inventory. Historical unproven observations remain `legacy_unverified`.

Server evidence: `/data/consignatio/inventory-refresh-20261006/runs/01a113b6-ec9d-73b1-afb9-8c5183ee5d97/coverage.json`, `temporal-receipt.json`, and `/data/consignatio/inventory-refresh-20261006/verification/finished-checkpoint-20261007T004450Z.json`.

The later verified B2 observation is generation `343801ed68ebbc6cdaddba5563fb0d93e11a4389ef13f362fa24b13d760b36ec`: 572,578 objects, 2,240,434,797,548 bytes, listed `2026-10-07T01:15:56.566185Z`, raw SHA-256 `6bb73715df8404303c8f36c9992e346070f6532eb980de79e06a73a140038cf6`. Its retained evidence is `/data/consignatio/inventory-refresh-20261006/runs/01a113ea-06e6-77cf-89cb-3ca3318b0a6c/coverage.json` and `b2-salem-data/listing.receipt.json`. The coverage receipt is also saved as `modules/Consignatio/docs/receipts/b2-preservation-refresh-coverage-20261006.json`. A tracked replay, `casebible-inventory-version-replay-20261006-v1` / `01a11400-7c0d-7d36-8944-de14122b467b`, completed one load Activity, preserved the listing generation and backfilled nullable provider version IDs from the exact hash-validated raw listing. It did not fabricate missing native SHA-1 values. Receipt: `b2-version-replay-temporal-20261006.json`.

## Verified lake publication and automatic refresh

Publication `casebible-lake-20261006-inventory-v2`, run `01a1142e-b398-7d7a-b1e4-bfdfaa42ff0a`, completed preparation and five publication Activities at `2026-10-07T02:50:08Z` (October 6, 22:50:08 EDT). LATEST independently reads `refresh-01a1142e-b398-7d7a-b1e4-bfdfaa42ff0a`. All 94 relations matched PostgreSQL-before, Parquet and PostgreSQL-after counts. All 96 uploaded objects passed SHA-256 and count readback; all 98 ledger entries matched, totaling 1,686,452,238 bytes including manifest and LATEST. All source fingerprints remained unchanged, including the 4,335-row preservation ledger; no guard was relaxed.

The schema contains 94 tables and 743 columns. `bucket_objects_current` has 2,191,270 rows and nullable `object_version_id`. `hash_pass_20261001` has 790 rows and the version ID, verification time and verification reference fields. The preservation ledger has 4,335 rows, and the classification audit has 33 rows. Source observations retain their original dates and scope; the active D upload is outside the retained B2 listing.

Physical generation: `b2:salem-data/consignatio/_system/lake/refresh-01a1142e-b398-7d7a-b1e4-bfdfaa42ff0a/`. Manifest SHA-256 `3cb383e9d1d23c2108505fed475041165e4f3aea1c81c09f6c5abfaae3f7bf74`; LATEST SHA-256 `729e411a24b078839863d8b50e464be10b86950aeea31efdf14024fd76f3e6bc`. Local final receipt `lake-publication-final-readback-20261006.json` has SHA-256 `f62f5a6fb224665bda3aff699f7a0d17029cfa3edcf6328107b3f9d0d8c35d53`; the server run directory preserves per-object readbacks, ledger comparison, schema and source fingerprints. The healthy Coolify worker and daily 03:15 America/New_York schedule remain active.

## Registry classification repair

The classification repair resolved all 33 original `unknown` entries with bounded, hash-guarded SQL batches (19 + 9 + 5) and retained the complete prior payloads in the audit relation. Independent readback reports 351 registry rows: 158 `current`, 133 `historical`, 15 `intermediate`, 44 `superseded`, 1 `unverified`, and 0 `unknown`. The single `unverified` row is `ops.secret_access`; its evidenced audit-log shape is recorded without claiming its origin or current writer.

Temporal workflows and live readback: first 19, `catalog-registry-classify-20261006-first19` / `01a113dd-c67b-7876-bb8f-dfa508cbc74f`; follow-up 9, `catalog-registry-classify-20261006-followup-9-retry` / `01a113e5-abe9-73d6-b86f-0021bcc19e39`; final 5, `catalog-registry-classify-20261006-final5-retry2` / `01a113eb-7d75-7ee4-8d2c-bed0a03f8dfe`. Each workflow completed validate, apply and readback Activities; all 33 target payloads matched. The receipt records the exact as-run SQL SHA-256 values. Classification review dates were not substituted for source-observation dates.

The inventory producer also repaired six current registry observation dates through workflow `casebible-inventory-registry-freshness-20261006-v1`, run `01a11416-f73e-7bac-aa00-3107932481bc`. Dates come from the actual selected complete or verified-empty listing receipts. A repeat check changed zero rows. Source commits `fe85c2b1` and `2b12947e` passed 17 inventory/publication tests. Retained local receipt `catalog-registry-freshness-20261006.json` has SHA-256 `6b55b8dba6cba4b653dc50cc6e1b91ad68a9d7ffd0ea45e5768aad5c3573ae6d`.

## Corrected whole-recorded-D comparison

Temporal `d-drive-proof-20261006-version-bound-run01`, run `01a1142e-0766-7524-8444-210186583062`, completed validation, comparison and readback for all 990,868 recorded D occurrences against B2 generation observed at `2026-10-07T01:15:56.566185Z`. The D observation remains October 2 EDT (`2026-10-03T01:04:48Z`); this comparison is not a new disk scan. Four older B2 objects totaling 104,484,850,203 bytes passed independent full-stream size/SHA-1/SHA-256/MD5 and unchanged-version checks, then all four version-bound hash-pass rows passed catalog readback: `b2-existing-version-hashes-20261006-run01`, run `01a11403-75d4-72ca-bd0f-c6ee6efbebf4`. Together with the archive proof, the corrected reader resolves five D occurrences (111,624,627,254 bytes) falsely shown missing by the old native-SHA1-only reader.

| Scope/status | Occurrences | Bytes |
|---|---:|---:|
| Backup/recorded hash on B2, matching metadata | 834538 | 742237648775 |
| Loose D root/recorded hash on B2 | 22 | 2319683485 |
| Backup/recorded hash on B2, changed or unknown metadata | 323 | 5370307998 |
| Backup/source hash missing | 95591 | 14120651360 |
| Backup/hash without accepted SHA-1 bridge | 19410 | 794599964 |
| Backup/known hash absent from current B2 | 5 | 92211 |
| Backup/quarantined all-zero payload | 10811 | 10590332535 |
| Backup/zero-byte files | 25893 | 0 |
| Other D directories/source hash missing | 4184 | 18386311156 |
| Other D directories/zero-byte files | 91 | 0 |

Recorded hash equality plus unchanged metadata is retained evidence, not a fresh source-byte scan. The comparison excludes filename/size-only fallback, detects conflicting bridges, and validates quarantine mappings. Source SHA-256 uses only actual full-stream SHA-256/SHA-1 bridge observations. No persistent SQL relations are created; session-local TEMP tables are discarded by final ROLLBACK.

Server exact inputs, output and Temporal receipt: `/data/consignatio/d-drive-proof-20261006-version-bound/`. Corrected output SHA-256: `3916e60e7ef72cc3979b47e9f64e76ad311d33949cf94acaa2495b04ec69fc39`; readback output SHA-256: `f636f7667571e46eb1919615506b8bab60f354f6d9b211f9845af19a3df88077`; SQL SHA-256: `ea8efbb143787ee56359309d067b5000735a5a7cd53b5692238a0eb809bf0bab`. Historical run03 remains retained under `/data/consignatio/d-drive-proof-20261006/`; its native-SHA1-only coverage is superseded. The corrected output and table above precede the active native upload and do not count its in-flight copies.

Native dry-run `d-preservation-native-20261006-dryrun-01` failed its quarantine scope guard before copying. A subsequent explicit partition retained one 137,552-byte PNG under an old `_TO_BE_DELETED/...junk` directory; that label is not hash evidence. The remaining 115,005 files (14,915,205,983 bytes) passed prepare and dry-run with zero errors and unchanged before/after source metadata. Initial workflow `d-preservation-native-20261006-upload-primary-01`, run `01a11418-9fba-7a17-a33d-7da92955ae7b`, copied partial progress before a tracked cancellation and immutable 16-transfer resume, recorded below. The launch receipt is under `modules/Consignatio/docs/receipts/d-preservation-native-20261006/upload-primary-01/launch-receipt.json`; destination is `Recovered/_Incoming/d-preservation-20261006/`. Copy completion and server byte verification remain pending. The PNG was subsequently preserved and independently verified as recorded below.

The separately held PNG is now copied and independently verified: `d-preservation-vps-verify-20261006-png-02`, run `01a11431-36e1-7a9e-9306-18edf16f23d2`, completed seven Activities and exact catalog readback. Size 137,552; SHA-1 `f505d9c2437f370f62a692a1e9d5fc09e4bfbc0b`; SHA-256 `c31d39e839c4326fd7a492d1d9ca076512ec81765addb5266ad1e4a35b15ad8b`; unchanged B2 version `4_z114e88e7f165bde198f00913_f106a303bb5a39391_d20261007_m020724_c004_v0402016_t0021_u01791338844655`. Receipt `d-preservation-png-verified-temporal-20261006.json` has SHA-256 `f9aa66abb9dfa39113a405d3bdd07d8c28a8929730a71397ec0d2c992f9e69c7`. Its hashless historical D occurrence remains hashless; this is version-bound destination proof following unchanged-metadata transport, not a fresh D-source hash. The verifier appends to the existing preservation ledger and creates no catalog table.

## Outstanding checks

Lake publication and readback are complete. The 115,005-file native upload is active; its copy completion and server verification remain open. Its original two-transfer run was canceled with history retained, then resumed immutably with 16 transfers in `d-preservation-native-20261006-upload-primary-02`, run `01a1143e-c7f2-7d44-b0f2-eb253a24be7f`. Existing size-only skips remain unproven until the entire manifest passes independent server verification. The separate PNG copy and independent VPS readback are complete, with the source-hash limit stated above. Checking retained September hash ledgers did not recover hashes for the 95,591 missing-hash subset. A separate 4,275-row D-other manifest (4,184 nonzero files totaling 18,386,311,156 bytes plus 91 zero-byte files) is retained at `/data/consignatio/d-drive-proof-20261006-version-bound/d-other-manifest.jsonl`, SHA-256 `9c9282976a89e65d88b1feaa034eaa2fe986fc6acc450c21be189d5af19fdea2`; native current-metadata validation and preservation are being extended to those paths. Fresh native whole-D inventory with a completion receipt is being repaired separately; the comparison above still uses the dated October 2 observation. None of these unresolved rows are described as safe duplicates or junk.

## Source locators and hashes

Local paths below are relative to the Propria main checkout; SHA-256 values identify the exact receipts reviewed for this update. The full preservation manifests, downloaded readbacks and producer artifacts remain on `ovh-files` at the listed server paths.

| Evidence | Source path / locator | SHA-256 |
|---|---|---|
| Initial 3,683-copy verification and catalog readback | `modules/Consignatio/docs/receipts/r2-preservation-temporal-20261006.json`; server manifests/readback: `/data/consignatio/r2-preservation-resume-20261006/` | `206e043fa249be4a11d14e1ad5080a6cee38f950f769762c61b3d396cfceec6a` |
| Katrina source/destination verification | `modules/Consignatio/docs/receipts/r2-katrina-preservation-temporal-20261006.json`; server: `/data/consignatio/r2-katrina-preservation-20261006/` | `54a3c4c7e9d239657587c7e1b18519d8c6245ca3973a5caa6f471d7f14c97d91` |
| Katrina version-bound proof | `modules/Consignatio/docs/receipts/r2-katrina-version-hash-temporal-20261006.json` | `dbb1d3f5af537d8c36e0d4669196fdb7a106a8832b5f0ffcce88cb2e780ad127` |
| Registry classification batch/readback receipt | `modules/Consignatio/casebible/tools/catalog_registry_classify_20261006_receipt.json`; SQL batches: `catalog_registry_classify_20261006.sql`, `_followup.sql`, `_final.sql` | `72de1c03bc1945ee8c23621efb7a42095e7bb2b225d2c047ca4b9b40206c8181` |
| Superseded D run03 workflow receipt | `modules/Consignatio/docs/receipts/d-drive-proof-temporal-20261006.json` | `60157b505f01d5dc23270c6cb25dcfa7f85015939eacad36a55ba87cb2fb42d0` |
| Completed native-D planning dry-run (not copy proof) | `modules/Consignatio/docs/receipts/d-preservation-native-20261006/partition-dryrun02-20261006/run/dry-run-1791337999771968900-receipt.json` | `480404abd24d183c3dae754d314381699470935ad88abc2b5da5e18f3caf6183` |
| Inventory checkpoint and previous verified B2/R2 generations | `/data/consignatio/inventory-refresh-20261006/verification/finished-checkpoint-20261007T004450Z.json` | `37d1e288b77ff61b604c60c695892596b783f961a65663a210dc70dc22741ec8` |

The later B2 receipt provenance is attached above. The failed native dry-run remains in Temporal history; its failure is distinct from the subsequent successful planning run and active upload. A successful planning receipt is never treated as a completed copy or byte-verification receipt.
