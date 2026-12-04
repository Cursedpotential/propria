# Consignatio urgent TODO

> _Byline: Claude Code · Opus 5.5 · 2026-10-02_

Open items only (owner 2026-10-02 19:18 EDT). When an item is finished, move it to [COMPLETED-TODO.md](COMPLETED-TODO.md) with its date and proof in the same turn; never tick it and leave it here. What happened and why goes in [LOG.md](LOG.md). Each item names the log section it came from.

## Follow-up discussions with Matt (raised 2026-11-16 09:05)

Source: `docs/planning/intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md` §0a, §0b and §0c. Matt flagged these lines; each needs a discussion before any build or doc change rests on it. _Claude Code · Opus 5.5 · 2026-11-16_

- [ ] **Chunking: which chunker, where.** E1 §0c row "Chunking: today's code (Sentence or Recursive, through the Rust core)" keeps Chonkie's Sentence/Recursive chunkers as Tier 0 beside the neural chunker used for AI chats. Matt (09:05): "how many … times!?" Settle with him: what chunking every source type gets, then make E1, `docs/OWNER-RULES.md`, the root `AGENTS.md` "current workflow" and the code (`PY/document_context_activities.py:77`, `PY/chunk_activities.py:115`) say the same thing, and remove the 2026-10-21 "neural chunking task-specific, not default" wording wherever it survives.
- [ ] **Remove the dead Superindex (Matt, 09:09: "THIS IS … DEAD. ITS UNITY BASED NOW AND I WANT THE NAME CHANGED!"; 09:18: "Kill the Super index. It needs to just go."; 09:22: Holdings "is an entirely different system").** Not a rename: the Superindex code is removed, and the work it still hosts moves to live workers. Its search parts (search routes, the `superindex_*_search` MCP tools, discovery UI) are not simply deleted: what still works becomes part of the search module on the Unity index (File system search first; owner 09:24 "We still have a search platform and a search application and a search module … At least we should. That was what I wanted."). Coolify app `superindex` (`f12skzwshwp85b1k4lbgm0pp`) stopped 09:19 by the E1 session; its volumes are kept until checked for Parquet data. The E1 session is moving the S4 Activities and the PackageProcess Python steps off its queue. Inventory of what remains, as recorded before this correction: 143 code/deploy files under `modules/` carry the name. The live pieces: the Temporal task queue `superindex` that Intake's Python worker serves (`Intake/backend/src/casebible_index/temporal_worker.py:76`, `TEMPORAL_TASK_QUEUE` defaults across `container_api.py`, `package_process.py`, `unit_catalog.py`, `native_chatgpt_api.py`, `surrealfs_api.py`; the Go side `engine/packageprocess/types.go:41`; deploy env), `ORIGIN_SYSTEM = "superindex"` (`cas_store.py:35`), and catalog metadata `"source": "superindex"` in Container Studio (`catalog.py`, `reassembly.py`, `sms_sets.py`, `takeout_sets.py`). Then one change across Go, Python and deploy files, a coordinated redeploy of both workers (old queue drained first), and stored `source`/`origin_system` values migrated or aliased.
- [ ] **Search module on the Unity index (owner, 2026-11-16 09:24; 09:40 "I want one built and one shared").** The one that exists (Find-1..9, `modules/Probata/probata/modules/workbench/api/app/service/search_core.py`) was extended in place on 2026-11-16 (unitysearch): `scope` = file_system | platform | analysis | evidence; `GET /v1/search`, `/v1/search/copies`, `/v1/search/status` on the Platform API (tailnet, no identity) beside the Workbench's `/api/intake/discovery/search`; Container Studio's `WorkbenchSearchClient` calls `/v1/search`; ContextForge registration `modules/tool-runner/register_unity_search.py` (plan mode only). Open: (1) deploy the Platform API and run `register_unity_search.py --apply` (parent session); (2) **STUB: Analysis and Evidence search** answer 501 until their stage records exist: the analysis-approval flag needs its schema from Matt (2026-11-14 15:02 "really probably just a database flag") and the evidence database does not exist; wire `app/service/search_scopes.py` `_MISSING` to them then; (3) code-index scope (`platform_bldr.code.entries`, bldrindex) through the same `/v1/search`; (4) retire the dead Superindex search lanes (list in the 2026-11-16 unitysearch report) once the MCP tools are repointed; (5) Platform search today is names + vectors over the files placement registered (`cs_audit` `placement_publication`); the owner's hybrid full-text + semantic over packages, chunks and derived works (2026-11-09 19:23; BM25 indexes already exist on `propria.platform` `chunk`, `turn`, `created_work`) is not built; (6) Intake's own search callers are not moved onto it yet. _Claude Code · Opus 5.5 · 2026-11-16_
- [ ] **Remove the walk code (Matt, 09:11: "MORE DEAD WALK LANGUAGE"; walks retired 2026-11-15, OWNER-RULES "Time and hindsight").** 69 Python/Go files under Probata `server/` and the engine still mention walks, starting with `server/temporal/approved_walk_activities.py:23` (`reason_approved_walk_step_activity`), `server/analysis/approved_walk` and the Go `approvedwalkflow`. E1 §4a already puts the walk workflow in "remove (retired)". Remove the code, the Activity registrations and the docs that describe walks, in one change.
  - **Code removed, not deployed: `c37833128` on main (2026-11-16).** The 15 walk files were moved to `modules/Probata/probata/to_be_deleted/walk-code-20261116/`. Registrations, routes, the web panel and the build gates are removed. Devbox ovh-files: engine build, vet and tests show the same failures as main; Probata pytest, workbench API and web build show the same failures as main, minus the walk tests.
  - **Temporal checked 2026-11-16 10:22:** zero running workflows of any type in `default` and `superindex-proof-20261004`, and zero `approved_context_walk_workflow` executions retained. Nothing to stop before deploying. The leftover namespace `superindex-proof-20261004` belongs to the Superindex removal.
  - **Still open:** the older Postgres walk-ledger generation (`server/evidence/derivation.py` `working.walk_*`, `deploy/docker/surreal-phase1-runner/`, `sql/drafts/walk_ledger…HOLD.sql`, `_wave1_*` scripts); "walk" as a test label in `scripts/ci_integration_gate.py`; "ignorant walk" comments in `engine/contextreview/types.go` and workbench `context_review.py`; ADRs 0045 and 0056; E1 rows 41/180/257/619, HANDOFF-20261115, REEVALUATION-20261115 and GAPS.
- [ ] **Embeddings route.** Matt, 09:08 (verbatim): "nemotron-3-embed-1b ----3.5 nim first OR fail over or through litellm. Voyage and jira Options for specialist embeddings are something down the road." **[Claude's reading, to confirm]:** move the text embedder from `nemotron-3-embed-1b` to its 3.5 successor if NIM serves one; call NIM first with a failover, or route it through LiteLLM; Voyage and Jina (assumed for "jira") specialist embedders are later options. Ties into the pending re-embed (GAPS Q15) and E1 §0c's Embeddings row. Nothing changed yet.
- [ ] **SBV standalone app.** E1 §0b lists the fork's standalone app: Go importers (`sms_xml_importer.go` with calls, `chatgpt_json_importer.go`, `facebook_json_importer.go`, `google_chat_importer.go`, `google_voice_html_importer.go`, `email_importers.go`, `messaging_csv_importer.go`, `messaging_html_importers.go`, `messaging_txt_importers.go`, `ndjson_importer.go`), its own SQLite database (`database.go`), custody (`custody.go`), handlers/API, export, automation/auto-import, and a React 19 conversation viewer; no deployment found. Discuss with Matt what of it the platform keeps (importers, viewer) and what conflicts with the current stores and workflow (SQLite, its own custody and auto-import).

## Packages by dependency (owner 2026-11-13; docs/decisions/2026-11-13-packages-originals-dedup.md)
- [ ] Re-detect `vault-v1/chats` (candidate container `ctr_b87840501c5a3685d6b48770`) on the live service with the fixed detector (deployed `06186f8d8`) and confirm `export_2025-12-20_hash.zip` is 1 candidate package with 4 conversations. Route: `POST /api/studio/api/scans` `{root_id: vault-v1, subpath: chats, provider: auto, recursive: true}`. The offline grouping of the 220 members gives only that container, which holds adopted packages, so the rescan deletes no candidate row. Blocked 2026-11-13 08:35 UTC: `surreal-case` (Studio's SurrealDB) exited. The old 4 per-conversation packages stay as they are. _Claude Code · Opus 5.5 · 2026-11-13_
- [ ] Matt decides the ChatGPT ZIP adoption. `prop_66dca399316dc961b108993f6d88fee4` was approved at 07:39 UTC, so the 4 per-conversation packages are adopted into `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1` (membership revision 2). Two pending proposals each adopt the whole-ZIP package `pkg_b0acbecdf0d6dcf6ec5f3edd` and remove the 4 (`edits: remove_package`): `prop_0836ff8c33f131adca483ea066d51abf` and, sent after the container-path fix, `prop_7489948e28cbe7244b0fcb3f5dbd3cfa`. Its review page shows "Lands at: ctr_b13dad3e16caf1f2af7e7d6d6632b8f1/export_2025-12-20_hash.zip". The container path is worked out when Matt approves, so either proposal lands the ZIP at the container root. Approving one makes the other fail on the stale revision. Approving deletes the 4 adopted `package` documents; their candidate rows and revision 2 stay. There is no withdraw route for proposals. _Claude Code · Opus 5.5 · 2026-11-13_
- [ ] Facebook detector against the package rule. Today it gives each thread folder two packages, one for the JSON and one for the HTML, each listing the same attachments, and no system (account/browsing) packages. The rule says one package per thread folder (JSON, HTML and attachments together) plus system packages. Matt's call; unchanged.
- [ ] Probata `server/ai_chat_pilot` reads turns per package without `record_pointer`. A shared-export package (several conversations) now answers 422 `record_pointer_required`, so the pilot needs to loop over the package's conversation members and carry the pointer into chunk IDs and the source URL.
- [ ] Chat Memo text exports are still split into one `lines:a-b` package per conversation. Bring them under the rule (one package per file)?
- [ ] Duplicate cleanup in order: validate keepers, separate personal files back to OneDrive, remove byte-for-byte duplicates (counts and sizes first), then Matt purges hidden B2 versions.

## CHAT-INFRA open concerns, 2026-11-11

Source: `docs/receipts/2026-11-11-chat-infra-completion-report.md` (evidence), plan `make-it-work/CHAT-INFRA-plan.md`, rulings `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md`. _Claude Code · Opus 5.5 · 2026-11-11_

### Master list, 2026-11-11 23:45 (owner 23:29: "a task list so that we don't miss anything"; 23:32: "the rest is approved")

_Claude Code · Opus 5.5 · 2026-11-11. The agent running each item is in brackets._

**Running now**
- [ ] **Needs Matt — who counts as Matt in Studio.**
  - Public sign-in is Keycloak since 2026-11-12 (`workbench.int` signs in as `keycloak:<sub>`; Matt is `keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620`). While `CS_OWNER_SUBJECTS` is unset on the Platform API, the Authentik and tailnet-owner-bypass paths still count as Matt until Authentik is removed. Service accounts (`keycloak-sa:`) are always refused.
  - The detection POSTs, triage and placement routes accept any signed-in subject, agents included.
  - Fix: set `CS_OWNER_SUBJECTS` to Matt's subjects, and gate those routes. This is a config change and waits for his yes.
- [ ] Studio follow-ups from studio-fix (2026-11-12):
  - DONE 2026-11-12 23:25 EST: the 58 / 1,312 old auto-copies were deleted from `container_studio.workspace` `container` / `package` (and 664 tag edges), in one transaction (backup `b2:salem-data/db_backups/surrealdb/container-studio-workspace-pre-cleanup-20261113T0425Z.surql`, sha256 `5ac31474…`). Left: `container` = 1 (chatgpt, approved by Matt), `package` = 0; candidates `cs_container` 59 / `cs_package` 1,312 untouched;
  - remove `ContainerAcceptWorkflow`/`V2` (`engine/superindex/container_accept.go`, `profferworker/worker.go:291`);
  - retired words left: Tauri `main.rs:27` "unit exports", route `/proposals/.../accept-packages`;
  - create and adopt are not yet run on the hosted 3.3.4 engine;
  - Probata tests `test_platform_api_deploy_contract` (2) and `test_studio_mount::test_backend_starts_with_database_unreachable` fail; not checked against the previous commit.
- [ ] Keycloak cutover, what is left (Authentik stopped, unrouted and backed up 2026-11-12; receipt `docs/receipts/2026-11-11-keycloak-cutover.md`):
  - Matt: approve deleting the Coolify app `authentik` with its volumes and ovh-app `/data/probata/volumes/authentik`, `/data/probata/secrets/authentik` (verified in `b2:salem-data/server-archives/authentik-final-20261112T155213Z/`; the permission system refused it for the agent);
  - Coolify OAuth → OIDC base URL to the Keycloak realm, Authentik provider off (Matt's click; no API);
  - Matt's click-tests;
  - later: rename the `authentik` header family and the internal `X-authentik-*` hop headers (contract change); Legal's `AUTHENTIK_*` names and `authentik:` prefix (Matt's ruling).

  [keycloak-cutover]
- [ ] Decision-model test: AI-chat router questions, Solar Decide with whole-day context, Span-02/Clef as the messaging gate, scored against Opus and Matt's labels [decision-test].
- [ ] Brain: purge the test rows; move `brain-extract` to Super 3.5 VL or Ultra with room to reason; rerun the pack evals (10/22 on Lightning) [brain-build].

**Approved, starts once what it depends on is done**
- [ ] Doc drift to today's rulings:
  - root `AGENTS.md` (volumes, Superindex retired, Keycloak);
  - CONTAINER-MODEL;
  - Studio README / UNIT_API;
  - ADR-0101 superseded markers;
  - CHAT-INFRA plan progress.
- [ ] Save the graph adviser's analysis-stage design as `docs/planning/unity-conversion-20261109/ANALYSIS-STAGE-GRAPH-DESIGN.md`.
- [ ] Studio reaches the whole bucket through the rclone Docker volume plugin (add a `[b2]` remote on ovh-app). Retire `vault-v1-mount-ovh-app` and its two per-prefix mounts. After studio-fix.
- [ ] Consolidation done right:
  - copy, verify, then a plain delete (never by version ID);
  - prune fully emptied source trees;
  - paths relative to the package root, with no chains of empty parent folders;
  - sources from anywhere except the system folders;
  - pin versions with a HEAD at plan time;
  - the Consolidate button in the container view;
  - placement Activities off the `superindex` queue;
  - the Activity route on `/v1`.
- [ ] Replace Studio's Superindex catalog reader with a Unity `casevault.index.files` reader. Remove `CS_SUPERINDEX_*` and `/api/superindex`. Decide whether the Unity table gets a version column.
- [ ] Retire the remaining duplicate container flows: CLI vault copy, Proffer placement, Intake select-and-mark. Move `CaseVaultStore` out of Intake first.
- [ ] Store migration M5–M10:
  - candidate tables;
  - the code switch to two connections;
  - SurrealFS in the platform;
  - retire the old workspace copies after a verified backup (Matt signs off each);
  - first real adoption;
  - docs.
- [ ] **Derived works go to SurrealDB and stay in their container** (owner 2026-11-12 17:54–17:55: "Derived works go to surreal", "And stays in container").
  - Each derived work is a record in `propria.platform`, linked to its package and container and read through SurrealFS `/containers/<ctr_id>/<package>/…`. Never a loose file on B2.
  - Writers that still put derived works on B2 and must move:
    - superindex-worker native-export deltas (`archive/casevault/DerivedKnowledge/ai-chat/native-exports/`);
    - engine `ai_workproduct_placement` (`…/KnowledgeBase/ai-chats/_derived/misc/`);
    - `approvedgraphqueryflow` (`…/DerivedKnowledge/analysis/queries/`);
    - `approvedwalkflow` (`…/DerivedKnowledge/analysis/walks/`): retire it, do not move it (owner 2026-11-15: no walks; `docs/OWNER-RULES.md`, Time and hindsight);
    - proffer-worker toolkit validation (`…/DerivedKnowledge/family-court/library-validation`).
  - What is already on B2 stays as history.
- [ ] **Retire the Superindex services** (`superindex`, `superindex-worker`, Coolify `f12skzwshwp85b1k4lbgm0pp`). Two live dependents come first:
  1. the Go engine pins container placement Activities to Temporal queue `superindex` (`superindex/container_placement.go:99-103`), so move them to the engine's own queue;
  2. the Superindex MCP search tools get replaced by the Unity and SurrealDB search (Workbench `/api/intake/discovery/search`).
  - Then stop both apps.
- [ ] **Don't remove the hidden B2 versions under `consignatio/` yet.**
  - Stored refs pin B2 key plus versionId, and some are hash-sealed: library_catalog.toolkit_working_object, casebible_recovery.toolkit_*, AI work-product occurrences, context.source_metadata, and the walk and query results in Temporal.
  - A server-side move gives every object a new versionId at `archive/X`. Until the version-mapped rewrite with resealed hashes (archive-repoint option a) has run, old refs read the hidden versions.
  - Readers accept the legacy prefix for recorded refs only (option c, 2026-11-12).
- [ ] `archive/` move:
  - the plan is drafted and waiting for Matt's sign-off and answers to questions A–E: `docs/planning/unity-conversion-20261109/ARCHIVE-MOVE-PLAN.md` (839,115 objects, 2,510.9 GB);
  - then move folder by folder, verifying each;
  - then create the Unity `archive` volume.
- [ ] Test Clairic on its extractions API for the event and created-work detail tier:
  - the endpoint and request shape work (`docs/receipts/2026-11-12-clairic-extractions-probe.md`; 354 ms, $0.000066 per call, synthetic text);
  - the real-turn run on the devbox has been handed to decision-test.
- [ ] Decision-model routes need a decisions-endpoint path through LiteLLM (D-P/D-F answer 400 on chat/completions).
- [ ] Three NIM routes time out (gpt-oss-20b, glm-5.3-flash, nemoguard-8b): re-test or prune.
- [ ] Split extraction build, after Matt marks up `SPLIT-EXTRACTION-DESIGN.md`.
- [ ] AI-chat pilot (CHAT-INFRA Steps 12–13), once a container exists and a package is adopted, either by Matt directly or by Matt approving an agent proposal.

**Needs Matt**
- [ ] Click-test the logins on the keycloak-cutover agent's list, then say yes to removing Authentik.
- [ ] Mark up `docs/planning/unity-conversion-20261109/SPLIT-EXTRACTION-DESIGN.md`.
- [ ] Turn `thinking` text in AI chats: store it (never extracted) or not.

- [ ] **Unapproved compression and packaging: find it and stop it** (owner, 16:41: "we have to come back and stop it from all that extra compression and packaging and shit that's not OK. Especially not without approval"). Seen in B2 `consignatio/vault/v1/transcript/mattsalem85/` and `.../salenma/`: a `conversations.zip` (577,939 B / 173,892 B) holding only `conversations.json`, written at the same second as the JSON (2026-04-14 20:36:53 / 20:48:44). The original ChatGPT export ZIP these came from (with `chat.html`, `user.json`, attachments) was stripped apart and is not in those folders. The detector then counts each conversation twice, once from the JSON and once from the ZIP. Done when the process that made these ZIPs is named, it can no longer compress or repackage anything without Matt's approval, and the original export is found or recorded as lost. For now the pilot uses `mattsalem85/conversations.json` as one package (owner, 16:41: "go with it for now").

- [ ] **Brain not deployed** (plan Step 9, in progress with the brain-build agent). Done when the Brain runs from `main` on ovh-files under a memory limit in namespace `brain`, reads back unmasked, stores blobs in `b2:salem-data/propria-containers/.brain/`, and the old `analysis.brain_*` databases and users are dropped.
- [ ] **`brain-extract` LiteLLM route** (owner option B, 13:57): Nemotron Ultra returned garbage through LiteLLM 2026-11-11 ~13:55; route on nemotron-fast now, back to Ultra when healthy. Done when a strict-JSON probe on `brain-extract` returns correct JSON and the Brain's extraction verify passes on it.
- [ ] **Container Studio document store** (plan Steps 2–6b, in progress with the studio-docstore agent): Doc-2 migrate, Doc-3/4 writes and nested reads, Doc-5 membership, AI-chat kind/tags, package read route, SurrealFS projection. Nothing verified yet.
- [ ] **Agent write access to Studio and Brain needs an auth decision (owner).** _Decided (owner 2026-11-11 23:08–23:17: a Keycloak service-account token) and live for Studio 2026-11-12: client `propria-agents` is accepted on the Workbench/Platform API doors as `keycloak-sa:<sub>` (receipt `docs/receipts/2026-11-11-keycloak-cutover.md`); registering it for agents in ContextForge and the Brain remains._ Every `/api/studio` route and its spec sit behind the Workbench sign-in; only `/v1/*` is tailnet-open. Read-only `/v1/studio/...` mirrors and a tailnet spec route are being added; agent *writes* (approve, start processing) through ContextForge need an identity (service token, Authentik service account, or similar) — owner's call.
- [ ] **Register the Brain and Studio OpenAPI specs in ContextForge as MCP** (owner 13:38), once both specs are reachable from the tailnet.
- [ ] **Wire the Workbench cards to the Brain** (owner 13:40–13:46): Claims & Knowledge, Context workbench, Knowledge workbench, Timeline (with the context → analysis approval step), Graph tab. Mapping report pending from the brain-build agent.
- [ ] **Package size per source type** must be confirmed before real containers are built (one SMS thread/contact, one Facebook thread, one AI conversation per package); it sets how finely analysis can be filtered.
- [ ] **Extraction quality on `brain-extract`** (30B model) is unproven until the Step 13 pilot conversation, reviewed by the owner.
- [ ] **Analysis-stage design** (owner 13:47–13:57): analysis store with its own stable schema, identity map across copies, chunks to analysis / whole packages to evidence, analysis backed up as precious. Proposed, not yet recorded as the plan.
- [ ] **Cleanup receipt numbers**: Docker and Coolify figures in `docs/receipts/2026-11-11-ovh-files-cleanup.md` were copied from the brief, not re-checked by the agent that wrote it.
- [ ] **Normalize human messages** (owner 2026-11-11 14:22: "another task… can wait for tomorrow"): first- and second-party human messages (SMS/MMS, iMessage, Google Voice, Facebook, …) into normalized records in containers, so Brain recollection leads can be matched against them in context. Not part of today's MVP.
- [ ] **AI-chat pilot stamp writes SurrealDB directly (MVP SHORTCUT).** `modules/Probata/probata/server/ai_chat_pilot/stamp_processed.py` sets `brain_processed_at` and `brain_document_ids` on `package:<id>` in `container_studio.workspace` with the root `propria_admin` login (password file on ovh-files, so the runner runs there under sudo), because Container Studio has no write route for the processing stamp. Done when Container Studio owns that write (a route or a Studio method behind the Go Temporal `StampProcessed` Activity, under the agent-write auth decision above) and the shortcut is removed. _Claude Code · Opus 5.5 · 2026-11-11_
- [ ] **Brain fork pre-existing defects**: migration 0173 fails the fork's own idempotence gate (unguarded `UPSERT`); `test/propria-packs.unit-spec.ts` has typecheck errors.

## Refactor queue (owner, 2026-11-10 16:17–16:19)

- [ ] **Go engine refactor (E1), first after B0/B1 (owner, 2026-11-15 14:44; "Yes, E1 first" 15:40).**
  - Matt on the engine as it stands: "This is a piss poor fucking representation of what the fuck we were building… After we figure out the plan, this needs a fucking refactor of its own."
  - Target: one SBV-derived Temporal workflow with a langchaingo front door ("It's all supposed to be the same fucking thing", 14:42).
    - Chonkie is a step in it (15:39).
    - Human review is the workflow pausing at metadata approval, chunk preview and candidate review.
    - It folds in the older `proffer` workflows and `PackageProcessWorkflow`.
    - Every step streams and reads one shared format/schema registry (15:44).
  - First: `docs/planning/intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md` goes to Matt for sign-off before any engine code.
  - Nothing is removed (old workflows, `approvedwalkflow`, other walk code) without Matt's yes.
  - Exit and phases: `docs/planning/intermediate-intelligence-20261113/PHASES.backend.md` E1. _(from: owner chat 2026-11-15)_ _Claude Code · Opus 5.5 · 2026-11-15_

- [ ] **The Workbench GPS Location Data page is Vestigia now (owner, 2026-11-12 12:57: "This is vestegia now").** It replaces his 2026-11-10 16:56 ruling that geo presentation belonged to Vestigia's separate Next.js app with the Workbench holding at most a link. Open: say what happens to that Next.js app (`modules/vestigia-geodata_processor/vestigia/ui`, already marked as the retired PostgreSQL path in Vestigia's `AGENTS.md`); the owner has not ruled on removing it. _(from: owner chat 2026-11-12)_

- [ ] **SurrealDB namespace re-layout + Brain promotion (owner: "put that on a list to refactor").** New `tooling` namespace takes Docstore (`probata.docs`, 33 tables/76,485 rows) and agent memory (`probata_memory.memory`, 5/80); the Brain gets a clean namespace of its own, `brain` (owner 2026-11-11 11:07: "the probata functions are getting taken over, a clean namespace is fine"; this replaces the earlier plan to move it into `probata`). Its old `analysis.brain_*` databases hold only migration bookkeeping and are dropped once `brain` is up (owner 2026-11-11 13:29; in progress with the Brain deploy, plan `make-it-work/CHAT-INFRA-plan.md` Step 9). The Brain itself gets renamed and moved to a more top-level home in the monorepo ("it needs to be more top level anyways"). Method per standing rules: B2 export verified first, one writer per store (stop Docstore / tool-runtime during their windows), repoint envs, live-verify, then drop old copies. Plan as proposed and acknowledged in chat 2026-11-10 16:16–16:17. _(from: owner chat 2026-11-10)_

- [ ] **UI quality: follow the geo module's pattern (owner, 2026-11-10 16:58–17:02; stack identity corrected by analysis).** The owner's judgment: most of the Workbench UI "sucks… it's not fully written," while the geo app "is basically fucking DONE. It looks great. Works great. Has visualizations, functional maps, dynamic queries." Analysis (17:02, owner asked for it): the geo app being built is the **Workbench's own Geo Data module** (`/workspace?view=geo` — maplibre, anomaly/scope charts, dynamic queries on `analysis.geo`, headless UI checks) and is **React + Vite + TanStack — the Workbench's existing stack**, not Next/Ant; the actual Next.js app (`vestigia/ui`) is the old TraceIQ rebuild, untouched since Oct 2 with a known map crash and the retired PG data path. So the ruling in practice: the rest of the Workbench's surfaces are brought up to the geo module's standard (real visualizations, working interactions, verified by automated UI checks) on the existing stack; no framework migration needed. **"GLIDE CAN STAY."** _(from: owner chat 2026-11-10)_ Still applies (owner, 2026-11-12 12:57), now with the page's 2026-11-12 state as the pattern: one type scale (13px text, 12px secondary), one control per kind of choice, one record list beside the map.

- [ ] **Docstore adopts the container document model and exposes docs over SurrealFS (owner, 2026-11-10 16:18).** Today Docstore has its own hand-grown schema and no SurrealFS projection. Align its documents to the CONTAINER-MODEL.md shapes and project them through SurrealFS so local filesystem-capable tools navigate project docs the same way DB-capable tools do. Owner: read the SurrealDB/SurrealFS documentation first and design from it. Key doc facts (read 2026-11-10): SurrealFS is one SCHEMAFULL `file` table (parent record links, COMPUTED path, content/bytes, hash, unix-mode permissions, embedding + HNSW + full-text, `fn::sfs_hybrid_search` in the schema); it does not project arbitrary tables — documents must live in its table. References the owner supplied (2026-11-10 18:21–18:25): LangChain's SurrealDB document loader and vector store (python.langchain.com integrations; old URLs now redirect — the integration lives in langchain-community as `SurrealDBStore`/loader), `github.com/dumblepy/nim-allographer` (Nim query builder with SurrealDB support), `github.com/jakin010/surrealdb_extra` (Python query-builder/model helpers over the SDK), `docs.rs/surrealdb-extras` (Rust derive macros for schema structs). _(from: owner chat 2026-11-10)_

## Vector index `propria.index`, open items (2026-11-12)

Source: `docs/receipts/2026-11-12-vector-index-reshape.md`, design `docs/planning/unity-conversion-20261109/VECTOR-INDEX-UPKEEP.md`. _Claude Code · Opus 5.5 · 2026-11-12_

- [ ] Load the chunk text and `short_summary` from `si.si_chunk_text_20261015` (484K rows) into SurrealDB before that table is cleared. **No re-embed is needed:** `nemotron-3.5-embed-1b` returned the stored vectors exactly (cosine 1.000, 30/30, tested 2026-11-12), so new chunks go into the same index.
- [ ] Vector search takes 6.4 to 9.5 s because resolving current paths reads the whole `casevault.index.files` Delta table on every call. Fix in the catalog writer: sort or Z-order by `original_location` and `sha1`, or add a lookup table keyed by `original_location` [unity-port / parent].
- [ ] Before `si.si_chunk_text_20261015` is cleared: change `casebible/tools/vector_index/chunk_file_map.py` to read its input from `propria.index.chunk_file` instead of PostgreSQL. Option B also needs that text, or a fresh parse from B2.
- [ ] 703 locators (174 chunks) point at four deleted `consignatio/_system/lake/refresh-*` folders; their vectors stay, unresolved.

## Priority — Unity conversion plan v2 (2026-11-09)

> _Byline: Claude Code · Opus 5.5 · 2026-11-09. Order follows `../../../docs/planning/unity-conversion-20261109/PLAN-v2.md`; the plan holds the work packages, these are the existing open items that fall under them. Triage: `../../../docs/receipts/2026-11-09-urgent-todo-triage.md`._

### Phase 3 — database migration and search

- [ ] **SuperIndex index has not advanced since 2026-10-15.** Active snapshot `20261015T180324…`; `/filesystem/status` still reports run `bac71cc0…` as `running` since 2026-10-15T18:01 with 0 files observed and `source_path: /app/sample_docs`. Find whether the consolidated supervisor (`worker-consolidation-20261020/superindex/manifest.json`) starts the indexer at all. _(from: From: 2026-10-26 — SuperIndex and search-plugin check (Claude Code · Opus 5.5))_

- [ ] **Rebuild the Superindex over all of B2 except source files and real junk (owner 2026-11-01); pilot awaiting sign-off.** The 2026-10-30 historical cleanup emptied 21 Weaviate classes, including `CaseBibleChunks20261002`, `ProfferChunks20261002`, `MsgEvents20260918`, `ProfferMsgEvents20261002`, `AiChatEvents20260918`, `DocEvents20261001`, `IntakeCorpus` and `IntakeImageV1`, so Superindex chunk, message, document and image search has nothing to return. Source: `docs/handoffs/HANDOFF-2026-10-30-UNIFIED-INTAKE-RAGFLOW.md`. B2 originals and the catalog were kept (2,454,452 current objects). Chunks and vectors survive as Parquet on the Superindex volume (447,730 distinct); message collections do not. Plan and options: `docs/planning/superindex-rebuild-20261101.md`. The cloud branch's 10-31 rule to keep existing Superindex Weaviate data until migrated was written after the data was gone. _(from: From: 2026-11-01 — Superindex search (Claude Code · Opus 5.5))_

- [ ] **Critical — SurrealDB unproven at scale.** The largest accepted runs found are 11 ChatGPT records and a 2 MB attachment. Load test a real SMS backup with attachments, search and restart before P2. The 600,398 existing Weaviate objects are about 4.9 GB of raw vectors on a 22 GB shared host. _(from: From: 2026-10-31 — Workbench failure analysis and cloud handoff (Claude Code · Opus 5.5))_

- [ ] **Critical — backups.** Test a restore of SurrealDB before P3 (corrections live there; export them too) and of PostgreSQL (it now decides what is safe to move or delete). No tested restore was found in these documents. _(from: From: 2026-10-31 — Workbench failure analysis and cloud handoff (Claude Code · Opus 5.5))_

### Container Studio desktop: local storage and local filesystem search (owner, 2026-11-10)
- The desktop app's purpose is tight integration with local storage: browse, search and select local files and bring them into containers through the Platform API (`/api/studio`). Owner: "secondary" to the API cutover, which is done (LOG 2026-11-10). Not designed or built. Design goes to the owner before code.

### Phase 4 — Container Studio as the one implementation

- [ ] **STUB — engine reads the container listing.** `package_resolve_members_activity` reads Container Studio membership straight from its database (`Intake/backend/src/casebible_index/investigation/studio_membership.py`, plus the `CS_DB_*` env and password mount on `superindex-worker` in `deploy/superindex.compose.yml`). Replace it with the `container-studio.listing/v1` API the cs-create session is building, then delete the module, the env and the mount. Also open: thread packages are slices of one shared original, and the SBV route extracts the whole original once per package (`docs/receipts/2026-11-09-engine-work-step-findings.md`, options A/B). _Claude Code · Opus 5.5 · 2026-11-09_

- [ ] **Critical — device-holder rule.** ADR-0101 §9 makes an unconfirmed number or account export "the owner", while §8 says never guess. A second party's phone with an unconfirmed number would attribute that person's messages to the owner. Proposed: unconfirmed holder is `unresolved`; rebuild normalized records when corrected. _(from: From: 2026-10-31 — Workbench failure analysis and cloud handoff (Claude Code · Opus 5.5))_

- [ ] **Critical — AI chats in open search.** A UI label alone can be lost. Proposed: `context, not evidence` in every API result; block AI records from evidence promotion and exports on the server. _(from: From: 2026-10-31 — Workbench failure analysis and cloud handoff (Claude Code · Opus 5.5))_

### Phase 5 — consolidation and retirement

- [ ] **Zero-filled replacement across accessible sources — dated scope corrected 2026-10-11:** the separate 103-case B2 damage ledger has 43 documented replacement versions and 60 originals without a documented replacement as of October 7; all 43 replacement versions and all 103 quarantine key/hash/size locations match the October 11 metadata observation. Historical damaged-original IDs and current quarantine IDs remain distinct. The 20,017-location D/F register includes 91 prior verified local repairs; it is not a current missing-original count. Retain the older 36/67 report and two vendor-DLL reconstructions as earlier/different scope, without folding the DLLs into the 103-case B2 ledger. Resolve native source identity for alternate candidates and search original sources, aliases, carved data and archives; exact filename/size/hash matches alone are not accepted replacements. Preserve originals/quarantines. [Current receipt](receipts/2026-10-11-catalog-pointer-repair.md), [older execution receipt](receipts/2026-10-06-zero-filled-restoration.md). _Codex · GPT-6 · 2026-10-11; LOG.md: catalog pointer repair and recovered retention history._ _(from: From: 2026-10-02 19:00–19:55 EDT — catalog registry, whole-bucket listings, R2 nothing-lost proof)_

- [ ] **Original-copy recovery remains open:** all 60 B2 cases still have no newly admitted replacement. The October 11 read-only verification found healthy associated candidates with historical hash links for 25; 35 have no verified usable candidate (33 recycle-artifact names, the Legacy Contact Access Key PDF, and one export-contents HTML). Bind original/source/version/package identity and independently compare oldest credible source date versus richest substantive other metadata; exclude size-only leads and software fixtures. Twenty of the separate 861 dated format-failure rows have different-hash healthy Drive candidates from the carved recup_dir.862 family. A full archive proof establishes a good 2.14 GB original counterpart for an exact-prefix 41 MB truncated Takeout part; native metadata/revisions and both copies remain retained, but nested members and whole-export identity/completeness remain open. Review the seven strict same-part structural alternatives among fourteen held directories and all 69 split signals without deconstructing native packages. The complete January SMS backup, sixteen December MMS payloads and 102 earlier Takeout alternatives (88 format-good / 14 decoder holds / zero admitted) remain separate potentially overlapping recovery work. Do not invent a global remaining-original count or sum overlapping ledgers. No source move or replacement is authorized by these verification outputs; a documented scoped repair must precede any final-home change. [Recovery verification receipt](receipts/2026-10-11-recovery-verification.md). _Codex · GPT-6 · 2026-10-11; LOG.md: read-only original-copy recovery verification._ _(from: From: 2026-10-11 — catalog pointer repair and recovered retention history)_

  Update 2026-10-11: the bounded 25+20 original-source review is complete. All 45 damaged versions match history; 25 remain all-zero. Twenty healthy images match live Google and rehashed B2 copies with D/F historical origin/hash corroboration. Twenty-four zero targets have one same-size healthy review group; Matthew-Salem 2.pdf has two different same-size groups. These are version clues, not replacement proof: no healthy exact-path pre-damage hash was found in the queried snapshots. Independent source-date/metadata review preserves ties and unknown clocks; one verified June 2022 photo-and-sidecar unit is the richest-metadata representative among assessed occurrences. Preserve every good version/package. Resolve exact lost-version identity, seven browser-index-only Takeout units, two capped photo-parent listings and complete native companion/member sets before any documented, separately authorized repair. [Latest source-verification receipt](receipts/2026-10-11-original-source-verification.md). No source move or replacement is authorized. _Codex · GPT-6 · 2026-10-11; LOG.md: source verification and independent best-copy review._

- [ ] **Finish original-volume and exact-version recovery.** Maps native-member repair, all 23 retained April ZIP payload checks and the 255-path Google body/version checks are complete; consult [the current repair receipt](receipts/2026-10-11-maps-package-repair-and-payload-verification.md). Original final-volume manifests remain unproved. Locate unit 222's eleven missing paths and establish unit 233's exact export binding before borrowing another unit's photos. Both exact original OneDrive PDFs remain all-zero; lost-byte identity remains unresolved. Preserve all healthy January PDF variants, every source occurrence/package and the current qualified-repair authority. No global remaining count is inferred. _Codex · GPT-6 · 2026-10-11; LOG.md: Maps repair and payload verification._ _(from: 2026-10-11 — current package repair authority and remaining payload checks)_

  **Later owner authority supersedes the earlier no-repair restriction for qualified carved-member repairs:** if the healthy carved payload is proved to be the same required native export member, document the exact repair first and add/replace under the correct native filename/path while retaining damaged and carved originals and every companion/history record. No further approval gate is required for that qualified repair. Filename/size/EXIF/recovery-folder labels alone are insufficient. The earlier PDF/Takeout pass found no qualifying carved member among its checked ZIP directories or scoped native bindings and applied no repair; the later Maps repair uses verified native-provider copies under its own documented scope. Do not misclassify recup_dir.862 through its Facebook-named enclosing recovery location.

- [ ] Tie the 15,736 zero records that have no copy (paths changed at quarantine) to their copies by hash or quarantine path, then exclude them. _(from: top of file)_

- [ ] **Owner go (no cost beyond compute): hash pass** on ovh-files over the 1,351 hash-less objects (1,316 matched-by-size + 35, about 2.6 TB): stream from B2, compute SHA-256/SHA-1/MD5, compare with each source's own SHA-256. B2 egress is free at this volume; about 3k download calls (< $0.01); about 5 h. _(from: From: 2026-09-30 22:21–23:10 EDT — is every vault file what it claims to be? (owner 22:21))_
  - _Unclear (2026-10-02 triage):_ VPS hash-pass/run.log 790/790 ok plus quickxor_results.tsv and moved_sms results (2026-10-01) but item scopes 1,351 objects; no file line reports completion or results

- [ ] Build the per-source packages (D-154), with the byte check of the 227 renamed large files and the 1,049 name+size matches. _(from: From: 2026-09-30 15:50–16:40 EDT — Case Bible: what to grab, from the catalog alone (owner 15:52))_

- [ ] Superindex worker logs in as `metabase_ro`, but Metabase is gone. Give it its own login and retire `metabase_ro` (needs a Coolify env change and a redeploy). _(from: top of file)_

- [ ] Retire pg_duckdb on casebible-pg (Matt approved 2026-11-03; propria-5c approved the file and says it's mine): it holds nothing and no database object uses it. Drop the extension in every database on the server. Remove it from the preload, which is set twice (the image CMD `-c shared_preload_libraries=pg_duckdb,pg_stat_statements` and `postgresql.conf` line 885): add `command: ["postgres","-c","shared_preload_libraries=pg_stat_statements"]` to `deploy/casebible-pg.yaml` and comment out line 885. HOLD until propria-5c messages "merge done, apps on main"; then pull main, commit to main, tell propria-5c, redeploy (Workbench, SuperIndex and platform-api read it; n8n's database lives there). Then point `catalog_reconcile/analytics.py` and `catalog_pointer_repair_20261011.py` at the DuckDB 2.0 server (`duckdb-elt`). _(from: top of file)_

### Owner decisions

- [ ] One PostgreSQL server, not two (Matt, 2026-11-03): probata-db and casebible-pg. dot (Codex) owns the read-only inventory and lettered options; Matt picks which server survives. _(from: top of file)_

- [ ] **Finish or drop the recovered dataset-processing code.** It was never committed and does not build against main: `modules/Probata/probata/modules/engine/runtimeapi/datasets.go`, `datasets_test.go` and `temporal/cmd/starter/datasets_composition.go` are behind the `propria_wip_datasets` build tag (STUB markers at the top; `loadServiceToken` is missing and `profferServiceAuth` changed signature). `workbench/web/src/app/unit-workspace/source-content.tsx.wip` imports a missing `source-media-preview` component. The Intake `casebible_index/datasets/` package is committed but not mounted. _(from: From: 2026-11-04 — working-tree cleanup (Claude Code · Opus 5.5))_

- [ ] **Re-apply or drop the 2026-11-01 `superset-deploy-stash`.** It no longer applies to main (85 conflicts). Saved whole as `docs/recovered/2026-11-01-superset-deploy-stash.patch` (stash commit `323870251bb3a624c6f3aedec3ec32fc5098af81`). The 16 changed files not already on main include Intake `api.py`, `temporal_worker.py`, the Dockerfile, `pyproject.toml`, profferworker `worker.go`, the starter `main.go`, Workbench `router.tsx` and `navigation.ts`, and tool-runner `compose.yaml` and `domain_registry.json`. It is probably the wiring for the dataset-processing code in the item above. _(from: From: 2026-11-04 — working-tree cleanup (Claude Code · Opus 5.5))_

- [ ] **Finish or drop the recovered native-metadata read code (2026-10-26 worktrees).** Ten Go files in `modules/Probata/probata/modules/engine/{postgres,runtimeapi,temporal/cmd/starter}/context_*` are behind the `propria_wip_native_metadata` build tag (STUB markers). Two retired Workbench files still contain merge-conflict markers and are parked as `sources-screen.tsx.wip` and `source-metadata-panel.tsx.wip`. Edits to files that main has changed since were saved as patches in `docs/recovered/2026-11-04-*.patch`, one per old worktree. Every new file from the 28 worktrees was copied onto main; where two branches added the same path, the newer one won. _(from: From: 2026-11-04 — working-tree cleanup (Claude Code · Opus 5.5))_

- [ ] **Retire the superseded Coolify record `proffer-worker` (`d24bb9eoo47qtw9eq1xc6u64`)**, which only shows a false `exited:unhealthy`; owner decision (deleting an application record). `superindex` (`f12skzwshwp85b1k4lbgm0pp`) is live again since 2026-10-26. `surreal-docs` (`r13ehbwuw3xji8x9mibeypp0`) was not checked. _(from: From: 2026-10-26 — SuperIndex and search-plugin check (Claude Code · Opus 5.5))_

- [ ] **Owner:** tag `svc:family-court` with `tag:docker`. The OAuth client cannot assign it: tagOwners gives it to autogroup:owner only. _(from: From: 2026-09-28 05:25 EDT — Family Law Toolkit hosted: tailnet + Authentik, portal tiles, preview retired)_

- [ ] **Owner:** policy grant `tag:docker → svc:family-court`, app capability `propria.mitechconsult.com/cap/family-court`, copied from the Workbench grant. The classifier refused applying it. Needed for devbox screenshots of the logged-in app; afterwards set `TAILSCALE_DEVICE_CAPABILITY` in the console env. _(from: From: 2026-09-28 05:25 EDT — Family Law Toolkit hosted: tailnet + Authentik, portal tiles, preview retired)_

- [ ] **Owner:** the autoMode line for the widget buttons. The dashboard, packet, route and search buttons stay disabled while the guide release label is STOP_AND_VERIFY. _(from: From: 2026-09-28 05:25 EDT — Family Law Toolkit hosted: tailnet + Authentik, portal tiles, preview retired)_

- [ ] **Discuss later (owner 09:36): OpenList vs a sync / file-drop tool.** _(from: From: 09:32–09:40 EDT — follow-ups (owner answers))_
  - The owner expected the storage layer to give easy desktop ↔ VPS ↔ bucket sync, and asked for Syncthing "or some other file drop type application" (09:33–09:34).
  - This conflicts with the 2026-09-14 rulings: OpenList is a viewer only, and transfers go direct to the source. On 09-13 its WebDAV path silently copied 0 of 22,565 files.
  - Owner: "I was unaware of this and we'll have to discuss this later."
  - The 2026-09-07 header of `deploy/openlist.yaml` already names "the desktop via its own WebDAV/SMB share or Syncthing".

- [ ] Scan-and-replace system (Matt, 2026-11-02, for later): scan text and replace names with stand-ins specific enough that nobody gets confused about who's meant, such as initials. People share names, so each person needs their own code.
- [ ] Dated one-shot scripts under `casebible/tools/` that filter `table_name='$t'` or `IN ('$names')` next to `table_schema='si'` still pass old table names, and `cb_load_raw.py` would load unprefixed tables into `si`. Fix when one is rerun; `si.si_merge_map` has the names.
- [ ] Zero-byte Takeout files: 9,246 of 21,777 on D: have no same-name copy with bytes anywhere. Decide what to do with `Takeout -  matt.salemnet` on D: and F:, and exclude zero files from keepers (keepers aren't picked yet).
- [ ] cb-catalog skill: keeper and match queries must filter `exclude_reason is null`.
- [ ] Premade search tools for the catalog, PostgreSQL, SurrealDB and the Superindex (Matt, 2026-11-01, for later): an agent fills in a query and variables and gets its answer quickly, instead of writing custom code each time, which burns context and money.
- [ ] Route catalog searches through DuckDB instead of `psql` (owner 2026-11-01). The `duckdb-elt` service exposes set operations, and catalog access through it is untested; the published Parquet copy of the catalog is the other route.

<!-- MAP:START -->
## Map: where everything is (owner 2026-10-02 19:30, option A)

> _Claude Code · Opus 5.5 · 2026-10-02. Keep this short; the detail lives in the registry._

**Start here: `si.si_catalog_registry`** (PG `casebible`, container `casebible-pg-*` on ovh-files). One row per catalog table and per outside object (buckets, Workers, ledgers, VPS folders, Weaviate collections): what it covers, as of when, `current` / `superseded` / `historical` / `unknown`, what replaced it, which script made it. Every table's own comment starts with `[registry: STATUS, as of …]`. Rebuild: `casebible/tools/catalog_registry_build.py`.

| Question | Where |
|---|---|
| What exists in which bucket (B2 and R2)? | `si.si_bucket_objects_current` (whole-bucket listings; loader `casebible/tools/bucket_objects_load.py`, raw listings in ovh-files `/data/consignatio/listings/`) |
| Where did each file come from? | `si.si_source_occurrences` (frozen 2026-09-14) and `si.si_catalog_reconcile_*` (2026-09-20) |
| Vault: kept copy vs deleted copy | `si.si_vault_keep_v7` ⋈ `vault_delete_v7` |
| Stale tables | schema `raw_duck_superseded` (moved 2026-10-02; nothing deleted) |
| Published copy of the catalog | B2 `salem-data/consignatio/_system/lake/<date>/` (verified 2026-10-04; `si.si_lake_publish_20261004`; see `CASE-BIBLE-CATALOG-GUIDE.md`) |
| Searchable content | Weaviate: messages yes (`MsgEvents20260918`, `ProfferMsgEvents20261002`), documents no (`DocEvents20261001` = 0) |
| R2 hashing | Worker `casebible-r2-hasher` (`casebible/tools/r2_hash_worker/`); older SHA-256 ledger in R2 `casebible-hash-ledger` |
| What happened and why | [LOG.md](LOG.md) · finished items [COMPLETED-TODO.md](COMPLETED-TODO.md) · receipts `docs/receipts/` |

**Renamed 2026-10-02 (old name -> new):** `si.si_b2_objects` -> `raw_duck_superseded.b2_intake_objects_20260914`; `si.si_vault_objects` -> `raw_duck_superseded.vault_objects_20260916_0810_prededupe`; `si.si_vault_content_v0` -> `raw_duck_superseded.vault_content_v0`. The Probata engine and `contacts_manifest.py` read `bucket_objects` now.
<!-- MAP:END -->

## Open items

### From: 2026-09-13

- [ ] **One file has no good copy anywhere:** `Google Data Export Archive Contents (0015A63D).html` (179,200 bytes, all zeros). Owner to decide whether to re-export it from Google.

### From: 2026-09-14

- [ ] **Tier 2 follow-up tooling: Google Cloud CLI / direct APIs for evidence packets (owner 01:48 EDT).**
  - Must be ready for per-item follow-up: revisions, comments, Drive Activity, native exports, People, Gmail notifications. See the Intake spec `backend/docs/SOURCE-METADATA-CAPTURE-AND-FORENSIC-PACKAGE-SPEC.md` §7c and the research doc §6–§7.
  - Blockers: the gadmin MCP needs reconnecting with more permissions (owner action), and gcloud/API credentials need Drive scopes per shard.

### From: 2026-09-14 night — change log (portal, logins, lockdown, DNS, federation)

- [ ] Path-blocking pattern at the gate (owner 21:52) — list not written yet.

- [ ] Owner: open the editor in a real browser and confirm the side-by-side preview renders and reloads on save; if the service-worker error persists, fix webview origin config (code-server behind Traefik/tailscale serve).

- [ ] **Security note:** the agent's `GET /api/v1/security/keys` printed Coolify's stored SSH / GitHub-App **private keys** into its transcript (not git-tracked). Owner policy says transcript-only exposure needs no rotation, but private keys are higher stakes than tokens — owner decides whether to rotate. Also: 3 stale Docker networks pruned on ovh-app (`…_workbench`, `…_agentos`, `…_librechat`) to free the address pool; root-only temp token files left in ovh-app `/tmp` (rm blocked by guard hook).

- [ ] **family-court-console: served through ContextForge, two owner decisions left** (owner 2026-10-02 22:26, "Switch family-court-console to the hosted copy through ContextForge, so sessions stop each running their own"). _(Claude Code · Sonnet 5.5 · 2026-10-03)_
  - _State, read back live 2026-10-03:_ the Coolify app `family-court-console` (`sokv65ibdq2y8xdaqmd6p4rq`, ovh-files, `100.91.190.107:9077/mcp`, case data in the shared `surreal-case`) is ContextForge gateway `family-court` (`4fb64f88c1bf4b4d8863658e32d98403`, its bearer held inside ContextForge) and virtual server `family-court-console` (`0b85f64905be468ba477d75cb2a80323`; 28 tools, 10 resources, 2 prompts). The 2026-09-08 plan's name `case-work` was not used. ContextForge names each tool `family-court-<tool>` with hyphens (`case_put` is `family-court-case-put`); the plugin's README and entry skill say so. Claude Code (propria-plugins 3.3.0, commit `142c84c`, the plugin's `.mcp.json`) and Codex (`[mcp_servers.family-court-console]` in `~/.codex/config.toml`) both reach it there. Proof: a fresh `claude -p` and a fresh `codex exec` each called `family-court-search-guide` (read-only; 12 results, first `MC-416`, the same as the direct call) while the process table was sampled: no `node mcp-app/dist/server.js` under either, and none created anywhere on the machine since. Five Claude sessions that started before the change still hold a local 3.2.4 copy until they end.
  - **Owner decision, inline widgets:** ContextForge drops the MCP-app metadata (`_meta.ui`) and serves the widget resources as `text/plain`, so the 8 inline widgets (`open_dashboard` and the route, deadline, packet, checklist, sources, search and chronology views) do not render in the apps; every tool still returns its data as text. (A) accept (default); (B) find a ContextForge version or setting that forwards `_meta` and the `text/html;profile=mcp-app` type.
  - **Owner decision, file paths:** `case_import`, `case_export` with a `path`, and `case_reference` load-from-path now read and write the hosted container's filesystem, not the desktop's. (A) leave as is (default); (B) let `case_import` take file contents instead of a path.

- [ ] **tavily / courtlistener:** no API keys in `~/.secrets` → owner supplies keys, then register.

### From: 2026-09-15 — where file-truth lives (one place), receipts moved into the repo, handoff_write fix

- [ ] Owner asked 00:25 whether an agent changed mouse/window-focus settings: read-only check shows Windows focus-follows-mouse (`UserPreferencesMask` bit 0) is ON with `ActiveWndTrkTimeout` 100 ms; nothing this session ran touches settings; when it was switched is not recorded in the registry. One-liner to turn it off given in chat.


### From: 2026-09-17 03:00–05:05 UTC — memsearch-milvus RESTORED (Claude Code · Opus 5)

- [ ] **Index pollution:** the same search returned `Consignatio/Intake/node_modules/@testing-library/jest-dom/README.md` — third-party
  node_modules content is in agent memory. Related to the 9,642 Consignatio rows item above; memsearch watch paths need excludes.

- [ ] Move off the nightly to **milvusdb/milvus v3.0.1** (released 2026-09-09) after a backup; nightly→3.0.1 readability unverified.
  Re-test JSON shredding there.
  - _Live check 2026-11-09:_ OPEN: memsearch-milvus runs milvusdb/milvus:3.0-20260811-7169df25 (dated build), not v3.0.1.

- [ ] Backups: schedule `etcdctl snapshot save` on `memsearch-etcd` + a segment backup (`milvus-backup` supports ≥3.0.1).

- [ ] Coolify's stop did not appear to wait the 300 s grace (05:00:09→05:00:19); harmless now that etcd is separate, unverified.

### From: 2026-09-16 08:10 EDT — desktop process audit + docstore hook leak (Claude Code · Fable 5.1, intake-23)

- [ ] Kill list (owner approval; nothing killed by the agent): the 54 UniGetUI pwsh (their conhosts follow), the 10 orphan bash, python3 37008. Root fix: UniGetUI → Settings → Package managers → Scoop: disable automatic update checks (or fix the `scoop update` hang: run `scoop update` in a terminal to see what it waits on — likely a git prompt or a stale lock).



### From: 2026-09-16 19:13 agent — memory half fixed end to end, 0.6.4 shipped

- [ ] **Docstore graph build (owner 19:21 EDT: "yes build it").** Agent dispatched 19:32: additive schema (theme, feature, rule[restriction|expectation|contract|do|dont], code_ref; edges about, describes, states w/ verbatim quote, references_code, duplicate_of, relates_to, implements, constrains, conflicts_with, rule_supersedes), NIM nemotron guided-JSON extraction on the VPS keyed by chunk hash (incremental), 25-doc sample → purge → full 1,217-doc run, query functions (graph_neighbors, rules_for, duplicates, theme_docs, feature_map, conflicts), quote-fidelity spot check, plugin 0.6.5 graph skill. No people/places entities.
  - _Live check 2026-11-09:_ NO-ACCESS: Docstore health ok (1225 docs, cdc verified), but no graph-build read op available to me; search tool does not expose theme/rule/edge tables.

### From: 2026-09-16 20:25 EDT — RESOLVED: zero FAILs, verified full run, decision amended

- [ ] **Reconciliation adapter** (`docstore_reconcile_query` / `docstore_reconcile_packet`): returns
  "Propria reconciliation adapter is unavailable". OWNER ACTION: stand up / point the control server
  at that adapter, then re-run `test_plugin.py --only mcp`.
  - _Unclear (2026-10-02 triage):_ No later mention of the adapter in file; plugin now has reconcile_* tools in session but adapter fix never logged
  - _Live check 2026-11-09:_ OPEN: reconcile_status call fails: KeyError 'packet'. Adapter still broken.

### From: 2026-09-17 morning — Spacedrive empty-folder bug reproduced; Xplorer-on-the-portal options

- [ ] Move `homepage`, `homepage-public`, `portal-editor` into Coolify; identify and remove/adopt the two unnamed containers on ovh-files. The Xplorer server gets built as a Coolify app from day one.
  - **2026-09-27 (Claude Code · Opus 5.5):** `homepage` and `homepage-public` are declared in git and the Coolify app `propria-portal` exists; the cutover waits on the owner's permission. `portal-editor` is an owner decision. See the 2026-09-26 portal entry at the end of this file.
  - _Live check 2026-11-09:_ OPEN: homepage and homepage-public containers now run under Coolify app propria-portal (DONE for those). portal-editor not in apps or services lists. ovh-files unnamed containers not checked.

### From: 2026-09-17 08:40 EDT — Intake web-mode contract found in the donor (plan only, nothing built)

- [ ] v2: Windows/Tauri native desktop port (owner 08:43), after hosted v1 is live-verified.

### From: 2026-09-17 09:57 EDT — merge and move `Propria/projects/consignatio` (owner: "merge and move", "ensure we don't lose anything")

- [ ] Owner-only: remove `Propria/Consignatio.junction-2026-09-18-undo` and, once satisfied, the six `memory.pre-merge-20260918` backups.
  - _Live check 2026-11-09:_ OPEN: 4 memory.pre-merge-20260918 dirs still exist (Consignatio, Probata-probata, Probata, projects-consignatio); item says six.

- [ ] Next projection push: include the `FL-MCP` source_root; verify with docstore_health (cdc_attribution verified) that family-court docs keep their rows.
  - _Live check 2026-11-09:_ OWNER-ish / partial: docstore_health ok, cdc_attribution verified, 1225 expected = observed, 0 missing. allowed roots lack FL-MCP; docs/family-court is listed.



### From: 2026-09-18 — Intake index-first search

- [ ] Owner: the scoped `intake_runtime` password (Windows Credential Manager) for the engine, so the Surreal timelines light up; nothing else is missing on the engine side.

- [ ] Implement project-wide default scope in the control server + plugin skills (0.8 baseline).

- [ ] Build graphs and memories automatically, and make memories graph-shaped (relationships between memories/docs), not flat rows.

### From: 2026-09-20 — surfaces only (owner 10:03: "control surfaces mean anything I use"; no B2 / catalog work)

- [ ] The to-do sync is still manual. Make it part of the turn that edits this file, or a scheduled pull on ovh-app.

- [ ] Not tested: that a real create/rename in a watched folder still refreshes the list. The only watched roots are on the B2 mount and the owner barred B2 writes today; test on the first owner-directed file operation.

- [ ] Advocatio: point the web app at a browser-reachable API origin (same-origin proxy like the Workbench BFF).
  - _Unclear (2026-10-02 triage):_ Line 2890: Legal Work Desk now at legal.int.mitechconsult.com, but no entry confirms the API origin fix
  - _Live check 2026-11-09:_ OPEN (unverified): https://legal.int.mitechconsult.com/ returns 200 HTML (Authentik-style login page). Item names no API path; browser-reachable API origin not confirmable.

### From: 2026-09-20 21:05 EDT — missing-payload register: ingestion side started in Probata; Codex's uncommitted catalog tooling committed

- [ ] **Gap:** the script that created `si.si_missing_message_payloads_20260920` + view `si.si_catalog_reconcile_missing_message_payloads` (16 rows) was run inline by Codex and is in no tracked file. It exists verbatim in the transcript source rollout (2026-09-20T21:27:47Z). Needs a tracked dated script here; `payload_id = sha256(json.dumps([backup_sha256, mms_attributes, part_attributes], sort_keys=True))`.


### From: 2026-09-23 — portal surfaces, Authentik login, public Workbench route (owner 08:15–09:41 EDT)

- [ ] ~~ContextForge `/admin`, OpenCode, n8n, Temporal and Infisical still have their own app logins.~~ **2026-09-24 05:35:** OpenCode, n8n and Temporal have no app login on the tailnet; off the tailnet, the Authentik login is the only login. For n8n that works through a hook trusting Tailscale's and Authentik's identity headers. Details in Probata `docs/planning/2026-09-20-TODO.md`. **Still open (owner call):** ContextForge (its tokens also guard the public `mcp.mitechconsult.com`) and Infisical.


### From: 2026-09-24 09:28–10:15 EDT — extraction test run on Matt's 2023–24 side: breaks found and fixed (owner 09:39: "you're testing everything … this is where we find out where the breaks are, and we fix it. Make notes. Make to-dos.")

- [ ] Readers still missing (the runner lists each as `no_reader`, per the owner's "no tool → add one"):
  - 6 PDF transcripts, including the 20 MB `Court/imessage export 8102689630 2023-2024 [gdoc].pdf`. Use pdftotext / pypdf / pypdfium2 per the bake-off.
  - 3 XLSX exports.
  - 3 Cube ACR recording-metadata JSON files.
  - 21 Google Voice MMS images, which must be extracted as attachments at parse (standing rule).
  - 12 "Messages with Katrina" CSVs plus 4 iMessage CSVs. Some are known scrambled or shuffled: check them with the repair toolkit first.

- [ ] Attachment-only messages: match by time + direction + attachment presence/type (2,660 undecided after 2024-06-27).

- [ ] Clock basis still unverified for the iMessage TXT export and the WhatsApp export (read as local). Cross-check them the way the HTML export was checked, once a second copy overlaps.

- [ ] The HTML/TXT readers read the whole file into memory (`read_text`, files ≤ 20 MB here). The owner's "stream everything" rule says replace them with line-streaming readers like the SMS sanitizer.

- [ ] Rebuild devbox from the updated Dockerfile (Probata `68be0db`) when convenient; the running container was patched in place.
  - _Live check 2026-11-09:_ OPEN: devbox container recreated 2026-11-04 (image probata-devbox:latest); cannot confirm it contains Probata 68be0db.

- [ ] Owner cleanup in devbox `persist/work/`: test bundles `elt-msg-smoke`, `-smoke2`, `-smoke3`, `-smoke4` (never loaded into the catalog) and an empty folder `comm_timeline_mvp.next`. The guard blocks agent deletes.

### From: 2026-09-24 13:20–14:30 EDT — publish, Jev scored, her other phone files, damaged backups salvaged

- [ ] 13 recovered-disk XML fragments still fail (binary noise / broken attachment lines; several cut at exactly 256 MB). They need a line-level salvage that skips corrupt lines. Toolkit first.

- [ ] `f850530928.xml` shows both 9302 and 9303 as the phone's own line. Investigate before relying on its `owner_line`.


### From: Open

- [ ] **Nine stateful services** (authentik, neo4j, pg-files, weaviate, milvus, surreal ×2,
  temporal, infisical) still carry stale webhook ids. Not broken — they simply will not
  auto-deploy on push until each is deployed once. Held back rather than cycling databases
  late at night.
  - _Live check 2026-11-09:_ OPEN (partial): Stateful apps present: authentik, data-pg-files, data-weaviate-native-v1, memsearch-milvus, surreal-case, surreal-intake-backup, infisical, temporal-stack. neo4j app absent. Webhook ids not exposed by list.

- [ ] **Archive the four old GitHub repositories** read-only once every app has deployed from
  propria. They are the rollback path until then.
  - _Live check 2026-11-09:_ OPEN: gh isArchived=true for Legal-Workspace, Consignatio, probata. Fourth repo unidentified (Vestigia, Legal-desktop, FL-MCP not found under Cursedpotential).

### From: 2026-09-26 23:20 – 2026-09-27 01:00 EDT — Homepage portal declared in git and rebuilt (portal lane)

- [ ] **Owner decision — the portal editor** (`portal-editor`, code-server on `/data/dashboards`,
  `portal-edit.tilapia-skilift.ts.net`): after the cutover it edits a host copy the portal no
  longer reads. Keep it, repoint it at a repository checkout, or retire it. Its tile says so.


### From: 2026-09-27 00:37–00:57 EDT — lakehouse published: the catalog on B2 as Parquet

- [ ] **Evidence.dev (Probata 09-27 #4)** reads `LATEST` and then the dated folder. It needs a read-only S3 key; whether `B2_KEY_ID` is read-only was not checked. The DuckDB httpfs read itself has not run anywhere yet.

### From: Still open on this surface

- [ ] `GET /api/tools` returns HTTP 200 with an empty array.
  - _Live check 2026-11-09:_ PARTIAL: Workbench /api/tools returns 200 with one entry {atomic-tools} carrying error: ContextForge HTTP 401 invalid auth. Not empty array, but tool unusable. Workbench Coolify app is exited:unhealthy.

- [ ] `GET /api/monitored-actions/capabilities` returns 404; no such backend route exists.
      Both are Docstore `note:probata_function_access_broken_20260912`, still active.
  - _Live check 2026-11-09:_ OPEN: /api/monitored-actions/capabilities returns 404 {"detail":"Not Found"}.

- [ ] No shared package across 40 frontend apps (14 TypeScript, 12 React, 13 Vite
      versions). `design-contract` is canonical by owner decision 2026-09-24 and has zero
      consumers. Audit: `modules/Probata/probata/docs/probata-surface-buildkit/STACK.md`.

### From: 2026-09-27 02:15–02:25 EDT — portal cutover done; LibreChat owner account created

- [ ] **Tailnet must not hit Authentik on `*.int` hostnames** (owner 2026-09-26 23:08 EDT; "there
  was supposed to be a patch"). The agent dispatch for this was refused by this session's auto-mode
  classifier ("Security Weaken") — it needs the owner's explicit go-ahead or a permission rule.
  - _Unclear (2026-10-02 triage):_ line 3077 forward-auth label fix on 4 apps and 3279 domain-wide provider covers *.int hosts, but no entry says tailnet bypass of Authentik on *.int was delivered

### From: 2026-09-27 10:25 EDT — Docstore memory writes fixed, errors report their reason, write schema documented (owner 10:01 EDT)

- [ ] **Open:** `release_api.invoke` still maps a plain `ValueError` to 409 for upgrade, adr, knowledge and sources. It needs a per-operation audit to split 409 from 422.

- [ ] **Owner call:** the root `plugins/docstore/` is a stale 0.6.3 snapshot that still documents raw `fn::remember` with a `probata` scope. (A) quarantine it, (B) replace it with the canonical tree, or (C) leave it.

### From: 2026-09-27 11:15 EDT — Probata Workbench: decision-free fixes built, deployed, six-step audit 6/6

- [ ] DF-33 (Intake lane): `/api/intake/discovery/unit-lookup` answers 503 and every Intake search mode reports false.
  - _Live check 2026-11-09:_ NO-ACCESS: Platform API (ovh-app 100.72.169.40:9071) answered 403 "Untrusted proxy" for unit-lookup; cannot reach intended route or params.

- [ ] DF-34: Review calls `/api/monitored-actions/capabilities`, which has no route (404). It is part of DF-13 and OD-04.

### From: 2026-09-28 04:01 EDT — Family Law Toolkit sources: R2 → B2 and a B2 → Surreal sync (plan; nothing moved)

- [ ] **Phase 1 done; Phase 2 waits on the owner's sign-off** (owner 04:01 "Everything needs to be migrated to B2. R2
  is being retired … synced with the canonical source … in Surreal … updated on change"). Plan and numbers:
  `docs/receipts/2026-09-28-fct-sources-r2-to-b2-plan.md`. Catalog load: `casebible/tools/fct_sources_inventory_20260928.{sh,sql}`
  → `si.si_fct_sources_inventory_20260928` (543 rows).
  - 143 files / 52,446,084 bytes, identical in R2, on the desktop and on ovh-files; none missing, none differing.
  - Store: the 193 `source` rows carry 0 sha256 values and 119 `r2_path` values that point at nothing; the 28
    PDFs have no store row. Decisions D1–D6 are in the plan's §7.

### From: 2026-09-28 05:25 EDT — Family Law Toolkit hosted: tailnet + Authentik, portal tiles, preview retired

- [ ] Unverified: the public route while logged out. The classifier refused the read-only probe.
  - _Live check 2026-11-09:_ NO-ACCESS: Item names no URL; could not identify the public family-court route to probe.

### From: 2026-09-28 05:45 EDT — plugin marketplace moved to `E:/AI_Workspace/plugins` (owner option A, 04:52 EDT)

- [ ] **Owner, after restarting every Claude session:** `python3 E:/AI_Workspace/plugins/tools/finish_move_20260928.py` — refuses while anything runs from the old folder or any file there is newer; then renames it to `~/.claude/local-plugins.pre-move-20260928` (quarantine), leaves a junction, and reinstalls the memsearch CLI from the fork's new path. Later: `--unlink` drops the junction.
  - _Unclear (2026-10-02 triage):_ quarantine folder ~/.claude/local-plugins.pre-move-20260928 does not exist but ~/.claude/local-plugins still does; AGENTS.md says marketplace moved 2026-09-28; no entry says the finish script ran

- [ ] `~/.claude/settings.json` path strings (Edit/Write permission, autoMode lines) go in the single owner command with the `propria-plugins` rename.
  - _Unclear (2026-10-02 triage):_ part of the same owner command as 3556; no entry confirms settings.json paths updated

### From: 2026-09-28 06:40 EDT — plugins: one folder per plugin for Claude Code and Codex; marketplace renamed `propria-plugins` (owner 04:53–04:54 EDT)

- [ ] **Owner call: the hyperfocus SessionStart hook fails in every Codex session.** `hyperfocus@hyperfocus-repo` (third-party) runs the bare path `${CLAUDE_PLUGIN_ROOT}/scripts/hyperfocus-hook.sh`; Codex runs hook commands through PowerShell, which hands a `.sh` file to the Windows file association, and this machine's `.sh` association (`shfile`) points at `C:\Users\matts\AppData\Local\hermes\git\bin\bash.exe`, which no longer exists. Codex also ignores the hook's `args`, so the script would get no `--root` and exit silently anyway. Proven 2026-10-02: one SessionStart hook fails per `codex exec`; with `-c plugins.hyperfocus@hyperfocus-repo.enabled=false` none fails. Options: fork it into propria-plugins with a Codex `commandWindows` (as memsearch does), or turn its Codex hook off. _(Claude Code · Opus 5.5 · 2026-10-02)_

### From: Found, not yet fixed

- [ ] Workbench `/api/tools` still `[]`: `settings.py:203` drops the only MCP entry (no
  `gateway`), and it is not pointed at ContextForge. `/api/monitored-actions` does not exist.
  - _Live check 2026-11-09:_ OPEN: Same evidence as 307: /api/tools not [] but entry errors with ContextForge 401; /api/monitored-actions/capabilities 404.

- [ ] MCP Inspector never deployed. coolify-write queue: summary-only `list_applications` /
  `list_deployments_for_app`, `get_deployment` error filter, services in `check_port_collision`,
  host port-owner operation.

### From: 2026-09-28 07:30 EDT — plugin best-practice audit (Claude Code + Codex), Codex-only plugins joined `propria-plugins` (owner 04:57 EDT)

- [ ] **Owner calls** (details in the audit doc): skill `name` ≠ folder in 130 skills (two ids per skill across harnesses); 12 commands Codex cannot migrate (`$ARGUMENTS`); hooks call `C:/Users/matts/.local/bin/python3.exe`; 10 SKILL.md bodies over 500 lines; 5 family-court agent names with spaces; Codex skill-metadata budget (~29k chars of descriptions vs ~8k); Codex memsearch hooks from the upstream clone.

- [ ] **Owner:** re-trust the changed claude-never-forgets hooks in Codex (hook text changed, so its trusted hash no longer matches).

- [ ] Docstore ADR-0096 still names `~/.claude/local-plugins` and `casebible-local`; amend it through `docstore_adr`.
  - _Live check 2026-11-09:_ NO-ACCESS: Docstore search (infra, adr) did not return ADR-0096; cannot read its text. Unverified.

### From: 2026-09-30 07:30 – 09:50 EDT — everything through ContextForge (option A), context-mode, Morph, and the `surrealdb` plugin (owner orders 09-29 08:42, 09-30 08:20 and 08:23)

- [ ] **Owner:** set the `MORPH_API_KEY` user variable, or tell this session to copy the key out of `~/.claude.json.bak-2026-07-31-repowire`.

- [ ] **Owner decision:** tools for surreal-intake. A: leave it without (default; Intake is isolated on purpose). B: add the allow-list to its compose and a ContextForge gateway with its runtime user.

- [ ] **Owner:** remove the two switched-off ContextForge entries (gateway `ctl`, server `propria-docstore-retired-8172`).
  - _Live check 2026-11-09:_ NO-ACCESS: ContextForge /health 200 but no admin listing access without auth.

### From: 2026-09-30 15:50–16:40 EDT — Case Bible: what to grab, from the catalog alone (owner 15:52)

- [ ] **Restore the correct versions of four Drafts action-group backups after unit/date/version comparison.** October 6 full-body checks: all four quarantined versions decompress as zlib JSON with 18 action objects and native date/UUID fields; old alternatives were not proved intact (three strict Zstandard frame checks fail; one remains unvalidated text). Preserve all variants; do not prefer a signature-only alternative. Exact placement and complete-unit validation remain open. All 324 historical restores are reconciled; no 1,126-file gap exists. Proof: [2026-10-06 assessment](receipts/2026-10-06-original-metadata-restoration-assessment.md). Byline: Codex · GPT-6 · 2026-10-06.

- [ ] Google file `Google Data Export Archive Contents (0015A63D).html`: owner answered "yes" to "re-export or drop"; which one is still open.

### From: 2026-09-30 22:21–23:10 EDT — is every vault file what it claims to be? (owner 22:21)

- [ ] `onedrive/Pictures` provenance: find the OneDrive listing those 41,801 files came from and load it as occurrences (catalog first; no new OneDrive read unless no listing exists).
  - _Unclear (2026-10-02 triage):_ VPS onedrive-pictures/pictures.lsjson (42 MB, 2026-10-01) exists, but no line shows it loaded as catalog occurrences

- [ ] Decide the disk-image work files and the ISO: keep as artifacts, outside evidence selection.


### From: 2026-10-02 02:54–03:46 EDT — Coolify: long builds, the 4.3.23 upgrade, SSH sharing back on (owner 02:54 "a", 03:41)

- [ ] coolify-realtime still 1.0.16 (compose names a newer one); bring it in line with the next Coolify restart.
  - _Live check 2026-11-09:_ NO-ACCESS: No coolify-realtime container found on ion-control (docker ps -a shows coolify 4.6.0, sentinel, db, redis, proxy); compose file unreadable (permission denied).

### From: 2026-10-02 07:44–08:35 EDT — Devbox redeployed through Coolify; step 1 of P-1 verified live

- [ ] **Owner:** sign Claude Code in at `http://100.91.190.107:7681` (tailnet): `claude` opens, then `/login` with the Max subscription.

### From: 2026-10-02 04:15 EDT – ongoing — casevault catalogued; messaging sources placed in their casevault home (owner 03:54)

- [ ] Owner sign-off on the copy list (10 SMS XML, 10 call logs, 2 Facebook exports of the owner–Katrina thread with 536 attachment files; ~11.7 GB), device slugs, Facebook export ids, and which Google Voice Takeout tree.
  - _Unclear (2026-10-02 triage):_ Placement tooling built and SMS backups copied into casevault 12:36Z (line 3965) but no line records the owner's sign-off on this copy list

### From: 2026-10-02 08:15 EDT – ongoing — owner's messages into Probata through Proffer (continuation of the overnight import)

- [ ] **Owner:** add 8102594380 as a confirmed phone of Matthew S. Salem ("Matt's current number", owner 08:40). The agent's write through the case-identity API was refused by the session's auto-mode classifier. Do it on the Workbench case identity page, or allow the write.
- [ ] **Same-device duplicate removal:** `message_dedupe_workflow` is written, not committed (parent session commits it, applies `probata/scripts/2026-10-02-message-dedupe.sql` as platform_dba, deploys). Then a dry run without `expected_copies`, owner review of its plan count, and the live run with the same `dedupe_id` and that count. Run the dry run while no import is committing (its deletes hold the projection validator's lock per step).

### From: 2026-10-02 08:45–09:25 EDT — probata-db: `casebible` gets its own login, `ai` password rotated (owner option A, 08:49); Docstore follows the Vestigia rename

- [ ] Confirm the 2026-10-03 08:15 UTC nightly build of `propria-docstore` succeeds with the new COPY path.

### From: 2026-10-02 08:38–09:00 EDT — automatic pre-deploy guard in coolify-write (owner 08:38, auto-guard A)

- [ ] The installed plugin copies follow the shared checkout `E:/AI_Workspace/plugins`. It still holds another session's uncommitted `github_app_webhook` work, so it trails `origin/main` until that session rebases.

### From: 2026-10-02 08:39–10:30 EDT — Kasm Workspaces CE live on ovh-files (P-1 steps 2–4, 6; owner GO 08:39)

- [ ] **ContextForge:** raise the `coolify-write` gateway's tool timeout above about 60 s, so guarded deploys report their real result.

- [ ] **Owner:** rotate the Kasm `admin@kasm.local` password. My `pgrep -af` printed it from the installer's argv into the transcript (transcript only, not git).

- [ ] Corpus read-only mounts: the owner names the paths.

### From: 2026-10-02 12:46–13:12 EDT — probata-db: every caller has its own login; `ai` refuses network logins (owner 12:46)

- [ ] 49 refusals on `context.activity_execution` (12:48–13:30 UTC) came from a login the old log lines do not name; the engine's own code only reads and inserts there, which `platform_runtime` may do. A repeat now names the login.

- [ ] Something tries to log in as `postgres` (no such role), 10 times today. The next attempt names its address.

- [ ] llm-probe answered one request with 500 after the restart (`AdminShutdown` from a pooled connection the restart closed); later requests are 200. Its pool does not check connections before use, so every database restart costs one failed request per pooled connection.

### From: 2026-10-02 12:00–16:30 EDT — scrambled files in the vault: survey, twins, quarantine list (owner 14:41 "Quarantine the messed-up files")

- [ ] Look for the 949 no-twin files elsewhere (export zips, D:/F:, Drive, OneDrive) by sha1 and name.

### From: 2026-10-02 12:00–17:00 EDT — HTML parsing tool for Facebook and other files (owner 11:59 "We need an HTML parsing tool", 12:00 "find the best one")

- [ ] iMessage HTML export (messages inside a JavaScript string) needs its own template (sibling: Case Bible `elt_imessage_html_v3`).

- [ ] Routing a Proffer run to a Python HTML tool needs a fourth execution path; an owner decision, not built.

### From: 2026-10-02 19:00–19:55 EDT — catalog registry, whole-bucket listings, R2 nothing-lost proof

- [ ] **R2 nothing-lost proof:** load the R2 listings (`/data/consignatio/listings/r2-all-20261002/`, running) into `si.si_bucket_objects`; match each R2 object to B2 by hash (R2 MD5 = a B2 content MD5 with B2 SHA-1, or SHA-1 from `casebible-r2-hasher` for the rest); deliver three lists (safe / missing / deliberately excluded) for owner sign-off before R2 is released.
- [ ] 33 registry rows are `unknown` status (mostly `inventory.*`, `llm_eval.*`, `media.*`, `knowledge.*`): classify.
- [ ] **Locate the one F scan candidate logged skip_missing:** count reconciliation is complete: 9,207 scan candidates, 9,206 unique successful moves. The missing move is the 1,664,871-byte IMG_5605.PNG under Disk Drill/Takeout/Google Photos/Fuck man followed by U+F028. Its present source/quarantine location remains unproven; do not count it as moved. [Exact receipt reconciliation](receipts/d-proof-investigation-20261006.md). _Codex · GPT-6 · 2026-10-06._

### From: 2026-10-02 20:30–21:45 EDT — toolbox, contacts, extraction, Surreal, workers (Claude Code · Opus 5.5)

- [ ] **Contacts import (`contacts_import_workflow`, live on proffer-worker 16ae62b6): fix, then dry run again.** Dry run `contacts-import-20261002-dry1`: 269 contact files, 6,155 contacts, 514 people, 970 numbers. It failed at the people step: grouping by shared number chained into one person over the 20-identifier limit. Also 6 of Matt's Google contact CSVs failed to fetch (spaces/parentheses in their keys), and contacts inside Takeout ZIPs are not listed. Fix in progress (agent `workbench-imported-mobile`, worktree `contacts-fix-20261002`). Owner goal: no non-aliased numbers from his or Katrina's backups.
- [ ] **Extract + Send to Surreal (owner 20:54–21:04):** conversation checkboxes on desktop and mobile. "Send to Surreal" writes the selection to surreal-case. "Extract" asks which extractors to use (one or several) and shows results by extractor, read-only on mobile. Extraction also starts automatically after an import is accepted. Only Go + kimi-k3 exists today; LangExtract, Semantica and CocoIndex are being added as selectable Activities (agent `extract-and-surreal`).
- [ ] **Cloudflare Workers (owner 20:50):** format sniffing (30,048 `.txt` and 9,308 `.html` AI-chat candidates), ZIP member listing (61 AI-chat ZIPs, 7.46 GB) and B2 hash backfill, each called from a Temporal Activity and writing to the catalog (agent `cf-workers-catalog`). An R2→B2 copy Worker comes after the missing-from-B2 list. Owner to decide keep/remove for the stale Workers `r2-explorer-template`, `bitter-bonus-00c1` and `casebible-sha256-backfill` once the caller check reports.
- [ ] **Owner choices from the tool registration:** where the neural chunkers run (tool-runtime with a model stack, or through temporal-worker); the XML sanitizer v2's home (move the SQL into Probata, or mount it).
- [ ] **Docstring back-fill:** 41 legacy tools still have a typed `description=` (`LEGACY_EXPLICIT_DESCRIPTION` in `probata/tests/test_tool_descriptions_from_docstrings.py`). The owner's rule (root `AGENTS.md`, 20:44): docs come from docstrings going forward, with the back-fill done later as its own task.

### From: 2026-10-04 Family Court recovery preservation

- [ ] Register the 15 exact-version preserved ZIP originals through a tracked metadata-only recovery catalog adapter, with independent catalog readback and explicit projection status. Separate ledger/view design awaits owner confirmation; preserve the September 20 global generation. See LOG.md, 2026-10-04 18:21 EDT. Byline: Codex, 2026-10-04.

### From: 2026-10-11 — catalog pointer repair and recovered retention history

- [ ] **Source-bound review after completed metadata repair:** review 1,293 keyed occurrence records (1,287 missing historical hash linkage; six without a current hash/size match), 36 archive-member hash lookups, ten absent recorded placement destinations with current candidates and 69 split-package review signals. Preserve all 608 unit IDs, 128,834 memberships, 219 parent links and 606 placement facts. Native acquisition/package completeness is unverified. Detailed worklists and proof: [receipt](receipts/2026-10-11-catalog-pointer-repair.md). _Codex · GPT-6 · 2026-10-11; LOG.md: catalog pointer repair and recovered retention history._

- [ ] **Reader/deployment and Super Index acceptance:** the installed catalog reader passed read-only acceptance with explicit current-host overrides; confirm default connection routing and all app/Go/static-path readers, full schema/writer readiness, published lake generation and whole-estate image/semantic search coverage before claiming application/search restoration. No app index rebuild or deployment was performed. Keep personal whole-estate inventory separate from selected Intake enrollment. Retire/supersede the stale August indexed summary that rejects carved filenames through the governed documentation/index workflow; current direct owner policy and receipt are captured, but capture did not reindex. _Codex · GPT-6 · 2026-10-11; LOG.md: catalog pointer repair and recovered retention history._ HEIC source inspection confirms inventory-only image selection, an FFmpeg attachment derivative path requiring live acceptance, and no verified platform HEIC viewing/visual search. See [the current receipt](receipts/2026-10-11-maps-package-repair-and-payload-verification.md) and its source-pinned support assessment.

### 2026-10-11 — current package repair authority and remaining payload checks

- [ ] **Register and independently read back the saved PDF/Takeout receipt through governed Docstore when its native revision route is restored.** Current capture/revision-state calls reject Dedicated native Docstore endpoint must be credential-free HTTPS, while ordinary API/store health is up. Local source/body SHA256 is 7219f458beebdb0a55dc937c2152f7f885d98d57229cca2f1a7e2d22dabd4d4b; pending key document:pdf_takeout_verification_20261011. Read current generation before retrying; use governed capture/get, no raw database write or indexing. DOCSTORE-REGISTRATION.json in the output folder binds the exact pending receipt. _Codex · GPT-6 · 2026-10-11; same LOG section._

### From: 2026-10-26 — SuperIndex and search-plugin check (Claude Code · Opus 5.5)

- [ ] **`GET :8765/index/cycles` returns 500:** `PermissionError` reading `/var/lib/superindex/output/cycles/superindex-accuracy-20261015/chain-deployment-receipt.json`. Fix `ledger.read_stage_receipts` to report an unreadable receipt instead of failing the whole route, and correct that file's ownership.
- [ ] **ovh-files `/data` is 97% full (467G of 492G, 20G free) and swap is 8.0G of 8.0G used** (2026-10-26). Not the cause of this report, but the next likely outage.
- [ ] **SuperIndex worker has no runtime healthcheck**, so Coolify reports the app `running:unknown`; add one to `deploy/superindex.compose.yml` (the API service has one).

### From: 2026-10-31 — Workbench failure analysis and cloud handoff (Claude Code · Opus 5.5)

- [ ] **High — identity without tokens.** The plan takes identity from the signed-in user, but the Go worker has none. Define worker identity; start moves only from a signed-in action, with tailnet limits and an audit log. _(Restored 2026-11-09: it had been closed on the strength of an AGENTS.md "no service-to-service tokens" rule that Matt says he never made; that rule is removed.)_

Basis: design documents on `origin/main` `35140b6ed` and `origin/claude/charming-keller-5cs88s` (plan, ADR-0101, handoffs, cut sheet). No code or live system was tested; host figures are from 2026-10-26.

**Verify when the cloud agent reports back (session on `claude/charming-keller-5cs88s`).** The owner said on 2026-10-31 that the first three items go to it. The other two were drafted for it in this chat; confirm whether they were sent.

- [ ] **Given to cloud — Dev mode.** `77ebfd81d` still sends the operating mode so Dev reaches a blocker, and the cut sheet still says "Dev blocks changes: one check", but Dev mode is removed (owner 2026-10-31). Verify the code and cut sheet no longer keep it.
- [ ] **Drafted for cloud — PostgreSQL / SurrealDB boundary (owner decision 2026-10-31).** PostgreSQL holds the records about the work: what a unit, container or package is, its members, marks, pinned B2 versions, processing runs, status and receipts, including move receipts. SurrealDB holds the actual data: native and normalized records, attachments, chunks, search data, corrections and extracted results. Originals stay in B2; manifests stay next to them. Verify the cut sheet's move receipts, `context_unit_catalog`, `container_catalog`, `unit_catalog`, the Dremio adapter and SurrealDB verification records conform. Whether corrections are data or records follows D4 for now; the owner may change it.
- [ ] **Drafted for cloud — crash safety, first part (do now).** Temporal owns recovery between the two stores, with no separate reconciliation system. SurrealDB record IDs derive from unit, source version, generation and record position; the PostgreSQL receipt is written in the workflow's final Activity. Verify both.

**Queued for later**

- [ ] **Crash safety, second part.** On permanent failure, record `failed` in PostgreSQL and show the partial generation as incomplete; a rerun replaces it. Live test: kill the worker mid-write on a real package, then confirm matching counts, no duplicates and one finished receipt. Until this passes, treat processed data as disposable and enter no corrections you intend to keep.

**Open failure modes from the analysis**

- [ ] **Critical — `/data` disk.** 97% full with swap full on 2026-10-26, and cap removal plus SurrealFS attachments add more. Estimate per package, stop before full, alert at 85% and 95%, free or grow space first.
- [ ] **High — vault move can split a package.** The per-file design can stop midway despite "moves only whole". Proposed: copy and verify every file, then delete; resume from a saved receipt.
- [ ] **High — merged backend blast radius.** One process serves everything. Isolate failures by route, keep heavy work in workers, keep one-step redeploy of the last good image.
- [ ] **High — late locators.** P0 processes files but positions arrive in P1, forcing reprocessing. Capture them in P0.
- [ ] **High — duplicate-message links.** Keep links reversible with a confidence and reason, and send uncertain ones for review.
- [ ] **High — inferred timezones.** Always keep the raw time, and store inferred values with their basis.
- [ ] **Medium — open workflows.** Drain or finish open runs before deleting `ProcessUnitWorkflow`; show unlimited retries as "still retrying".
- [ ] **Medium — unproven dependencies.** No LiteLLM app appeared on the 2026-10-26 list, Brain has search timeouts, and Retab and Extend are unidentified. Prove each with a real request before removing the old route.
- [ ] **Medium — donor sprawl.** Prove one thin end-to-end path before polishing surfaces.
- [ ] **Analysis gaps.** Recovery times are not estimated, existing monitoring is unknown, and the no-token and Move delete risks need a threat model.

**Cloud status as reported (relayed by the owner 2026-10-31; not verified here)**

- [ ] **Verify the Probata Platform API agent's report.** It reports two unmerged commits with no newly failing tests: nothing built at import (Weaviate or a missing file can't stop startup); internal tokens and Dev mode removed; chunk writes no longer blocked on a call to the starter; size caps removed; Agno replaced by one LiteLLM client, with Chonkie no longer depending on Agno; DuckDB 2.0; evidence-search Weaviate code removed, so evidence search returns "not enabled"; Superindex-style search legs and the chunk index kept. Go, Intake, and Workbench API plus web agents were still running.
- [ ] **Verify its two items left for the fold step.** Delete `POST /v1/ingest` (the broken evidence custody path) together with the Workbench API promote and runs callers that still use it, and drop the Workbench screen reads of removed data (Weaviate keys on the schema view and health).


### From: 2026-11-01 — ContextForge v1.1.0 (Claude Code · Opus 5.5)

- [ ] **Re-apply the tailnet patch on every ContextForge upgrade.** v1.1.0 blocks `100.64.0.0/10` in code with no setting. `patch_allow_tailnet.py` removes that check and stops the image build if the check has changed. Consider raising it upstream as a setting request.


### From: 2026-11-04 — environment setup scripts (Claude Code · Opus 5.5)

- [ ] **Docling's model work on a hosted Granite model.** The owner believes IBM Granite (docling's document model) is now offered on Ollama Cloud. Check that, then point docling's VLM pipeline at the hosted endpoint. The desktop runs `docling-slim` without torch (owner 2026-11-04: no models on the desktop; CPU models on the VPS only if they don't strain it, hosted services preferred).
- [ ] **Geo Data: following a review finding does not select a record.** Clicking a row in the Review tab opens its day on the map, but the "Selected" panel stays on its prompt: recording-gap findings carry no path or activity (they have `before` and `after`), and for path findings the selection is not shown either (seen live 2026-11-10 with the first finding, a recording gap). Repair on the next pass with other Geo work (owner 2026-11-10 14:58): select the path or activity when there is one, otherwise the event before the gap, and show the finding's own details (rule, times, detail) in the panel. Code: `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/geo-module.tsx` (Follow, Inspector); check with `scripts/devbox-geo-ui-check.mjs`. _Claude Code · Fable 5.2 · 2026-11-10_
- Platform API startup hangs on a FUSE mount (found 2026-11-11 21:50 EST, Claude Code · Opus 5.5): after the 21:41 redeploy the Workbench answered 502 for about 10 minutes. uvicorn printed nothing and sat in `request_wait_answer` (a FUSE call) before startup completed on its own at about 21:53; at the same time `ls /mnt/b2-vault-v1/*` on ovh-app timed out after 8 s while `/mnt/b2-casevault` answered. Something in app import or startup touches a mount synchronously; find it and make it lazy or bounded so a slow mount never takes the whole Workbench down.

### From: 2026-11-12 — Geo Data redesign rev 3 (Claude Code · Opus 5.5)

- [ ] **Reitti on the owner's desktop, maybe later (owner 2026-11-12 10:24).** Reitti (github.com/dedicatedcode/reitti, AGPL-3.0, Java with PostGIS and Redis, imports Google Timeline exports) is not deployed; its layout was copied into the Geo Data page instead. If he wants it: it needs his ruling on PostGIS for geo data (his 2026-11-10 rule is SurrealDB only) and on where it runs. Owner 2026-11-12 13:00: "Later".
- [ ] **Deploy SurrealFS properly (owner, 2026-11-12 13:00).** It has to project the documents into the same folders and be viewable like a file system by anybody. It no longer blocks GPS reports (owner 15:47: saved runs in SurrealDB now); saved reports should appear in it once it is deployed. Nothing was done on this in the GPS session; check the root `AGENTS.md` storage section (2026-11-11) and which session owns SurrealFS before starting.
- [ ] **GPS Location Data: saved views (owner, 2026-11-12 13:00: "Yes saved views").** Not built. Where a saved view is kept is not decided.
- [ ] **GPS Location Data: court presentation switch contents.** The owner will check them later (2026-11-12 13:00); the list is in the design notes, section 4.
- [ ] **GPS Location Data reports: what is still not built (state 2026-11-12 16:50).** Reports are templates (`report_def`) and saved runs (`report_run`, `report_section`) in the geo graph database, rendered as Markdown and an HTML page (owner 15:47); 18 of 31 templates run at least one section. Not built: Day types (clustering); place dossier, proximity across record types and period comparison (each needs an input the report form lacks: a place, an address with a radius, a second date range); internal consistency beyond points away from a visit; daily rundown, daily book, weekly and monthly summaries; trips at unusual hours and longest trips; duplicates and the effect of noise on totals; the five court templates (waiting for the owner's check of the court switch); the full data package. Engine gaps: no server-made Typst PDF with metadata and attached files; no charts or maps in a report; the Sections, Include, Layout and Court options are shown disabled; a service restart cuts off a run in progress (it then shows as interrupted). Design: `modules/vestigia-geodata_processor/vestigia/docs/design/2026-11-11-reports-and-analysis.md`.
- [ ] **Four activities are in the raw tables but not in the geo graph** (no activity type; segment index 2106, 13790, 14618, 18567 of export 6df477c7…). Add them to `analysis/geo2` so the graph holds all 6,379. Found 2026-11-12 23:40.
- [ ] **Merge the two geo databases into one (owner 2026-11-13 03:21 "DO IT"), then load Matt's 55 MB export.** Plan and runbook: `modules/vestigia-geodata_processor/vestigia/docs/plans/2026-11-13-one-geo-database.md`. First step: make the graph hold more than one export and person (today it assumes one). Open for the owner: the database name, getting export files onto the server, retiring `analysis/geo`. The new tables screen, the flat raw view (export order and time order, activities split, path times from points), paging, per-coordinate and per-address links, and report charts follow the merge.
- [ ] **32 Google place IDs have no details; blocked on a working Google Maps key (owner 2026-11-13 03:33: resolve them with Google).** 4 are the trip-memory destinations (never asked), 28 are in the old cache as empty; 367 visits sit at those 28. Of 647 place IDs in her records, 615 have details. Both Google keys on file answer "API key not valid" (`GOOGLE_API_KEY` in `~/.secrets/probata.env`, `GOOGLE_KEY` in `~/.secrets/traceiq-corpus-keys-2026-07-24.txt`; tried Places API (New) and the older Place Details endpoint, one call each, 03:40). Needs a Google Cloud key with the Places API enabled, saved as `GOOGLE_MAPS_API_KEY` in `~/.secrets/traceiq-providers.env`. The lookup script is written (one call per ID, whole responses kept, upserts `place` in the graph).
- [ ] **GPS Tables tab: check on the rendered page** (deployed 2026-11-13 02:24, checked only by build and served code): the five tick-boxes, a row click opening the day's map, details and path points, and Ctrl+C on a cell range.
- [ ] **Residence label for places (parked by the owner 2026-11-13 01:39).** Owner's rule: a verifiable address of a house or building that is not a business is a residence; a point in the road or an unverifiable address is not. Radar's stored answers have no residential/commercial field; find where Radar shows it (owner remembers an indication) and settle the distance cut-off.
- [ ] **Second device: owner to check the intermixed-path read against a day he knows**, and set its thresholds (100 m, 3 alternations).
- [ ] **Home between 2024-02-18 and 2024-07-07 is not recorded** (`lived_at`), so nights in that span count as away. Owner to give the address; then re-run `fn::build_visited` for that span.

## Merged 2026-11-12 from memory/TODO-propria-5c.md

_Source: `memory/TODO-propria-5c.md`, dated 2026-11-04 by Matt's propria-5c lane list; items kept as written, not re-verified on 2026-11-12. The devbox rebuild item was skipped as a duplicate of the earlier devbox entry; other overlaps with the Studio, Keycloak and Unity sections above may remain. Lane session IDs and the PLAN.html reference are from the source: `docs/planning/container-studio-20261104/PLAN.html`._

**Building now (2026-11-04; verify live before calling done)**
- [ ] CS: Discovery shows scan results in place (containers, members tree, packages, findings); remove promo text.
- [ ] CS: detection: Facebook gave 0 packages and a wrong anchor; .claude was labelled Snapchat. Test real phone/FB/Snapchat/Takeout/AI_Chats.
- [ ] CS: file tree instead of dropdown; scan any folder; drop the slow /* startup.
- [ ] CS: remove Settings safety panel and the wrong "PostgreSQL canonical" wording.
- [ ] CS: C2 (si catalog-first proposals, reassembly), C4 (Accept).
- [ ] BE: CP, one Probata backend (Platform API absorbs Workbench API + intake/context routers, SDK 3.0, repo-root build, SBV + /surrealfs-dav repoints).
- [ ] D9: /api/studio mount + D10 live-query channel (+ read-only vault mount on ovh-app).
- [ ] CC: Catalog (Dremio) mode in the Sources card.
- [ ] After D9: retire standalone container-studio app (ftymihy3tthduonpwxsfere7) and tailscale serve :8767.
- [ ] Then C5 (copy -> hash verify -> delete original; NO extra copy), C6, C7, C8.

**propria-5c operations**
- [ ] Verify /sources redirect + Sources card = Container Studio after owner hard-reload (deploy y7opfrlczqrbyt0it9xri1qf).
- [ ] After the devbox rebuild (tracked above): delete the old 24 GB image and ~/.cache.
- [ ] ovh-app: verify devbox-rescued 19 GB upload done, delete local copy + /root/propria/to_be_deleted.
- [ ] Remove 3 glances services (approved).
- [ ] LiteLLM errors; probata-tool-runtime unhealthy; temporal-workers-consolidated exited; delete surreal-docs.
- [ ] Superindex search "doesn't work": verify and fix.
- [ ] Workbench 403 "Untrusted proxy" from servers.
- [ ] Stale tailscale serve entries on ovh-files (attu, fileflows...).
- [ ] Host services into Coolify: rclone-openlist, coolify-tailnet-forward, KASM rclone mount.
- [ ] Check OpenObserve stack dashboards in the UI.
- [ ] SuperIndex chat: confirm it got the casebible-pg go-ahead (in HANDOVER file).

**Waiting on owner (2026-11-04)**
- [ ] Memsearch: one shared store everyone writes to (plan given; "let me think").
- [ ] Code-search usage skill for existing CCC indexes.
- [ ] Restore drill target for surreal-case backups.
- [ ] b2native-full key on ovh-files; probata-db/casebible-pg merge; si snapshot tables.
- [ ] Later: red/green test; home page stack tiles; retire worktrees.

## 2026-11-13
> _Byline: Claude Code · Opus 5.5 · 2026-11-13_

- [ ] **CocoIndex v1 migration, later today** (Matt, 11:37-11:39 EST: "need to migrate to v1 also today, later tho"; "yes coci"). Wait until the desktop is less loaded ("we are taxing the pc. maybe later"). The `ccc` daemon restarted 11:38 (PID 28120) and is left running (Matt 11:41 "if it running let it go"); the CLI's `ccc index` call timed out waiting for it.

## Merged 2026-11-12 from Intake/backend/docs/MASTER-TODO.md (triaged)

_Source: the Sept 9-12 phase plan (about 187 open items), triaged 2026-11-12 against current truth. 91 open rows collapse into the clusters below; 78 obsolete, 13 duplicates of lines above and 41 done are not copied. Every row's class and reason is in `docs/receipts/2026-11-12-master-todo-triage.md`. Wording updated to current stores (SurrealDB, Unity Catalog, Container Studio, Temporal, LiteLLM). Claude Code · Sonnet · 2026-11-12._

- [ ] **A. Occurrence and provenance checks.** Verify context ingestion keeps every occurrence with provenance, shows unsupported/empty/broken/unhydrated entries as metadata without hydrating them, persists route evidence, and never drops a file silently; every record carries provenance. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (L6, L7, P2-005, DONE-003).
- [ ] **B. Selection-aware organizing in Container Studio/Workbench.** Verify find, group, compare, decide, move and the selection-aware copilot (LiteLLM) against real files with Matt. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (L8, L33).
- [ ] **C. Multimodal capability status.** Track OCR, STT, video and SLM extraction by actual implementation and live verification. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (L9).
- [ ] **D. Identities, relationships, overlays.** Stable IDs for container, package and derived work (check the `ctr_` scheme), a fixed relationship vocabulary (byte_identical_copy, corroborates, alternate_representation, derived_from, near_duplicate_candidate, containment, membership, origin, mention, temporal) as SurrealDB edges, and separate imported / machine-proposed / human-overlay values. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (L97, P0-002, P0-004, P0-006, P6-003, P6-004).
- [ ] **E. Vector-space identity and embedding choice.** Record model, dimension, normalization and input digest per vector set; a new model or dimension makes a new versioned set, switched only after validation. Decide the re-embed model (text and image-capable). Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P0-007, P5-008, P8-005, H-003, H-004).
- [ ] **F. Search provenance and rebuild.** Hybrid platform search with filters, score components, matched unit, occurrences and derived-work labels; results open at the exact locator; search spans text, sessions, PDFs, images, audio, video; the index rebuilds from originals with count/ID reconciliation. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P0-008, P5-006, P5-007, P5-009, P12-002, DONE-007).
- [ ] **G. Graph neighborhood and expansion API** in SurrealDB (sessions, units, corroboration, derived works, timelines). Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (L100, P6-008).
- [ ] **H. SurrealQL hygiene.** Bind parameters, never interpolate; add indexes only after measured query plans. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P6-005, P6-006).
- [ ] **I. Operations visibility.** Keep credentials and signed URLs out of logs; honest run totals; structured logs with correlation IDs; health/readiness that separates service, source, provider and store; metrics; visible errors, partials, dead letters and cost. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P1-010, P1-011, P12-006, P12-007, P12-008, DONE-008).
- [ ] **J. Container Studio detectors and sidecars.** Metadata-first, signature-based and bounded-archive detection; Takeout, ChatGPT, iMessage, repository, archive and mailbox detectors (the Facebook failure is already listed above); JSON/JSONL/CSV export recognition; package-aware sidecar resolver that keeps unmatched and conflicting sidecars. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P2-001 to P2-003, P2-008 to P2-015, P3-007).
- [ ] **K. Dedup as relationships only.** Perceptual image and media fingerprints beside raw-byte hashes, a relationship classifier with independent-origin override, and no automatic removal of corroborating, alternate or derived copies. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P2-017, P2-018, P8-002, DONE-004).
- [ ] **L. Extraction (Brain).** Structured metadata, decision extraction with message citations, validated and repaired LLM output, derived works stored apart from originals with source spans. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P3-002, P3-004, P3-005, P3-009).
- [ ] **M. PDF and Docling.** PDF text/scan route detection, Docling document/JSON/markdown persistence, PARTIAL_SUCCESS treated as partial, typed extraction with page citations, page images only when needed, throughput/cost forecast before bulk PDF runs. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P7-001, P7-003 to P7-005, P7-008 to P7-010).
- [ ] **N. Image captions and faces.** Caption/classification proposals with model provenance. Photo face detection is wanted (Matt, 2026-11-12 15:34: "Photo face detection yes"); it is "supposed to be a helpful tool for me to find and identify and classify ppl" (15:46). The "biometric policy" HOLD gates (P8-009, H-008) are dropped (Matt, 15:46): an agent wrote them into the 2026-09 Intake plan, and they follow the context-first, no-gates rule like the removed ingestion gates. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P8-004, P8-008 to P8-010, H-008).
- [ ] **O. Audio and video.** Probe, timecoded transcription via LiteLLM, transcript/diarization/summary as derived works, resumable segmentation, video as audio track plus keyframe manifest. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P9-001 to P9-007).
- [ ] **P. Remote-source capture and OneDrive.** Source metadata capture and forensic package per `Intake/backend/docs/SOURCE-METADATA-CAPTURE-AND-FORENSIC-PACKAGE-SPEC.md` (census, selective capture, forensic package, completeness receipt, Intake UI, acceptance on a real item); OneDrive/SharePoint Graph adapter and account-type behavior. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P10-006 to P10-008, P10-010 to P10-015, H-007).
- [ ] **Q. Whole-package moves.** Packages move whole; if layout changes, write a complete reversible mapping. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P11-009).
- [ ] **R. Cost and acceptance thresholds.** Per-route budgets (bytes, pages, duration, tokens, calls, dollars), benchmark and forecast before every large run, and agreed thresholds for recall, extraction accuracy, partial rate, cost and lag. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P12-009, P12-010, H-010).
- [ ] **S. Dependency and parser-isolation review** for untrusted inputs. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P12-012).
- [ ] **U. Validate published Parquet snapshots.** DuckDB-validate each `inventory.parquet` and dated snapshot before treating it as current. Triage: `docs/receipts/2026-11-12-master-todo-triage.md` (P4-007).

## Server cleanup — next after the repo cleanup (Matt, 2026-11-12 12:57)

- [ ] **Coolify and server cleanup.** Found during the 2026-11-12 repo cleanup (`docs/planning/2026-11-12-repo-cleanup-proposal.md`):
  - `workbench` still builds from `deploy/workbench.yaml`, which was moved to `deploy/_retired/`; the app is exited/unhealthy.
  - The `superindex` app still runs although the Superindex is retired.
  - `family-court-console` is parked and unmaintained (`modules/family-court/`) and breaks on its next deploy.
  - `parser-activity-runtime` is exited/unhealthy.
  - `proffer-starter` still sets `PLATFORM_DEV_AUTH_BYPASS` although Dev mode was removed on 2026-10-31.
  - `librechat` is described as running behind Authentik and via Portkey (both being retired).
  - Also: server disks, stale volumes and anything kept on a server instead of B2.
  - Plan with counts and sizes before anything is stopped or removed.

## SurrealDB 4 cutover follow-ups (2026-11-13)

- Bring the SurrealDB routing docs in line: the `surrealdb` plugin's `surrealdb-deployments` skill, `deploy/exec.yaml` and other deploy comments, `docs/agents/data_model.md`.

## Reference leads (2026-11-13)

- Matt's links and files (Free Law Project tools, Jureeka citation regexes) are in `docs/references/README.md`; each row is a lead to evaluate.

## Workbench workflow review (Matt, 2026-11-22 19:07)

- Review written 2026-11-22 20:10 from live page text: `docs/planning/workbench-review-20261122/REVIEW.md` (7 ranked problems with options, nothing built). Still open: screenshots. Devbox headless Chrome loads and reads pages but every screenshot call hangs, even on a blank page (CDP `Page.captureScreenshot` and `--screenshot` both). The survey script is in `/tmp/wb-review-20261122/` in the devbox. Geo and Graph text also timed out.
- Right-side Agent Chat dock (Matt 19:06, option A) is committed (`1a3731289`, `33af3e703`) but not deployed and not seen in a browser.

## SMS package walkthrough (Matt, 2026-11-23 07:21 EST) — queued, no changes until his run-through ends

Matt, verbatim: "I'm gonna go ahead and just create this package with a generic name. Assume that it's correct. I need to be able to view. Inside of this file. I need to be able to see like the metadata. I mean it doesn't appear to have read anything. Detector should have seen how many messages there were, who was from the dates. Like it was supposed to detect things in here. It was supposed to read the file and then show me, let me see the file, the the preview features are gone and this white screen. Is shit. It's white on white. But I'm going to run through the don't change, don't push anything out yet new. I'm going to try and get all the way through the process as much as we can."

- [ ] Package view shows nothing read from the file: no metadata, no message count, no who, no date range (detector output for the SMS XML).
- [ ] Preview features are gone (file preview of the candidate/package).
- [ ] White-on-white screen in the Workbench.
- Hold: no code changes, pushes or deploys until Matt finishes walking the process (07:21).
- [ ] Approving "Adopt 1 package into a new container SMS-M_SALEM" (prop_b61a5ce54b6e6e7eb061ea30658cce04) fails: Matt approved 12:22:55Z; `container_studio_proposal_execute_step` aborted 5/5 attempts with "memory allocation of 30284505 bytes failed" at peak RSS ~256 MB under its 1024 MB cap (`modules/engine/studioproposal/activities.go:65`, steprunner limit=data = RLIMIT_DATA). The workflow is parked on a 24 h timer and the card shows "Being carried out". The cap counts reserved address space, not memory used. Fix and redeploy wait for Matt's go.
- [ ] ChatGPT package carried extra folder structure (Matt 07:26, verbatim: "This ChatGPT package. Carried over too much extra folder structure. It should have just been right at export that chat GPT slash 2 sort is extra unnecessary folder structure that didn't need to come."). The package shows as `chatgpt/_TO_SORT/export_2025-12-20_hash.zip` (decision dec_1d9f4b2696fb4f563f33c4402d769893, container ctr_b13dad3e16caf1f2af7e7d6d6632b8f1, run f0433962a21b). The package should sit at the export itself, without the `chatgpt/_TO_SORT/` source folders above it. Its metadata card shows 4 AI conversations and 217 messages.
- [ ] After Approve there's no next-step feedback (Matt 07:26, verbatim: "And once I selected Approve, now what there's. Back button, there's no continue button, there's no nothing. What happens now?"). The run had continued on its own (P1 approved 12:25:26Z, then chunk planning started), but the screen shows only Back.
- [ ] Workspace "Waiting on you · Metadata review · Waiting 6 d 11 h" points at the old 6-day run package-process-2137f485… (still Running at P1) for the same package. The new run package-process-efc6de69…f0433962a21b is past P1. The card should follow the current run, and the stale run should be cleared (Matt 07:27: "It still says it's in review status. Why?").
- [ ] "Run queue now" fails every time (12:27:42Z, 12:28:49Z, 12:30:56Z): `agent_queue_run_states_activity`: "PROFFER_AGENT_SUBJECT is not set on the proffer worker". No queued run ever starts. Processing → "Open processing" points at the never-started queued workflow package-process-e0d0b433…, so it shows "No execution is available" (Matt 07:31: "And nothing seems to actually be doing anything.").
- [ ] ChatGPT run package-process-efc6de69…f0433962a21b finished chunk planning at 12:28:06Z (peak 959 MB of a 1536 MB cap). It is now waiting for Matt's chunk review (`workflow_reviews.go:551` chunkAndReview → waitFor). The Workspace "Knowledge Processing" card says "No files waiting for chunk review", so the review he must give isn't shown anywhere.
- [ ] Container folders in B2 are named by ID (`vault/propria-containers/ctr_b13dad…/`, `ctr_d9feba22…/`), not by a name that says what they hold (Matt 07:30: "I thought we were doing container names that. Actually denoted what it was."). The chatgpt home has `.propria/` (container.yaml, manifest.json, inventory.parquet, packages/, placements/), the zip at the container root (495,086 bytes), derived/ and extracted/pkg_b0acbecdf0d6dcf6ec5f3edd/. The SMS-M_SALEM home holds only `.propria/`, since the adopt failed. Matt expects each package in its own folder with its metadata, moved from its scattered origin.
- [ ] Clarify what "Move to" does: today it moves a package between containers (logical membership). Matt: the move is meant to take the package from its physical place into the new container's created folder, with its metadata. "Review consolidation" (placement plan placement_24d3a182d7761ed955fb3437eac7cd18 created 201) is the physical step and shows no visible progress.
- [ ] Workbench flow (Matt 07:37, verbatim: "Things need to fail more loudly. It needs to make more sense, be more intuitive to click through, bounces around everywhere. There's no clear workflow. Like it's fucking rough."). Failures must show on screen where Matt is (the queue error, the proposal crash and the hidden chunk review were silent), and there should be one clear path from Sources to adopt, process and review, instead of bouncing between pages.
- [ ] P2 chunk review ignores the donor decisions (Matt 07:40, verbatim: "Where the fuck is the fucking? Rag flow or the fucking any of the donor fucking chunk viewers. This isn't what I fucking wanted. ... You completely ignored all of the fucking donor code. ... And what are these fucking chunks mean? Starting at turn 78 and shit like that. Like, why don't we start at turn zero? ... Did we just say fuck the donors?"). `docs/DONORS.md:24-25` names RAGFlow (pin 94369fc: preview, chunk list/edit, retrieval testing, parse config) and turbopuffer-gui (D008) plus Weavit UI (D007) for chunk viewing. The P2 review (`components/review/chunk-decision.tsx`, 3fd8edbe5 2026-11-16) is a plain JSON card list built without them. The RAGFlow panels in `workbench/web/src/app/datasets` exist but aren't wired to canonical chunks.
- [ ] Chunk labels show file record ordinals ("Turns 75, 45", "Start: turn 75"), not the turn's place in the conversation. The plan orders turns by the ChatGPT mapping tree (`package_chunk_plan_activities.py:335`), so chunk 1 holds the conversation's first turns, but those carry record numbers 75 and 45. Also check: the two turns in chunk 1 are timestamped 0.13 s apart (2025-12-19T00:16:16.87Z – 00:16:17.004Z), which looks like the wrong time field.
- Chunker in use: Chonkie NeuralChunker (`CHUNKER_LABEL = "chonkie-neural"`, DistilBERT model, `package_chunk_plan_activities.py:82,143`).

## Package step flow stubs (Matt, 2026-11-23 08:38 EST, "Go with this")

- The step flow, the pinned Waiting-on-you strip and the one app frame are committed but not deployed. The backend session holds deploys; Matt is running the flow.
- [ ] Upload button (Matt 10:03, verbatim: "I also need an upload button.  That will handle large file and directories and zips"). The existing POST /api/proffer/upload is a single-file stream through the Platform API to the Go starter's upload seal root on ovh-files, not B2. Design pending: straight-to-B2 multipart for large files, folder paths kept, zips kept whole, landing where Container Studio's scan sees it. UI goes to the UI session, backend here.
- [ ] One of everything (Matt 10:32, verbatim: "Not even sure why there's three. It's supposed to be modular. We're supposed to be calling the same modules, the same parsers. Everything's supposed to be one of everything. Everything is fucking pulled one time, built one time, used everywhere, built once used 11 fucking copy. What the what? What the fuck?"). Remaining Python SMS readers to route to SBV and delete: Intake `casebible_index/context/imports.py:163` (ET.fromstring on the whole file), `message_sources.py:113` and `streaming.py:285` (iterparse), `deploy/duckdb-elt/server.py` sms_xml handler. Then a monorepo-wide duplicate-implementation sweep: one parser per format, one module per job.
- [ ] Member labels show the scan path (Matt 16:13, verbatim: "this is stil wrong it copied the parent folders ...."). B2 has no parent folders (the zip is at ctr_b13dad…/ root). The Waiting-on-you strip and the reviews label members by the run's member.path, the source path relative to the scan root, instead of membership `container_relative_path` (membership.container_path). Sent to the UI session to label by container_relative_path everywhere, keeping the scan path under Details.
- [ ] Copy-quality flag in Unity's file index (Matt 17:53, verbatim: "Not to mention, it's supposed to be in the index as a fucked up scrambled fucking copy. So when you pull all the things, you should be able to pull the good copies versus the shit copies, and you should get not the fucking scrambled fucking copies, right?"). `casevault.index.files` has no field for a scrambled or zero-filled copy. Add one, and have every selection (dedupe keep, package placement, search) prefer the good copy.
- [ ] AI-chat duplicate hide is ON HOLD: Unity's file index is stale. Of the duplicate list built from it (docs/receipts/2026-11-23-ai-chat-duplicates.tsv), only 249/456 kept keys and 148/2,058 duplicate keys have a current version in B2; e.g. `archive/casevault/SourceCorpus/_Incoming/ChatGPT - Clarify research request.md` was hidden on 2026-11-12. Order: refresh the index against current B2 (copy-quality session, local_504476bb…), rebuild the list, show Matt the counts, then hide. Nothing deleted.
- Decision, 2026-11-23 18:14 (Claude Code, newest-owner-statement rule, for Matt to veto): for AI chats, Matt's owner P2 chunk approval is also the commit to stores (no separate commit pause). Basis: Matt 17:19 "one stop, the chunks, approved in one action" (relayed by the review chat) plus 2026-11-16 11:13 "final commit to stores stops at me"; the approval is his. The require_owner_commit guard accepts the owner P2 approve for AI chats only; other formats keep the commit pause.

## AI-chat path (Matt, 2026-11-23 16:46 EST, "Build this")

- STUB `web/src/app/package/page.tsx` "Claims, timeline, people" > People and places: no entity-list read exists for Brain output yet (asked of the backend session). Claims and the rough timeline read Analysis through AnalysisTimelineModule.
- Live checks waiting on the backend deploy: read and approve the ChatGPT run's chunks in one action (run f0433962a21b), the P3 held-batch review against the real batch, and real rows in claims and the timeline.
- STUB `web/src/components/sbv/sms-summary.tsx` SmsLine: whose phone an SMS backup is from waits on a device field on sms_summaries (Matt 2026-11-23 17:14: "it's supposed to figure out. What phone or device or phone number it's from"). Asked of the backend session.
- STUB `web/src/components/review/candidate-decision.tsx`: "Modify to keep" (fix the words or the links: who, which event, when) waits on a typed correction route. "Not now" is held locally as neither kept nor dropped until a reason-bearing action exists (HELD-CANDIDATE-CONTRACT.md, P3 owner choices).
- [ ] Remove the Provenance card from the container workspace (Matt 2026-11-24 16:47, verbatim: "THIS Card seems dumb and unnecesary"). It shows Studio revision, "Retained in B2", generation count/digest and saved-revision counts: bookkeeping he does not act on. Keep its one useful action, "Open conversations and created works", by moving that link onto the Sources card. Files: modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/ (the Provenance card and its route). Goes out with the next Workbench web deploy.

## Rename copy-quality (Matt 2026-11-25 14:27 EST)

- [ ] Matt, verbatim: "quality_copy is the most ai slop bull shit file/table name ever" / "just fyi". The name `copy_quality` (registry `modules/Probata/probata/registry/copy_quality.yaml`, env `COPY_QUALITY_REGISTRY_FILE`, catalog fields `copy_quality`/`quality_basis`, `propria_containerkit/quality.py`) needs a plain name. Queued; ask Matt for the word before renaming.

## Sources screen redesign — next after the workflow works (Matt 2026-11-25 14:25 EST)

- [ ] Matt, verbatim: "and next is the sources screen cause its god awful but first make it work". Starts once the workflow pass (restart clears the old run, failed proposal retry, Process key) is verified live.

- **Strip Container Studio down; plain B2 search; real file manager; manual moves (Matt 2026-11-25 17:17-17:21 EST, verbatim, queued; scope not yet confirmed):** "FUCK IT GIVE ME A FUCKING FILE SYSTEM SEARCH ACROSS B2 JUST A PLAIN ASS VECTOR ENHANCED SEARCH. NO CATALOG PICKING. AND A REALY FILE MANAAGER CAUSE THIS ONE BLOWS ASS AND FUCK THE AUTO DETECTORS. WHEN I LOOK IT UP ILL SCAN IT FOR FORMAT AND META DATA AND THATS WHAT THE DETECTORSA WILL BE REDICED TOO ILL MOVED EVERYTING MANUALLY JUST GIVE ME A BUTTON TO CREATE CONTSINER AND TO CREATE A PACKAGE FROM A SELECTION OF FILES" / "STIP THE REST OUT" / "WHYY THE FUCK WOULD IT DO ANTGHING ELSE?!?!?!?!?!?!??!?!?!?! BUT FUCK IT AND FUCK YOU STRIP THE CODE DOWN" / "WASNT THAT THE PPOIJNT OF PRESCANNING A DETECTING WAS MAKE IT QUICKAAND EASY?!?!?!" / "WOULD A FYCKING ICEBERG TABLE BE BETTER???" / "CAUSE LIKE I CAN SEARCH R2 QUICK AND EASY" / "I DONT THINK YOU SARTE BUILDING THE CATLOG CORRECTLY" / "THIS FUCKING THING IS USED BY MASSIVE GLOBAL CORPERATIONS!" / "BUT WE CANT SEARCH A SINLGE FUCKING BUCKET?????????????" Context: the matt_sms_boost move (sms-20251021220238.xml, 802,558,289 B) failed because the move step loads the whole Unity file index (casevault.index.files, 3.2M rows, 727 MB) to find a file whose B2 address is already recorded. _Queued by Claude Code · Opus 5.5 · backend chat, 2026-11-25._

- **Contact-book files into the alias table** (Matt 2026-11-30 11:57: 'theres connect book files floating around also'). Contact exports (vCard/CSV) are scattered in the holdings. After TASK-21 lands, find them and run them through the existing contacts import (engine activities/contacts_import*) into registry.entity_alias, so numbers resolve to names. Same path as the SMS run: through the workflow, owner review.
  - Files named by Matt (2026-11-30 12:00), local OneDrive: Documents\MicrosoftAutofillData.csv; Documents\contacts (2019_08_12 08_00_08 UTC).vcf; Documents\matt salem contacts (2019_08_12 08_00_08 UTC).csv; Case Bible\contacts_20241124081843.vcf; Case Bible\contacts (1).csv, contacts (2).csv, contacts (3).csv, contacts 2.csv. These need to reach Holdings and go through the workflow; they are not imported straight from the desktop.
  - Alias candidates seen (Matt to confirm): numbers saved as 'Salem' or 'Matthew Salem' (+18103364855, +18102682739, +18102522779, +18102751930); Katrina's emails katrinakinzel95@gmail.com and kinzelkatrina95@gmail.com; Matt's emails salemnma, matt.salem85, mattsalemnet, cursedpotential, salemscurse85 @gmail.com. The T-Mobile blocks of several hundred carrier numbers are system numbers, not people.

- OCR for SMS/MMS picture attachments (Matt 2026-12-03 13:38-13:41, verbatim: "Did the attachments get registered in? The database. We may or may not embed those." / "Can we do OCR across an image without embed?" / "docling ? tesseract?" / "nemo parse?" / "paddle!"). State: each attachment is recorded only on its part in the raw row and on the normalized message; no record of its own, nothing embedded, no OCR run. In the repo today: tesseract is wired in Intake (`casebible_index/image_ocr.py`), docling is referenced, NeMo parse is in the model catalog, PaddleOCR is not referenced anywhere. Open: which OCR tool, and one record per attachment to hold its text. Not decided. (Claude Code · Fable 5.2, session d48de57f)
  - Matt 13:41, verbatim: "i want all avaialbe ... they will like each excel and suck at differsant things". Direction: use every available OCR tool (tesseract, docling, NeMo parse, PaddleOCR) rather than pick one; each result kept per tool. PaddleOCR would need adding. Not built.
  - Matt 13:42, verbatim: "i know theres a coupe py go and js libs.. we tested some the most popular one suckedf ass". Earlier OCR library tests exist; find their results before choosing or re-testing.

- SMS backup redundancy check (Matt 2026-12-03 12:48 "WHEN TGERES A BUNCH WITH BACK TO BACK DATES YOU SHOULD TRY AND ELIMINATE ANY THAT ARE ENTRELY REDUNDANT BEFORE WE RUN IT"; 14:44 "use duckdb on the xml"; 15:08 "and if yuou compare correctly its stupid fast cause duckdb hashes by default the fuield you guve it to compare"). Compare backups with DuckDB on number + original timestamp (+ direction) before running them. Measured: one DuckDB pass over the 987 MB November XML reads every record timestamp. Not built. (Claude Code · Fable 5.2, session d48de57f)

- SMS preview and run from the same XML, repair on failure (Matt 2026-12-03 15:12, verbatim: "and my preference is that we use the saeme xml to previewq and run, and use the webbed/xml parser, so if it fails it gets repaired , the old is backed up and so the run should naturally use the repaired copy. a ciopy of the repapir and what it repaired goes with the file"). Fits his 02:06-02:34 rulings (.bak beside the original, .PACK/repair.json, repair only as needed). Not built: no repair step runs in the SMS flow today. (Claude Code · Fable 5.2, session d48de57f)
- After ingest: search and graphs (Matt 2026-12-03 15:12, verbatim: "once its ingest i should get full text search now when do i get graphs and the fancy serches"). State: the normalized message table has a full-text index on body; there is no API route that searches it yet; no graph or vector search is built on these messages. Needs an answer and a plan. (same session)

- File-type tools to add (Matt 2026-12-03 16:07-16:13, verbatim: "well while were at grab the plub in fot json jsonl csv html might as well grab a md formatteer maybe also markdownit or something to go md-html and back and pretty sure thats the main file types we are dealing with, or get the surreal lsp and sql" / "https://github.com/gomarkdown/markdown go https://github.com/showdownjs/showdown js" / "https://github.com/prettier/prettier  https://github.com/docling-project/docling   might as well get this loaded" / "https://github.com/genspark-ai/genoffice  note this for the legal side"). Named: gomarkdown/markdown (Go), showdownjs/showdown (JS), prettier, docling; genoffice is for the Legal side. Checked on the running worker: lxml, json_repair, jsonschema, csv, pandas, duckdb, bs4, html5lib, markdown_it are installed; mdformat, xmllint and an HTML-to-Markdown converter are not; docling is referenced in the repo but not installed on the worker. `server/tools/repair/` already covers streaming repair for XML, HTML, JSON, NDJSON, CSV and PDF. The earlier toolbox (tool-runner hub, tool-gateway, tool-runtime, atomic-tools ContextForge gateway) is DEAD since 2026-12-02 12:16 by his order, to be rebuilt later ("WE WILL REBUILD IT LATER WHEN WE REFACTOR THE CUSTOM PLUG INS"). None of these links has been read or installed yet. (Claude Code · Fable 5.2, session d48de57f)
  - Matt 16:15, verbatim: "https://github.com/kepano/defuddle   so i use this in the way of obsidians web clipper Even if I'm not sending it to. It's fucking great. It just works. I'll copy and paste it, or I'll put it into a markdown file, whatever. But it works really well." Add defuddle (web page or HTML to clean Markdown) to the list; it is his proven choice for HTML to Markdown, which is the converter the worker is missing.
  - Matt 16:18, verbatim: "https://github.com/NanoNets/docstrange" with its page text (free cloud processing up to 10000 docs per month; local GPU mode keeps everything on the machine) and "If need be, if we run over the limit and really need it to work. We could wire it to Google colab." Open question for him before any use: the cloud mode sends documents to a third party, and these are his case files; the local GPU mode does not. Not read, not installed.

- FRONT END: linting, formatting and data-shape checks (Matt 2026-12-03 18:19, verbatim, pasting ContextForge's `eslint.config` : "lets steal this ... I'm sure it needs a tweak, but. It's IBM. I'm sure they know how to do it right"; 20:47 "I mean do we have anything like that for our front end code?"; 20:48 "I don't think we're using any linters. I don't think we're using. Schemas or Zod or? Fucking anything."; 20:50 "add it to the front end tyodo.... but ummm the rest of that is much worse than i expected"). Front-end lane; not built. State read from the repo 2026-12-03 (forks and to_be_deleted left out):
  - ESLint config exists in 3 of our front ends: Probata Workbench (`modules/Probata/probata/modules/workbench/web`, run by `.github/workflows/probata-workbench.yml` with `npm run lint`), family-court workbench (no workflow runs it), llm_probe_ui (Next default, no workflow). None in Container Studio web (only a `tsc --noEmit` script), Legal-desktop web, Intake, docstore picker, progress-board, design-contract.
  - No Prettier config in any of our own front ends. No pre-commit hook runs lint.
  - The Workbench config has no Prettier and no bans on `eval`, `new Function` or `dangerouslySetInnerHTML`; the pasted IBM config has all three, loads `.prettierrc` explicitly so `eslint --fix` agrees with the Prettier CLI, and has separate blocks for `src/`, `e2e/` and `server/`.
  - QUEUED 2026-12-03 23:10 (Matt, verbatim: "https://github.com/microsoft/rnx-kit/tree/main/packages Microsoft has felt generous to. Gift us with a present. It is a gift to the react. Community. Is a collection of tools to fill gaps. We should pull it into the repo."). Not started. First step: read the package list and say which packages apply to our Vite web front ends (rnx-kit is built around React Native); nothing pulled in until Matt picks.
  - Zod is installed in 3 packages and imported in 4 files (`workbench/web/src/lib/agent-workspace-tools.ts`, `family-court/workbench/src/routes/timeline.tsx`, `family-court/console/src/mcp-app/src/{server,store-tools}.ts`). No front end generates its types from the API's OpenAPI; API responses are typed by hand and not checked on arrival.
  - To do: adopt the IBM config (with its `.prettierrc`) for our front ends; decide how API response shapes get checked. Split for two workers (Matt 20:51: "split it in 2 one for sonnet one for codex" / "give codex more i hazve more usage there"): `docs/handoffs/HANDOFF-2026-12-03-frontend-lint-part1-sonnet.md` (shared config, Container Studio web, Legal-desktop web) and `docs/handoffs/HANDOFF-2026-12-03-frontend-lint-part2-codex.md` (all other front ends, the workflow, generated API types and response checks). The pasted config is in part 1.

- Decision models to try: Bison 1 and Elephant 1 (Matt 2026-12-03 21:07-21:09, verbatim: "https://www.baseten.co/library/bison-1/" / "https://www.baseten.co/library/elephant-1/" / "yhyea these are new we should next soon" / 21:11 "test soon* not today"). Test soon, not on 2026-12-03. He also sent the maker's chart at 21:10 showing a third model, mammoth-1 (27B), ahead of elephant-1 (9B) on both the Jev Decision Index and the Artificial Analysis Decision Index; Bison 1 is not on that chart. From the two pages, read 2026-12-03, not tested: both by Base Labs, MIT licence, take text or images plus questions and return structured decisions with a probability per option (routing, classifying, yes/no checks, rubric scoring), no free text. Bison 1: 31B, from Gemma 4 31B, 128k context, $0.10 per 1M input tokens. Elephant 1: 9B, from Qwen3.5-9B, 16k context, $0.035 per 1M input tokens. Both called at Baseten's own endpoint (`POST https://inference.baseten.co/v1/systemone`, fields `model`, `state`, `questions`), not shown as OpenAI-compatible. Weights linked at huggingface.co/baselabs/bison-1 and /elephant-1 (cards not read). Open: what to try them on, and paid API versus self-run weights (his 16:44 ruling was free APIs).
  - Matt 21:12, verbatim: "we hhad mixed results  And these models really, really are. Dependent on like. What you're doing like you have to fit the model to the. Use case really well." So: test on our own real decisions, one use case at a time, not on the published indexes; find the earlier mixed results before re-testing (which tests he means is not yet confirmed).
