# Backup of the small casebible database from probata-db

> _Byline: Claude Code · Opus 5.5 · 2026-11-02. Read live on ovh-files that day._

Matt, 2026-11-02: this is earlier work saved as a backup. It moves under a schema in the Superindex database and doesn't need its own database.

**Where it is:** schema `si_backup_probata` in `casebible` on `casebible-pg`, 36 tables, 108 MB. Tables are named `<old schema>_<old table>`. All 36 row counts match the source. Dumps: `/data/consignatio/backups/probata-casebible-20261102/` on ovh-files.

**Source not retired yet:** `casebible` on `probata-db` is unchanged. Coolify app `llm-probe` uses it as its database, for `llm_eval`.

## What's there

| Table | Rows | Contents | Notes |
|---|---|---|---|
| `media_faces` | 6,911 | Face boxes, vectors, cluster IDs, `person` | Named: Kailah 2,549, Katrina 1,767, Matt 228, Ashley 85, Rose 44. Others are clusters with no name |
| `media_faces_scanned` | 7,121 | Files scanned for faces | |
| `media_photos` | 7,121 | Dates and what the path says about platform, phones and names | 3,379 have no date; Snapchat 3,440, Facebook 2,142, iMessage 137 |
| `media_screenshots` | 3,113 | Platform, participants, device owner side, OCR text, relevance | 985 conversations; platform unknown on 1,688; side unknown on 2,133; 1,067 need review; some dates are bad (1980) |
| `media_enrichment` | 15,252 | Per-file type, summary, parties, dates, relevance, disposition | 8.6 GB of files, 11 models; relevance evidence 6,899, junk 2,644 |
| `analysis_human_label`, `analysis_human_label_gold` | 1,918 each | Message text with labels, severity and notes | |
| `working_context_record` | 1,741 | AI chat messages (Claude 1,617, ChatGPT 124) | |
| `evidence_raw_sms`, `working_normalized_record`, `working_event_source_record` | 445 each | Marked "test ingest corpus" | Test data, not to become real |
| `reference_*` | 990 | Behavior categories, detection patterns, lexicon, custody factors, topic codes | |
| `llm_eval_*` | 1,086 | Model test results; latest 2026-10-07 | |

## Limits

- Scan dates in `ts` are about June 2026.
- `source_path` values are relative desktop paths, not B2 keys, so these rows don't join to the catalog without a path match. Not attempted.
- Quality not checked: face names, classifications and relevance are machine output unless a person labelled them.
