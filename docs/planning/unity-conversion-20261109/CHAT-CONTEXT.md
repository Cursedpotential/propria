# AI chat → Brain: rulings so far

> _Byline: Claude Code · Fable 5 · 2026-11-11_
>
> Owner rulings for the AI-chat / timelines / claims / created-works front, recorded as they
> land. The design pieces come after CHAT-CONTEXT-RECON.md and BRAIN-DEEP-DIVE.md report.

## Owner rulings (2026-11-11)

- **Batch, not live.** The Brain already has an AI-chat domain; the gap is a batch feed of
  stored conversations through it, not live processing ("brain has ai chat domain we just
  need to batch instead of live").
- **Permanent stores only** ("we need to remain in the permanent stores"). Permanent SurrealDB
  tables are the sole system of record for conversations, created works and extraction
  outputs. Nothing in the pipeline may depend on expiring state:
  - Batch state is a `brain_processed_at` field on each conversation row itself (owner
    rejected a separate watermark/cursor as an added complication, 10:17). Batch =
    rows where it is NONE; stamp on completion; a re-run is clearing the stamp. No
    cursor table, never a changefeed position.
  - A SurrealDB `CHANGEFEED` (retention-bounded conveyor) may serve at most as an optional
    wake-up signal ("new rows arrived, run a batch"); if it expires or drops, nothing is
    lost. It may also be skipped entirely in favour of a schedule.
- **Extraction scope.** Extract created works ("artifacts" in the chats' own vocabulary —
  never table names) and ensure the Brain extracts the facts and entities we want; the
  fact/entity spec goes to the owner for review.
- **Pipeline order.** Chunk/parse/load come before the Brain, which only handles small chunks.
- **Evaluate against good SurrealDB graph design examples**; reconcile existing state vs the
  plan and record contradictions.
- **Expected extracted data — reconcile against what the Brain actually extracts** (10:19):
  legal documents (drafts/filings among the created works), events, relations, timelines,
  strategy, "and so on" — the owner's open-ended target list. Reconciliation = for each,
  does the Brain's AI-chat domain (or any other domain pack) already extract it, is it
  extracted elsewhere (DuckDB/Python/Go/JS tooling history), or is it missing; record
  contradictions and gaps for the owner's review alongside the fact/entity spec.
- **Purpose of the extraction** (10:21): the AI chats carry the owner's recollection of
  events; extraction turns those recollections into leads (event, date, actors, relations,
  strategy context), each linked to its source conversation, which are then corroborated
  against the message corpus ("my recollection of events which we need to find evidence of
  in the message corpus"). Chats are leads/context; corroborating messages are candidates;
  nothing is evidence until the owner promotes it.
- **Extract every personal recollection and every event** ("it needs to extract all personal
  recollections and events", 11:07). Coverage is total, not filtered to themes: each
  recollection the owner states and each event mentioned becomes a record (date or date
  range as stated, actors, place, what happened, source conversation + locator). The
  behavior themes the owner is looking for — narcissistic abuse, love bombing,
  deceitfulness, parental blocking, conflict (11:01) — are labels applied ON TOP of that
  complete set, as episode-level hypotheses per D-22/SD-065 (never a label on a person,
  same definitions applied to every party, cooperation and repair retrieved too).
- **Everything personal is extracted — a baseline, not a theme filter** ("can't make comparisons
  without a baseline so everything is extracted. we just leave coding, programming and
  non-historical non-personal history behind", 11:09). The only exclusion is at conversation
  level: coding/programming conversations and conversations with no personal or historical
  content. Every other conversation is extracted in full. A conversation that mixes the two
  is extracted; an uncertain one is extracted (exclusion must never drop personal history).
- **Context is pulled from the containers; Container Studio handles data discovery, packaging
  and cataloging** (11:16). The pipeline never hunts for exports or reads raw locations on its
  own: Container Studio discovers the AI-chat exports, packages them and catalogs them; the
  Brain batch reads conversations out of those containers. (The package unit for an AI-chat
  export is the owner's earlier ruling, "files/dir as packages, packages into containers";
  how individual conversations are addressed inside a package is an open design point.)
  Owner, 11:22: "Packages are discovered and put into containers in the Studio; processing looks
  in containers for packages to work." The package unit is Container Studio's decision;
  processing selects packages from containers and never decides or reshapes them.
- **Containers are document stores in SurrealDB with nested packages, exposed both through the
  database and through SurrealFS** (owner, 11:24, verbatim: "containers will be doc stores in
  surreal with nested packages exposed both through the db and surrealfs"). This brings the
  SurrealFS projection (CONTAINER-MODEL Doc-7) into scope and supersedes the Doc-1 storage
  shape of packages as a separate linked table. Nesting shape ruled **C** (owner, 13:11): package
  records stay their own records and are read back nested through the container (and shown
  nested in SurrealFS), so processing can stamp one package without rewriting the container.
- **Brain host: ovh-files, as its own Coolify app** (owner, 13:11).
- **The Brain's code replaces the hand-rolled parsers and knowledge-ingest** (owner, 13:17); it is
  the extraction engine (with the 11-09 14:43 ruling: custom domain packs, Go engine logic folded in,
  Temporal-wrapped, UI-guided with a human in the loop).
- **Context only; nothing is evidence until promoted** (owner, 13:29). AI chats and everything the
  Brain derives are context; looking for evidence in the messages is itself context analysis.
  Promotion moves or copies a record into a separate database. The Brain's `EVIDENCE_*` settings are
  upstream names for its file store; what it stores is context.
- **One document store, each container a top-level document** (owner question 13:31, Claude's
  recommendation, owner confirmed `propria-containers` 13:32): packages nested by link (shape C);
  everything created or extracted (documents, created works, chunks, Brain facts/entities) stored in
  the store directly, linked to its package and container; SurrealFS overlays the containers as
  `/containers/<ctr_id>/<package>/…`; file bytes in B2 under `propria-containers/<ctr_id>/`; Unity
  indexes the B2 volumes. Old vault and `consignatio/casevault` are source material only.
- **Agent endpoint + GUI, OpenAPI-first** (owner, 13:38): Brain and Container Studio processing each
  expose an agent-to-agent API described by OpenAPI specs, registered in ContextForge to serve as MCP
  (where the agent endpoint lives); the same API backs the GUI. Bar for today: a functional MVP that
  begins processing context; every step validated, nothing skipped, the whole re-evaluated before
  anything is called done.
- **The Brain stores; the cards read** (owner, 13:40-13:45). Each domain pack can fill its own card;
  Brain processing fills Claims & Knowledge, the Context workbench, the Knowledge workbench and the
  Timeline. Cards mostly display Brain data; interactive actions call the Brain. The Timeline is a
  time-scale display of Brain-processed events, with a **basic approval step** so the owner controls
  what goes on it.
- **Three stages, each step an owner approval** (owner, 13:47): (1) **Ingest → Context**: everything
  goes in, no gate. (2) Owner approves → **Analysis**: where agents cross-reference, the knowledge graph
  is built, timelines and all analysis work happen. (3) Owner approves again → **Evidence**: promotion
  into the separate evidence database. The timeline approval above is this context → analysis
  promotion; the Knowledge Processing card's Proposed/Completed view, expanded, is the review of
  context items awaiting promotion against those already in analysis.
- **Analysis is a separate, filtered copy with full graph capabilities** (owner, 13:49): approval
  copies the item (and what it links to) into an analysis store holding only what was approved;
  full graph work happens there, filtered so it never receives everything pushed through the system.
  Context is where the owner sorts out what is potentially relevant.
- **The package is the unit at every stage; packages stay whole end to end** (owner, 13:54): approval
  promotes whole packages, never fragments; context → analysis → evidence carries the whole package
  (its records, extractions and links), and every stage traces back to its container and the most
  original file (e.g. the original zip) — "that's what the whole object of the containers really is…
  traceability, and all in one piece." Bulk approval = selecting many whole packages at once (all of a
  container's, or the packages the Brain's relevance view surfaces for a person, topic or time window);
  the relevance view finds packages, approval moves each one complete.
  Refined (owner, 13:57): context → analysis may move **chunks** — a chunk travels as data in the
  document store, always carrying its package and container links, so analysis can be filtered
  finely (e.g. the relevant parts of a long conversation); the owner's conversations with Katrina
  Kinzel essentially all go to analysis whole. **Analysis → evidence brings the whole package over**:
  evidence always receives the complete package, traced to its container and original file.
- **The Brain is the context-stage engine** (owner, 13:51): it searches, parses, relates and sorts
  everything, separates it into the proper stores, and proposes what is relevant so the owner can
  approve it into analysis. Analysis may run different agents, likely more hand-rolled, so the
  analysis store need not be a Brain tenant. (A second Brain tenant for analysis remains an option,
  Claude's proposal, not a requirement.) Evidence is a further copy on the second approval.
  Brain processing also builds out the **Knowledge Graph** shown in the Workbench's Graph tab
  (owner, 13:46): the Brain's entities (nodes) and relation edges, each traceable to its source turns.
- **Parsing follows ELT, then Chonkie, then the Brain** (owner, 13:53): extract with the existing Go /
  Python extractors (DuckDB handles text, the other extractors handle everything else), load the raw
  output linked to package and container, transform (normalize, Chonkie chunks; neural chunking only
  where task-justified), then the Brain extracts from the chunks.
- **Old Brain databases** (`analysis.brain_system`, `analysis.brain_tenant_propria`, users
  `brain_deployer`/`brain_caller` in `analysis`): nothing to carry over (only migration bookkeeping,
  in the 2026-11-11 B2 export); dropped once the `brain` namespace is up (owner, 13:29).
- **Infrastructure first** (11:05): the pipeline (container identity, runnable Brain,
  conversation store, Temporal batch) is built before any analysis runs. The job is a
  platform over the historical corpus, not ad-hoc review of chats (11:04).
- **Brain namespace: a clean namespace of its own** (11:07; "the probata functions are getting
  taken over"; personal project, so cross-namespace permission concerns are moot). Name
  pending the Brain's rename; placeholder `brain`.
- **geo2 joins the same graph corpus once done** (11:00).
- **Every process ends up Temporal-wrapped** ("every process we do will be wrapped with
  temporal in the end", 10:29). The batch pipeline is designed as a Temporal workflow (or
  trivially wrappable as one): activities for select-batch / chunk-parse-load / Brain-extract
  / stamp, so retries, resumption and receipts ride on Temporal rather than hand-rolled.
- **Everything is context until promotion** ("the evidence side isn't built yet — everything
  is context till promotion", 2026-11-11 10:17). The evidence lane does not exist yet and the
  pipeline builds none of it: conversations, created works, facts, entities and claims all
  land as context. Evidence comes into being only by explicit owner promotion, later, when
  that side is built — nothing is auto-classified as evidence.
- **Detector output is candidates only** (owner, 16:29–16:35; restates the 2026-11-09 18:38–18:52
  ruling in Engram `conv_PYclv8zPlfu5CeiqIwxEr`): Matt has created no containers and selected no
  packages. The 58 containers, 1,312 packages, 13 tags and 664 tag edges that Doc-2's `migrate_rows`
  copied into `container`/`package`/`tag`/`tagged` are detector candidates. They stay, connected, as
  candidates ("They can stay as connected. As candidates."; edges and tags too: "Just candidates").
  Nothing a detector writes is ever a container, a selected package or a created tag.
- **Detectors suggest; Matt selects** (owner, 22:52–22:55): "The detectors suggest. THEM I select them."
  "WE. HAVE. NO. FUCKING. CONTAINERS YET". Candidates "wouldn't come along until they're accepted".
  - Candidates live only in Container Studio's candidate tables (`candidate_container`,
    `candidate_package`) and are always called candidates, never containers.
  - The platform store (`propria.platform`) `container` and `package` tables hold only containers Matt
    created and packages Matt adopted. There is no candidate stage in them. The database refuses a
    package row without a created container and Matt's adoption.
  - Adoption copies the package in from the candidates. The 58 candidate copies now sitting in
    `container_studio.workspace` `container`/`package` do not move to the new store. They go with the
    old workspace after a verified B2 backup.
- **Detection only when Matt starts it** (owner, 22:59): "Studio shouldn't be detecting until I point it
  at a root to detect. Or send it on a search for a particular pattern." Nothing detects, rescans or
  proposes on startup, on a schedule, or as a side effect of opening a view.
- **Store spec approved** (owner, 22:55 / 23:07): `PLATFORM-STORE-SPEC.md` in this folder. The decisions
  it records:
  - the move to `propria.platform`;
  - Brain facts stay in `brain`, linked by `brain_link` rows;
  - legacy Accept and the duplicate container flows are retired;
  - only Matt creates and adopts.

  Agent access to Studio writes goes through a Keycloak service-account token (client credentials; option A, owner 23:08 "IDC"; Keycloak, not Authentik, owner 23:17: "key cloak, that's fine. That's what it was" — Keycloak replaces Authentik, `docs/planning/2026-11-09-keycloak-replaces-authentik.md`). The Workbench identity check must accept Keycloak tokens, which is part of finishing that cutover.
- **Models** (owner, 22:35–23:10): every usable decision, free and low-cost model goes into LiteLLM,
  added live through its admin API rather than by redeploying. The dead NIM routes are pruned. Ollama
  Cloud is added with all available models; the never-glm rule covers glm-5.1 only.
- **What can be processed** (owner, 16:36): a package is processed only when its container has been
  created by Matt and Matt has adopted the package into it. The container does not have to be
  sealed, consolidated or moved first. Candidates are never processed.
- **A one-off file goes through the same door** (owner, 16:37): processing a single file starts by
  adding it to a container and classifying it as a package; there is no side path that processes a
  file outside a container.

- **Bucket layout: two new top-level prefixes, one Unity volume each; system data stays where it is**
  (owner, 18:30–18:45).
  - `vault/` holds only the new `propria-vault/` and the container area (`propria-containers/`).
  - `archive/` holds everything else, as it is. That covers `consignatio/` (including
    `consignatio/casevault/`, which keeps its unorganized data where it is: "Leave that where the
    fuck it's at") and `propria/`.
  - Three areas: vault, archive and system (owner, 21:40-21:42).
    - The system folders `server-staging/`, `db_backups/`, `server-archives/`, `cleanup-archive/`,
      `superindex/` and `validation/` stay where they are. Their existing Unity registrations stay as
      they are. Nothing that system data or the services using it depend on is changed ("leave them
      the fuck alone").
    - System data is not search-indexed.
  - Two Unity volumes for working data: `vault` (new) and `archive` (old), both external.
  - The archive is cataloged and searchable, because that is how old files are found to build
    containers (owner, 21:40). The files catalog `casevault.index.files` (at `propria/unity/files`)
    moves with `propria/` and is re-registered at its new path.
  - Search uses both volumes. Container Studio searches the archive (old) for files and creates
    containers in the vault (new) (owner, 21:42).
  - Done 2026-11-11 21:37: `vault/` created. `propria-vault/` (136 objects) and `propria-containers/`
    (2) moved server-side, with SHA-1 manifests identical before and after. Landing folder:
    `vault/propria-vault/landing/`. Unity: `casevault.placement.containers` and `.vault` were replaced
    by one `casevault.placement.vault` at `s3://salem-data/vault`. Code was re-pointed in `192f0b51f`.
  - The bucket is about 2 TB. Moves run through OpenList, folder by folder, each verified before the
    old copy is removed. The whole move plan (counts, sizes, source → destination) is signed off
    before anything moves.
- **Deletes in B2 need no copy first; Matt clears hidden versions** (owner, 21:16): `salem-data` keeps
  every old version (no lifecycle rule, read 2026-11-11), so a deleted or moved file stays recoverable as
  a hidden version. Nothing is copied to another bucket before a delete. After the move, Matt removes
  the hidden versions himself. Until he does, the moved data is stored twice.
- **Landing area for uploads, inside the vault** (owner, 21:09–21:11): uploaded files land in a folder
  inside `propria-vault/`, not in a prefix of their own. Container Studio scans it; adopted files move
  from there into their container's home when consolidated. The folder name is not yet given.
- **Uploaded exports reach the new vault by consolidation** (owner, 18:36): the Claude, TikTok and
  Perplexity exports placed in `consignatio/casevault/` on 2026-11-11 move into `propria-vault/`
  through the consolidation process once testing closes out, not by hand.
- **Consolidate button** (owner, 18:39–18:40):
  - It sits in the container view, usable at any time while working in a container. It moves every
    adopted package's files into the container's home.
  - It never recreates parent folders above a package's own root. Each package lands as one folder
    with its own internal structure kept.
  - Each file is verified before its old copy is removed.
  - A source folder tree that the move empties completely is removed. Anything with files left in
    it stays.
- **Container Studio reaches the whole bucket** (owner, 17:34–18:27: "Container Studio is already
  supposed to have access to the entire fucking bucket"; 11-09 11:03: "the external should really just
  be the whole fucking B-2 drive"). No per-prefix mount apps. The rclone Docker volume plugin already
  on ovh-app is the proposed route. It needs a `[b2]` remote, which it doesn't have yet (it has only `[r2]`).

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (rulings 16:29–18:36)_

## Existing machinery (classification in progress)

- Vendored `semantica` (modules/Probata/probata/server/vendored/semantica/): KG library with
  relationship provenance, temporal versioning, conflict tracking. **Owner: "mostly dead,
  never configured" (10:26)** — donor of shapes/vocabulary only, not live infrastructure.
- `ClaimsWorkspace.tsx` (Legal-desktop): corroboration vocabulary already defined —
  `supports | partial | contradicts | context`.
- Timesketch fork (modules/Probata/probata/modules/forks/timesketch/) and the Rust
  `timeline` module in the xplorer-copilot intake-engine: **owner (10:27): viewer donors —
  still wanted as a module for analysis, consuming extracted events — "particularly
  timesketch" (10:28), i.e. Timesketch is the preferred donor.** They sit downstream
  of extraction: the Brain/pipeline produces event records; the timeline module is where
  they are viewed and analysed. Not extraction machinery.
- Temporal `entity_event_activities.py` + vendored extractors. Live-or-dead pending recon.

## Standing constraints (earlier rulings, still in force)

- Whole conversations + created works + topic chunks; never individual-message rows.
- AI chats are context, never evidence.
- `claim_candidate` accumulates, never rewritten (ADR-0052/D-054).
- Owner vocabulary is "created works"; no `artifact_*` table names.
