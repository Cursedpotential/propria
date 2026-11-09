# Unity conversion — execution plan

**Date:** 2026-11-09. **Repo:** `Cursedpotential/propria`, main @ `3cbb937` (verified 2026-11-09).
**Status: PLAN ONLY. No code changed, no PR, no Unity registration/creation, no volume/table created, no data deleted, no search leg changed.** Nothing in this plan is decided except what Matt already decided; everything else is marked open.

This plan was written at Matt's request (2026-11-09 11:54): "a written fucking plan. Detailed each section, each component. In order of execution. That can be distributed amongst multiple agents." It is built on `plan-to-intended-state-2026-11-09.md` (the written Unity plan, updated 11:51) and validated claim-by-claim against the actual decisions in the 2026-11-09 conversation — see §6, the validation appendix. Anything that does not trace to a decision Matt made is labeled as what it is: open, an assumption, a verified fact, or my assessment.

## 0. How to read this plan

- **DECIDED** = Matt said it, quoted in his words, with the time. Source: `~/MEMORY.md` and the Engram decision records (conversation IDs in §6).
- **OPEN** = not decided. Needs Matt's ruling, in the order given in §5.
- **ASSUMPTION** = labeled as whose assumption it is. Do not build on an assumption without naming it.
- **VERIFIED** = repo code or a live check established it, with the source file named.
- **ASSESSMENT** = my judgment, not Matt's decision. Never presented as decided.
- **CORRECTED** = something I said earlier that was wrong, and what replaced it (§6.2).
- No data is deleted anywhere in this plan. Deleting existing rows needs a separate explicit approval from Matt, which has not been given.
- Do not use `unity-conversion-plan.md` §0a/§0b/§4 as a source — those sections restate misreadings Matt corrected on 2026-11-08. Use it only for its repo evidence (§1 inventory, §2 Unity live service, §3 term table).

## 1. Scope: the three parts

**DECIDED (Matt, 2026-11-09 11:49):** "Unity conversion. And the database migration. And the retirement of all the separate indexes and catalog." Three parts: (1) Unity conversion, (2) the database migration, (3) retirement of all the separate indexes and catalogs. Everything moves to Unity; the separate indexes and catalogs get retired once consolidated.

**The core requirement — governs the architecture, not the other way around (Matt, 2026-11-09 10:54):** "I just want all of the files searchable and indexed. I don't really fucking care how. I want all of my B-2 files and my local files and stuff, if possible, if there's already a record of it fucking searchable. So that when I go through intake I can easily find the files I'm fucking looking for, make containers and make and fucking add packages and then fucking move it into God damn intake into the platform and then work it from the platform." Every architecture decision in this plan has to satisfy this.

**The end goal — Gate One (Matt's current focus, 2026-11-07):** Superindex search → create container → packages in it → package container up → work within it. Then move physical files into their home in the managed container volume (Unity Catalog). Platform intake catalog entry in SurrealDB as soon as a package/container is created, so work can begin immediately — working is NOT gated on seal/move. No complete Propria container exists yet; the live counts of 60 containers / 1,057 packages are demo / improperly created data. Phase 6 proves Gate One end-to-end with the first complete container. Next after Gate One (not in this plan's build scope, named here so it isn't lost): a working card for extracting entities, extracting events, creating timelines, clarifying metadata, clarifying participants, validating that it is properly read.

**Consolidation is the whole point (Matt, 2026-11-09):** "All of the existing. And catalogs and searching and everything, all of that. Gets moved to Unity. That's the whole fucking point. Consolidation."

## 2. Global rules for every agent working this plan

These apply to every work package. An agent that cannot meet them stops and reports, rather than improvising around them.

1. **Remote execution only.** Builds, tests, processing, indexing, and data work run on remote infrastructure (VPS / ovh-files / ovh-app), not the workstation (cursed-ws-1) and not this VM for heavy work. The workstation holds the canonical working checkout and may contain uncommitted changes — preserve them. No force-push, hard reset, or destructive checkout to resolve divergence without Matt's explicit authorization. Verify repository sync (workstation checkout vs GitHub) before making changes that could conflict.
2. **Server-to-server transfers.** Cloud-to-cloud and server-to-server transfers stay direct. Do not route files through the workstation as an intermediate.
3. **No deletion without approval.** Nothing in this plan deletes data. Retiring a store means stopping writes and reads to it after its replacement is verified working; deleting its rows needs a separate explicit approval from Matt.
4. **One of everything.** One container identity, one creation action, one catalog write path, one move path (spec constraint). If a package finds two implementations of the same process, that is the bug — report it, do not paper over it.
5. **Container Studio is the original.** The process was built in Container Studio first; the platform's Intake/Go version is the half-assed import of it (Matt, 2026-11-09 11:49). The work is to properly import Container Studio and use it as the one implementation, with proper modular detectors. Detectors/schemas must be highly modular, easily swapped in/out, new ones addable; a singular monolithic detector is a big deviation.
6. **Files, not records.** We import FILES. No "mark" or "sealed/unsealed" language. Container = one export as arrived, never split; Package = the processing unit inside one container; in code unit = package. A container can always be added to.
7. **Muse talks only to ContextForge.** ContextForge routes to the workstation and other cloud agents. No direct Muse-to-workstation connection, no RDP.
8. **Out of scope for this plan:** billing (Matt handles it himself — never pay, change payment details, or click payment links), Keycloak/Authentik (adjacent, tracked elsewhere), Memsearch (write route paused at Matt's direction — do not ground decisions in it), the A2A/ACP desktop-Claude work (separate design, separate checklist).
9. **Receipts.** Every work package ends with a short written receipt: what was done, what was verified (with evidence), what remains, what blocked. A tool call succeeding is not a receipt. "Attempted" is not "done."
10. **Decisions are Matt's.** An agent that hits a point needing a ruling stops that package and reports it to Matt with a structured question (what's already decided, the options, what each means, what it unblocks) — it does not pick for him.

## 3. The phases, in execution order

Each phase breaks into work packages (WP). A package is one agent's job: it names its objective, its decided inputs, the gates that block it, what it must produce, and how "done" is checked. Packages in the same phase can run in parallel unless a dependency says otherwise. A package whose gate is a Matt ruling does not start until the ruling lands.

### Phase 0 — Verify before moving (read-only, no writes)

All six packages can run in parallel, on remote infrastructure. Nothing here writes, migrates, or deletes.

**WP 0.1 — G1: find the Weaviate backup. (OPEN)**
- Objective: locate the backup of the Weaviate message collections emptied 2026-10-30, or exhaust the leads and write the negative.
- VERIFIED starting point: no Weaviate backup in the places already looked (index-recheck-2026-11-09.md). Matt's lead checked 2026-11-09 (server-archives-check-2026-11-09.md): `\server-archives\ovh-files\surreal-consolidation-20261020\initial-backups` is a B2 prefix (bucket salem-data), not a host/workstation path — SurrealDB .surql exports of the three pre-consolidation databases (~1.24 GiB, uploaded Nov 4). No Weaviate backup in that tree; no vector datasets; no index snapshots.
- Work: (a) descend the two unexamined leads — `server-archives/ovh-files/devbox-rescued/` and the `server-archives/ovh-app/` side; (b) content-grep the .surql exports (intake `tl_*` message/timeline tables) for message rows — the messages likely survive there in .surql form, predating the Oct 30 emptying, but restoring Weaviate from them would need transformation, not a direct restore.
- Done: backup located (with path + size + how to restore), OR both leads exhausted with a written negative. The known surviving copy remains PG `si.si_comm_events_20260918` — the only working message search. Nothing irreversible happens to that PG table until its role is decided.
- Runs on: VPS/host (the .surql files were not downloaded; PG is unreachable from this VM).

**WP 0.2 — G9: pin the deployed :8765 commit. (PARTLY DONE)**
- VERIFIED: deployed :8765 is the propria-repo Intake backend copy (index-recheck-2026-11-09.md) — the earlier "deployed ≠ HEAD" note compared against the wrong repo copy. The catalog DSN is set (`/messages/search` reads PG live).
- Work: pin the deployed commit hash (needs host access).
- Done: commit hash recorded in the receipt.

**WP 0.3 — G7: diagnose the Intake list 500. (OPEN)**
- Work: server logs or a trusted-header call against the Intake list endpoint.
- Done: the failing line identified, with the log line or the failing call quoted.

**WP 0.4 — G12: live PG counts. (PARTLY DONE)**
- VERIFIED: the only working file search is a frozen Oct 15 snapshot — 6,051 docs / 482,261 chunks, all from one source (consignatio-vault-v1), 46 cycles Oct 14–15, `last_commit: null`, nothing since; 80% of the snapshot's docs are `_system` files, only 200 under `consignatio/vault/`; no local workstation files indexed by anything. The 0.3% ratio is NOT settled: the numerator (6,051) is verified, but the denominator (~2.19M) is a recorded Oct 2 count in the catalog view's SQL comments, not live — PG is unreachable from this VM.
- Work (VPS/host): live row counts for `si_chunk_text_20261015`, `si_text_vector_nim_20261015`, `si_comm_events_20260918`, the live `si_bucket_objects_current` + the 8 bucket names; host vector-shard counts.
- Done: the coverage ratio settled or corrected with live numbers; the exact pre-computed vector count recorded (`SELECT count(*) FROM si.si_text_vector_nim_20261015`).

**WP 0.5 — G5: verify the C4 Accept tables live. (OPEN)**
- Work: do `si.si_intake_mark` and the `context_*` tables (`context_container_catalog`, `context_container_member`, `context_package_member`, `context_unit_catalog`) exist, and do they have rows?
- VERIFIED context: the C4 proposal was accepted 2026-11-04 but said "Nothing built" as of then; the Accept endpoint's live state was not verified in the workbench-app study (workbench-app-study-2026-11-09.md).
- Done: a written inventory — table, exists (yes/no), row count.

**WP 0.6 — Is the 15-minute Superindex schedule firing? (OPEN)**
- VERIFIED context: the runbook and README describe the 15-minute Temporal schedule as the deployed reality, but the Nov 9 recheck found the content index frozen since Oct 15 with `last_commit: null`, and no scheduler exists in the Python service code. The schedule is created by the Go engine (`cmd/superindex-schedule ensure`), not the Python service — so its absence from service code proves nothing.
- Work: Temporal schedule/workflow history on the VPS.
- Done: firing (yes/no) with evidence; why runs stopped Oct 15 identified if possible.

### Phase 1 — Rulings (Matt only) and the first execution

**WP 1.1 — Execute the test MANAGED volume. (DECIDED — can start now)**
- DECIDED (Matt, 2026-11-09 11:45): root storage = the containers home (`s3://salem-data/consignatio/casevault/containers`), with go-ahead to configure it and create one test MANAGED volume. The existing EXTERNAL volume already points here — the test confirms whether Unity accepts the overlap.
- VERIFIED context: live Unity Catalog OSS v0.7.0 reports `storage_root: null` for all catalogs; the Coolify compose has no storage-root configuration, only a data-volume mount; no `create_volume` POST was attempted. B2 as Unity storage root is unproven: the Nov 5 trial hit S3-compatibility errors (Delta log PUT 501 `If-None-Match`; `/temporary-table-credentials` "S3 bucket configuration not found").
- Work: configure the metastore root storage; create one test MANAGED volume; attempt a write to it.
- Done: the test volume exists and is writable — OR the failure is written up with the exact error. Nothing else depends on a MANAGED volume until this passes.
- Runs on: the Unity host (trial Coolify service, `100.84.202.29:18880`). Use the Coolify operation for lifecycle changes, not manual docker stop/start.

**The rulings (Matt, in order — §5).** These are not agent work; they are the gates. Phase 2 needs R1 + R2. Phase 3 needs R2. Phase 4 needs R1. No package guesses a ruling.

### Phase 2 — Build the Unity side (needs WP 1.1 + R1 + R2)

**WP 2.1 — Unity deployment: trial → real deployment. (OPEN design)**
- VERIFIED: Unity is a single test install — trial Coolify service only (`unity-catalog-message-trial`), OSS v0.7.0, `100.84.202.29:18880`. 8 tables (7 Delta, 1 Parquet — all test/canary data), 2 volumes, both EXTERNAL, all catalogs `storage_root: null`. No index table. Superindex is not yet in Unity. (Matt, 2026-11-08; live state matches.)
- DECIDED direction (Matt, 2026-11-08): "Superindex IS an index, and converting it to Unity was the job." Full adoption of Unity, to unify from separate indexes and catalogs. "We minimize moving parts." After conversion and migration, search would be conducted on the Unity Catalog. Unity is infrastructure — Matt stated no spatial placement for Unity (inside, underneath, or outside the platform).
- Work: turn the trial install into the real deployment. What "real" means (host, sizing, catalogs, auth) is an open design item — the trial service is the starting point, not the answer.
- Done: a Unity deployment the rest of the plan can build on, with its catalogs, storage root (from WP 1.1), and access recorded.

**WP 2.2 — Unity container/package/member tables. (Needs R1 C4 + R2 D-U2)**
- DECIDED format (Matt, 2026-11-09 10:52): "I think I'm also for Delta." All new Unity tables are Delta Lake. The one existing Parquet table stays as an EXTERNAL Parquet table; the sample marksheet tables are demo data to clean up.
- Work: create the container, package, and member tables in Delta, with the identity R1 picks and the shape R2 picks.
- Done: tables exist in Delta; a container row can be written with the decided identity; the shape is recorded.

**WP 2.3 — Write at creation. (Needs WP 2.2)**
- DECIDED (Matt, 2026-11-09 10:58): "The container creation should create the Managed volume. Hopefully we can still view that within the container. With its metadata that it creates. Because it has all the side car files it has to be created." The managed volume (home + manifest + metadata + sidecars) is created at container creation and viewable within the container. Member files stay in their original (external) locations during assembly; at closing, when Matt decides it is good, the decided files move into the managed home.
- DECIDED (Matt, 2026-11-09 11:01): metadata, sidecars, and derived data start accumulating in the managed volume from creation; the container view shows everything in the container from the beginning — members, metadata, sidecars, derived data.
- VERIFIED schema (Container Studio ARCHITECTURE.md, Vault layout): inside the container (managed volume), metadata gets the `.propria/` dot folder — `container.yaml`, `manifest.json`, `inventory.parquet`, `verification.json`, `transfer-receipt.json` (only after COPY), `packages/{package_id}/{package.yaml, manifest.json}`. Layout: `vault/containers/{container_id}/` with `compressed/` (byte-identical source archives), `uncompressed/` (untouched extractions), `.propria/` (generated metadata, no source files). Do not create `.propria` inside a source extraction tree. Inventory format is Parquet (Matt, 2026-11-09 11:41 — "parque", selecting Parquet over the JSONL alternative).
- Work: one action at container creation writes the MANAGED volume + manifests + metadata + sidecars + catalog row. Member files stay external until closing.
- Done: a container created through the flow has all three (volume, `.propria/` manifests, catalog row) — verified by reading them back.

**WP 2.4 — Container list reads Unity. (Needs WP 2.3)**
- DECIDED (Matt, 2026-11-09): "So actual work is done at a container level, listing the containers with the packages within them." (His assumption, not decided: "I assume that'll be a catalog listing.")
- Work: the container list reads Unity instead of Superindex.
- Done: the list returns containers with their packages from Unity.

### Phase 3 — Database migration: unify search (needs R2 D-U2; WP 3.2 needs the Surreal vector schema)

This phase is part 2 of the three-part plan — the database migration — and the search half of the Unity conversion. Build order inside it is infrastructure first, population later (Matt, 2026-11-09 11:05): "Just get it built infrastructure wise. We'll begin. Populating it later." Population sources and mechanism are an open decision to make later (R9), not now.

**The stores being migrated/retired — the full list (VERIFIED, index-recheck-2026-11-09.md):**
| Store today | What it holds | Decided target | Status |
|---|---|---|---|
| PG `si.si_chunk_text_20261015` | Chunk text (482,261 chunks) + zero-vector placeholders | Surreal (vectors + chunks) + Unity index | Target decided; migration not built |
| PG `si.si_text_vector_nim_20261015` | Pre-computed vectors (~half the pending chunks) | Surreal | Migration direction DECIDED (Matt, 11:31); move vs copy OPEN (R6) |
| PG `si.si_comm_events_20260918` | Message rows — the only working message search | Surreal vector search over message files | Bridge today; retirement timing OPEN |
| PG `si.si_intake_mark` | One row per copy that became a member | Retire (stop writing) | Phase 5; si's only post-intake job is the mark (plan D1) |
| Weaviate `CaseBibleChunks20261002` | Chunk vectors (publish target) | Surreal | Retire for the platform (DECIDED); Superindex question OPEN (R4) |
| Weaviate `IntakeCorpus` / `IntakeImageV1` | File/image lanes — both empty (0 objects) | Retire | `/filesystem/search` and `/images/search` are Weaviate-only today and dead — replacing them is part of WP 3.3 |
| Weaviate (25 other collections) | 3,035 objects, all knowledge/context | Undecided — not file search | Not in this plan's scope until ruled |
| Parquet `si_datasets/` | Documents, chunks, members, locators, vectors (`text_nim`), summaries, published, inventory, snapshots | Surreal + Unity | Duplication confirmed; migration not built |
| Parquet `normalized_messages` (Unity trial table) | One-off trial export, static | Clean up or keep as EXTERNAL | DECIDED format only (stays Parquet); stays-or-cleanup decided in Phase 5 |
| SurrealDB `intake/context` | Container/package/unit catalog (post-intake store) | Unity catalog | The catalog moves to Unity; Surreal keeps vectors/graph/derived works |
| SurrealDB `container_studio` / `workspace` | Studio working store (`cs_*` tables) | Stays — it is the working store, not the catalog | Not migrated; the kit's store |
| Unity trial (8 tables) | Test/canary data (7 Delta, 1 Parquet) | Clean up (marksheet demo tables) | Phase 5 |

**WP 3.1 — Surreal vector store: one chunk-and-vector store. (OPEN design)**
- DECIDED (Matt, 2026-11-09 10:47): "let's go with surreal." Vector home is Surreal. SUPERSEDES the Nov 9 PG pgvector decision — vectors do NOT go to PG; the halfvec fix for PG's 2,000-dim HNSW cap is moot. SurrealDB 3.x has native HNSW vector search (no 2,000-dim cap), so vectors + graph + full-text + derived works can live in one store, one query.
- DECIDED (Matt, 2026-11-09 10:47): "Search as a function." Search runs as a function over the single Unity index — one chunk-and-vector store, search as a function over it, no fan-out to multiple stores, no separate index per search need. Unity is the layer on top (catalog, directing, lineage); the stores underneath stay independent.
- Work: design and build the Surreal vector schema (chunk + vector + locator + graph + full-text). The schema itself is an open design item — no ruling exists on it yet. (My offer to draft the vector migration plan — source, Surreal schema, linkage, host-side checks — is unanswered; the migration direction is decided, the plan is not.)
- Done: vectors, chunks, graph, and full-text live in Surreal and answer a search in one query.

**WP 3.2 — Migrate the found pre-computed vectors to Surreal, with chunk linkage. (DECIDED direction; needs WP 3.1)**
- DECIDED (Matt, 2026-11-09 11:31): migrate these vectors to Surreal. The vectors exist — host dataset `si_datasets/vectors/text_nim/` and PG `si.si_text_vector_nim_20261015` (Nov 5 copy), roughly half the 479,886 "pending" chunks (5 of 9 sampled, low-to-mid six figures; exact count needs WP 0.4). They never showed because the embed stage writes to the vectors dataset and never merges back into the chunk rows, and no cycle ever committed. The 2,375 "ok" chunks have content_hash NULL and can never match via the PG vector list.
- Requirements: the migration must carry the chunk linkage (vectors keyed by content_hash → their chunks/files) so search returns locators; it must run where the data is (VPS/host; PG unreachable from this VM).
- OPEN (R6): move vs copy — migration copies them in; retiring the PG/Parquet copies is a separate call.
- Done: the vectors are in Surreal, attached to their chunks/files, and a search returns locators. The ~half of chunks without vectors get embedded during population later (R9).

**WP 3.3 — Search as a function over the single Unity index; retire the Weaviate legs. (Needs R2 + WP 3.1; R4 gates full Weaviate retirement)**
- DECIDED (Matt, 2026-11-09): "Weaviate is being retired. As far as platform goes." Weaviate retired for the platform.
- VERIFIED wiring today (probata-search-wiring-2026-11-09.md, HEAD `3cbb937`): Probata's `/v1/context/retrieve` has four legs — intake (Weaviate-backed `/filesystem/search`), proffer (Weaviate), casebible (Superindex `/chunks/search`, PG FTS + pgvector), ai (Weaviate). The `:8765` service is one service for both Superindex and Intake search, with Weaviate + PG `casebible` behind it.
- Work: rewire the legs onto the single Unity index with Surreal vectors; replace the Weaviate-only `/filesystem/search` and `/images/search` lanes (both dead today — Weaviate file collections empty).
- Done: all four legs read the single index; no leg reads Weaviate for the platform. Whether Weaviate stays for Superindex is R4 — if it stays, it stays for Superindex only, not the platform.

**WP 3.4 — Message search as Surreal vector search over message files. (Needs WP 3.1)**
- DECIDED (Matt, 2026-11-09 11:33): "in surreal vector based search to locate text in messages files." Message search works by vector search in Surreal, locating text within message files (e.g. SMS/MMS XML exports) — no pre-intake normalized-messages table needed for it.
- DECIDED (Matt, 2026-11-09 11:14): "my intention was never to have all the normalized messages until after intake. When I wanted them like indexed or searchable, I just figured we would search the fucking vectors." Pre-intake, there is no materialized normalized-messages store: search works on vectors over the raw files. Normalization happens at/after intake.
- VERIFIED bridge today: `/messages/search` reads PG `si.si_comm_events_20260918`, verified live (3 hits for "Kailah") — the only working message search. It is the bridge, not the design.
- Work: build the Surreal vector message lane (vectors over the raw message files); keep the PG table working until the lane is verified.
- Done: a message search returns hits from Surreal vector search over the message files. When the PG bridge retires is still open.

**WP 3.5 — Restart and standardize indexing; cover local files. (Needs WP 0.6; local-file bridge is OPEN design)**
- DECIDED direction (Matt, 2026-11-09 10:51): "right now the index is basically hacked together. PG and Parquet. That's the part that I want to move to something standardized and then add it to Unity." Standardize the index first (one store — Surreal, per the vector-home decision), then add it to Unity. The standardized shape (D-U2) is still open (R2).
- Work: diagnose why runs stopped Oct 15 (WP 0.6); restart the cycle; cover local workstation files (none indexed today). ASSESSMENT (not Matt's decision): local files and cloud services cannot be Unity external volumes directly — Unity can only point at storage its server can reach, so those need a bridge (sync to B2 or an S3 gateway); the index can reference them, the volume part cannot until they're reachable. Additional external volumes for local files and cloud services can be added if needed (Matt, 2026-11-09 11:04, tentative — "I guess") — an option, not a requirement.
- Done: indexing runs again; the index covers B2 and local files; the snapshot is no longer 80% `_system` files — index selectively, per the consolidation decision (usable/good/functional/relevant only), not indiscriminately.

**WP 3.6 — Own-parser output → searchable index. (Needs R3)**
- Settled: do NOT use Superindex's indexed parsed messages — reprocess with our own parsers (it does not know Propria's particular parsing instructions/expectations).
- OPEN (R3): how does our own parsed output get into the searchable index? If nothing re-indexes own-parser output, message search loses its source. Constrained by the 2026-11-09 principle: no normalized-messages store before intake — pre-intake search works on vectors over the raw files, and normalization happens at/after intake; so own-parser output enters the searchable index at/after intake, not before. The mechanism is still open.
- Done: own-parser output is indexed and searchable, by the mechanism R3 picks.

### Phase 4 — Container-level working surface: properly import Container Studio (decided direction; catalog writes need R1)

**WP 4.1 — Properly import Container Studio as the one implementation. (DECIDED direction)**
- DECIDED (Matt, 2026-11-09 11:48): the kit "is describing the exact same fucking process that we're already fucking talking about, and it's just a second fucking version of it." The kit duplicates the Intake/Go container flow (scan → membership → placement → Accept) — a parallel implementation of the same process, not a distinct thing.
- DECIDED (Matt, 2026-11-09 11:49, confirming the reading): Container Studio is the original — the process was built there first; the platform's Intake/Go version is the half-assed import of it. The work is to properly import Container Studio and use it as the one implementation, with proper modular detectors.
- VERIFIED: the kit is Container Studio's Python library `propria_containerkit` (`modules/Consignatio/ContainerStudio/src/propria_containerkit/`), mounted in the Platform API at `/api/studio`. It scans sources, detects logical containers/packages, holds membership decisions, and plans placement. Its SurrealDB workspace (`container_studio`) is the working store, not the catalog.
- Work: make the kit the one implementation of scan → membership → placement → Accept; remove or retire the platform's duplicate version of the same process (one container identity, one creation action, one catalog write path, one move path). Detectors stay modular — highly modular, easily swapped in/out, new ones addable; a singular monolithic detector is a big deviation.
- Done: one implementation of the process exists; the duplicate is gone or explicitly retired; a new detector can be added without touching the core.

**WP 4.2 — Container creation flow. (DECIDED)**
- DECIDED (Matt): he chooses whether something goes as a solo container, is added to another container, or goes into a new container. Creation = identification of the files that will belong to it, a logical sorting of physical files — no processing at this point. Preview files in a file tree, select/deselect individual files; not every package in a directory necessarily goes in. After creation, view the container as a logical container showing only its files. Workflow must be user-friendly, with previews and split screens for search and for package/container creation.
- DECIDED: work begins immediately at creation — working is NOT gated on seal/move. A container can always be added to.
- Done: a container can be created through the flow (search → preview → select → create), with the managed volume created at creation and everything visible from the beginning (WP 2.3).

**WP 4.3 — IntakeUnitWorkflow reads the container. (Needs R1; confirmation pending)**
- DECIDED principle (Matt, 2026-11-09 11:46): "The Go workflow should be reading from the container, not creating a new container." The Go workflow reads the container's existing identity and references it; it does not mint container identity.
- CORRECTION (Muse, 2026-11-09 11:47, awaiting Matt's confirmation): the workflow in question is the whole-unit one — IntakeUnitWorkflow (Go-assigned UUIDv5 over [scope, subject, matter, request_key]; writes `context_unit_catalog` + `context_unit_source_lookup` only, no container row) — not ContainerAcceptWorkflow (the Accept flow, which writes the container row keyed by kit `ctr_`). This matches spec S4.4 (whole-unit declarations must reference the same container row instead of standing alone). C4 still formally awaits Matt's pick.
- Work: make IntakeUnitWorkflow read the container (`ctr_`, fixed at accept) and reference it when declaring a whole unit.
- Done: a whole-unit declaration carries the container's identity; no new container identity is minted by the Go workflow.

**WP 4.4 — Container list and post-intake search scope. (Needs WP 2.4)**
- DECIDED: work is done at the container level, listing the containers with the packages within them. The listing contains anything within that container, including derived works stored in SurrealFS.
- DECIDED (Matt, 2026-11-09): once it's in the platform, once it's gone through intake — processing it — we only search the accepted containers. (Reading of a fragmented voice message — correct me if the reading is wrong.)
- DECIDED: all derivative works, extractions, and metadata screens work from the logical projection — that container. Derived items stored in the database, and as objects in SurrealFS, need to be part of their proper containers and logical volumes — not stored globally/unscoped.
- Done: the container list shows containers with packages and derived works; post-intake search is scoped to accepted containers.

**WP 4.5 — Closing + move. (Mechanism OPEN — R6)**
- DECIDED (Matt, 2026-11-09 10:57, refining the 10:56 rule): "Post closing of the container and processing the move of the container which is an independent action that is not a requirement. That does not seal it permanently. That still allows things to be added or removed. But is a function of consolidating all of the binaries and all of the data in one fucking place. Into its fucking decided home." The flip to MANAGED happens post-closing and move-processing, not simply post-intake. The move is independent and NOT a requirement. Closing does not seal permanently — a container can always be added to, things can be added or removed. The closing + move consolidates all binaries and data into the decided home.
- OPEN (R6): mechanism — convert vs move vs copy. Technical note (VERIFIED): Unity has no in-place external→managed conversion — the conversion is create-managed + move/copy files in + retire external staging.
- DECIDED (Matt, 2026-11-09 10:55–10:56): consolidation = one B2 location = Unity MANAGED volume, incorporating Surreal derived works. Selective — only usable, good, functional, relevant data from the old vault, not a bulk copy.
- Done: a container can be closed and its decided member files moved into the managed home by the mechanism R6 picks, with things still addable/removable afterward.

### Phase 5 — Consolidation + retirement (needs Phases 2–4 working)

This phase is part 3 of the three-part plan — retirement of all the separate indexes and catalogs. Nothing retires until its replacement is verified working. Deleting rows needs a separate explicit approval.

**WP 5.1 — Selective consolidation of usable data into B2. (Needs R7)**
- DECIDED scope (Matt, 2026-11-09 11:03): "Everything should be in B-2. At this point everything from R2 and local should be in B-2 now and OneDrive and all the Google drives well. One of the four Google drives anyways." The usable data from R2, local files, OneDrive, and one of the four Google Drives all belongs in B2.
- OPEN (R7): which R2 bucket, which OneDrive account, and which one of the four Google Drives.
- DECIDED rule: selective — usable, good, functional, relevant data only, not a bulk copy of the whole vault.
- Done: the usable data from the decided sources is in B2, in the decided structure (containers/packages, Unity MANAGED volumes in Delta, Surreal vectors and derived works, search as a function).

**WP 5.2 — Retire the parallel populations. (Needs Phases 2–4; deletion needs approval)**
- The 60 containers / 1,057 packages of demo / improperly created data: rescan / re-derive under the new detector boundary, or delete, per Matt. All 1,057 are still pending with no membership; live package detection still splits per record/thread (one SMS XML file is the sole member of ~26 separate 1-member packages; one Snapchat `json/chat_history.json` is the sole member of 5 packages; one HTML export is one package per `subpage_<user>.html`, each with 0 messages).
- Stop writing `si.si_intake_mark`. The Surreal intake DB stops being a second index.
- Done: no demo rows remain as if they were real; no writes go to the retired populations. Deleting the Surreal intake DB rows needs separate explicit approval.

**WP 5.3 — Unity cleanup.**
- The sample marksheet tables are demo data — clean up.
- The one existing Parquet table (`casevault.messaging_trial.normalized_messages`) is a pre-intake materialization Matt never intended — a trial artifact, not the design. The Delta decision settled only its format (Parquet, not converted to Delta); whether it stays or is cleaned up is decided in the cleanup.
- Done: demo tables gone; the Parquet trial table's fate decided and executed.

**WP 5.4 — Retire the separate indexes and catalogs. (Needs WP 3.3 + WP 3.4 + WP 5.2)**
- Retire, in order, once each replacement is verified working: the PG si index tables, the Weaviate collections (platform legs first; Superindex question is R4), the Parquet snapshot, the Surreal intake DB as a second index.
- The PG message bridge (`si.si_comm_events_20260918`) retires last — only after WP 3.4 (Surreal vector message search) is verified working.
- Done: one index (Unity), one vector store (Surreal), one catalog (Unity) — no parallel populations left writing or being read.

### Phase 6 — Gate One proof (needs Phases 0–5)

**WP 6.1 — One complete container, properly created and processed.**
- The proof: Superindex search → create container → packages in it → work within it → close and consolidate. Platform intake catalog entry in SurrealDB at creation; work from creation, not gated on the move.
- Done: the first complete container in Propria's history — created properly, with membership, in its managed volume, worked inside, and closed. Verified by reading back the container row, the `.propria/` manifests, the members, and the derived works — not by a demo count.
- After Gate One (named, not built here): the working card — extracting entities, extracting events, creating timelines, clarifying metadata, clarifying participants, validating that it is properly read.

## 4. Distribution: how this splits across multiple agents

- **Phase 0 packages (0.1–0.6) run in parallel, immediately.** Each is read-only and targets a different system (B2 archives, the :8765 host, Intake logs, PG, the Accept tables, Temporal). No package depends on another.
- **WP 1.1 (test MANAGED volume) starts now.** It is the only build step that does not need a ruling.
- **Phase 2 needs R1 + R2.** Until C4 and D-U2 land, no agent writes a Unity container/package/member record — there is no identity or shape to write it in.
- **Phase 3 splits three ways:** WP 3.2 (vector migration, host-side) can proceed once WP 3.1 sets the Surreal schema; WP 3.3 (search rewiring) needs R2; WP 3.5 (restart indexing) needs WP 0.6. WP 3.4 (message lane) needs WP 3.1 only. WP 3.6 needs R3.
- **Phase 4 splits two ways:** WP 4.1 (proper Container Studio import) can start now — the direction is decided; WP 4.3 (IntakeUnitWorkflow) needs R1 and Matt's confirmation of the workflow.
- **Phase 5 is last by design.** Nothing retires until its replacement is verified working, and deletions need a separate approval.
- **Handoff format:** each package's receipt goes in `~/workspace/propria-audit/` as `<wp-id>-receipt-YYYY-MM-DD.md` (what was done, what was verified with evidence, what remains, what blocked). The next agent reads the receipt, not the chat.
- **One agent per package, one package at a time.** An agent that finds two implementations of the same process, a second copy of the same data, or a decision that needs Matt stops and reports it — it does not resolve it alone.

## 5. Decision register — the rulings this plan still needs, in order

| # | Ruling | Status | Evidence for the ruling |
|---|---|---|---|
| R0 | Test MANAGED volume — root + go-ahead | **RESOLVED 2026-11-09 11:45 (Matt)** — root = containers home, go-ahead given; execution WP 1.1 pending | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| R1 | C4 — the one container identity | **OPEN.** Options: Intake container_uuid UUIDv5 / kit ctr_ at acceptance / Go unit UUIDv5, no container. The defined design already answers it as kit ctr_ fixed at accept (Nov 4 "Build with all 4"; Matt 11:46: the Go workflow reads the container, does not create one). Both point at kit ctr_, but C4 is still formally awaiting Matt's pick. The options widget from 11:45 is still open. | MEMORY.md; Engram conv_3GuE0cMfI1gO9mzazDBOd |
| R2 | D-U2 — the Unity index table shape | **OPEN.** Format DECIDED: Delta Lake for all new tables (Matt, 2026-11-09 10:52). Shape open. | MEMORY.md; Engram conv_qLhn3vQ3PXeYEdkGKmkCK |
| R3 | G3 — own-parser output → searchable index: how? | **OPEN.** Mechanism undecided; constrained by the no-normalized-messages-before-intake principle (own-parser output enters at/after intake). | plan-to-intended-state §3 G3 |
| R4 | G8 — keep Weaviate for Superindex, or retire entirely? | **OPEN.** Note: `/filesystem/search` and `/images/search` are Weaviate-only today — retiring Weaviate entirely means replacing those too. | plan-to-intended-state §3 G8 |
| R5 | C2/C3 — Accept path move-gating | **OPEN.** Path-dependent: the Accept / Container Studio path is move-gated, the Intake path is not. | repo-backend-review-supplement-2026-11-08.md |
| R6 | G10 — move or copy? (vectors on acceptance; external→managed; found-vectors retirement) | **OPEN.** Same question in three places; the move is independent and not a requirement. | MEMORY.md |
| R7 | G13 — which R2 bucket, which OneDrive account, which one of the four Google Drives? | **OPEN.** Scope decided (everything into B2); the specifics unspecified. | MEMORY.md |
| R8 | G11 — does the Superindex end up built in Surreal, populated/searched through Unity? | **OPEN.** Matt's question (2026-11-09 10:47), not decided. | MEMORY.md |
| R9 | G14 — population sources + mechanism | **OPEN, later.** Infrastructure first, populate later (Matt, 2026-11-09 11:05). | MEMORY.md |
| — | IntakeUnitWorkflow confirmation | **PENDING Matt.** Is IntakeUnitWorkflow the Go workflow he meant (11:47)? | MEMORY.md; Engram conv_3GuE0cMfI1gO9mzazDBOd |
| — | Surreal vector schema | **OPEN design.** No ruling exists; gates WP 3.2. My offer to draft the migration plan is unanswered. | This plan §3 WP 3.1 |
| — | Unity "real deployment" shape | **OPEN design.** Gates WP 2.1. | This plan §3 WP 2.1 |
| — | G1 Weaviate backup | **OPEN.** WP 0.1; next leads devbox-rescued/ and the ovh-app/ side. | server-archives-check-2026-11-09.md |
| — | G7 Intake list 500 | **OPEN.** WP 0.3. | plan-to-intended-state §3 G7 |

## 6. Validation appendix — every load-bearing claim checked against the actual decisions

Matt asked that every thing said be validated against the actual decisions in this conversation. This section is that check. The base document (`plan-to-intended-state-2026-11-09.md`, updated 11:51) and `~/MEMORY.md` were re-read in full for this plan; Engram records are cited by conversation ID (each append was confirmed by the Engram API at write time).

### 6.1 Claims that trace to a decision Matt made (DECIDED)

| # | Claim in this plan | Matt's words (time) | Record |
|---|---|---|---|
| D1 | Three-part plan: Unity conversion, database migration, retirement of all separate indexes/catalogs | "Unity conversion. And the database migration. And the retirement of all the separate indexes and catalog." (2026-11-09 11:49) | MEMORY.md; Engram conv_GXOsZumYA-145Z3JTo28v |
| D2 | Core requirement: all files searchable and indexed (B2 + local, incl. existing records) | "I just want all of the files searchable and indexed..." (10:54) | MEMORY.md; Engram conv_mwGO50xrdcV7DCoYiCuJ5 |
| D3 | Search is a function, over the single Unity index, one chunk-and-vector store | "Search as a function." (10:47) | MEMORY.md; Engram conv_mwGO50xrdcV7DCoYiCuJ5 |
| D4 | Vector home is Surreal | "let's go with surreal." (10:47) | MEMORY.md; Engram conv_mwGO50xrdcV7DCoYiCuJ5 |
| D5 | All new Unity tables are Delta Lake | "I think I'm also for Delta." (10:52) | MEMORY.md; Engram conv_qLhn3vQ3PXeYEdkGKmkCK |
| D6 | Consolidation = one B2 location = Unity MANAGED volume, incorporating Surreal derived works | "Consolidate the files to one location within B-2. That is a Managed volume within Unity. That also incorporates its derived works that are stored in surreal." (10:55) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D7 | Selective consolidation — usable/good/functional/relevant only | "I want to consolidate all of the usable, good, functional, relevant data into a consolidated nice neat fucking home." (10:56) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D8 | Consolidation sources: R2, local, OneDrive, one of four Google Drives → B2 | "Everything should be in B-2. At this point everything from R2 and local should be in B-2 now and OneDrive and all the Google drives well. One of the four Google drives anyways." (11:03) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D9 | External first, managed once assembled-and-decided | "It's an external volume first while we fucking assemble everything..." (10:56) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D10 | Refined: flip to managed post-closing + move-processing; move independent, not a requirement; closing does not seal | "Post closing of the container and processing the move of the container which is an independent action that is not a requirement. That does not seal it permanently..." (10:57) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D11 | External volume = the whole B2 drive; managed containers live in the containers home | "No, the external should really just be the whole fucking B-2 drive. The containers are the home for the containers where the managed containers will be." (11:03) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D12 | Additional external volumes for local/cloud files can be added if needed (tentative) | "And then we can add if we. The additional external containers for. Local files and cloud services I guess." (11:04) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D13 | Container creation creates the managed volume; files move in at closing | "The container creation should create the Managed volume..." (10:58) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D14 | Managed volume stores metadata/sidecars/derived data immediately; everything visible from the beginning; move timing flexible | "In the managed volume is where the metadata and the sidecars derived data will immediately begin being stored..." (11:01) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D15 | Superindex is an index of everything; intake search searches it | "superindex just supposed to be an index of fucking everything that I have." (11:02) | MEMORY.md; Engram conv_mwGO50xrdcV7DCoYiCuJ5 |
| D16 | Index build: infrastructure first, populate later | "Just get it built infrastructure wise. We'll begin. Populating it later." (11:05) | MEMORY.md |
| D17 | No normalized messages before intake — search the vectors | "my intention was never to have all the normalized messages until after intake. When I wanted them like indexed or searchable, I just figured we would search the fucking vectors." (11:14) | MEMORY.md; Engram conv_mwGO50xrdcV7DCoYiCuJ5 |
| D18 | Message search = vector-based search in Surreal over message files | "in surreal vector based search to locate text in messages files." (11:33) | MEMORY.md; Engram conv_mwGO50xrdcV7DCoYiCuJ5 |
| D19 | Migrate the found vectors to Surreal | "So we can just migrate these to surreal." (11:31) | MEMORY.md; Engram conv_mwGO50xrdcV7DCoYiCuJ5 |
| D20 | Each container gets a managed volume — the storage route | "Inside the fucking managed volume, each managed volume being a fucking container... Each container gets a managed volume. That's the fucking point." (11:37) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D21 | Inventory format is Parquet | "parque" (11:41, selecting Parquet over JSONL) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D22 | Test MANAGED volume: root = containers home + go-ahead | "Use the containers home" (11:45, tapped option) | MEMORY.md; Engram conv_W8cOyDix_IfNtuinRn0Fh |
| D23 | Go workflow reads from the container, does not create one | "The Go workflow should be reading from the container, not creating a new container." (11:46) | MEMORY.md; Engram conv_3GuE0cMfI1gO9mzazDBOd |
| D24 | Kit is a second version of the same process | "pretty sure [the] kit is describing the exact same fucking process that we're already fucking talking about, and it's just a second fucking version of it" (11:48) | MEMORY.md; Engram conv_3GuE0cMfI1gO9mzazDBOd |
| D25 | Container Studio is the original; properly import it, with modular detectors | "Correct, with proper modular fucking detectors." (11:49, confirming the reading) | MEMORY.md; Engram conv_3GuE0cMfI1gO9mzazDBOd |
| D26 | Weaviate retired for the platform | "Weaviate is being retired. As far as platform goes." (confirmed 2026-11-09) | MEMORY.md; plan-to-intended-state §1.4 |
| D27 | Files, not records; container/package definitions; work from creation; Gate One | Nov 7–8 decisions, reaffirmed in this conversation | MEMORY.md |
| D28 | Unity conversion ordered, with emphasis on the INDEX; "Superindex IS an index, and converting it to Unity was the job"; "We minimize moving parts" | Nov 8, 2026-11-09 | MEMORY.md |

### 6.2 Corrections — things I said that were wrong, and what replaced them

| # | What I said (wrong) | Correction | When |
|---|---|---|---|
| C1 | "99.5% unembedded" — the index's chunks had almost no vectors | Wrong. The real vectors live in a separate host dataset + PG table; roughly half the pending chunks have vectors. Chunk rows carry zero-vector placeholders. | Recheck 2026-11-09 11:22 (index-recheck-2026-11-09.md) |
| C2 | The dot folder = the managed volume itself | Wrong. Inside the container (managed volume), metadata gets the `.propria/` dot folder. Verified in Container Studio's Vault layout. | Corrected 2026-11-09 11:39; MEMORY.md |
| C3 | "Unity is the map, Surreal is the ground" as Matt's decision | Wrong. That is my reading, unconfirmed. Matt's question (G11) is OPEN — he has not confirmed it. | MEMORY.md (G11); do not present as decided |
| C4 | ContainerAcceptWorkflow is the Go workflow in question | Wrong (probably). The whole-unit workflow is IntakeUnitWorkflow. Awaiting Matt's confirmation. | Corrected 2026-11-09 11:47; MEMORY.md |
| C5 | The kit is a distinct thing from the Intake/Go flow | Wrong. The kit is a second, duplicate version of the same process. | Matt, 2026-11-09 11:48 |
| C6 | The 0.3% coverage ratio as settled | Wrong. Numerator (6,051) verified; denominator (~2.19M) is a recorded Oct 2 count, not live. Not settled. | Recheck 2026-11-09 11:22 |
| C7 | memsearch-principles.md as Matt's words | Wrong. It was a compressed paraphrase, not verbatim; the underlying principles were verification items, not settled definitions. | Matt's challenge, 2026-11-08; MEMORY.md |
| C8 | "Deployed :8765 ≠ HEAD" | Wrong. Deployed :8765 is the propria-repo Intake backend copy; the comparison used the wrong repo copy. | Recheck 2026-11-09 11:22 |
| C9 | Nov 9 PG pgvector decision (vectors to PG) | Superseded. Vector home is Surreal (Matt, 2026-11-09 10:47). The halfvec fix is moot. | MEMORY.md |
| C10 | Nov 4 ADR-0101 record-range amendment | Superseded. Files, not records (Matt, Nov 7, reaffirmed). | MEMORY.md |
| C11 | The Nov 8 19:51 UTC reevaluation of the Unity exchange as Matt-confirmed | Not confirmed. Matt did not explicitly confirm it; he moved on to ordering the conversion. Do not treat as Matt-confirmed. | MEMORY.md |
| C12 | "Based on factors" reading of Matt's garbled 11:32 message | Wrong. Corrected to vector-based message search in Surreal (11:33). | MEMORY.md |
| C13 | The external volume as just the casevault.placement.containers prefix | Wrong. The external volume is the whole B2 drive (Matt, 11:03). | MEMORY.md |
| C14 | The C4 options presented before Matt knew what "the kit" was | He asked "What is the kit?" (11:46) — the option needed the explanation first. | This conversation |

### 6.3 Claims in this plan that are NOT Matt's decisions (labeled in the text)

- **My assessments:** the assembled design is technically coherent with three proofs needed (§3, Phase 0 intro); B2-as-root is unproven because of the Nov 5 trial errors; local/cloud files need a bridge (sync to B2 or an S3 gateway); Parquet fits the write-once inventory manifest and Delta would add nothing (Matt decided Parquet — the reasoning is mine); vectors-only pre-intake makes the build simpler/smaller.
- **Matt's assumptions, not decisions:** the container listing will be a catalog listing ("I assume that'll be a catalog listing").
- **Spec constraints, not Matt's words:** "one of everything" (one container identity, one creation action, one catalog write path, one move path) comes from the Gate One correction spec; the C4 Accept design answering C4 as kit ctr_ comes from the Nov 4 owner decisions ("Build with all 4"), not from Matt's Nov 9 ruling — C4 is still formally open.
- **Unverified:** whether the 15-min Superindex schedule is firing; the deployed :8765 commit hash; why runs stopped Oct 15; whether `si_intake_mark` / `context_*` tables have live rows; the exact pre-computed vector count; the live B2 object denominator. Each is a Phase 0 package, not a claim in this plan.

### 6.4 What this validation did NOT find

- No decision in this conversation contradicts another decision in it. The one apparent tension — "external first" (10:56) vs "managed at creation" (10:58) — was reconciled by Matt's own refinement (10:57) and the exchange: the FILES are external during assembly; the HOME is created managed. The plan carries both as decided.
- No work package in this plan depends on a claim that failed validation. Every package's decided inputs trace to §6.1; every open gate traces to §5.

## 7. Evidence index

- `~/MEMORY.md` — settled decisions in Matt's words (re-read in full for this plan).
- `~/workspace/propria-audit/plan-to-intended-state-2026-11-09.md` — the written Unity plan (base document, updated 11:51).
- `~/workspace/propria-audit/unity-conversion-plan.md` — §1–§2 evidence only (§0a/§0b/§4 contaminated, do not use).
- `~/workspace/propria-audit/index-recheck-2026-11-09.md` — coverage recheck: doc count stands, vectors found, message search works, no fuller index/backup.
- `~/workspace/propria-audit/workbench-app-study-2026-11-09.md` — Lance files, "container store" mapping, C4 Accept decisions, defined intake as four lanes.
- `~/workspace/propria-audit/server-archives-check-2026-11-09.md` — B2 prefix, no Weaviate backup, .surql exports.
- `~/workspace/propria-audit/storage-route-lookup-2026-11-09.md` — no decided storage route existed before 11:45.
- `~/workspace/propria-audit/probata-search-wiring-2026-11-09.md` — search wiring at HEAD `3cbb937`.
- `~/workspace/propria-audit/gate-one-correction-spec.md` — governing-document conflicts C1–C8, spec §3, S4.4.
- `~/workspace/propria-audit/repo-backend-review.md` + supplements — catalog writers, Go workflow registrations, path-dependent gate.
- Engram decision records (private, agent_id `muse`): `conv_bhltK4MQD4UVQZ4d5TMb7` (Nov 8–9 backfill); `conv_mwGO50xrdcV7DCoYiCuJ5` (search function + Surreal vector home); `conv_qLhn3vQ3PXeYEdkGKmkCK` (Delta format); `conv_W8cOyDix_IfNtuinRn0Fh` (consolidation to managed volume); `conv_3GuE0cMfI1gO9mzazDBOd` (container identity + Go workflow); `conv_GXOsZumYA-145Z3JTo28v` (Unity conversion, migration, retirement). Memsearch does NOT yet hold the Nov 8–9 decisions (write route paused at Matt's direction) — do not ground them there.
