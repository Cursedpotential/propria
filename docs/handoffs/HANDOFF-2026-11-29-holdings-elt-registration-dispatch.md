# Holdings second-batch catalog dispatch

November 29, 2026 · Propria TASK-69 / TASK-66

- **DEAD** — The retired Superindex is outside this workflow.
- **PIVOTED** — Holdings serves the active DuckLake/Tantivy workflow. The Filestash SQLite index is separate.
- **RULINGS** — Use the existing catalog writer and active scope for the three approved versions. The TASK-69 coordinator controls writer dispatch and the managed restart. Lane A owns projection and exact readback.
- **UNCOMMITTED** — The VPS readiness check made no catalog, provider, Filestash, or deployment changes.
- **BLOCKED ON OWNER** — No new owner decision is required to identify the sanctioned writer. The pending operational step is TASK-69 dispatch to the existing write-capable path.

Lane A prepared one exact version per admitted production root. Its root-only normalized receipt is
`task66-batch2-sealed-20261129T065729467637Z-465`. The three source versions matched live exact
provider reads and were absent from the serving catalog. The previous three retained body hits
survived the managed ELT restart and opened byte-exactly after it. [First batch verification](HANDOFF-2026-11-29-holdings-shared-body-pilot.md)

D independently read the running ELT source on ovh-files at startup
`2026-11-29T06:54:41.533013231Z`. The serving catalog attaches with `read_only=True`; the live
Holdings HTTP dispatcher has no import action. `HoldingsCatalog.import_observations` is present in
the installed library. The known registration path uses the dedicated existing devbox writer role
`holdings_ducklake` and metadata schema `holdings_task69_canary_20261128`. A callable write session
was not established in this check. The reserved writer window awaits explicit dispatch of that
sanctioned invocation or its already-open write session. The staged Go mutation producer is a separate
integration path.

For this batch, dispatch only the sealed inputs, then confirm three inserts and zero inserts on exact
replay. Lane A will read each exact current observation through the running owner HTTP route, compare
the sealed provider version and complete source bytes, and project through the existing Tantivy
`project_batch` during the exclusive slot. This projection path needs no additional PostgreSQL
attachment. After projection and readiness, the TASK-69 coordinator performs one managed ELT restart.
Lane A then repeats authenticated body-only search, exact full-byte opens, and fixture, ungranted and
anonymous denial checks.

Stele coordination receipt `63f41275-5bb3-4ef6-a54d-8364a8d1c6dd`.
[TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69)
