# Original and metadata restoration: gap and quarantine assessment

Byline: Codex · GPT-6 · 2026-10-06. Status: bounded assessment completed; physical restoration and canonical two-representative selection remain unfinished. Owner instruction in this chat: continue the 33 hash-evidence gaps, four quarantine placements and retained sample. This receipt extends [the October 5 audit](2026-10-05-original-metadata-restoration-audit.md).

## Findings that change the repair plan

**All 33 hash-evidence gaps are present.** Fresh B2 metadata requests found every historical kept key with its expected size. Each current file ID matches the historical `catalog_reconcile.object_versions` ID. These are 331,373,650,345 bytes of large objects whose B2 `contentSha1` is `none`; their `fileInfo` carries only `src_last_modified_millis`, not a whole-object hash. The prior audit's 33 unknown identities are not demonstrated missing files.

All 33 also match successful retained full-stream hash receipts by exact key and expected/read size. Four groups additionally have a matching comparable native source hash. Important correction to the earlier audit's reuse language: the historical `hash_pass_20261001.py` reader hashes an unversioned B2 key and does not pin a provider file ID. Thus these receipts provide historical key/size/hash evidence, not definitive exact-version binding. They must not be silently upgraded to current version-bound integrity or usable-package proof. No 331 GB reread was performed.

**The four quarantined Drafts files pass full bounded zlib decompression and JSON parsing.** All four contain dictionaries with `actions`, `uuid`, `createdAt`, `modifiedAt`, `changeTag` and other action-group fields. Each has 18 action objects. Their compressed sizes total only 37,883 bytes. Each decoded content has its own SHA256; matching lengths or UUIDs do not justify collapsing the backup versions. Exact provider hashes matched every body read.

The four historical alternative rows represent three unique B2 versions. Three rows carry Zstandard markers but fail the strict complete-single-frame check (`incomplete_or_multiple_frames`); the fourth row is text that has not passed the expected action-group syntax check. This does not distinguish a truncated frame from an unsupported multi-frame representation, and no blanket corruption label is assigned. It does refute the old assumption that the alternatives were proved intact by `marker_ok`/`text` labels.

The historical scramble survey read heads and selected alternatives from signatures/text and filename/size. The current full-body observations give no valid basis for preferring those alternatives over the quarantined zlib JSON. Preserve all variants and record the quarantined copies as recovery candidates. JSON syntax/action-array checks do not yet prove the application's full schema, required relationships, complete backup-unit membership or final canonical eligibility.

Raw native `createdAt`, `modifiedAt`, UUID and change-tag values are retained privately with exact compressed-version and decoded hashes. These timestamps are numeric and have not been validated for epoch or meaning; they are not promoted to original dates. The source dates survive in the existing bodies, so they should not be replaced with cloud upload or restoration dates.

## Retained sample assessment

The pinned sample has 30,698 occurrences in 12 historical byte groups. Each group crosses two to six recorded source/scope combinations; no occurrence is recorded as `verified_good`. The comparison now enumerates source/scope boundaries, metadata-field coverage and raw date observations. It retains separate unknown date and metadata winners. Recorded `btime`, `mtime`, `ModTime`, owner/permissions and MIME fields need interpretation; field count is not substantive metadata quality. Historical byte groups remain comparison candidates, not established equivalent complete source units.

## Execution and evidence chain

All processing ran on `ovh-files` through one-shot Temporal workers. The four completed workflows contain 14 separately tracked Activities in total:

| Workflow | Run | Completed Activities |
|---|---|---|
| `restoration-audit-assess-20261006-run01` | `01a11370-39f9-76a9-b498-d462d102294a` | 5: scope, provider, formats, compare, readback |
| `restoration-audit-followup-20261006-run01` | `01a11374-dd29-7e6a-9a8e-e4968b32bb61` | 3: retained hashes, broader formats, readback |
| `restoration-audit-compression-20261006-run01` | `01a11377-b5f5-7d68-9385-60e894523b02` | 3: retained hashes, compression, readback |
| `restoration-audit-compression-20261006-run02` | `01a11379-38a6-76f1-a50f-1a154701298b` | 3: retained hashes, compression/native observations, readback |

Server outputs are under `/data/consignatio/restoration-audit-20261005/` in those four assessment/followup/compression directories (directory names omit the `restoration-audit-` prefix). All prior outputs remain retained. The earlier compression implementation is retained as `compression-20261006-run01/source-at-execution.py`.

Final `compression-20261006-run02/summary.json` SHA256: `51b049163525b99610d39f0329fed3b20f4b52cd46f985943b1125dfd6e579b2`. Its manifest receipt SHA256 is `524f2990c16199fbe0aa5d1a85593d8ca88cab631dd3bd15cdb2195486c0d2ae`. Readback finished at `2026-10-06T23:07:58.278616+00:00` (19:07 EDT). The first assessment's manifest/readback separately pins the scope exports and sample comparison.

Small private summaries, manifest receipts, readbacks, Temporal receipts and final format observations are copied into the actual checkout at `restoration-assessment-20261006/`, with hashes checked against the manifests. JSON payloads are Git-ignored; detailed source occurrences and sample metadata stay on the server. Source tools are the `restoration_assess_*20261006`, `restoration_followup_*20261006` and `restoration_compression_*20261006` Python/Go pairs under `../../casebible/tools/`. All units carry docstrings/comments. Server AST checks, synthetic zero/JSON/UTF16/XML/compression/truncation/expansion-boundary checks, Go build/vet and whitespace checks passed. Compiler work directories were retained. A mistyped first vet invocation failed before verification; the corrected vet commands passed.

Four format passes each read 66,627 unique source bytes, totaling 266,508 bytes. These were intentional narrower follow-ups after unsupported formats were identified. No source bodies or decoded action definitions were persisted or transported to the desktop. No source objects were copied, moved, hidden, deleted or overwritten; no catalog writes, lake refresh or search indexing occurred.

Catalog context remains B2 `salem-data` and existing `consignatio/casevault/` routing. Recorded inventory observation is still `2026-10-04T04:38:00.501280Z`, 568,130 objects, from the bucket inventory/load path described in `../CASE-BIBLE-CATALOG-GUIDE.md`. Fresh provider requests covered only the 33 exact kept keys and four quarantine/four alternative rows, not a new whole-bucket generation. No R2 routing was used.

## Updated implementation status and next repair boundary

The previous statement that retained-source integrity was undeployed is now stale. Governed Docstore handoff `document:cxel52dnsh0l65hty541` records independently verified deployment of release `cf83d7a799c863b216e325bab60cab46bf907ec6` and completed standalone workflow `integrity-retained-source-20261006-run01`, run `01a11087-d6a3-7ce4-9dcb-a73d8de60cb5`. That proof covers a 553-byte retained source and whole-stream zero assessment only; its result remains `unknown/format_validation_unassessed`. This assessment retrieved that current handoff; it did not rerun or independently redeploy that lane.

Current main source `runtimeapi/source_observation_tools.go` still explicitly documents an unwired general embedded/container/media metadata reader. No general complete-unit validator or policy-compliant independent two-winner selector was proved here. The separately saved catalog-refresh plan `document:3wk2qb6zqgj1pdx9ug2l` is proposed design, not an executed refresh; this work does not supersede or implement that lane.

The next physical repair candidate set is the four parsed quarantine versions, not 33 missing large objects or the entire deletion manifest. Before restoring them, establish application/package completeness, interpret the native dates and compare substantive version differences, then enumerate exact existing destinations/collisions and intended recovered placement. Copy only any missing selected complete units; retain quarantine and all local originals. Do not restore the unvalidated alternatives or rewrite catalog integrity from a head signature. This receipt establishes a concrete classification defect and bounded recovery candidates, not completed physical restoration or approved canonical winners.
