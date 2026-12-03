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
- Attachments are extracted last, and only for the threads Matt selected. DuckDB attaches the SQLite file read-only, reads the selected threads' rows and blobs, and the files go to `<package folder>/attachments/<thread>/<file>` in the cell.
- Deferred ("later", Matt's word): a references-only cache, with attachment references in SQLite and bytes decoded only on selection. Codex proposed it at 19:13.

Tested on the workstation: DuckDB 1.5.5 attached a SQLite file with `ATTACH ... (TYPE sqlite, READ_ONLY)`, selected rows by address, and wrote a blob to a file with `COPY (SELECT media_data ...) TO ... (FORMAT BLOB)`, with the byte count matching. Not tested: writing straight to B2, and DuckDB 2.0 on the duckdb-elt service.

Status: ruling only. The deployed worker (commit 4953711fa) still decodes every MMS attachment while reading (`sms_xml_importer.go` unchanged). The copy code change is Codex's to make.
