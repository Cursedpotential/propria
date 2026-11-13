# The container as a SurrealDB document: full workflow vision

> _Byline: Claude Code · Fable 5 · 2026-11-10 ~05:50 EST. Written at Matt's direction (05:19–05:31: "fully flesh out the entire workflow… make sure that it's fully envisioned… ensure that it's fully integrated in Container Studio properly as to not destroy the logic created in there"). Doc-1..Doc-5 are built and verified live; Doc-7 and the read routes built 2026-11-11 by Claude Code · Opus 5.5 (status under §6). Every line is tagged: **[ruling]** = Matt's words on the record · **[code]** = how it works today, read in the file named · **[verified]** = run live tonight · **[proposal]** = Claude's design, Matt's to change · **[open]** = not decided._

## 0. What Matt asked for (the rulings this answers)

> **Consolidation clarified by Matt, 2026-11-13 14:32:** once a working container exists, its member packages can start moving into the new container vault at `vault/propria-containers/<ctr_id>/`, a different prefix in the same B2 storage, to sort and clean up. Consolidation can proceed during assembly, before processing or closing. Processing can also proceed before consolidation. The container view is available from creation; derived results appear as processing produces them. _Codex · GPT-6 · 2026-11-13._

> **Intake boundary clarified by Matt, 2026-11-13:** this document's working document store, processing and unified SurrealFS view apply after container creation and package adoption. Pre-intake discovery retains vectors and file locators, not parsed text, extracted chunks or summaries. Detector candidates are not adopted members. B2-backed post-intake file payloads remain part of the container document store; B2 does not become a separate pre-intake chunk repository. See the authoritative [before/after-intake contract](../../OWNER-RULES.md#intake-is-the-boundary-discovery-first-container-document-store-after-intake). _Codex · GPT-6 · 2026-11-13._

- **[ruling 11-11 16:29-16:36] Candidates, not containers.** Everything a detector found, and everything the Doc-2 copy wrote, is a **candidate**: "can stay as connected. As candidates." A container exists only when Matt creates it (`record_kind` 'working'); a package is selected only by Matt's membership action. Edges and tags too: "they have to be candidates. That's it. Just candidates." Processing: "The container has to be created. Package has to be adopted." (no seal, consolidation or move needed). Recorded as the `stage` field, §1 and §6.

- **[ruling 11-10 05:21]** "Fully utilize. Surreal document store. Model… Create the containers in the document… Write the relationship… embedded either into the file or next to the file in the database. So that there's no confusion about what the container is, where it's at, and what members it has."
- **[ruling 11-10 05:23]** The problem to kill: "Nothing is stopping some code or an agent… from completely disassembling the container, the package. Removing it, adding to it, splitting it up, flattening it. Moving it in pieces, not moving it at all, only reading parts of it."
- **[ruling 11-10 05:24]** "All of those documents can be exposed. Surreal FS."
- **[ruling 11-10 05:27]** Option A chosen; full workflow/feature/function vision wanted first.
- **[ruling 11-10 05:14]** Detect time records "metadata… statistics. Fingerprints. Whatever is needed to properly put the package together" — and nothing more. Extraction = separate engine: parse → chunk → Brain (**[ruling 05:13]**).
- **[ruling 11-09 12:47–12:50]** A package is a file or a group of files that depend on each other. One SMS XML = one package. (Shipped: `158384b1e`.)
- **[ruling 11-09 12:40]** Unity governs registration and placement; Container Studio governs membership decisions and revisions; SurrealDB/SurrealFS holds linked working and derived data.
- **[ruling 11-10 02:38]** Search first, in small pieces. (§8 puts the order question to Matt.)

## 1. The data shape

**[verified 11-10 on live surreal-case, SurrealDB 3.3.4, throwaway namespace, removed after]** — every refusal below was actually produced tonight:

```surql
DEFINE TABLE container SCHEMAFULL;
DEFINE FIELD label      ON container TYPE string;
DEFINE FIELD where_it_is ON container TYPE object;            -- volume + propria-containers/<ctr_id>/
DEFINE FIELD packages   ON container COMPUTED <~package;      -- DERIVED list: cannot drift, cannot be edited

DEFINE TABLE package SCHEMAFULL;
DEFINE FIELD container  ON package TYPE record<container>
    REFERENCE ON DELETE REJECT      -- "Cannot delete `container:c1` as it is referenced by `package:p1`…" (verified)
    ASSERT $value.exists();         -- "field must conform to: $value.exists()" on a dangling link (verified)
DEFINE FIELD members    ON package TYPE array<object> FLEXIBLE DEFAULT [];  -- files+roles+stats INSIDE the doc
```

What each of Matt's 05:23 failure modes hits **[verified or code]**:

| Attack | What stops it |
|---|---|
| Delete/disassemble a container that has packages | DB error, ON DELETE REJECT **[verified]** |
| Orphan a package (point it nowhere / at a ghost) | DB error, ASSERT exists **[verified]** |
| Flatten or desync the container's member list | Impossible: `packages` is computed, there is no stored copy to corrupt **[verified]** |
| Split a package / steal a member | Members have no row of their own; they exist only inside the package doc **[verified shape]** |
| Write a half-shaped package | SCHEMAFULL refuses undeclared fields (it refused the probe's own first attempt) **[verified]** |
| Move it in pieces | Placement already plans/verifies whole frozen manifests (§4) **[code: placement.py]** |
| Edit membership behind the UI's back | Committed revisions are digest-verified snapshots; a tampered page fails `revision_digest_mismatch` **[code: membership.py:185]** |

Honest limits **[proposal/known]**: a root/system session bypasses record permissions (the docs say so), so REJECT is *integrity against accident and sloppy code*, not a lock — which matches **[ruling 11-09]** "nothing is locked". And per **[ruling 11-09 12:44]** moves stay possible: delete-with-intent goes through the function that releases packages first, on purpose, audited.

## 2. What is kept from today's Container Studio (not destroyed)

**[code, read tonight]** The current engine spreads this across 11 `cs_*` tables with plain-string `container_id` fields and no enforcement. The machinery worth keeping, kept:

| Today | Fate **[proposal]** |
|---|---|
| `cs_container`, `cs_package` | Kept. Their rows are copied into the `container` / `package` documents (IDs unchanged: `ctr_…`, `pkg_…`) as `stage='candidate'`; only Matt's creating a container and adopting packages into it makes `stage='created'` documents |
| `cs_membership_revision` + `cs_membership_entry` (immutable, digest-verified snapshots; membership.py) | **KEPT.** The computed list is *live truth*; revisions are *history* and what placement freezes against. Collapsing them would destroy the placement guarantees (`stale_membership_revision`, `…preserve_frozen_membership` tests). |
| Placement engine (frozen plan → reserve → move → verify → publish receipt to `.propria/placements/…`) | **KEPT as is.** Already implements [ruling 11-09 12:44] copy-verify-then-delete. |
| `cs_edge` (TYPE RELATION) | **KEPT** — the graph: associations with metadata on the edge (the "graph network" part). |
| `cs_occurrence`, `cs_finding`, `cs_audit`, `cs_outbox`, `cs_alias`, `cs_meta` | Kept; `cs_occurrence` (copies of a file elsewhere) stays its own table — embedding copies into packages would duplicate truth. |
| Detectors, sms_sets census, triage, reassembly | Unchanged — they produce the same Package objects; only `save_report` writes the new shape. |
| `unit_id` fields inside membership entries | Renamed in the new shape (retired word; [ruling 11-09 12:15]). |

## 3. The workflow, end to end, with the example

Fixture names below are from the real test; the flow is **[code]** where marked, **[proposal]** where the shape changes.

**(1) Find files** — search (SEARCH.md Find-1..8): vector + filename search over the index. Output: file locations. **[ruling 11-09 13:02]**

**(2) Create the container** — `POST /api/membership/containers` **[code: membership_api.py create_container]**, already does, in order: ① Surreal rows + revision 1 → ② **Unity check**: the one volume `casevault.placement.containers` is registered, EXTERNAL, at `propria-containers` (rollback + named step on failure) → ③ writes `containers/<ctr_id>/.propria/` to B2 (`container.yaml`, `manifest.json`, `inventory.parquet`). **So "does it create Surreal or Unity? → Both stores are touched at creation: the Surreal document and the B2 folder inside the one Unity-registered volume. Unity itself is only read.** ① also writes `container:<ctr_id>` with `stage='created'` — ② and ③ unchanged.

**(3) Detect → packages proposed** — detectors stream the files and record **stats, metadata, fingerprints only [ruling 05:14]**. Example, the real output: package `sms-20260609173028.xml`, owner `+18102594380` (read from the file's sent-MMS FROM), members = the XML + its 4 `.derived/` files, counterpart rows: Kristen `+12152850413` (2 SMS, 1 MMS), shortcode 129, one group MMS. **[verified detector output, 158384b1e]** Each proposal is also written as a `package` document with those members and stats embedded, `stage='candidate'`: a proposal, not a selection.

**(4) Review in the Studio (viewing)** — the assembly pane shows proposals; Matt keeps/excludes; **commit = a new immutable revision** (digest over the exact membership) **[code: membership.py]**, and **every committed revision rewrites `.propria/`** in B2 **[code: membership_api.py with_home]** — the human-readable metadata lands next to the files at every commit, which is the 05:18–05:19 flow Matt confirmed, plus: it updates on every commit, not only placement. The package card renders the §3 table (owner, counterparts, counts, dates) instead of raw JSON **[proposal — the "viewing correct" work]**.

**(5) Associations / graph** — `RELATE package:a->same_person->package:b SET confidence, why` — metadata on the edge; traversal with arrows. **[code: cs_edge exists; proposal: used for people/entities]**

**(6) Consolidate / move to the vault** — unchanged placement engine: plan frozen against a revision, reserve, copy, verify, only then delete; receipts under `<home>/.propria/placements/<plan_id>/`. **[code]**

**(7) Post-intake: parse → chunk → Brain** — the separate engine **[ruling 05:13]**. Derived works land in SurrealFS carrying the container's identity **[ruling, standing]**, linked to `package:<id>` — REJECT means a package with derived works can't silently vanish from under them **[proposal]**. Background NER during intake: **noted as Matt's brainstorm (05:30–05:31), explicitly not being built now.**

**(8) Search over containers (post-intake)** — platform search (full-text + semantic) reads packages/derived works. **Cross-database note [open]:** vectors live in `propria.index`, containers today in `container_studio.workspace` (ruled future: `propria.platform`). A record link does not reach across databases; the join is by ID string in the application, or the chunk row carries `container_id`/`package_id` fields. Not "one query" until both sit in one database — that colocation question is Matt's.

## 4. Unity: the exact interface

- **[code: unity.py, 78 lines, read tonight]** Container Studio only **reads** Unity: one GET validating the one external volume. It never registers, writes or creates anything in Unity. Per-container = a folder inside that volume, told apart by Container Studio's records **[ruling 11-09 18:06–18:12]**.
- **[ruling/plan]** Unity's Delta tables hold the **file list** (registration + placement): one row per file saying where it is. Rows change when files *move* (step 6), never when membership changes. Membership never goes to Unity; placement never goes to Surreal.
- **[open]** Who writes the Unity file-list row updates after a placement move (the index conversion hasn't started).

## 5. SurrealFS: what "exposed" means, honestly

**[checked: the surrealfs skill/upstream]** SurrealFS is a real virtual filesystem backed by SurrealDB (files as records, POSIX-ish ops, remote over WebSocket) — but it is its **own** file tree, **not** an automatic view over other tables. So exposing containers needs one of:

- **A [proposal, default]:** a thin projection the Studio writes: on each committed revision, upsert `/containers/<ctr_id>/…` entries in SurrealFS (package folders, the metadata as readable files) — the same moment `.propria/` is rewritten, same source, two views (B2 for durability, SurrealFS for browsing). Derived works already belong there, so parse/chunk output lands in the same tree.
- **B:** skip SurrealFS for containers; the Studio UI + `.propria/` are the views. Less moving parts, no browsable tree.

**[code, 2026-11-11]** A was built (Doc-7, `surrealfs_projection.py`): the SurrealFS `file` schema lives in the workspace's own database (`container_studio.workspace`, beside the documents) and holds `/containers/<ctr_id>/container.json` plus `/containers/<ctr_id>/<package_id>/package.json`, written through the `surrealfs` library. Which database holds the tree is Claude's default, not an owner ruling (alternative: the `intake/context` tree that `/surrealfs-dav` already serves; see the Doc-7 status line).

## 6. The functions (small pieces, in build order)

Each one function, checked live before the next **[proposal]**:

| # | Function | One job |
|---|---|---|
| Doc-1 | `define_schema()` | The §1 DEFINEs in the workspace DB (idempotent; alongside the existing tables) |
| Doc-2 | `migrate_rows()` | Copy `cs_container`/`cs_package` → documents, counts proven equal, old tables untouched |
| Doc-3 | `save_report()` writes the new shape | Detect lands as documents |
| Doc-4 | reads switch (`container_view`, `list_packages`, roster) | UI reads documents; revisions/placement untouched |
| Doc-5 | membership commit links revisions to documents | History pinned to the new shape |
| Doc-6 | retire the old rows | Only after 1–5 verified; quarantined export first |
| Doc-7 | SurrealFS projection (§5 A) | In scope: Matt chose A, 2026-11-11 11:24; built 2026-11-11 (status below) |

**Status (2026-11-11, Claude Code · Opus 5.5; live on `container_studio.workspace`, SurrealDB 3.3.4):**

- **Doc-1 — done.** `DOCUMENT_DDL` in `workspace.py`, extended for Doc-2 with every field the `cs_*` rows carry, the package processing fields `kind`, `extract_scope` (option<object> FLEXIBLE), `brain_processed_at` (option<datetime>), `brain_document_ids` (array<string> DEFAULT []), and indexes on `package.container`, `package.kind`, `container.record_kind`.
- **Candidates only, 2026-11-11 22:56 (owner 22:52-23:31; Claude Code · Opus 5.5).** Detectors suggest; Matt selects. Detection (`save_report`, triage, set proposals, `import_snapshot`) writes only the candidate tables (`cs_*`), read as `candidate_container` / `candidate_package` (`/candidates/...` routes). `migrate_rows` and the detector-path mirrors are removed; connecting copies nothing. Only `MembershipStore` writes `container` / `package`: `create` (Matt creates) and a committed membership action (Matt adopts: the candidate package is copied in with `container` = `owner` = his container and `candidate_container_id` naming where it was found; a released package is deleted). The DDL refuses anything else: `container.record_kind` must be 'working', `package.container` and `package.owner` must be the same created container, `accepted_revision_id` is required, `stage` can only be 'created', and `approved_by` must be 'matt' on both (owner 23:31: an agent's create/adopt is a `cs_proposal` row until Matt approves it). Every document read filters on created/adopted, so the 58 container and 1,312 package candidate copies Doc-2 left here are never answered; they stay until the old workspace is backed up and retired with the store move. The legacy Accept (outbox, `/api/platform/*`, `/v1/units/import`) is removed.
- **Doc-2 — superseded.** `migrate_rows()` copied the 58 `cs_container` and 1,312 `cs_package` rows into the documents (13 tags, 664 `tagged` edges); those copies are candidates (owner 16:29-16:35) and the function is removed (22:56).
- **Doc-3 — superseded.** Detection no longer writes documents (22:56); membership commits do.
- **Doc-4 — revised.** `get_container`, `list_containers`, `get_package`, `list_packages` read `cs_*` again (candidate rows and membership heads); `list_created_containers`, `container_view`'s nested packages and every document route read the documents, filtered to created/adopted.
- **Doc-5 — done.** A committed membership revision header carries `package_refs` (record links to `package:<id>`); in the same transaction the adopted package document is written (`container` = `owner` = Matt's container, `package_revision`, `accepted_revision_id`, `approved_by`) and the created container's document.
- **Doc-6 — not started** (out of scope).
- **Doc-7 — built, 2026-11-11 (Claude Code · Opus 5.5).** Only created containers are projected; a candidate answers `not_projected`. `project_surrealfs()` writes `/containers/<ctr_id>/container.json` (record `container:<id>`, tags, package IDs) and one `<package_id>/package.json` per nested package (record `package:<id>`, `container`/`owner` record IDs, identity, stats, members) through the `surrealfs` library as ROOT; a folder whose package left the container is removed. It runs on every committed revision and container creation (response field `surrealfs`) and on `POST /api/studio/api/containers/{id}/surrealfs`. Live check (before the stage ruling) on candidate `ctr_4c97c20f47b8e640715ea722`: SurrealFS `ls` listed the same 2 package IDs as the database read; a planted stale folder was removed; the test rows were purged (the schema's own `/home` row stays). Tree location is a default: **(a, current)** `container_studio.workspace`, the same database as the documents, which moves with them to `propria.platform`; **(b)** the `intake/context` SurrealFS tree that `/surrealfs-dav` (OpenList, Brain) already serves, cross-database (IDs as text, a second credential).
- **Read routes — built, 2026-11-11; candidate routes 22:56.** `GET /v1/studio/documents/packages` (adopted packages only; filters `processable`, `container_id`, `kind`, `tag`, `processed`, cursor `after`), `/v1/studio/documents/packages/{id}`, `/v1/studio/documents/containers[/{id}]` (created containers only, adopted packages nested), `/v1/studio/documents/packages/{id}/turns` (Probata's `decode_native_conversations`, each turn traced to package, container and the export by JSON Pointer and hash), `/v1/studio/candidates/candidate_containers[/{id}]` and `/v1/studio/candidates/candidate_packages[/{id}]` (the candidate tables), and `/v1/studio/openapi.json`. The same routes sit behind the Workbench sign-in at `/api/studio/api/...`.

## 7. Who sees what

| Surface | Sees |
|---|---|
| Intake / Studio UI | Proposals, the package card (§3 table), container view, revisions, placement state |
| Probata workbench | Post-intake: containers/packages by ID through the one Platform API; derived works via SurrealFS |
| Brain (later) | Package members + locators in, derived works + entities (graph edges) out; never membership writes |
| Search | Pre-intake: files only. Post-intake: packages, derived works. **[ruling 11-09 12:58–13:02]** |
| Unity | Volumes + file list (placement); no membership |

## 8. Open for Matt

1. **Order — decided (Matt, 2026-11-10 08:37: "Search first, then this")**: Find-1..7 first; Doc-1..7 after.
2. **Colocation** (§3-8): move the Studio workspace into `propria.platform` so index+platform share a namespace? **[open]**
3. **SurrealFS** §5 — **decided A, projection (Matt, 2026-11-11 11:24):** "containers will be doc stores in surreal with nested packages exposed both through the db and surrealfs." Doc-7 is in scope (CHAT-INFRA plan Step 6b).
6. **Nesting shape — decided C (Matt, 2026-11-11 13:11):** packages stay their own records (the Doc-1 `package` table with the `container` REFERENCE), read back nested through the container; one store, each container a top-level document; everything created or extracted links to its package and container. **Tags — decided B (10:58):** `tag` nodes with `tagged` RELATION edges carrying `source`/`at`, created at container creation (live in `container_studio.workspace`, verified 2026-11-11).
4. **Embedded desktop engine**: tests/desktop pin `surrealdb==3.0.0b10`; REFERENCE/COMPUTED there is **[open — not yet probed]**. Live 3.3.4 is proven.
5. Replacement names for the retired `unit_id` field (no terms named yet **[ruling 11-09 12:15]**).
