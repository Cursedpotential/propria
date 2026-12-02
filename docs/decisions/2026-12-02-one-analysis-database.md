# ADR: One SurrealDB database for everything ingested (`analysis/main`), reaffirmed

Date: 2026-12-02. Status: accepted. This REAFFIRMS a ruling Matt made on 2026-11-16; it is not a new decision. Matt, 2026-12-02 16:02: "FOR THE RECOD THAT WAS A;LREADY DECIDED". It supersedes the separate `raw` database in [2026-12-02-sms-raw-copy-run-tables.md](2026-12-02-sms-raw-copy-run-tables.md); the per-run table shape in that ADR stands.

## Original ruling (2026-11-16)
Engram conversation `conv_X-QQmtKiywxvEYoU5v0vB` ("Propria | 2026-11-13 | Intermediate intelligence and adopted-package integration"), Matt, verbatim, via claude-code ef369fee:
- 21:53 EST: "That means you fucked up because you were supposed to build the analysis databases in the analysis database next to the fucking Geo. stuff. That was that was the contract. That was the fucking contract."
- 21:56 EST: "now in the analysis section. ... we have the analysis tables which in theory should have the Geo. data. The normalized messaging. And the knowledge and experiences that's been filtered through the brain, approved by myself as being relevant, now that's all sitting in the same fucking home."

Recorded in `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/first-draft-superseded.md` (the "What Matt fixed" table, which read it as one database; item 4 notes it governs over the older 2026-11-05 "keep geo in its own database" ruling) and `03-graph-adviser.md` §8 (default: build in `analysis/main`; move the geo graph into it once). I found no ADR or specification that recorded it; this ADR is that record.

## Drift
Work since then created separate databases (`analysis/raw`, `propria/platform`, and `analysis/geo`/`geo2` left standing), contrary to the ruling. Matt's 2026-12-02 words show the drift was noticed (all EST):
- 15:55: "We have all of the shit that's not. Ingested yet? That's holdings. We have everything else. And then we'll have evidence later. But that can all be sent through API or whatnot."
- 15:55: "Geo will get. Brought over into the analysis database in due time."
- 15:56: "There's no way for the databases to communicate with each other." 15:57: "It's not able to reference. The other document stores.??"
- 16:00: "THERE HAS TO BE A BETTER WAY" (after Surreal extensions were shown to be per-database with no documented cross-database access).
- 16:01: "YES GO" to the one-database plan below.

## Decision
- One database, `analysis/main` on surreal-analysis, holds everything ingested: the raw run tables, cells, cell buckets and the adopted-source index, and the normalized tables. They are separated by table, not by database.
- Holdings (not yet ingested; DuckLake/Tantivy) stays separate. Evidence comes later. They talk to `analysis/main` through the API.
- `analysis/geo` moves into `analysis/main` later ("in due time"). `analysis/raw` and `propria/platform` are copied into `analysis/main` once.
- A move plan is being designed. Nothing moves until Matt approves it.

## Why (verified live 2026-12-02)
Record links, RELATE, functions and buckets work only inside one database (a bucket defined in `analysis/raw` fails from `analysis/main`). Only an in-query `USE` + `LET` can carry values across.

## Executed 2026-12-02 17:02–17:25 (Session 120eb2de-9ecf-4486-a705-706f60ad394d)

Matt 17:02, verbatim: "what do you mean point??? i thought you were gonna copy it over??? why do yiou kleep askling shit overt and over??? one data base was the goal right>?>>?" and "IVE SAGREED EVERY FUCKING MASSAGE TO THE SAME FUCKING QUESTIOBN WUYY!?"

- **Copied into `analysis/main`** (commit c2e973b81; row counts matched source to target):
  - `container_studio/workspace`: all 17 tables, the `fn::sfs_*` functions, the `fts_simple` analyzer and the `container_studio` user.
  - `propria/platform`: the 24 in-use tables with their analyzer and users.
  - `reference/case` (to be called `knowledge_base`, Matt 16:55): `person`, `identifier` and `identifies` were already in `analysis/main` from an earlier copy and were not overwritten. `reference_revision` was copied.
- **Sources not removed.** Live services write to the old databases until the next deploy, so the copied tables must be emptied and re-copied right before that deploy (`docs/handoffs/CODEX-backend-slice-1.md`).
- **Config now points at `analysis/main`:** `CS_DB_NAMESPACE`/`CS_DB_DATABASE`, `SURREAL_CASE_NAMESPACE`/`SURREAL_CASE_DATABASE` (747dbc2f0; `fct/case` never existed live), `SURREAL_ANALYSIS_NS`/`SURREAL_ANALYSIS_DB` (new), and the `PLATFORM_STORE` default (65f090baa). None of this is deployed yet.
- **SMS copy** writes its rows to `analysis/main` and its attachments to the cell bucket with a Surreal `put` (c2ce673da, 012d4fa3b; tested live with 2 messages, then cleaned up). `surreal-analysis` carries `SURREAL_HTTP_MAX_SQL_BODY_SIZE=134217728` again.
- **Start fresh** (7c9c47aeb):
  - `analysis/raw` has no tables or buckets left.
  - 147 old attachment files (202 MB) are hidden in B2.
  - `sms_backup_*` is removed from `analysis/main`.
  - `overleaf_probe_*` is removed from `propria/platform`.
- **Cell `sms`** (Matt 17:23: "JUST MAKE SHIT FUCJKING WORK@!!"):
  - `SMS-M_SALEM` (`ctr_d9feba22c8f10210714f39ab3ffd2dd3`) was renamed `sms` with Container Studio's `rename()`, now revision 4. It keeps both placed backups.
  - Its bucket is defined in `analysis/main` over `global://vault/propria-containers/ctr_d9feba22c8f10210714f39ab3ffd2dd3`. `file::head` returned 802,558,289 and 987,064,739 bytes.
  - The empty cell made at 16:21 (`ctr_aef561c8…`) was discarded.
  - `matt_sms_boost` and `chatgpt` were left alone (Matt 17:22: "lewave it").
  - Open: the package names are still `boost_sms` and `20251102230302`, and the B2 folder is still named by the id.
- **B2 reader:** httpfs, path style, about 110 MB/s on the 802 MB backup, beat duckdb_opendalfs and a plain download. `webbed` `read_xml` read the raw Boost backup without repair and counted 9,263, the same as SBV.
