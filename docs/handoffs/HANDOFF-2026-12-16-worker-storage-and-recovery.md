# TASK-330 · Worker storage and SMS source recovery · December 16, 2026

Session: 01a22d7b-ddf9-7e92-aa5f-d2c962b8573b

## DEAD

Backblaze is retired for active reads and writes. Older run fields, version strings and placement receipts remain provenance. Do not replace a historical version with a current Drive version. A duplicate message by itself cannot identify a duplicate file.

## PIVOTED

Matt narrowed recovery to files linked from current message rows. Start from both SMS raw tables and follow both the first run and the later runs. Keep the separate vault transfer under its current writer. That writer stages and verifies complete Packages and controls its ledger. A verified recovery on Drive does not authorize a global switch to Seafile.

## RULINGS

Use the shared provider configuration. A Package owns its files and its metadata as one unit. Verify the original, every expected member, the Package manifest and the enclosing Cell index together. Keep source copies and audit history during recovery. If a later authorized operation removes a verified duplicate file, reconcile its catalog and placement in that same operation.

## UNCOMMITTED

No case files, message bodies, local reports, provider secrets or transfer ledgers belong in Git. Preserve unrelated workstation edits. All release commits here used explicit paths against the shared remote tip.

## BLOCKED ON OWNER

None for this readback. No selection, deletion or new raw import was requested by the final source trace.

## Objective and release

Resolve the mismatch between persisted messages and missing originals. Verify which storage the newer runs used and reopen the linked backups in Workbench.

- The provider registry and removal of obsolete writers landed in `a8608a56c`. The running worker is `6711995fd`, deployment `mot46pkh8ddwkfoyohoy8gdn`. The dormant standalone hasher was removed in `491ba47ed` and compiled separately. That alternate process was not running.
- Platform changes `10380b7d4`, `4e1146d07` and `801f2beeb` include complete membership checks, shared storage metadata reads, streaming recovery and bounded previews. Deployment `dr7ay1pthjnsrmpzja31pmfz` was healthy with the Cell vault mount. The worker and API had no retired provider environment keys.
- The eight existing repaired backups that previously failed thread reads returned HTTP 200 with nonempty lists and versions after deployment. The failed read had sent the Package repair metadata lookup to the database instead of the provider serving the original.

## Verified state

- Both raw tables together hold 73,687 messages. The Workbench conversation totals were 45,535 and 28,152. A page from each largest conversation opened. Each of the nine historical run endpoints also returned a linked message.
- 70 distinct linked runs resolve to 58 Packages. The first recorded source of each message is one of 15 Packages. The other 43 supply additional links. All 73,687 first-source records matched the native XML sequence and SHA-256. This does not establish byte equality between whole overlapping exports.
- Of 4,857 current messages linked to runs after December 8 Eastern, 4,414 have older links too. The other 443 have first sources on Linode object storage (340) or Google Drive (103). The rest of the current rows have earlier first-run references, including 69,086 dated December 8 Eastern. Saved dates do not establish when the database was last restored or whether a specific read hit a cache.
- The surviving raw rows include 209 first linked to a timed-out copy. The raw run list still marks one linked run running. Do not infer that a timed-out operation wrote nothing or start a duplicate job.
- Nine historical originals totaling 10,528,068,851 bytes were verified on Salem85 Drive in their existing Packages. Seven are in one Cell and two in the other. The Drive digest, size, exact current version, file association, membership revision, `.PACK/manifest.json`, presence of `.PACK/package.yaml` and `.CELL/manifest.json` checks passed. The Workbench Package tree, verified placement, raw XML (ranged for large files) and text preview passed for each. The November 2022 SMS backup also rendered in the signed-in browser. All 58 linked originals appear in the source list. The 49 other linked backups had matching heads and tree revisions, including eight verified repairs.
- The restored Packages lack a current `.PACK/threads.json`. Each source thread picker returned 409 requesting Process for the new version. This is independent of reading saved conversations. No new Process, raw import, attachment recovery or database cleanup was run. Keep imported data separate from a future request to rebuild source indexes. Never present a partial list of retained rows as a full source index.

## References and resumption

1. [Storage maps and sequencing](../planning/TASK-330-unified-search-and-marmot-20261216.md), [earlier retirement handoff](HANDOFF-2026-12-16-storage-b2-retirement.md) and [Cell vault transfer](HANDOFF-2026-12-16-cell-vault-reader.md). The restricted host receipt is under `/data/probata/run/TASK-330-worker-recovery-20261216/receipt.jsonl` on Linode. It pairs intent with source identity, destination revision, digest, Cell, Package and membership. Use the private source report to reopen each Package.
2. [SBV duplicate handling](../../modules/Probata/probata/modules/forks/sbv/internal/surreal_sink.go#L121-L159) preserves the first run and appends later links. The [historical cache check](https://github.com/Cursedpotential/propria/blob/e857c62876/modules/Probata/probata/modules/engine/smsraw/smsraw.go#L245-L263) could reuse a matching cache before opening the old source. The [December 12 readback](../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-12-12-sms-thread-decisions.md) already recorded 45,115 retained rows after cleanup.
3. Use the [Studio recovery command](../../modules/Probata/probata/server/tools/repair/studio_drive.py) only with exact prior identity and independently verified bytes. On interruption compare the current destination, ledger and membership before retry. Check `placement-status?verify=head` and the original version on repaired roots. Skip any partial Package. No evidence retirement, no new import and no silent repointing of the worker.
4. The original 98 counted placements across the inventory. The final live census across nine Cells reported 72 verified files, 89 recovery entries outside this SMS row trace and one distinct unplaced file. No files were dropped. The SMS Cell at revision 68 had 64 fully placed Packages out of 73. The separate writer confirmed resumption after the API release and file verification. The old Holdings catalog needs separate source inventory. Storage reconciliation precedes unified search and Marmot.
