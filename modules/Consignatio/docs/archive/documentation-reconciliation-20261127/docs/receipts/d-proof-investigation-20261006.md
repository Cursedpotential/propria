# D inventory completeness and hash-proof sidecar — 2026-10-06

Status: **the recorded D inventory is not fully hash-proven on current B2**. This read-only sidecar is on branch `codex/d-proof-20261006`, created from `origin/main` at `f1fc2f5986f0835d2002e052d678369788c84684`. It covers the whole recorded D inventory and separately labels the prior preservation scope. It makes no copy recommendation for D paths outside that earlier approved scope.

## Authority and local evidence

The current owner clarification requires comparing the full recorded D inventory while separating the historically approved preservation scope (`D:/Backup` plus the 22 files directly at `D:/`) from all other D directories. The earlier October 2 D comparison script selected all `D:` rows; the current comparison below retains that full inventory and makes the scope distinction explicit. No other D directory is treated as approved for copying.

The D-specific October 2 local evidence read was `modules/Consignatio/docs/LOG.md` (comparison and quarantine entries) and `modules/Consignatio/docs/receipts/corruption-hunt/dbackup-quarantine-20261002.md`. No D-specific October 2 HANDOFF file was present. The local lane instructions are `modules/Consignatio/AGENTS.md`; no `casebible/AGENTS.md` exists. These local copies were not changed. Docstore's literal `docstore_related_updates` search for the D scope returned no records; the semantic search surfaced unrelated/stale items, so the current owner clarification controls.

## Recorded generations and coverage

Live reads were issued in the discovered `casebible-pg` container on ovh-files. Catalog reads used read-only transactions. The final coverage pass used bounded session-local temporary tables, `statement_timeout='30s'`, `lock_timeout='3s'`, `enable_nestloop=off`, join-key indexes, and `ANALYZE` before the join. No persistent table was created or changed.

- D inventory: `raw_duck.drive_objects_current`, `drive='D:'`, latest `listed_at=2026-10-03 01:04:48+00`, **990,868 entries**.
- Current B2 inventory: `raw_duck.bucket_objects_current`, provider `b2`, bucket `salem-data`, latest `listed_at=2026-10-04 04:38:00.50128+00`, **568,130 objects; 568,093 with SHA-1**.
- The accepted identity bridge is `raw_duck.md5_sha1_bridge_20261002`, joined on `(MD5,size)` and then to current B2 on `(SHA-1,size)`. Its builder (`casebible/tools/r2_b2_proof_20261002.sql`) retains only MD5/size pairs that map to exactly one SHA-1. Same key, basename, size alone, and copied/content disposition do not count as content-hash proof.

| Recorded D scope | D entries | Nonzero, non-quarantined | Strict SHA-1 match in current B2 | Nonzero without hash proof | Zero-byte | Verified all-zero quarantine |
|---|---:|---:|---:|---:|---:|---:|
| `D:/Backup` — earlier approved preservation scope | 986,571 | 949,867 | 834,243 | 115,624 | 25,893 | 10,811 |
| 22 files directly at `D:/` — earlier approved preservation scope | 22 | 22 | 22 | 0 | 0 | 0 |
| Other D directories — recorded, outside earlier copy scope | 4,275 | 4,184 | 0 | 4,184 | 91 | 0 |
| **Full recorded D inventory** | **990,868** | **954,073** | **834,265** | **119,808** | **25,984** | **10,811** |

“Without hash proof” means the current listing row has no source MD5 or no accepted unique MD5-to-SHA-1 bridge currently present in B2. It does **not** establish that the bytes are absent from B2. The 4,184 nonzero entries under other D directories are unproven and outside the prior copy approval; do not auto-copy them. The full recorded inventory therefore is not proven complete on B2. The 834,265 strict matches are evidence of matching content hashes, not a claim that every D entry is covered.

For the earlier preservation scope, `local/D-Backup` has 890,091 historical `source_occurrences`; **889,564** have `native_hash_kind='sha256'`, leaving 527 without that native SHA-256. The native hash is SHA-256, not SHA-1. `local/D-root` has 22/22 rows with MD5. In the full D proof comparison, 95,591 healthy nonzero Backup rows lack an MD5 on the comparison row, while 20,033 have an MD5 but no accepted unique SHA-1 bridge; these sum to 115,624. Do not treat 527 as the full current gap: it is the missing-native-SHA-256 count in the older source-occurrence set, not the current D listing denominator.

The October 2 `raw_duck.d_drive_vs_b2_20261002` also has an `on_b2_by_b2_key` fallback for five Backup rows. Those five are included in the no-bridge/unproven class above and excluded from strict proof. Its stored `on_b2` labels were originally calculated against the October 2 B2 generation; the coverage totals above come from rejoining its bridged hashes to the October 4 current B2 generation.

## Actual quarantine move-to-original mapping

The 10,811 current destinations under `Backup/_quarantine_zero_filled/` were joined to the original relative `path` in `raw_duck.source_occurrences` by mapped original path and size. All **10,811/10,811** destinations matched an original occurrence marked `integrity_status='moved_to_quarantine'`, `integrity_reason='all_zero_payload'`; all 10,811 had `metadata.quarantined_to`, whose destination suffix matched the mapped path. There were **zero** destinations without an original catalog row and **zero** marked originals without a current destination. The October 2 move receipt independently records 10,811 verified same-volume moves and preserved the original relative paths.

For server-tracked comparison, map `Backup/_quarantine_zero_filled/<relative-path>` back to `local/D-Backup.path=<relative-path>` before assessing source coverage. Confirm size and the integrity marker. Classify these as quarantined first; never call the relocated destination an unscanned upload need. If the mapping/marker fails, report an audit exception for review rather than queuing a copy.

## Exact inputs for the parent’s Temporal comparison

Use these recorded generations and row projections as the server-side inputs:

1. Full D: `raw_duck.drive_objects_current`, `drive='D:'`, generation `listed_at=2026-10-03 01:04:48+00`, fields `rel_path,size,mtime,error`. Label each row `D-Backup`, `D-root`, or `D-other-directories` from its path.
2. Original source identity and quarantine evidence: `raw_duck.source_occurrences`, sources `local/D-Backup` and `local/D-root`, fields `path,size,md5,integrity_status,integrity_reason,metadata->>'quarantined_to'`.
3. Identity bridge: `raw_duck.md5_sha1_bridge_20261002`, fields `md5,size,sha1`, accepting only its unique mapping.
4. Current B2: `raw_duck.bucket_objects_current`, provider `b2`, bucket `salem-data`, generation `listed_at=2026-10-04 04:38:00.50128+00`, fields `sha1,size,key` (key is context only; it is not proof).
5. Move receipt: `modules/Consignatio/docs/receipts/corruption-hunt/dbackup-quarantine-20261002.md` and catalog integrity markers. The TSV move ledger is a gitignored payload; use it only if present in the parent’s existing receipt set.
6. Historical cross-check only: `raw_duck.d_drive_vs_b2_20261002`. Recompute from the four source generations above; do not inherit its key/size fallback as proof or its older B2 status as current.

## Retained D hash ledgers and exact overlap with the 95,591 gap

Read-only server inspection on 2026-10-06 found the supplied inputs under `/data/consignatio/receipts/corruption-hunt/hashes/`. The `Path` field in the JSON/JSONL records is the full relative file path (the `Name` field is its basename), so the comparison key is normalized full path plus exact `Size`; basename and size alone are not accepted.

| Retained input | Bytes | File mtime UTC | Records / lines | Valid hashes in record |
|---|---:|---|---:|---:|
| `D_Backup_hashes.repaired.json` | 90,011,601 | 2026-09-14 04:30:38 | 158,149 | 157,434 each with valid MD5 and SHA-256 |
| `D_Backup_hashes.json` | 85,721,331 | 2026-09-14 00:15:09 | 158,149 | 157,434 each with valid MD5 and SHA-256 |
| `D_Backup_hashes.part2.json` | 41,278,378 | 2026-09-14 04:59:05 | 80,458 | 79,967 each with valid MD5 and SHA-256 |
| `D_Backup_hashes.part2.jsonl` | 263,477,343 | 2026-09-14 13:47:30 | 767,897 | 731,942 with size and valid MD5/SHA-256; 716,495 distinct path-size keys |
| `D_Backup_hashes.part3.jsonl` | 55,951 | 2026-09-14 18:44:01 | 191 | 191 with valid MD5 and SHA-256 |
| `D_Backup_unhashed.filtered.list` | 62,430,221 | 2026-09-14 04:34:08 | 731,942 lines | Path-only; no size or digest |
| `D_Backup_unhashed.list` | 73,138,009 | 2026-09-14 04:33:41 | 828,409 lines | Path-only; no size or digest |

The exact historical target query was:

```sql
COPY (
  SELECT rel_path, size, mtime
  FROM raw_duck.d_drive_vs_b2_20261002
  WHERE rel_path LIKE 'Backup/%'
    AND size > 0
    AND md5 IS NULL
    AND rel_path NOT LIKE 'Backup/_quarantine_zero_filled/%'
) TO STDOUT WITH CSV;
```

It returned **95,591** unique path-size targets. The five retained hash files were streamed on ovh-files and compared by normalized full path plus exact size. Only the repaired and original JSON files intersected: **437 target keys each** (the same 437 keys), and none of those matching rows had a valid MD5, SHA-1, or SHA-256 value. `part2.json`, `part2.jsonl`, and `part3.jsonl` had zero exact path-size matches. Therefore these retained hash ledgers reduce the historical 95,591 hash gap by **zero**; all **95,591 remain unproven by these inputs**. This does not claim the content is absent from B2, and it is not a refreshed post-copy/current-B2 result.

For the 437 path-size rows in each JSON copy, there were 874 ledger-record comparisons: `ModTime` equaled the October 2 D-listing mtime in 856 and differed in 18. Those rows had no valid digest, so timestamp agreement does not add byte proof. The 95,591 denominator is already healthy, nonzero, and excludes the validated quarantine subtree.

The actual list filenames include the `D_Backup_` prefix: the exact requested basename `unhashed.filtered.list` was absent, but `D_Backup_unhashed.filtered.list` exists. Its 731,942 lines / 716,495 unique paths had zero normalized path-only overlap with the 95,591 targets. `D_Backup_unhashed.list` had 812,962 unique paths and overlapped **95,132** target paths by path only; the remaining 459 targets were not in that list. Since neither list carries size or hashes, the 95,132 are manifest candidates only, not content proof. Preserve this distinction when using either list.

The observed bridge materials are separate from those D hash ledgers: `source_occurrences.native_hash_kind` is SHA-256 for 889,564 historical Backup rows; `hash_pass_20261001` has 790 `ok` full-stream rows with MD5/SHA-1/SHA-256; `r2_b2_proof_20261002` has 24,418 rows with streamed R2 SHA-256 and SHA-1, of which 15,992 are `safe_sha1` and 8,426 are `missing_on_b2`. A source SHA-256 plus exact size can bridge only through a unique matching actual-stream R2 SHA-256/size row to its streamed SHA-1, then to current B2 SHA-1/size. Parent's comparison SQL owns that join and the source-occurrence-vs-current-D-mtime stale/changed flag; this sidecar does not duplicate it.

## Transport route for unresolved approved-scope files

The existing documented upload route is laptop `D:/Backup` to rclone remote `source-buckets/local/D-Backup`, originally run with `--immutable --metadata`; the contemporaneous `COMPLETED-TODO.md` records the subsequent SHA-1 `rclone check` against B2 and the catalog load. For any later authorized transport, derive a fresh manifest from the parent's full comparison output: keep only unresolved `D-Backup` rows, remove the `Backup/` prefix to form paths relative to `D:/Backup`, and exclude verified quarantines and zero-byte rows. A reviewed manifest can feed `rclone copy D:/Backup source-buckets/local/D-Backup --files-from-raw <manifest> --immutable --metadata`; run a dry-run and inspect the manifest before any copy. The retained `D_Backup_unhashed.list` is not that manifest because it is path-only and misses 459 historical gap paths. Do not route `D-other-directories` into this copy command; that scope is outside the earlier approval. No manifest was created and no copy was run in this investigation.

Quick review of the parent's `d_drive_hash_compare_20261006.sql` found an execution blocker in the version visible at review time: it starts `BEGIN ... READ ONLY` and then issues `CREATE TEMP TABLE ... AS`. PostgreSQL rejected that exact operation in this catalog session with `cannot execute CREATE TABLE AS in a read-only transaction`. Do not expect the generic read-only runner to reach the comparison until its temp-table/read-only strategy is corrected. The parent-owned SQL was not edited here.

The bounded execution pattern already succeeded: materialize the full D comparison rows and the distinct current B2 `(sha1,size)` pairs in temporary tables; index and `ANALYZE` both join keys; set `enable_nestloop=off`; hash-join on `(bridged_sha1,size)`. For the source-aware Temporal compare, likewise materialize the D scope, the two source occurrence slices, unique bridge, current B2 SHA-1 slice, and the small quarantine origin/destination slices; index their join keys and `ANALYZE` before joining. Keep per-statement timeouts and `ON_ERROR_STOP=1`; stop on timeout. Use ordinary keyed joins, not correlated `EXISTS`. Export only unresolved rows for review, preserving the outside-scope label; do not automatically copy any rows outside `D:/Backup` and the 22 D-root files.

## Execution boundaries

The three long-running source-join sessions identified by the owner (PIDs 242195, 242213, 242214) were canceled after confirming their query text. One first temp-table attempt hit its 30-second limit building a wide path index and left no persistent database object. The successful full-coverage recheck then used a narrower hash-key temp index and finished within the same 30-second per-statement limit. The quarantine original-path join also completed within that limit. No desktop bulk hashing, file scan, copy, move, deletion, WSL, browser, inference, or persistent stack was performed. R2 preservation remains with the parent; the other agent owns refresh of all inventory listings.

The parent owns the refreshed server-tracked comparison after R2 preservation and a fresh B2 listing. This receipt establishes that the retained September 14 D hash ledgers do not close the October 2 95,591 Backup gap by exact path-size-digest evidence, and provides the preserved-path transport route for any later authorized unresolved subset. Full recorded D is **not yet hash-proven complete**; this receipt does not authorize copying outside the earlier preservation scope.

## October 6 run03 comparison and reviewed native-transfer inputs

The earlier transport paragraph describes the historical `source-buckets/local/D-Backup` route. On 2026-10-07 UTC, the current Windows rclone config reported remotes `od:`, `r2:`, `b2:`, `od1:`, `r2all:`, `gd_salemnet:`, `gd_salem85:`, `gd_salemnma:`, `gd_caminstaller85:`, and `openlist:`; `source-buckets:` is absent. The active target is the `salem-data` bucket using the new collision-preserving prefix `Recovered/_Incoming/d-preservation-20261006/`. A read-only listing found zero objects under that exact dated prefix. The historical source-buckets alias must not be used for this transfer.

Parent run03 completed as Temporal workflow `d-drive-proof-20261006-run03`, run ID `01a113d4-9e12-7ed6-b494-ab61e219073b`. Its 60,700,995-byte `apply.log` SHA-256 is `bd1b333eb950149b5dde3754091bfeef215d2945b4e58abf63377c174a81ceb4`, matching `apply.json.output_sha256`. Its D generation is 2026-10-03 01:04:48 UTC; the compared B2 listing generation is 2026-10-07 00:23:37.902966 UTC. The broader inventory still records 4,184 unresolved files / 18,386,311,156 bytes under D-other-directories; those are outside the approved desktop-copy scope and are absent from these manifests.

Within approved Backup plus the loose D-root scope, the current run03 unresolved groups are:

| Run03 class | Files | Bytes | Transfer treatment |
|---|---:|---:|---|
| `source_hash_missing` | 95,591 | 14,120,651,360 | Candidate; source bytes remain unproven |
| `source_hash_without_sha1_bridge` | 19,410 | 794,599,964 | Candidate; source bytes remain unproven |
| `source_hash_not_on_current_b2` | 10 | 111,624,719,465 | Candidate; current comparison found no matching B2 SHA-1/size |
| Hash-proved, metadata changed or unknown | 323 | 5,370,307,998 | Excluded from new-copy candidates; do not treat metadata drift as missing content |
| All-zero quarantine | 10,811 | 10,590,332,535 | Excluded; validated original-to-quarantine mapping remains applicable |
| Zero-byte entries | 25,893 | 0 | Excluded |

The current approved-scope candidate manifest therefore has **115,011 files / 126,539,970,789 bytes**. It contains zero error rows, zero zero-size rows, zero unsafe newline-delimited paths and zero duplicate source paths. The 22 loose D-root files have no unresolved rows in run03. The manifest's roots are `D:/` and `b2:salem-data/consignatio/casevault/Recovered/_Incoming/d-preservation-20261006/`; every destination key retains the original D-relative path below that dated prefix. No other D directories are included.

Server-side review artifacts were written without copying D payloads:

- `/data/consignatio/d-drive-proof-20261006/native-upload-run03-review/d-drive-unproven-run03.files-from-raw` — 115,011 source-relative paths; SHA-256 `a48ddb6e0f75cff70b8da67eb3cb1532267f329c8cb2314180a01edff617f978`.
- `/data/consignatio/d-drive-proof-20261006/native-upload-run03-review/d-drive-unproven-run03.jsonl` — row-level status, size, timestamps, available hash provenance, quarantine-independent scope, and destination mapping; SHA-256 `98496844e84e376309a3431779c927bd3f6f7ee17c7302c80c8a74a4108808d50`.
- `/data/consignatio/d-drive-proof-20261006/native-upload-run03-review/review.json` — build inputs, totals, validation results, artifact names and hashes.

The ten `source_hash_not_on_current_b2` paths (sizes in bytes) are:

1. `Backup/deploy_chunker.fish` — 29,162
2. `Backup/deploy_chunker.sh` — 31,257
3. `Backup/Documents/Katrina-1-001_DUPLICATE.zip` — 7,139,777,051
4. `Backup/Documents/Katrina-1-001.zip` — 7,139,777,051
5. `Backup/image_remaining.dd` — 78,284,156,928
6. `Backup/image_remaining.dd.digikamtempfile (2).tmp` — 7,900,495,872
7. `Backup/image_remaining.dd.digikamtempfile.tmp` — 11,160,420,352
8. `Backup/text-generation-webui/installer_files/conda/pkgs/idna-3.10-pyhd8ed1ab_1/info/licenses/LICENSE.md` — 1,541
9. `Backup/text-generation-webui/installer_files/conda/pkgs/platformdirs-4.3.8-pyhe01879c_0/info/licenses/LICENSE` — 1,089
10. `Backup/UniversalFileChunker/deploy_chunker.fish` — 29,162

The two Katrina ZIPs each have the same source SHA-256 (prefix `caa7017…`, as reported by the parent) and size. They remain two separately mapped D occurrences while one independently verified B2 content object may prove both. Parent reports `r2-katrina-preservation20261006` completed all four Activities for one cloud copy with full-source hashing, copy, independent readback and catalog publication. The fresh B2 listing is still running. Until that listing confirms the matching hash and a fresh D/B2 comparison is available, both paths remain in the 115,011-row manifest; the current comparison predates the R2 copy. A conditional manifest excluding those two rows is staged for parent review only: **115,009 / 112,260,416,687 bytes**, expected raw path-list SHA-256 `25676258208610e0698b4f2817bedf1114af29e4ef7390bbe412a580822eceb3`. Do not use it as a copy input until the fresh hash match is published; regenerate from the fresh post-R2 comparison before copy.

The ten unmatched paths account for 111,624,719,465 bytes. They include the 78.284 GB `image_remaining.dd`, two 7.140 GB Katrina ZIPs, and two large DigiKam temporary disk-image files. Their preservation would establish a byte copy only; it makes no claim that any disk image is mountable, complete or usable.

## Native Windows Temporal transfer seam

No existing native Windows upload Activity was found. The closest Temporal sibling is `Intake/backend/src/casebible_index/temporal_worker.py`, which runs the `superindex` queue for Intake's indexing stages and does not perform laptop D: uploads. The R2-to-B2 `remote-runtime/transfer_runner.py` is server-side, fences its source to `r2:` and writes to a different fixed B2 prefix, so it cannot be repurposed for this source.

`rclone v1.74.4` is available on Windows and its local help confirms `copy`, `--files-from-raw`, `--immutable`, `--metadata`, and `--dry-run`. The active Windows base interpreter has no `temporalio` module; no Intake backend `.venv` exists. The already tracked Intake backend `pyproject.toml` declares `temporalio>=1.7,<2`. No existing native Windows upload Activity was found; the parent is dispatching the implementation. A draft was quarantined without affecting the receipt and is not part of the active source tree.

No local D payload was opened or hashed; no rclone dry-run or upload was started. The post-R2 115,009-row artifact remains conditional on the fresh B2 listing and comparison; parent review is outstanding. Any uploaded objects still require server-side hash/readback proof and source-mtime comparison before a completeness claim.

## October 6 whole-D follow-up: outside-Backup paths and retained ledgers

Owner clarified that the whole recorded D inventory is in scope. This supersedes the earlier statement that D-other-directories were outside the copy approval. This follow-up is still read-only: no D payload was opened, hashed, copied, moved or changed. It uses the completed run03 D generation (`drive='D:'`, `listed_at=2026-10-03 01:04:48+00`) and the matching unresolved rows in `/data/consignatio/d-drive-proof-20261006/apply.log`; refresh and recompare after the inventory agent publishes its new generation.

Run03 has **4,184 nonzero D-other rows / 18,386,311,156 bytes** with status `source_hash_missing`. The rows have no source occurrence or source digest in that comparison. The top-level path breakdown and largest file in each group are:

| D-relative top directory | Rows | Bytes | Largest observed path (bytes) |
|---|---:|---:|---|
| `WSL` | 2 | 15,966,869,896 | `WSL/Ubuntu/ext4.vhdx` (15,966,666,752) |
| `users` | 49 | 1,060,899,204 | `users/xpipe-portable-windows-x86_64.zip` (211,573,493) |
| `diskimage` | 3 | 566,427,648 | `diskimage/f147868384.diskimage` (565,854,208) |
| `casebible` | 230 | 535,653,824 | `casebible/raw_sizehash.txt` (80,477,574) |
| `ai_tools` | 1,475 | 98,513,579 | `ai_tools/Personal-Context-AI-Agent-Pattern- AGENTS_MISSING_CLAUDE.MD/agent-model/context-data/Audio/Asr_Recording_-_2025_10_03_11_34_08.mp3` (16,490,223) |
| `projects` | 846 | 89,946,493 | `projects/Trace IQ/databases/timeline_radar_enriched (1).sqlite` (39,612,416) |
| `Documentation` | 1,338 | 41,850,950 | `Documentation/Context_Files/Court Statement Narrative Synthesis - Copy - Copy.docx` (6,210,520) |
| `Rclone` | 241 | 26,149,562 | `Rclone/b2/cache/vfs/b2/salem-data/consignatio/vault/v1/Narrative Reconstruction： Forensic Biography & The Salem Affidavit (Phase I).docx` (3,037,950) |

The two largest disk-image paths are preserved as ordinary byte-preservation candidates; these observations make no claim that either image is mountable, complete or usable. In particular, the 15.967 GB `WSL/Ubuntu/ext4.vhdx` was identified from catalog metadata only; no WSL environment was started or opened.

The same D generation contains **91 zero-byte D-other occurrences**, with no row-level error:

| Top directory | Zero-byte paths |
|---|---:|
| `ai_tools` | 62 |
| `Documentation` | 17 |
| `projects` | 10 |
| `casebible` | 2 |

Examples from the exact recorded paths are `ai_tools/claude-context-master/evaluation/retrieval/__Init___(2).py`, `casebible/raw_hashes.err`, `Documentation/archive/wiki/plannotator-noncanonical-2026-04-08/.claude/.gitkeep`, and `projects/02_Voice_Analysis/Context_Analysis_Suite/Video_Analyzer_App/components/AdvancedReportDisplay.tsx`. The full bounded read-only query for these rows is:

```sql
SELECT rel_path, size, mtime, error
FROM raw_duck.drive_objects_current
WHERE drive = 'D:'
  AND listed_at = '2026-10-03 01:04:48+00'
  AND size = 0
  AND rel_path NOT LIKE 'Backup/%'
ORDER BY rel_path;
```

The query returned 91 rows; all had size zero and a null error. Keep these entries separate from nonzero hash gaps. For full path-preserving preservation, retain them as 91 explicit zero-byte paths rather than dropping them from a manifest or treating their universal empty-content digest as unique evidence.

## Existing hash-ledger coverage for D-other

The following retained source-hash JSON/JSONL ledgers were streamed and compared with the 4,184 D-other rows using case-folded full relative path plus exact size, then requiring a valid MD5/SHA-1/SHA-256 field: `D_Backup_hashes.json`, `.repaired.json`, `.part2.json`, `.part2.jsonl`, `.part3.jsonl`, `D_root_hashes.jsonl`, `F_Disk_Drill_hashes.json`, and `F_case_hashes.json`. The results were **zero exact path hits, zero path-and-size hits, and zero digest-bearing hits** across these inputs. In particular, the retained D-root ledger covers only the separately recorded loose-root inventory; the D_Backup ledgers cannot be treated as D-other coverage. No basename/size-only association was counted.

The streamed B2-object hash pass also does not bridge these D paths by the available path mapping. The authoritative live table `raw_duck.hash_pass_20261001` returned **790/790 `ok` rows**, each with valid SHA-256, SHA-1 and MD5; summed `size_read` is 1,673,495,443,307 bytes. The retained flat export at `/data/consignatio/court-ready-20261001/hash-pass/results.tsv` has a conflicting status summary: 790 rows total, 781 `ok`, 9 `size_mismatch`. Across all 790 flat-export rows, there were zero exact-size matches from a D-other relative path to either the recorded `consignatio/vault/v1/<rel_path>` suffix or the exact `Rclone/b2/cache/vfs/b2/salem-data/<object-key>` path mapping. Thus the pass proves hashes for those B2 object versions, but it does not prove any of these D-other source occurrences. Reconcile the flat export against the canonical table before reusing it as a status receipt.

For the next full-D comparison, carry the 4,184 nonzero rows and 91 zero-byte paths as their own classes, preserve each original D-relative path under the dated incoming prefix, and let the fresh B2/hash comparison remove only entries with a validated source-to-object identity bridge. The run03 gross subset discussed here is **4,275 entries / 18,386,311,156 nonzero bytes**. Do not treat exact names, matching sizes, a VFS-cache path, or a B2 key suffix alone as byte proof. The owner-approved conflict-preserving route remains a native `rclone copy` from `D:/` to `b2:salem-data/consignatio/casevault/Recovered/_Incoming/d-preservation-20261006/` using a reviewed files-from list, immutable destination handling and original modification-time preservation. The copy and server-side full-hash/readback remain parent-owned and have not started in this lane.

## Follow-up: current listing age, metadata-walk seam and F missing occurrence

Read-only live PostgreSQL verification on 2026-10-07 UTC found the latest recorded D listing is still `2026-10-03 01:04:48+00`; it is not a fresh observation of the laptop after later copy/quarantine activity. The D generation has **990,868 rows**: `Backup` 986,571 (960,678 nonzero / 773,113,632,843 bytes; 25,893 zero), loose D-root 22 (all nonzero / 2,319,683,485 bytes), and D-other-directories 4,275 (4,184 nonzero / 18,386,311,156 bytes; 91 zero). All three groups have zero catalog error rows. This reconciles the 4,184 unresolved nonzero D-other comparison rows with the 4,275 total D-other occurrences; zero-byte rows are separate.

The live `raw_duck.drive_objects_current` is a view over `raw_duck.drive_objects` that chooses `max(listed_at)` independently per drive. A new timestamped partial D load would therefore replace the current D view even without a completeness check. Live `raw_duck.catalog_registry` has no row for either relation. A code/history search found no tracked `drive_objects_load.py`, D-drive catalog loader or D-specific refresh command. The source/coverage provenance of this live table is therefore not recoverable from its registered producer metadata in this checkout or registry.

The closest native metadata-walk code is `docs/receipts/corruption-hunt/dbackup/inventory_any.py`; `inventory.py` is the same pattern hard-coded to `D:/Backup`. They use `os.walk` plus `os.stat(..., follow_symlinks=False)` and record relative path, size, integer-second mtime and Windows attributes, with aggregate count/bytes/zero/offline/stat-error/time and top-directory summaries. They do not read file contents. The arbitrary-root script has no pagination, concurrency cap, deadline, resumable checkpoint, atomic output publication or loader. Its `os.walk(onerror=lambda e: None)` silently ignores traversal errors, so a zero stat-error count is not proof of a complete walk. At the last D generation the traversal scale was 990,868 recorded file rows; that is an observed row count, not a runtime benchmark. No current local file stats or new D walk were run; Cicero owns the bounded native metadata review after copy/quarantine.

There is also no native Windows D-inventory Temporal seam in the current source. The sibling `casebible-corpus` CLI and its `superindex` Temporal worker perform Intake content-index stages; the scheduled worker runs on ovh-files and does not inventory local D:. The Intake backend declares `temporalio>=1.7,<2`, but the active Windows Python has no importable `temporalio` module and no backend virtual environment exists. This is not a usable native worker installation. Keep the refresh as a future separately tracked operation; do not run it through the content-index worker or load a partial generation into `drive_objects`.

The historical F scan-list occurrence `Disk Drill/Takeout/Google Photos/Fuck man\uF028/IMG_5605.PNG` (1,664,871 bytes) remains `skip_missing` in the quarantine apply receipt. Read-only searches of `raw_duck.source_occurrences` under `local/F-Disk-Drill` and `local/F-case`, first by its recorded size plus path suffix and then by filename, returned no current row. `raw_duck.drive_objects_current` has no F: generation. No current catalog digest was available to test against other paths; basename/size was not promoted to identity. The prior retained F hash-ledger lookup also found no exact path row. Its present location, move status and any same-content occurrence remain unproven.

## F: 9,207 scan candidates versus 9,206 successful move records

The read-only F scan list `dbackup/F_all_zero.tsv` contains **9,207** all-zero candidates totaling **7,456,430,029 bytes**: 9,166 under `Disk Drill` and 41 under `case`. Its historical path strings dropped the first character of each top-level folder (`isk Drill/` and `ase/`); the quarantine apply records preserve the repaired relative paths.

The two retained apply logs record 2,734 successful moves in `20260913-124140-F-local-quarantine-APPLY.jsonl` and 6,472 more unique successful moves in `20260913-124716-F-local-quarantine-APPLY.jsonl`: **9,206 unique `moved` paths total**, with no extra moved paths beyond the scan list. The second log has 2,735 `skip_missing` rows, consisting of the 2,734 paths already moved by the first pass plus the single scan-list path below. This reconciles the `docs/LOG.md` ledger count (41 `case`, 9,165 `Disk Drill`) and contradicts the stronger `docs/COMPLETED-TODO.md` statement that all 9,207 were verified moved.

The exact missing successful-move occurrence is `Disk Drill/Takeout/Google Photos/Fuck man\uF028/IMG_5605.PNG`, size **1,664,871 bytes**; its `decision` is `skip_missing` in the second apply log. `\uF028` denotes the literal U+F028 private-use character in the folder name. The receipts establish that this path was in the scan list but was missing when the apply pass checked it; they do not establish its present source or quarantine-destination state. Separately, `F_zero_summary.txt` reports one scan read error, but `zero_scan.py` does not record the failing path, so the receipt set cannot determine whether that error relates to this missing move. No F source or quarantine payload was opened for this reconciliation.

The current preservation plan is to include the D-other nonzero paths and the 91 D-other zero-byte paths in the parent's full-D, path-preserving manifest after the fresh listing/comparison, preserving B2 conflicts under the dated incoming prefix. No new upload candidate is removed on name/size coincidence, and no local data was changed in this follow-up.
