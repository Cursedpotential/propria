# Recovery verification — 2026-10-11

_Byline: Codex · GPT-6 · 2026-10-11._

Completed the owner's bounded read-only recovery assessment across B2, all nine connected R2 buckets, OneDrive and four Google Drive accounts, using historical catalogs found on this computer. This completion covers discovery and verification. It does not complete original recovery, select survivors, authorize source placement changes or establish application/search acceptance.

## Findings

- All 60 unresolved B2 ledger rows remain: 25 have format-good associated candidates with historical hash links; 35 have no verified usable candidate in the checked slice. Candidate source/version/native-package equivalence remains unverified. The 35 comprise 33 recycle-artifact names and two named documents. B2 discovery found no native $I companions for the 33 $R targets.
- All 861 dated format-failure rows remain: 20 have different-hash, format-good same-name Google Drive candidates from the carved recup_dir.862 family. Nineteen JPEG-named and one PNG-named rows have leads. The other 841 were not established to have usable alternatives in this bounded slice; this is not a fresh 861-body integrity retest.
- All 69 split-package review signals remain. All 665 positive Takeout archive locations had exact-version bounded directory checks: 651 readable, 14 held. Seven held locations have strict same-part structural counterparts. 312 ambiguous native filenames are held. A central directory does not prove full member integrity or expected complete native parts.
- The 20231119T033545Z family has observed CaseVault part 001 versus parts 001–016 in each of two older trees. Corresponding directory signatures match and each older tree lists 78,867 members. Native account/export and expected complete-part binding remains open.
- Seventeen historical catalog paths (15 distinct working snapshot hashes) were processed read-only on the VPS. They include D:/casebible/casebible.duckdb and two 590,560-row hash lists, old 3,113-row screenshot and 7,121-row photo Parquet indexes, sort/merge metadata and backup manifests. Originals remained in place; local stat/WAL observations stayed unchanged. Server working-copy hashes do not claim independent full desktop hashing of every original.
- Listing pagination finished for all nine R2 buckets (1,618,692 object metadata records), OneDrive (529,806 account metadata records), and four Google Drive accounts (499,436 account-visible metadata records). OneDrive aliases od/od1 share one native drive. Google shared access and folders/trash metadata can duplicate observations. Separate Google Photos, disconnected accounts and shared-drive census are not claimed. The hash-ledger's 338,845 object bodies were not exhaustively searched.

## Fully verified original counterpart for a truncated Takeout part

takeout-20250608T203955Z-1-253.zip: the 41,156,608-byte damaged B2 copy is exactly the beginning of the 2,137,534,449-byte original. Both were read through EOF and independently hashed on the VPS. Both exact B2 versions and native Google metadata stayed stable. Computed body hashes match the respective live Google records. The larger outer ZIP has one member, which completed CRC validation. Its nested ZIP internal members were not independently validated. Whole-export completeness remains open.

Original B2 key: consignatio/vault/v1/Takeout [gdrive-salemnet]/takeout-20250608T203955Z-1-253.zip. Native Google ID: 1Gd5w0PoFtra9XitliNzz4U5SQnDG4N0a. SHA256: 4e7ae16bfc0134be3e159ecd8882a8a3783893e935f8d347fe94ab2995d50c87.

Damaged B2 key: consignatio/vault/v1/Takeout/Takeout-3/Drive/Takeout/takeout-20250608T203955Z-1-253.zip. Native Google ID: 1xy8TSSipJEkPokbwQwQerM1rcIuij_OT. SHA256: adb6f57ce507548036e43a0395ce2fa640949d6cb0ea83b5ec83729ebd31c365. The damaged body SHA256 equals the first 41,156,608 original bytes. Both copies and histories remain retained; replacement admission is false.

## Rules and corrections

Integrity precedes the independent oldest credible original/source-date and richest substantive other-metadata decisions. Carved copies can win either. Preserve all good user data, original ZIPs, extracted counterparts, sidecars, multipart neighbors and complementary backups. File size, names, folder state, field counts and ingestion dates alone never select a source. All broad winner fields remain null. A scoped documented repair must exist before any final source home changes, and the current pass authorizes verification only.

Ninety-two size-only or ambiguous target associations are held and excluded from recovery-candidate counts. The earlier 58-target candidate count is superseded by the final 25-target result. Software fixtures and a utility-project example are held separately. Earlier receipts remain unchanged. Additive fixes normalized B2 unverified: hash prefixes, kept bracket-leading text as text and read historical timezone values through SQL text. Unsupported/decoder-held files remain unknown rather than automatically corrupt.

January sms-20260105063120.xml remains partial; the native Google revision lookup returned only the current revision there. No verified complete replacement was found. December MMS payloads, earlier Takeout alternatives and broader D/F incidents remain separate potentially overlapping queues; no global loss total is claimed.

## Actual executions and evidence

Go/Temporal completed eight executions and 37 Activities. Python executed separately tracked bounded operations. An initial isolated archive-runtime attempt failed before source reads due to stale import caching of the newly created dependency directory; a new pinned attempt corrected it and completed. Its failure and all previous assessment receipts remain retained.

| Workflow | Run | Completed Activities |
|---|---|---:|
| readonly-recovery-20261011-run01 | 01a12ad2-3272-7b3d-98db-702ffbf61000 | 6 |
| provider-recovery-20261011-run01 | 01a12ad8-67b0-76bb-b9da-748412c31099 | 6 |
| historical-recovery-20261011-run01 | 01a12adb-8dff-7019-9123-f2cd996f3a93 | 3 |
| package-recovery-20261011-run01 | 01a12ae0-4c52-7d58-9907-5ad8a3b033fa | 3 |
| recovery-readback-20261011-run01 | 01a12aec-1811-7c22-b2de-016071d850f3 | 7 |
| recovery-review-20261011-run01 | 01a12af6-319b-7858-8e5b-334c6f87a76d | 5 |
| archive-proof-20261011-run02 | 01a12b03-d351-7966-b6eb-e8f4b402c843 | 4 |
| recovery-associations-20261011-run01 | 01a12b06-4571-73f7-af1d-f2b404928a3b | 3 |

Portable outputs: E:/AI_Workspace/2026-10-11/referenced-chatgpt-conversation-this-is-an/outputs/recovery-verification-2026-10-11/. Start with REPORT.md, RECOVERY-CANDIDATES.csv, UNRESOLVED-60.csv, CORRUPTED-FILE-REVIEW.csv and SPLIT-PACKAGE-REVIEW.csv. JSON companions retain exact hashes/native IDs/versions; FULL-ARCHIVE-PROOF.json and native-origin.json retain the strong original/truncation proof. Provider full metadata inventories remain on the VPS with exact snapshot hashes and pagination receipts.

REPORT.md SHA256: aeaedae9478be71e33596057536d4fd7689e4dbf417a8a0fb0ae8d471092991d. FULL-ARCHIVE-PROOF.json artifact SHA256: 2909db9769374e8ba83b020185ec9e9c7db9b1ff6bddc500178a5f799b030297. Delivery validation passed target conservation, native proof, original/delivered hash checks and credential/link exclusion. Portable sanitized copies omit temporary authorized download URLs; original assessment files remain unchanged in restricted jobs. SANITIZATION-MANIFEST.json traces original and delivered artifact hashes.

All source writes, moves, replacements, deletions and replacement admissions are zero. Source bodies/decompressed chunks remained memory-only on the VPS. Only historical catalog metadata copies and derived report artifacts were created. This pass made zero governed catalog writes, index rebuilds, app deployments or lake LATEST changes, and did not resume Context_Files. Whole-estate multimodal Super Index acceptance remains a separate task.

The governed documentation key is document:recovery_verification_20261011. Capture/readback is separately receipted in the deliverables; document capture does not index. Open source-binding and original recovery work remains in URGENT-TODO.md; bounded read-only verification completion is recorded in COMPLETED-TODO.md.
