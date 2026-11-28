# D/F zero-filled candidate manifest and bounded body validation

Byline: Codex · GPT-6 · 2026-10-07. Status: report-only manifest complete; eight exact B2 versions were body/hash/format checked. No replacement was approved from that sample; no survivor winners were selected.

## Scope and source snapshot

The live repeatable-read transaction on `ovh-files` selected `casebible.raw_duck.source_occurrences` rows with `integrity_status='moved_to_quarantine'` for `local/D-Backup`, `local/F-case`, and `local/F-Disk-Drill`. It conserved **20,017 distinct source/path/size records**: D 10,811; F-case 41; F-Disk-Drill 9,165. These are the successful quarantine records; the separate F scan’s one `skip_missing` path is outside this scope. Source row timestamps, source IDs, original paths, quarantine paths, source digests, and dispositions are retained per row in the private manifest.

The catalog comment for `source_occurrences` identifies its base inventory as of 2026-09-14. This run uses the rows and `recorded_at` values read in its transaction; it did not refresh local-drive scans. The prior audit [2026-10-06-zero-filled-recovery-candidate-audit.md](2026-10-06-zero-filled-recovery-candidate-audit.md), SHA256 `6fb7d7b91381b7dce43700afb8639e81dc1a060f84eb639aa747c809179fbe5d`, is explicitly a dated snapshot. The requested main commit prefix `104a…` was not available in this checkout; the observed shared `main` and `origin/main` refs and absence of that report path are recorded in the snapshot notice. Its old source pins and object totals are not treated as current.

Candidate evidence was joined from the selected current `raw_duck.bucket_objects_current` rows and their `bucket_inventory_current_receipts`, retained `source_occurrences`, and full-stream hash bridges in `hash_pass_20261001`, `r2_b2_proof_20261002`, `md5_sha1_bridge_20261002`, and the October 6 rows of `r2_candidate_preservation_20260920`. The two current views are catalog-selected generations, not direct provider requests for every candidate object. Each inventory generation and raw listing SHA256 is embedded in the manifest; the selected receipts were all marked complete:

| Provider / bucket | Listed (UTC) | Generation | Objects | Raw listing SHA256 |
|---|---|---|---:|---|
| B2 / `salem-data` | 2026-10-07 01:15:56.566185 | `343801ed68ebbc6cdaddba5563fb0d93e11a4389ef13f362fa24b13d760b36ec` | 572,578 | `6bb73715df8404303c8f36c9992e346070f6532eb980de79e06a73a140038cf6` |
| R2 / `casebible-hash-ledger` | 2026-10-07 00:01:16.736931 | `2a05b4b5509e8b9fe9cc5f5fe0bcefd0eee2aac4b627ba034665b07e2d4c1fed` | 338,845 | `4e9532355672f0d35f3ed55e690f20da13bd5ff0da9093f1b40c682b418598e8` |
| R2 / `casebible-lakehouse` | 2026-10-07 00:04:41.384333 | `2e8bce5119e46465de97713e40cd94bc649f523e984303d0ee9891dfeebd928a` | 67 | `dd303f0d542f68c2d82bf323037734abf723b48deb59c0bdd9a690f7c7bce5e0` |
| R2 / `casebible-quarantine` | 2026-10-07 00:04:49.363193 | `7c4be14b449b80bdf5bb1b21a5314aae7f1d198286e0f9ac0f3c08e826703eb9` | 441,984 | `4fcf45812d5f3f6c455cc1cd7a1e255aecc2f2ef821ea75e1ce784cf5b988839` |
| R2 / `casebible-raw` | 2026-10-07 00:15:32.808532 | `9e7c910524421d8f88f903f4d0922e4a5c647e10a2b77779ba0564405694456a` | 492,317 | `5b0684a465b9a481f1f12c18228baa6af88f0eb236901e0c866e8593cd4babd1` |
| R2 / `casebible-sorted` | 2026-10-07 00:20:48.444416 | `2125be51f9b602dc2ee63f3cb5966aa0997a73aed766c32a5819d3eeff67e4c9` | 345,416 | `3170aeb4fc2b262058e0df1095684b390b24baf44efc1a1b91a8ecdf49cbf975` |
| R2 / `nexus` | 2026-10-07 00:23:36.555322 | `d399ba745da56c7b45a3f0637b8f64d2b2a2e4c317979ab8b0f7f752535a8b97` | 14 | `849b48a2c090c5b50f9e3e0fb9fe0d4ffaff9f67dc46836026e918c11a87370d` |
| R2 / `photos` | 2026-10-07 00:23:36.966190 | `f136ac8a84b6b22dd174c19b2f254c4923445904cf91df35f978757070ca76b0` | 49 | `ce3b195aa66e210938a5b10b22a618100ad7afb59861ce9d4c20bf5e33226087` |

## Manifest results

The private JSONL manifest has **153,802 distinct source-occurrence/current-object candidate pairs**, in addition to the 20,017 source records, 91 prior repair links, and eight generation receipts. Match evidence is attached to each pair, so evidence counts overlap:

| Evidence attached to candidate pair | Pairs | Distinct damaged rows with this evidence | Meaning |
|---|---:|---:|---|
| Filename and size only | 152,651 | 19,924 | Unverified lead only; names, sizes and paths do not establish identity or usability. |
| SHA256 full-stream bridge to provider SHA1/size | 10,565 | 8,142 | Historical source-digest bridge. The candidate body must still be checked against its exact current version; the digest’s timing relative to zero-filling is not established by the bridge. |
| MD5-to-SHA1 full-stream bridge | 552 | 211 | Historical digest bridge; same timing/current-body caveat. |
| Previously verified source-bound repair link | 91 | 91 | Existing repair records with full local readback and format-validation evidence; not revalidated in this run. |

The 152,651 filename/size pairs comprise 37,470 B2 `salem-data` pairs and 115,181 R2 pairs: 43,810 `casebible-quarantine`, 34,575 `casebible-raw`, and 36,796 `casebible-sorted`. The remaining five current bucket receipts contributed no filename/size matches. **93 damaged rows** had no filename/size lead in these selected current listings. That does not establish that a copy is absent outside those recorded generations. The SHA256 and MD5 bridge matches were only in B2 `salem-data`; the manifest retains 9,056 B2 version IDs for SHA256-linked pairs and 221 for MD5-linked pairs. The pair counts are not counts of distinct contents.

Every source row and candidate pair leaves `candidate_equivalence` unassessed; `oldest_original_winner` and `richest_metadata_winner` are null. The 91 existing repair links remain separate evidence; they do not authorize collapsing source units or establishing either independent retention winner.

## Exact-version report-only validation

The workflow selected at most eight distinct B2 versions with a SHA256 full-stream bridge, each at most 8 MiB and no more than 32 MiB total. A stable SHA256 ordering of version ID and key made a reproducible *validation sample*, not a priority or survivor ranking. The eight bodies totaled **17,536,537 bytes**. For each, the worker confirmed that the catalog version was still the visible key version, fetched that exact B2 file ID, checked its provider SHA1 and size, calculated the complete body SHA256, and ran the existing `restoration_zero_repair_20261006.format_check`.

**Result: 8/8 bodies matched the historical source SHA256 bridge and 8/8 format checks returned `all_zero`. Zero of these eight is a usable replacement.** This proves that the historical digests for this sample identify zero-filled bytes. It does not prove the same about every one of the other 8,345 rows with at least one hash-bridge lead. Those remain unvalidated. No filename/size-only candidate body was promoted into this shortlist.

The check establishes exact bytes and an all-zero format result for those versions only. No package/atomic-unit completeness, semantic or application usability, source-unit equivalence, credible original date, or substantive-metadata comparison was established. No canonical or replacement decision was made.

## Execution and reproducibility

The existing `restoration_assess_20261006.py` sibling is pinned to 33 gaps, 12 groups, and eight bodies; its Temporal runner does not cover the 20,017 D/F rows. This extension ran through a separate one-shot report-only Temporal workflow modeled on that runner, with three independent Activities (`manifest`, `validate`, `readback`) on `ovh-files`. It completed as workflow `restoration-candidates-20261007-run01`, run `01a1147c-a19d-7a04-957e-3ae04c075f0e`: three Activity tasks scheduled, started and completed, then one workflow completed.

| Artifact / source | SHA256 | Location / role |
|---|---|---|
| Candidate manifest | `a2474693cd8b7454bd0b3ee3fd533ba2cece1160bbe416c779ec307314a601e9` | VPS `/data/consignatio/restoration-audit-20261005/zero-candidate-manifest-20261007-run01/candidate_manifest.jsonl`; 155,669,488 bytes, private derived artifact, not committed. |
| Manifest summary | `ad35b97fe991dfb861a42231c238de137f6f5a27367c780d034953ecd2963996` | Same run directory; counts and read-only/source-change assertions. |
| Validation shortlist | `8e68bbeab54e3d13bc8eff936a531d2038caeebc739ff98e9413c8186a5267ef` | Same run directory; eight exact-version references and byte-budget record. |
| Validation results | `e76d51294f713c9778da3ba86cbcdba5052a9fd43e626565f814c389acf23533` | Same run directory; exact-version body SHA1/SHA256, format status and limits. |
| Independent artifact readback | `8a3fcf5b3f2fec428bd44f286ec8250b62ae04b1accc79cf60e9da8ba766157b` | Same run directory; 20,017-row conservation and five artifact hashes. |
| Workflow history receipt | Run `01a1147c-a19d-7a04-957e-3ae04c075f0e` | Same run directory `temporal_receipt.json`; three Activities completed; zero source changes, copies and catalog writes. |
| Candidate manifest generator | `ef2bf2b71b746b9b03b034286a20e6252e02d15145ce0310411f8d4877b6d0ef` | `modules/Consignatio/casebible/tools/restoration_zero_candidate_manifest_20261007.py`; includes fixed SQL `REPORT_SQL` SHA256 `31c0479463948f46885ce853ab9ee3fe33a560a8047cfdea1301fc1c331d7427`. |
| Temporal runner source | `7020ece481e0ba6e0b39578d087d66ecc55f0e72b515b074fd48189bec1f48dd` | `modules/Consignatio/casebible/tools/restoration_zero_candidate_manifest_temporal_20261007.go`. |
| Linux Temporal runner binary | `5a78ec8722e7449fd89501c383c41f6284cf6f473c2320fc782389ef6ad8e8bd` | Private run directory; executed only for this one-shot workflow. |

The bounded verification command executed on `ovh-files` was:

```text
/data/consignatio/restoration-audit-20261005/zero-candidate-manifest-20261007-run01/restoration-candidate-manifest /data/consignatio/restoration-audit-20261005/zero-candidate-manifest-20261007-run01 restoration-candidates-20261007-run01
```

Local source tests passed (2). They verify that only SHA256-linked, versioned B2 entries enter the bounded body sample and that name/size evidence and winner nulls remain explicit. The server readback verified all four manifest record counts and five artifact hashes. This run performed no local corpus reads, no catalog writes, no copies, and no source changes. The local R2 policy/read-only and restoration-assessment guidance remains in the dated audit and installed Case Bible skills; the manifest and exact body receipts above are the current run evidence.
