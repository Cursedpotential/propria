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

## Raw table shape, extraction, picture path and order of steps (2026-12-03 12:22-12:39 EST)
Matt, 2026-12-03 EST, his words verbatim. Supersedes in part the Decision bullet "its raw rows carry only `run.index#` as row id. Nothing else is added at copy time" (09:40 ruling) for the row contents only. Stele: TASK-21 / TASK-299. Status per item below.

### 1. Raw table shape (12:22). Settled, built
- 12:22 "the raw table should be the fields SBV parsed from the XML, each as its own column exactly as written (attributes, addresses, parts), with no reduced copy and no filler values. YES!!!!"
- Built: commit 596246851. Verified on raw table `run_821a326bacf2` (5,539 rows, 24 threads).
- Fact: diffing the fork against upstream github.com/lowcarbdev/sbv found that upstream's 20-field message model turns "null"/missing into 0 and cuts dates to seconds. The fork keeps every attribute.

### 2. Extraction follows the format reference (12:28-12:37). Settled, built
- 12:28 "DID YOU SEE THIS" and "IT DOES" (matter). 12:37 "The instructions for doing it are right here."
- Source: the SMS Backup & Restore format reference Matt supplied (`f:\Users\matts\Downloads\xml-format.md`, SyncTech field doc).
- Rule as built: dispatch by `ct`; `application/smil` skipped; `text/plain` text concatenated in `seq` order; any other part's base64 `data` decoded; file name from `cl`.
- Built: commit bc2a20b7a.

### 3. Picture path on its own part (12:32-12:34). Settled, built
- 12:32 a separate attachments list tied by order and name "will immediately become a fucker".
- 12:33 "Path on the part. Each entry in parts gets the relative path of its file, right beside the emptied data, matched by the part's seq. So the row reads: this part, this content type, this file. BUILT FROM THE CL"
- 12:34 "AND THE THREAD REMEMEBER"
- Built: commit 0f9e58717. 244 of 244 content parts carry `path` = `attachments/<thread>/<record seq>_<part position>_<cl>`, with bytes and sha256.
- Claude's measured exception (not Matt's words, not yet confirmed by him): `seq` cannot identify a part. Every non-SMIL part has seq 0, and 199 messages repeat it. The match is therefore by the part's position in the message. `seq` is still used to order text.

### 4. Order of steps (12:39). Settled
- 12:39 "KATRINA GETS A RAW ALSO" and "NORMALIZE IS A SECOND STEP".

### 5. Row dedupe and redundant exports (12:43-12:48). Items 12:43-12:45 built; 12:46-12:48 not built
- 12:43 "NEXT WE DO IT AND AGIN WITH ROW LEVEL DEDUPE / CAUSE THE BACKUPS WERE CUMMULATIVE"
- 12:44 "just ADD TO THE RAW WITH A DIFFERANT RUN ID /EXPORT ID"
- 12:45 chosen: "Skip it, but note it. The row stays once, keeps the run that first brought it, and gains the new run id in a list of every export that contained it."
- 12:46 "AND WE ALWAYS KEEP A BACKUP IF EVEN THERES A SINGLE PRESERVED MESSAGED THAT IS UNIQUE"
- 12:47 "That we preserve. If we don't export it, we don't give a fuck about it. It doesn't get included in our consideration."
- 12:48 "WHEN TGERES A BUNCH WITH BACK TO BACK DATES YOU SHOULD TRY AND ELIMINATE ANY THAT ARE ENTRELY REDUNDANT BEFORE WE RUN IT"
- Built (12:43, 12:44, 12:45): one raw table `sms_raw`; each row has `run` (first export) and `runs` (every export that contained it). Verified on live, rollout `20261203192904__sms_raw_one_table`.
- Not built (12:46, 12:47, 12:48): keeping a backup that holds a unique message, and eliminating redundant back-to-back exports before a run. The redundancy check is open work on Stele TASK-21.

### Claude's choices (not Matt's words)
- Raw table name `sms_raw`. (Row id: superseded in part 2026-12-03 15:07; the row id is now the message identity below, not the element hash.)
- `bytes` and `sha256` on each part; file name `<record seq>_<part position>_<cl>`.
- `package_dir` and `backup` on the run row.
- The cache build number.

## Row identity and MMS parts as an array (2026-12-03 14:43-15:07 EST)
Matt, 2026-12-03 EST, his words verbatim, in order:
- 14:43 "these are literal exact bsackups same device same  messages just use the epoch time (unix milisecond) and the other party number"
- 14:44 "original timestamp... use duckdb on the xml"
- 15:06 "theres no way! 340 times an mms came thrgh at exactly tjhr same timme??? no i dont buy it"
- 15:07 "do it as an array !!! they are the same fucking message!!!" and "add part to the mms and your done"

Ruling (built and verified on live, rollout `20261203200909__message_id_from_raw_row`):
- A row in `sms_raw` is one message. Its identity is the other party's number, the original date (epoch milliseconds), and the direction. (Matt's 14:43 words name the epoch time and the other party's number; direction is Claude's choice, see below.)
- An MMS that the phone stored as several `<mms>` elements with one timestamp is one row. The parts of every element are added to the row's `parts` array. Each part names its element (`record_id`, `record_hash`), and `record_hashes` on the row lists the elements.
- The row keeps the first element's attributes.

Measured (evidence for the ruling, not rulings): identifying a row by the hash of the whole XML element made 195 October messages look unique when only `contact_name` had changed. Of 123 same-number, same-timestamp MMS groups in the November export, 81 share one transaction id (one message split into elements) and 23 are batches of pictures sent together. A DuckDB pass over the November XML showed every MMS `date` is whole seconds and every SMS `date` has milliseconds.

Result: November export of the 24 threads = 5,539 XML elements -> 5,334 message rows, 244 pictures. October export of the same threads = 0 rows added, 5,084 already present and noted, no pictures extracted again. Katrina's thread normalized as the second step: 3,857 messages (Matt 3,479, Katrina 378), 145 pictures.

Open, not a ruling (on Stele TASK-21): Matt's 14:44 words "use duckdb on the xml" conflict with ruling 5 of the 2026-12-03 01:37-02:36 section ("DuckDB does nothing in the SMS flow"). Not resolved here.

### Claude's choices (not Matt's words)
- Direction is part of the identity, so a sent and a received message in the same second stay separate.
- An SMS's body is part of its identity, because an SMS has no parts to merge into.
- `record_id` and `record_hash` on each part; `record_hashes` on the row.
- The row keeps the first element's attributes.
- The table name `sms_raw`.

## Which tool does what in the SMS back end (2026-12-03 15:50 EST)
Matt, 2026-12-03 EST, his words verbatim, 15:50: "well we decided that we dont want to extract all the images rifght??? and we wanted to hande it differantly... so it came back there. plus reading meta data  and diffs,,, basically quick read or attachment extract is duck, parse, cache , export messages and later display messages sbv"

Ruling, as Matt states it:
- DuckDB does the quick read, the metadata, the diffs and the attachment extract.
- SBV does the parse, the cache and the export of messages.
- Display of messages comes later and is the front end's job, reading what the API returns (see the back end and front end rule in `docs/specifications/platform-api-spec.md`, Standing rulings).

This settles the open point between 2026-12-02 02:36 ("DuckDB out of the SMS flow, kept for preview and scans") and 2026-12-02 14:44 ("use duckdb on the xml"). It supersedes the 2026-12-03 02:36 ruling 5 ("DuckDB does nothing in the SMS flow") in this file, which was the assistant's wording and is withdrawn.

Status (not done yet):
- Attachment extract is still inside the SBV export today. It has not been moved to DuckDB.
- The quick-read, metadata and diff routes are not built.

## Coverage and device scope (2026-12-05)

Matt directed eight and a half years of messaging across every platform and device, for his history and as much of Katrina’s history as he has. Each SMS backup uses the lines of its own device to group messages. The deployment-wide line setting is superseded. Keep the original source and version and the existing separation of the holders’ Cells. [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)

## Matt SMS thread decisions (2026-12-12)

Matt approved storing the reviewed **Keep** and **Always Remove** thread decisions in a SurrealDB lookup table. The scope is Matt’s `analysis/main/sms_raw`. Match the exact stored `thread_key`, including the whole key for a group.

- Reject a write to `sms_raw` when its exact thread key is on **Always Remove**. This is the scoped exception to the earlier raw copy rule.
- **Keep** records Matt’s decisions. The existing copy workflow can be started with those saved decisions for one exact adopted backup. It queries the saved decisions and intersects Keep with the SQLite cache before publishing. An unlisted thread still needs explicit selection.
- The keeper and removal decisions apply to Matt’s raw SMS only. Katrina’s separate raw table and the normalized message table are outside this ruling.
- The copy workflow can flush the backup’s temporary SQLite cache once the raw copy completes. Its run receipt records when the cache was flushed.

The lookup rollout, seed and live workflow acceptance are tracked in [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21).

### Shared contact aliases and Katrina’s retained SMS

Matt confirmed on December 12 that both holders use the same contact alias registry. Add source-backed phone and name matches from either holder’s exports to that registry. Katrina’s messages stay in `katrina_sms_raw`; the Keep and Always Remove lists apply only to Matt’s `sms_raw`.
