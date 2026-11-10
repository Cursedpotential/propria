# Unity conversion — plan v2

> _Byline: Claude Code · Opus 5.5 · 2026-11-09. Re-bases Muse's execution plan (`EXECUTION-PLAN.md`, verbatim copy of Matt's Downloads file, 11:54) on the decisions Matt made 12:13–13:31 EST. Where the two differ, this file wins. Where Matt's decisions differ from this file, his win._

**Sequencing under re-evaluation (11-09 14:20):** the parallel run of phases 1-4 is stopped. Matt asked for a re-evaluated plan; the order below is not in force. The proposed order, in chunks of one chat each for backend and front end with their donors, is in `CHUNKS.md`. The decisions in §1 stand.

**Status: plan only.** Nothing here is built, migrated or deleted until its work package (WP) runs. Data moves and deletions state their count and size, and Matt signs off on the totals first.

## 0. Sources

- Matt's decisions, in his words: the Engram records `conv_W8cOyDix_IfNtuinRn0Fh` (volumes and consolidation), `conv_mwGO50xrdcV7DCoYiCuJ5` (search and vectors), `conv_qLhn3vQ3PXeYEdkGKmkCK` (Delta), `conv_3GuE0cMfI1gO9mzazDBOd` (identity and terms), and `conv_GXOsZumYA-145Z3JTo28v` (scope).
- The four approved decisions (12:40): `docs/transcripts/2026-11-09-external-final-decision-reconciliation.md`.
- Repo facts: as cited per WP.

## 1. Decided — do not reopen

| Area | Decision | When |
|---|---|---|
| Scope | Three parts: Unity conversion, database migration, retirement of the separate indexes and catalogs. | 11:49 |
| Goal | Every file in B2 and local is findable. Then build containers, add packages and work them in the platform. | 10:54 |
| Unity Catalog (self-hosted OSS) | Registration and placement: containers, packages, file locations, the external volumes, lineage. Delta Lake for new tables. Unity does not run search. | 10:52, 12:40 |
| Container Studio | The one implementation of container creation, assembly and membership, with modular, swappable detectors. The Go/Temporal workflows become its execution engine. There is no second Intake process. | 11:49, 12:40 |
| SurrealDB / SurrealFS | One shared index (vectors, full-text, graph), plus working data and derived works. Vectors never go to PostgreSQL. Weaviate is retired. | 10:47, 12:13, 12:40 |
| Container | Holds all of its packages. Often one export, but can be a collection (surveillance video, call audio). | 12:50 |
| Package | A file, or a group of files that depend on each other. Moves as a whole. Exists to keep structures intact, label, classify, sort relevance, and reassemble what was torn apart. | 12:47–12:49 |
| Identity | Container Studio assigns one stable, deterministic ID at creation. The existing `ctr_` is minted at `create()` from the request key (`ContainerStudio/src/propria_containerkit/membership.py:118,143`). | 12:40 |
| Volumes | Everything is external; there is no managed storage. Three volumes: `containers` at `s3://salem-data/propria-containers` (each container a folder `propria-containers/<ctr_id>/` with `.propria/` inside: `container.yaml`, `manifest.json`, `inventory.parquet`, `verification.json`, `transfer-receipt.json` after a move, `packages/<id>/`); `vault` at `s3://salem-data/propria-vault` (the case vault's structure, no data); and everything else in the bucket, registered as eight per-folder volumes because Unity refuses the bucket root. The two new prefixes are the new intake prefixes. | 15:06-15:10, 17:54, 18:06-18:12 |
| Lifecycle | Work starts at creation. Closing and consolidation are optional, never a seal. | 10:57, 12:44 |
| Locks | Nothing is permanently locked. Originals may be set read-only as a plain storage setting. No hard-coded move refusals. | 12:44, 12:46 |
| Moves | Copy, verify, delete the original. No extra copies. | 10-31, 11-04 |
| Consolidation | Target is each container's folder, `propria-containers/<ctr_id>/`, in the one external containers volume. Source is B2. Only usable, relevant data. | 10:56, 12:53 |
| Search | **Pre-intake:** vector search plus filename search over all raw files, with no full-text and no derived works. **Platform (after intake):** hybrid, full-text plus semantic and whatever other search features are ultimately available, over containers, packages, files and derived works; this is also how a container is found to act on. | 12:58–13:02, 19:23 |
| Derived works | In SurrealDB/SurrealFS, indexed, tagged with their container and package. | 12:40, 12:58 |
| Embeddings | Superseded 11-10 04:29–04:37: the files get re-embedded, on Google Colab, with any open or free model (Ollama); model not chosen, fate of the 447,730 existing vectors not stated. | 11-10 04:29–04:37 |
| Superindex cleanup | Move existing vectors into SurrealDB in batches, freeing space as each batch lands. Clear all pre-intake parsed and full-text content, archiving it to B2 first. | 13:30–13:31 |
| Terms retired | unit, accept, seal, kit, mark. Code identifiers keep their names until renamed. | 12:15, 12:43 |
| Receipts | `docs/receipts/` in this repo. | 12:09 |
| Backup first | Back up the vectors and the normalized messages so the stores can be recreated. This comes before any clearing or migration of the Superindex stores. | 14:09 |
| Container Studio status | Not done and not tested. No real containers are built until it is. The two SMS containers built on 11-09 were not authorized by Matt. | 14:09 |
| No trial anything | No trial servers and no trial code. Everything is deployed where it belongs. | 14:12 |

## 2. Open — design for Matt to approve, not decisions to reopen

| # | Item | Proposal | Gates |
|---|---|---|---|
| O1 | Unity table shape | Below (§4) | WP 2.2 |
| O2 | SurrealDB index schema | Below (§4) | WP 3.1 |
| O3 | Unity deployment (host, sizing, auth) | Deploy Unity where it belongs, declared in Coolify with bind mounts. Nothing is promoted from the trial host (Matt, 14:12). Host is Matt's call; Claude's default is ovh-files, for data locality. | WP 1.1 |
| O4 | GPU rental for the embedding backlog | Matt is looking at it later today, after the backlog count | WP 3.4 speed |

## 3. Phases and work packages

Each WP is one agent's job. Every WP ends with a receipt in `docs/receipts/`: what was done, the evidence, what remains, what blocked. Global rules for every WP:
- Remote execution only.
- No new containers or databases.
- Purge any test data.
- Stage explicit paths only.
- Stop and report on any contradiction with this plan, any duplicate implementation, or any decision that needs Matt.

### Phase 0 — checks (read-only, parallel)

| WP | Check | Done when |
|---|---|---|
| 0.1 | **Vector reuse readiness** (running now). Which model made `si_text_vector_nim_20261015`; counts; SurrealDB 2048-d HNSW proof; sizing; embedding backlog; NIM batch throughput; inventory of pre-intake parsed and full-text data with archive plan. | `docs/receipts/2026-11-09-vector-reuse-readiness.md` |
| 0.2 | Pin the commit the Superindex service (`:8765`) runs. The app deploys from `main` (live check 11-09). | Hash recorded |
| 0.3 | Why indexing stopped on Oct 15. The `superindex-cycle` schedule is paused on purpose and was repointed to `proffer-desktop-v1` on 11-09. | Cause written down |
| 0.4 | Is anything usable from R2, OneDrive or the one Google Drive missing from B2? Use the catalog, not a rescan. | Missing list, or "none" |
| 0.5 | Local desktop files: is any listing in the catalog? Filename search needs one. | Yes/no, plus plan to load a listing |
| 0.6 | Container Studio `ctr_`: are there any other ID paths (detector proposals)? Any duplicate-container risk from different request keys? | Finding written down |

### Phase 1 — Unity on B2

| WP | Work | Done when |
|---|---|---|
| 1.1 | On the real Unity deployment (O3), not the trial host: register the external containers volume and write to it (there is no managed storage; the first deployment set a managed storage root, which was removed at 17:55). This tests on our self-hosted Unity, not from Databricks docs: does B2 support the Delta conditional write that failed on 11-05 (`If-None-Match`, 501)? Does Unity accept the managed root overlapping the existing external volume? | Writable test volume, or the exact error written up. **Done 15:03:** Unity is live on ovh-files (`http://100.91.190.107:8078`), storage root set, test volume written, read back and removed. Delta writes are still blocked by B2's 501. Receipt: `docs/receipts/2026-11-09-b2-unity-deploy.md`. |

If 1.1 fails on B2 compatibility, stop and put the options to Matt. Do not swap storage on our own.

### Phase 2 — Unity side (needs 1.1 and O1)

| WP | Work | Done when |
|---|---|---|
| 2.1 | Record the real Unity deployment (O3): host, storage root, access. The trial install on `ovh-trial-app` is left alone and is not a source for anything. | Recorded host, storage root, access |
| 2.2 | Create the Delta tables (§4). | Tables exist; one row written and read back, then purged |
| 2.3 | Container Studio `create()` also creates the container's folder `propria-containers/<ctr_id>/` with `.propria/`, inside the one external volume `casevault.placement.containers` (no managed storage, no volume per container; Matt, 15:06-15:10, restated 17:54), in one action. | A created container shows all three on read-back |
| 2.4 | The container list and search read Unity plus the shared index. | List returns containers with packages |

### Phase 3 — database migration and search (needs O2)

| WP | Work | Done when |
|---|---|---|
| 3.1 | Build the SurrealDB index (§4). | Schema live; KNN and full-text queries return locators |
| 3.2 | **Move the existing vectors** in batches: copy, verify, delete from PG and Parquet, so space frees as it goes. The count and size sign-off comes from 0.1. | All vectors in SurrealDB; old copies gone; space reclaimed |
| 3.3 | **Clear pre-intake parsed and full-text data:** archive to B2 (checksummed, recorded in `si.si_server_archive_manifest`), then drop. Keep only the locators search needs. Sign-off on totals from 0.1. Message search through `si_comm_events_20260918` stops working until 3.6. | Stores dropped; archive verified; space reclaimed |
| 3.4 | Embed the backlog: usable files only, each unique content once, large batches; GPU if Matt approves O4. | Backlog embedded; counts match |
| 3.5 | Pre-intake search function: vector search plus filename search over all raw files, excluding derived works. Rewire Probata's legs off Weaviate. | Queries return files and locators; no Weaviate reads |
| 3.6 | Platform search function: full-text plus semantic over container files, packages and derived works. Covers message search inside containers. | Queries scoped to a container return hits |
| 3.7 | Restart indexing (after 0.3) so new B2 and local files are indexed selectively. | New files appear in pre-intake search |

### Phase 4 — Container Studio as the one implementation

| WP | Work | Done when |
|---|---|---|
| 4.1 | Inventory the Go/Temporal workflows. Move the container-process execution (creation, membership, moves; e.g. `IntakeUnitWorkflow`, `ContainerAcceptWorkflow`) into Container Studio as its engine, and retire the duplicate container process. Extraction workflows (`PackageProcessWorkflow` and similar) stay in the Go engine and are out of scope (§5). | One creation path, one membership path, one move path |
| 4.2 | Creation flow: search, preview the file tree, select or deselect files, create or add to a container. Split screens for search and building. | A container is created end to end through the UI |
| 4.3 | Detectors: modular and swappable. Fix splitting per record (one SMS XML is one package, not 26). Add reassembly of broken packages. | A new detector is added without touching the core; the SMS fixture yields one package |
| 4.4 | Closing and consolidation: whole packages move into the container's folder (copy, verify, delete); `transfer-receipt.json` is written. Optional read-only flag on originals. No refusal code. | One container consolidated and read back |

### Phase 5 — retirement (each only after its replacement works)

| WP | Work |
|---|---|
| 5.1 | Retire the PG `si` index tables, the Parquet snapshot, Weaviate, and the SurrealDB intake database's role as a second catalog. Each step states counts, gets sign-off, and archives to B2 first. |
| 5.2 | Rescan or remove the 60 demo containers and 1,057 demo packages. Matt decides. The two SMS person containers (`ctr_af53523912acd51ccbfcb8a6` Matt Salem, `ctr_beb06b3c0421b5bc9d82a265` Katrina Kinzel) are provisional. |
| 5.3 | Clean up the Unity trial tables (marksheet demo; `normalized_messages` is covered by 3.3). |

### Phase 6 — Gate One proof

One complete container: search, create, packages, work inside, optional close and consolidate. Verified by reading back the Unity rows, `.propria/`, the members and the derived works.

## 4. Proposed shapes (O1, O2) — for Matt to approve

**Unity (Delta, catalog `propria`):**

| Table | One row per | Key columns |
|---|---|---|
| `files` | every B2 and local file | `file_id`, bucket, key, B2 version, size, hash, media type, current and original location, read-only, last seen |
| `containers` | container | `ctr_` ID, label, created at and by, folder path, membership revision, closed |
| `packages` | package | `package_id`, container, detector, label, classification, relevance |
| `package_files` | file in a package | package, file, role (main, attachment, sidecar), relative path |
| `moves` | moved file | file, from, to, verified at, receipt |
| `derived_works` | derived item | ID, container, package, source file, SurrealDB record, kind, generation |

**SurrealDB (one shared index).** Layout confirmed by Matt 14:49-14:54: namespace `propria` with database `index` (the `chunk` and `image_vec` tables below, nothing else), database `platform` (`derived`, `catalog_entry`, containers and working data) and the Brain's own databases; a separate `evidence` namespace. Full statement: root `AGENTS.md`, Product ownership.

| Table | Holds |
|---|---|
| `chunk` | `file_id`, locator, `content_hash`, embedding (HNSW, 2048-d), model. Pre-intake chunks carry no text (Claude's reading of the 13:31 ruling; Matt to confirm). |
| `image_vec` | jina-v4 multi-vector image embeddings (10-29 export at `b2:salem-data/superindex/_migration/weaviate-image-vectors-v1-20261029`) |
| `derived` | parser output and extractions, with container, package and source file, plus text and a full-text index for platform search |
| `catalog_entry` | one searchable entry per container and per package (name, labels, classification, package types, file names), linked to the Unity ID |

**Search functions:**
- **Pre-intake:** KNN on `chunk` plus filename match on Unity `files`.
- **Platform:** hybrid full-text plus KNN on `derived`, `chunk` and `catalog_entry`, filtered to the container's files, fetched from Unity at query time. Membership is not copied into SurrealDB.

## 5. Out of scope (Matt, 13:36)

Extraction, normalization and named-entity recognition are not part of this plan and have not been designed or discussed. They come later, in the SBV-derived Go engine. That engine calls the container listing (WP 2.4) to get data to view and then process; Matt calls this step "work". This plan's only obligation to it is a container listing that the engine can read. "Derived works" in this plan means whatever that later step produces. Their storage and indexing (SurrealDB, tagged with container and package) is decided; how they are produced is not.

**Matt, 14:43–14:44:** once the containers are figured out, the INITE Brain donor is modified with the custom domain packs already discussed and is used to read, parse and store each container's data into the normalized stores and tables. The existing Go engine and parsing logic can be incorporated into the Brain. It is all guided through the UI, with each step and each result previewable. The Brain is pretty much taking over the Go engine's job; the engine is reconciled against the Brain so that the custom logic makes it in, likely mostly as custom domain packs or changes to the existing Brain packs (14:56). The Brain's functions get an API so the work can be agent-driven or UI-driven, with a human in the loop, and Temporal is incorporated (Matt, 14:57). This is chunk B6 in `CHUNKS.md`; its design is not done yet.

## 6. Corrections to Muse's plan

- R6 (move vs copy) was decided: copy, verify, delete (10-31, 11-04). Vector move-vs-copy on acceptance is moot (shared index).
- R7 (which R2, OneDrive or Drive) is not a ruling. The source is B2; WP 0.4 checks for gaps.
- R4 and R8 (Weaviate for the Superindex; Superindex built in SurrealDB) are settled by 12:13 and the shared-index decision.
- R1 (identity) is settled at 12:40, pending WP 0.6. R5 (gating on accept) is moot, since accept is retired.
- Rule 6, "container = one export as arrived", is superseded (12:50).
- Receipts go in `docs/receipts/`, not `~/workspace/propria-audit/`.
- The "Databricks" volume constraint in the 12:39 reconciliation is unverified for self-hosted Unity; WP 1.1 tests it.
- Pre-intake chunks keep no text. This is Claude's reading of Matt's 13:31 ruling, for him to confirm. Muse's plan kept chunk text.
