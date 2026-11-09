# Work chunks — backend and Workspace front end

> _Byline: Claude Code · Opus 5.5 · 2026-11-09. Proposed order; Matt strikes or reorders. Decisions are in `PLAN-v2.md` §1. Donors are in `docs/DONORS.md` and `docs/design/workspace-system/05-donors.md`._

## Rules for every chunk (Matt, 2026-11-09)

- One chunk, one chat, one result. Two chunks run together only when they share no files and no service. Chats use Sonnet where the work is mechanical (Matt, 14:31).
- Small enough to finish in one context. If it grows, stop and split it.
- Check the listed prior conversations and docs before doing anything.
- Use the donor code that is already in the repo. Adapt it; do not rebuild it. Custom code only where nothing existing covers the need.
- No license checks. This is a personal project (14:29).
- No trial servers, no trial code (14:12). Deploy from `main` to where it belongs.
- No real containers until Container Studio is proven with a test container that is then purged (14:09).
- No data is moved or deleted without Matt's sign-off on count and size.
- Done means read back live. End with one short receipt in `docs/receipts/`.

## Backend chunks

| # | Chunk | Uses (existing, not new) | Read first | Done when |
|---|---|---|---|---|
| B0 | **Back up the vectors and normalized messages** to B2 so the stores can be recreated. 13 `si` tables in PostgreSQL `casebible`, about 10 GB. | `pg_dump` streamed through `rclone` to B2. No server-side archive. | Engram `conv_mwGO50xrdcV7DCoYiCuJ5`; this session's inventory (PLAN-v2 WP 0.1) | Dump in B2, checksum matches, archive listing reads back, row counts recorded |
| B1 | **Container Studio reads work.** Every database read returns 500 because the pooled SurrealDB session loses its sign-in. | `propria_containerkit/async_transport.py` (uncommitted fix from the archived chat is on disk; review it first) | `docs/receipts/2026-11-09-d9-review.md` | `/api/studio` container list returns 200 on the live Platform API after 30 minutes idle |
| B2 | **Unity Catalog deployed where it belongs**, with the one external containers volume on B2 and no managed storage. | Unity Catalog OSS 0.7.0 as a Coolify app with bind mounts | Engram `conv_W8cOyDix_IfNtuinRn0Fh`; PLAN-v2 WP 1.1. Known: B2 returns 501 on `If-None-Match` writes; Unity 0.7.0 has no `s3.endpoint` property | Test volume written and read back, or the exact blocker written up for Matt. **Done 15:03**, read back live by the orchestrator. **As Matt approved (17:54, 18:06-18:12):** no managed storage, everything external, three volumes: `containers` at `propria-containers/` (a folder per container), `vault` at `propria-vault/` (case vault structure, no data), and everything else in the bucket as eight per-folder registrations, since Unity refuses the bucket root. All created and read back live. |
| B3 | **Container create** writes the container's folder `propria-containers/<ctr_id>/` and `.propria/` inside the one external containers volume, in one action. No volume per container. | Container Studio `create()` (`membership.py`), `placement.py`, the adopted `home.py` | Engram `conv_3GuE0cMfI1gO9mzazDBOd`; PLAN-v2 WP 2.3 | One test container shows its row and `.propria/` files on read-back, then is purged. **Done 18:31** under `propria-containers/` (receipt `docs/receipts/2026-11-09-b3-container-create-volume.md`); the orchestrator read back the empty prefix and the 404. Container Studio has no delete route; the test row was removed with a one-off script. |
| S1 | **SurrealDB layout looked at** (Matt, 14:34: overlapping tables, namespaces and databases). Read-only inventory of every instance, namespace, database and table, who uses each, the overlaps, and a proposed clean layout for Matt to pick. | SurrealDB `INFO` statements; the 2026-10-20 consolidation audit | Root `AGENTS.md` data boundary; Engram `conv_2eDhMiJt6nFhRbkdjki10`, `conv_1NThjqJ8u8oYTRn1Dok2F` | Receipt `docs/receipts/2026-11-09-surrealdb-layout.md`; Matt has picked a layout before B4 loads anything. **Inventory done 14:46** (14 namespaces, 37 databases, 540 tables). **Matt's direction, 14:49 (to confirm as a concrete layout):** with Unity, one namespace for the platform, and a separate one for evidence; keep the platform namespace free of unnecessary material, because the index of all files (including files that are not part of the platform) is its own separate part. `fct` is archived for later (14:48). The layout has to align with the Brain code (14:50): the Brain fork takes one namespace plus a system database and a tenant-database prefix from settings (`SURREALDB_NAMESPACE`, `SURREALDB_SYSTEM_DATABASE`, `SURREALDB_TENANT_PREFIX` in `modules/Probata/probata/deploy/tool-runtime.yaml`), so it fits inside one platform namespace with its own databases. Geo data (14:52): it will be cross-referenced with the other data, but it is not right yet, so it stays in a holding namespace until it is verified and then moves into the platform. |
| R1 | **Design reconciled against the SurrealDB layout, then against the Brain code** (Matt, 14:54: everything aligns before building). Read-only. | The Brain fork, the confirmed layout in root `AGENTS.md`, PLAN-v2 §4 | The design docs, the Brain fork, the prior conversations on custom domain packs | Receipt `docs/receipts/2026-11-09-r1-design-layout-brain.md`; Matt has settled its open decisions. **R1 gates only the Brain work step (B6).** It does not stop the Container Studio deployment or the UI implementation (Matt, 14:58). |
| B4 | **Vectors into SurrealDB.** One `chunk` table with an HNSW index, loaded in batches from the existing vectors. No re-embedding. | SurrealDB native HNSW; existing 447,730 vectors (`nvidia/nemotron-3-embed-1b`, 2048-d) | Engram `conv_mwGO50xrdcV7DCoYiCuJ5`; PLAN-v2 §4 | Counts match; a nearest-neighbour query returns file locators |
| B5 | **Pre-intake search function:** vector search plus filename search, in the Platform API. | B4 index; existing `intake_discovery` routes | PLAN-v2 WP 3.5 | A live query returns files and locators with no Weaviate read |
| B6 | **Work step: the Brain reads, parses and stores** (Matt, 14:43–14:44). Once the containers are figured out, modify the INITE Brain donor with the custom domain packs already discussed, and use it to read and parse each container's data and store it in the normalized stores and tables, wherever it needs to go. The existing Go engine and parsing logic are incorporated into the Brain: the Brain is pretty much taking over the Go engine's job, and the engine is reconciled against the Brain so the custom logic makes it in, likely mostly as custom domain packs or as changes to the existing Brain packs (Matt, 14:56; the inventory is part of R1). The Brain's functions get an API so the work can be agent-driven or UI-driven, with a human in the loop, and Temporal is incorporated (Matt, 14:57). All of it is guided through the UI: each step and each result is previewable (Matt, 14:44). Start read-only: pull the custom domains from the prior conversations and map what exists (`casebible_index/investigation/brain.py`, built but not wired; the Go engine; the SBV parsers). Split into smaller chunks before building. | INITE Brain (pin recorded in Engram `conv_vzAuzfkBnPvVdpp7dG7i4`), the Go engine, SBV Go parsers, commit `b24ea939c` | Engram `conv_1NThjqJ8u8oYTRn1Dok2F` (seq 7–8: typed domain packs, schema and predicate validation), `conv_uGD3kNjqf7FP3y-FbGbBe`; the chats "I wanna brainstorm a bit…" (11-05: six domain packs, separate domains and entity graphs) and "Propria project-knowledge and SurrealDB agent-memory digest plan" (10-30: custom Brain domain pack as a SurrealDB app); `docs/receipts/2026-11-09-engine-work-step-findings.md` | One real container read, parsed and stored once; records in SurrealDB trace to their container and package |
| L1 | **Queued (Matt, 15:16): the lake at `consignatio/_system/lake` on B2 holds a lot of data that can be incorporated.** Read-only: counts and sizes by subfolder from the catalog, and what each holds. What it gets incorporated into is Matt's call. | The catalog (`si.si_bucket_objects_current`), `modules/Consignatio/docs/CASE-BIBLE-CATALOG-GUIDE.md` | The catalog guide | A short inventory receipt; not started |
| B7 | **Retire the old stores** (PostgreSQL `si` index tables, Parquet, Weaviate). Counts stated, Matt signs off. | — | PLAN-v2 WP 5.1 | Old copies gone, space reclaimed |

## Front-end chunks (twelve-card Workspace, approved baseline 1.0.0-rc.1)

Each chunk binds one card to its donor and the live backend. Each card gets created, filled out or has its functions wired in as its backend lands, in the order the backend work dictates; a card with no backend wired yet is fine and says so (Matt, 14:59). Extraction and parsing have not been dealt with, so no preview of extracted or parsed data is built yet (Matt, 15:00); the cards that show it (F3, F7, F8) wait for the Brain work step. Shell and card registry: `web/src/app/unit-workspace/page.tsx`.

| # | Card | Donor already in the repo | Needs | Done when |
|---|---|---|---|---|
| F1 | Sources, two halves (Matt, 15:02): (1) containers, packages and their original files; (2) the B2 drive's file system, browsed as a tree and searched by index-based search and by file-system (name and path) search | Dremio (`web/src/donors/dremio`), mounted through `components/catalog/catalog-mode.tsx` and `components/studio/intake-mode.tsx`; the existing live B2 browse routes and `searchDiscovery` client | B1 | Containers and packages are browsed live; the B2 tree is browsed live; search is wired to the existing discovery route, or says plainly that it is not wired yet. **Done 18:31** (receipt `docs/receipts/2026-11-09-f1-workspace-sources.md`); the orchestrator opened `/workspace` live and saw the Sources card listing containers with its search box and the other cards marked not wired. Search answers from the old catalog snapshot, so it does not see `propria-containers/` or `propria-vault/` yet. |
| F2 | Search | Existing discovery clients (`lib/api-client.ts` `searchDiscovery`) | B5 | A search opens a file and hands it to Sources |
| F3 | Messages | SBV (`components/sbv/message-browser.tsx`), re-pointed to SurrealDB records | B6 | A processed thread opens at an exact message |
| F4 | Knowledge Processing | RAGFlow panels (`app/unit-workspace/chunk-reader.tsx`, `app/datasets`) | B4 | Real chunks list, preview and retrieval test |
| F5 | Chunk and vector inspection | turbopuffer-gui and Weavit UI (`web/src/donors/turbopuffer-gui`, `weavit-ui`), plus `regl-scatterplot` | B4 | Real vectors browsed and queried |
| F6 | Metadata, Context, Activity | Existing components (`context-source-metadata.tsx`, `ai-context-package-workspace.tsx`, `UnitProcessProgress`) | B1 | Each card shows real data for the selected container |
| F7 | Timeline | Timesketch fork, option B: vis-timeline over SurrealDB | B6 | Real events on the timeline with source links |
| F8 | Claims & Knowledge, Graph | INITE Brain, Synapse, Taro | B6 | Real claims open with their sources |
| F9 | Geo Data | Vestigia `MapView` and `ResultsTable` | Adapter to the Vestigia events API | Real points on the map |
| F10 | Audio & Video | Existing media viewers | Donor choice is Matt's | — |
| F11 | Documents | Retab and Extend | Matt names the exact repositories | — |

## Sources card — what it is (reconciled 2026-11-09 18:50)

Sources: Matt's decisions of 2026-11-04 in `docs/planning/container-studio-20261104/PLAN.html` (D2, D8, D11 and the flow), and his statements today (15:02, 15:15, 18:40-18:44). Where they differ, today's win.

- **One surface.** Everything to do with finding files and making containers happens in the Sources card. Container Studio's screens live inside it; there is no second app and no iframe (D11).
- **Top: the data.** All the B2 files, browsable and searchable with the search tool (18:43, 15:02).
- **Below: where containers are made.** A space to create a container, make sure its packages are right, and preview files (18:43).
- **The list of existing containers,** and working inside one: opening a container is how the rest of the Workspace gets its subject (18:44).
- **A container exists only when Matt creates it.** A detector is not a container and neither is what it finds (18:40). Detector output is called **candidates** (18:43) and appears only as suggestions in the create space.
- **Detectors are being rewritten** because they were not imported properly, and package detection was very wrong; the existing detector data in the database is removed after an archive (18:43).
- **The container is the full dataset** (15:15). This replaces D8's "virtual dataset = package"; how packages are shown inside it is not yet stated.
- **Retired from the 11-04 flow:** the words accept, triage-as-approval and seal; the destination `casevault/containers/<type>/<subtype>/`, replaced by `propria-containers/<ctr_id>/`.
- **Where it is stored:** Container Studio's working database is the SurrealDB server `surreal-case`, namespace `container_studio`, database `workspace` (D2), until the approved `propria` layout is applied.

## Order

B0 → B1 → F1 → B2 → B3 → S1 → B4 (R1 runs alongside and gates only B6) → B5 → F2 → B6 → F3 → F4 → F5 → F6 → F7 → F8 → F9 → B7. F10 and F11 wait on Matt.
