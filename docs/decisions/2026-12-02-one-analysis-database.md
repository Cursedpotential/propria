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
