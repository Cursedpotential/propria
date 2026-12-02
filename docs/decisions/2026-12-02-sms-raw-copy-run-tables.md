# ADR: SMS raw copy is one table per run, keyed by run index

Date: 2026-12-02. Status: accepted (Matt, 2026-12-02). Contract: `modules/Probata/probata/docs/contracts/sms-raw-copy.md`. Superseded in part (2026-12-02 16:01): the raw tables live in `analysis/main`, not a separate `raw` database; see [2026-12-02-one-analysis-database.md](2026-12-02-one-analysis-database.md). The per-run table shape stands.

## Decision
- Each run gets an id; its raw rows carry only `run.index#` as row id. Nothing else is added at copy time.
- Matt selects threads; all selected threads go into a single table. Device owner and backup holder live in one new one-row table joined by run id. Nothing gates the copy.
- Thread listing reads the backup where it sits with DuckDB `read_xml`; SBV parses only accepted threads.
- (Superseded 2026-12-02 15:06-15:12: attachments go through the cell's SurrealDB bucket on B2; see [2026-12-02-cells-are-surreal-buckets-on-b2.md](2026-12-02-cells-are-surreal-buckets-on-b2.md).) Attachment files are moved into the package folder in B2 with the existing client; no public or presigned links, no Surreal bucket.

## Why
Matt, 09:40: "add what ever you want to run table only add a fucking identifier to the raw dump". 10:00: "we build graphs out of normalized tables later". 13:09: "Simplest fucking route." / "Move the fucking file." 13:45-14:25: "read the file directly from where it's at and give us the head, the thread names. That's it."
