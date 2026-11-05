# First native export implementation tasks

Owner instruction: reconcile first, then start. Implementation chat: `01a1abf5-278a-7c73-bb7a-c1b87d04e88c`. Baseline main: `fd0265314`.

TaskCreate/TaskUpdate are not exposed in this session; this file is the session task list. A checked box requires the recorded live check. Source/test completion is recorded separately from deployment and product acceptance.

| Task | Status | Completion evidence required |
|---|---|---|
| R1: Reconcile kit, latest decisions, current main and reusable seams | Source reconciliation written; live audit in progress | Exact source findings and conflicts in RECONCILIATION-2026-11-05.md |
| P0: Verify actual Unity/DuckDB/Delta/B2 and worker compatibility | Exact B2 GET, source-volume readback and synthetic external Delta v1 readback passed. Direct B2 log writes fail on `If-None-Match`; attached Unity SQL fails credential vending. Worker release and Activity execution pending | Existing production Activity worker reads the exact source and published Delta generation |
| B1: Select one native ChatGPT export through existing catalog; freeze source/member references | Diagnostic fixture exact version and 23 in-memory detector results verified. Workbench Scan fails on missing `CS_SUPERINDEX_PREFIXES_JSON` root mapping. User has selected no package to move. Sources repair is owned by separate chat `01a1ac07-5a99-7310-af8f-577441e35712` | UI discovery and selection, persisted membership and whole-container coverage |
| B2: Native normalization with mapping branches, parts, metadata and loss accounting | Decoder and 9 local tests passed; exact B2 read through live Platform yielded 23 conversations, 658 mapping slots and 635 messages. Every emitted locator resolved to its original JSON value; no durable publication yet | Durable batch and replay proof on selected real export |
| DuckDB compatibility floor | Declared `>=2.0.0` per owner; health probe accepts 2.x or newer; `uv lock --check --offline` resolved 331 packages | Verify worker health/extension compatibility on the deployed build |
| B3: Project completed generation into Surreal and verify source navigation | Stage, register and project Activities implemented in the existing Python worker; real workflow and hosted readback pending | Counts, identities, retry and exact original readback |
| F1: Existing Workbench opens full conversation, selected branch/message and original | Catalog → Open package → Workflow panel and same-origin Platform routes wired. Requires registered direct draft member; live acceptance pending | Real browser journey |
| Preserve PostgreSQL retrieval migration and shared unrelated work | Ongoing | Final explicit-path diff and status |

Physical placement and global source-authority cutover remain later phases B4/F2/B5. No source is moved by the first parsing slice.
