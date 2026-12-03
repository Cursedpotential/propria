# ADR: SMS raw copy is one table per run, keyed by run index

Date: 2026-12-02. Status: accepted (Matt, 2026-12-02). Contract: `modules/Probata/probata/docs/contracts/sms-raw-copy.md`. Superseded in part (2026-12-02 16:01): the raw tables live in `analysis/main`, not a separate `raw` database; see [2026-12-02-one-analysis-database.md](2026-12-02-one-analysis-database.md). The per-run table shape stands.

## Decision
- Each run gets an id; its raw rows carry only `run.index#` as row id. Nothing else is added at copy time.
- Matt selects threads; all selected threads go into a single table. Device owner and backup holder live in one new one-row table joined by run id. Nothing gates the copy.
- Thread listing reads the backup where it sits with DuckDB `read_xml`; SBV parses only accepted threads. (Superseded in part 2026-12-02 19:01: the thread list comes from SBV's SQLite cache, and only selected threads are extracted from it; see "SQLite is the cache" below.)
- (Superseded 2026-12-02 15:06-15:12: attachments go through the cell's SurrealDB bucket on B2; see [2026-12-02-cells-are-surreal-buckets-on-b2.md](2026-12-02-cells-are-surreal-buckets-on-b2.md).) Attachment files are moved into the package folder in B2 with the existing client; no public or presigned links, no Surreal bucket.

## Why
Matt, 09:40: "add what ever you want to run table only add a fucking identifier to the raw dump". 10:00: "we build graphs out of normalized tables later". 13:09: "Simplest fucking route." / "Move the fucking file." 13:45-14:25: "read the file directly from where it's at and give us the head, the thread names. That's it."

## SQLite is the cache; selected threads are extracted to raw (2026-12-02 18:57-19:01 EST)
Matt, 2026-12-02 EST, ruling at 19:01. Supersedes in part the 09:38 direction that the copy writes straight into Surreal with no SQLite step, and the thread-listing line in Decision above. DuckDB remains only for the quick look at a file before it is imported.

His words, verbatim, in order:
- 18:57 "that exposes an issue... upstream you can select a thread to read ... iof we are reweading every thread we might as well dump all the thrrads the point is to save usag and spacce..."
- 18:58 "so if it has to read them all then we can resticturre thingsa i wnarted you to onl;y parse the threrads i wanred"
- 18:58 "check the upstream code"
- 19:00 "might as well go upstream"
- 19:01 "we use sql light as rthe cache"
- 19:01 "and extract desired threads froim there to move to raw"

Measured: copying one 21-message thread (run_f0c2a501bd99, October backup, 802 MB) took 146 seconds, because the fork's copy walks all 9,263 records and decodes every MMS attachment before it checks the thread. Upstream SBV (github.com/lowcarbdev/sbv, v0.1.13, `internal/parser.go` `ParseSMSBackupStreaming`) imports the whole backup into SQLite once; selecting a conversation is a database query afterward, and it never reads part of the file.

Settled flow:
1. SBV imports the whole backup into its SQLite once, as upstream does.
2. The thread list comes from SQLite.
3. Matt selects threads.
4. Only the selected threads are extracted from SQLite into the Surreal raw run table in `analysis/main`, keyed by run id and index, with their attachments going to the cell.
5. Normalize builds `message` from the raw table.

Surreal still receives only selected threads.

Status: ruling only. The copy code is not changed yet (Codex has it open).

## Import upstream unchanged; attachments extracted last for selected threads (2026-12-02 19:07-19:14 EST)
Matt, 2026-12-02 EST, confirmed at 19:14. Refines the settled flow above.

His words, verbatim, in order:
- 19:07 "Why are we saving attachments that we don't save threads to?"
- 19:07 "Why not just have Duck DB read the globs for the selected threads out of fucking SQL light."
- 19:08 "Or just wait for the extraction step until after we decide on the threads."
- 19:08 "The MMS attached. Don't have to come at the beginning, they can come at the end."
- 19:11 "The even cooler way to do it? Would be if we could modify the code to just not extract the MMS attachments. But we'll deal with that later But we'll deal with that later. keep your way"
- 19:14 (quoting Claude's comparison back) "Upstream's way uses code that already exists and is tested on multi-GB backups, and the cost is disk on the worker, around 800 MB per backup. this is the way then"

Ruling:
- Import is upstream SBV's import unchanged: the whole backup goes into SQLite once, with media stored as BLOBs the way upstream stores them. No fork change to skip or reference attachment bytes.
- The SQLite file stays on the worker as the cache for the next thread. It is about the size of the backup.
- Attachments are extracted last, and only for the threads Matt selected. DuckDB attaches the SQLite file read-only, reads the selected threads' rows and blobs, and the files go to `<package folder>/attachments/<thread>/<file>` in the cell. (Superseded in part 2026-12-03 02:36 EST: DuckDB does no extraction in the SMS flow; SBV and the worker do it from the SQLite cache. See "SMS package layout, repair, DuckDB role and one raw table" at the end of this file.)
- Deferred ("later", Matt's word): a references-only cache, with attachment references in SQLite and bytes decoded only on selection. Codex proposed it at 19:13.

Tested on the workstation: DuckDB 1.5.5 attached a SQLite file with `ATTACH ... (TYPE sqlite, READ_ONLY)`, selected rows by address, and wrote a blob to a file with `COPY (SELECT media_data ...) TO ... (FORMAT BLOB)`, with the byte count matching. Not tested: writing straight to B2, and DuckDB 2.0 on the duckdb-elt service.

Status: ruling only. The deployed worker (commit 4953711fa) still decodes every MMS attachment while reading (`sms_xml_importer.go` unchanged). The copy code change is Codex's to make.

## SMS package layout, repair, DuckDB role and one raw table (2026-12-03 01:37-02:36 EST)
Matt, 2026-12-03 EST, go at 02:36 ("OK fine what you said otherwise"). Supersedes in part the DuckDB extraction line in the 2026-12-02 19:07-19:14 section above (marked there) and the 2026-12-02 Q6 repair answer (repaired copies at `<package>/repaired/<original name>`, which is not in this file).

His words, verbatim, in order:
- 01:37 "Raw table. Whole fucking export. All of the selected threads. You chose Gwen for a test. I didn't want Gwen. I didn't say Gwen."
- 01:37 "Clear all of the raw tables. All of them. Clear everything."
- 01:38 "tell me what threads are available ... Let me pick the threads and then let me see you do a fucking correct export"
- 02:06 "We want the XML to be at the same level as the attachments folder. So instead of doing. A repaired file. Make the old file. Appended with .bak   That way the repaired and the original sit next to each other, which sit next to the attachments, so there's no issues with relative linking."
- 02:07 "On the file that got repaired, what repaired it? That kind of thing. Just a log, quick log of the repair wouldn't be a bad idea."
- 02:21 "I left the original files in there, just try and run. And after you rebuild the metadata. But don't just force it fucking fix the workflow. Running through the workflow produce the fucking correct result through the workflow."
- 02:34 "Either way, repair tools should only be ran as needed."
- 02:36 "the more lenient parser Duck DB parser still needs to be on deck for if it if we do need a preview a file. Or scan it quickly. But OK fine what you said otherwise"

Ruling:
1. Raw is one table for the export. It holds all the threads Matt selected and nothing he did not select. The Gwen Click test thread was Claude's choice, not Matt's, and is cleared.
2. Cleared on 2026-12-03: all run tables and run rows, all 4,032 normalized message rows and both thread rows, every attachment file in the sms cell, and the worker cache file.
3. Package layout, following the `chats` cell pattern (`vault/propria-containers/chats__ctr_e2f13a3a/claude_20260530`):
   - `<package>/.PACK/` holds `manifest.json`, `package.yaml`, `threads.json` (every thread in the backup), `selected.json` (the threads Matt selected, the run, row counts, raw table), `attachments.json` (each picture: thread, message, path, size, hash), and `repair.json` only when a repair ran.
   - The XML sits at the top of the package, level with `attachments/<thread>/<file>`.
4. Repair: no `repaired/` folder. When a repair is needed, the repaired XML takes the original's name and the original is kept beside it with `.bak` appended. `.PACK/repair.json` logs what was repaired, which tool and version, when, and the result. Repair tools run only as needed.
   Measured: SBV read both originals without repair (9,263 of 9,263 and 9,841 of 9,841, zero rejected). The existing repaired copies were made automatically for the DuckDB XML thread list.
5. DuckDB does nothing in the SMS flow. The thread list, the copy and the pictures come from SBV and the worker, from the SQLite cache. The lenient DuckDB parser stays available for previewing a file or scanning it quickly.
6. The result must come from the workflow, not from hand edits. The old `sms` cell (bare-id folder `ctr_d9feba22c8f10210714f39ab3ffd2dd3`, created before labelled home folders) is to be removed, and `sms` created with its two backups applied through the normal routes.

Status: rulings 1 to 6 are recorded. Ruling 6 is not done yet. This file does not change any code.
