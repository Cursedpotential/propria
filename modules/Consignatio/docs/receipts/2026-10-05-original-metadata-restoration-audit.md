# Original and metadata-rich copy restoration: first execution receipt

Byline: Codex · GPT-6 · 2026-10-05. Status: report-only comparison completed and independently read back; canonical selection and physical restoration remain unfinished. The owner approved proceeding from the minimal restoration plan in this chat. This receipt records the first bounded execution slice, not completion of the entire restoration.

## Authority and scope

The governing plan is [2026-10-05-minimal-original-metadata-restoration-plan.md](2026-10-05-minimal-original-metadata-restoration-plan.md), captured as Docstore `document:consignatio_minimal_original_metadata_restoration_20261005`, generation 1, SHA256 `b15cb7498f1cb83f42a00c608b642ed9120935db9be252bf828dca556faff929`. Active owner retention policy is `note:casebible_consolidation_retention_20261004`, revision 3; Temporal policy is `note:casebible_temporal_atomicity_20261004`, revision 2. Both were recovered from governed Docstore readback, with the prior conversation identified as `codex://threads/01a104dd-a744-7992-bfd6-fffbbeb3174a`.

Within established same-source/same-unit equivalent candidates, integrity precedes independent selection of the oldest credible original/source date and richest substantive metadata. Keep one representative if both winners coincide, otherwise two. Complementary exports and different source/account/device/representation scopes stay separate. Required attachments, manifests, sidecars and relative paths remain physically together. Historical hash groups do not establish these equivalence boundaries.

## Verified findings

| Question | Finding and limit |
|---|---|
| What did the main historical deletion manifest affect? | `raw_duck.vault_delete_v7` records 1,172,978 deleted placements across 284,191 `(canonical_key,size)` groups. Their repeated historical byte total is 2,253,771,411,881; it is not a recovery transfer estimate. All group-to-keeper mappings matched, and summing the grouped output conserved the placement count. |
| Are matching bodies already recorded in B2? | 284,158 groups have matching historical SHA1 and size in the recorded B2 generation. The remaining 33 lack historical SHA1 evidence. No group with a known historical SHA1 lacked a recorded B2 match. This does not establish usable format, complete units, present provider availability, or the correct date/metadata representative. |
| Why did 1,450 restore candidates have only 324 completions? | The 1,450 occurrence rows represent exactly 324 distinct source B2 version IDs. The restore input and completed SQLite ledger both contain all 324, with no missing or unexpected identities. Thus subtraction by row count falsely suggests 1,126 missing files. |
| Were those restores verified against the provider? | Exact metadata requests verified the original and restored versions for all 324, including size, SHA1 and retained `fileInfo`. At the checked destination keys, 320 restored versions remained current. Four had later placement changes requiring review. |
| Are those four lost? | Their matching bytes are currently listed under `consignatio/_quarantine/scrambled-20261002/` at the corresponding old paths. They are tool backup `.draftsActionGroup` files. Historical original/restored versions still exist. The catalog's related scramble rows retain `dry_run`, so status alone is stale evidence. Do not repeat restore or undo quarantine until usability and intended placement are resolved. |
| Can prior expensive integrity evidence be reused? | `raw_duck.hash_pass_20261001` contains 790 successful whole-stream checks totaling 1,673,495,443,307 bytes read. This is retained version-specific evidence; it does not certify format usability or unit completeness. |
| What candidate context was retained? | A bounded sample over 12 affected groups retained 30,698 source-occurrence rows, including recorded metadata and source identities. It is evidence for assessment, not a winner selection. |

Catalog physical scope: B2 bucket `salem-data`, including the existing Case Vault prefix `consignatio/casevault/`. The recorded B2 inventory has 568,130 objects, observation `2026-10-04T04:38:00.50128+00:00`, produced by the existing bucket inventory/load path documented in `../CASE-BIBLE-CATALOG-GUIDE.md` and `../../casebible/tools/bucket_objects_load.py`. The audit read that recorded generation on October 5; it did not relist the whole provider. Live provider readback covered the 324 historical restore versions and the four later quarantine placements. Historical R2 inventory was recorded as context only; no application routing or recovery was sent to R2.

## Execution and durable proof

Processing ran on `ovh-files` through a one-shot Temporal worker using five separately tracked Activities: catalog, ledgers, provider, manifest and readback. No new persistent service, application deployment or normal-worker change was made.

Final workflow `restoration-audit-run03`, run `01a10c3d-a44e-7dc1-b729-ee1f095adc6e`, completed. Its history contains five scheduled, started and completed Activities and one completed Workflow. Final readback time is `2026-10-05T13:28:04.246842+00:00` (09:28 EDT).

Full derived artifacts are retained on `ovh-files` at `/data/consignatio/restoration-audit-20261005/run03/`. The manifest is `change_manifest.jsonl`, SHA256 `59e19b448725524f8afd5bf595712fc2c8f4477b01f6f9a90352a2b316a5917e`. It contains 324,185 assessment/action rows, not 324,185 proposed file transfers:

- 320 verified restores requiring no repeat.
- Four later placement cases held for review.
- 284,191 historical groups needing original-date, metadata and unit assessment.
- 39,670 other historical grab-plan rows needing exact reconciliation with completed and current evidence.

`readback.json` verifies 22 derived files. `summary.json` SHA256 is `40cb264a5bcc9835d2ca6d5907d38b7b3d118d29c1993bce5e5cb9449db7778b`; `manifest_receipt.json` SHA256 is `963101f8b08eaddfe839045d6b9dc5cc182b0d4239279378df0a3c9ae36adb46`. A small hash-verified private proof subset is saved in this actual project checkout at `original-metadata-restoration-20261005/`, including those receipts, Temporal history summary, provider-reuse receipt and the four-case trace. These JSON payloads are ignored by Git. The full manifest and candidate metadata remain server-side to avoid unnecessary corpus-context transport.

The provider checks from completed run01 were reused by final run03 only after exact version-scope equality and receipt hash checks. Run02 is retained as failed evidence: its catalog query hit the 180-second timeout. The narrower final query completed with read-only SQL and explicit resource bounds. No failed run was overwritten or represented as success.

Executable source is retained under `../../casebible/tools/restoration_audit_20261005.py` and `../../casebible/tools/restoration_audit_temporal_20261005.go`. Python AST/import checks, three synthetic provider-boundary checks, server-side Go build/vet and whitespace checks passed. The provider reader permits only authorization and metadata/list calls; it has no copy, hide or delete operation. Database sessions were read-only, and SQLite was opened read-only. New receipt writes refuse overwrite.

## Remaining work and minimal next slice

There were zero source-byte changes, zero source transfers and zero catalog writes. Local originals remain untouched. No catalog or search projection refresh was performed.

The next assessment should start with the 33 groups lacking historical hash evidence and the four later quarantine cases, then use the bounded sample to establish same-source/unit boundaries and the independent date/metadata decision reasons. Existing byte matches should suppress redundant body transfer only after exact current version, usability and required-companion checks.

The capability review found that the general embedded source-metadata observation path still returns an empty result, and no deployed general two-winner selector or complete format/package validator was proved. The held source-integrity implementation has focused synthetic proof but no verified deployment or live Temporal execution. Its nonzero-stream check alone leaves usability unknown. Existing live ZIP inventory/preservation proof is bounded to its named toolkit packages and cannot be generalized to the whole vault.

Accordingly this execution has not selected canonical winners, validated complete source units, or supplied a defensible physical restoration cost. Use the retained manifest to close those specific gaps; do not run the historical field-count/date-first selector or recopy all affected groups. Unknown and failed checks remain explicit in the proof files and manifest.
