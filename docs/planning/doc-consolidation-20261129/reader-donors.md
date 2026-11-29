# reader-donors: extraction of normative items

Scope: `docs/planning/donor-reconciliation-20261029/` (18 .md + JSON/CSV/HTML/artifacts) and `docs/planning/workspace-code-donor-review-20261116/` (21 .md). Read-only extraction. No mapping judged. Paths below are relative to `E:\AI_Workspace\Projects\Propria\docs\planning\` (abbrev `DR` = donor-reconciliation-20261029, `WR` = workspace-code-donor-review-20261116).

Column key: `file:line | date | who | kind | quote | donor`. who = owner (doc quotes or attributes it to owner/Matt), agent (agent proposal/finding/recommendation), unknown (attribution not stated). Quotes are exact or tight-paraphrase marked "(para)". Agent proposals are never upgraded to owner decisions.

## 0. KEY FINDINGS FOR THE JUDGE (read first)

1. The owner's 2026-10-30 donor ruling text ("real donor code transplanted with an upstream pin; a rebuilt UI uses the donor's source as the specification; never ship a reduced imitation under the donor's name") does NOT appear verbatim, or as a near-paraphrase, in any file I was given (grep for "imitation", "upstream pin", "transplant", "as supplied", "specification" across both folders). The closest owner statements present are: (a) SurrealFS owner correction DR/CHOSEN-SURREALFS-AUDIT.md:3; (b) Matt 2026-11-16 11:34-11:36 EST "minimize hand-rolled code" clarification (WR/REVIEW.md:17, WR/TASKS.md:6, WR/DONOR-BOUNDARIES.md:6). The only "imitation" text is an agent exclusion: "imitation Dremio REST domain" (WR/DONORS-001-025.md:39). The ruling must be sought elsewhere (e.g. `docs/DONORS.md`, `HANDOFF-2026-10-30-SURREALFS-INSTALLATION.md`, Engram).
2. Almost all donor-adoption-mode statements in these folders are AGENT recommendations. WR/DONORS-001-025.md:5 states "Recommendations are agent inferences for Propria, not new owner adoption decisions"; WR/DONORS-026-085.md:5 "proposed boundaries, not new installation choices"; WR/DONORS-086-127.md:5 "proposals". Only the items in section "OWNER-ATTRIBUTED DONOR SELECTIONS" (end of file) have owner attribution.
3. The 152-entry register (DR/DONOR-BASELINE-152.md, INVENTORY.json) is a HISTORICAL reference archive; the owner said it is not an approved backlog (DR/README.md:9, DR/CHOSEN-DONORS-20261030.md:5, DR/MEMORY-CORRECTIONS-20261030.md:11). The "Prior disposition" column has unknown attribution (carried from older register `DONOR-ADOPTION.csv`, `maybe-useful-apps-2026-09-22.md`).
4. One flagged-unverifiable owner claim: WR/RESEARCH-F1-BACKEND-CONTRACTS.md:108 relays "13:07 semantics" (Relevant moves into analysis; Not relevant hides while retained/reversible) as "received owner memory", agent could not locate source message.

---

## 1. DR/README.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| DR/README.md:3 | 2026-10-29 | owner | requirement | "Owner assignment: inspect each discussed donor and reconcile its actual features, examples, cookbooks, plugins and add-ons with the existing Propria code. Identify direct reuse, required adaptation, excluded components and missing integration." (analysis not implementation/deployment) | all chosen |
| DR/README.md:9 | 2026-10-30 | owner | ruling | "Owner correction, 30 October: reconcile the chosen donors, not every application mentioned in an old conversation or reference list." | all |
| DR/README.md:11 | 2026-10-30 | agent | contract | INVENTORY.json = 155 entries (152 snapshot + 3 owner-supplied Surreal candidates); "aliases and grouped references, not 155 distinct approved or audited donors" | n/a |
| DR/README.md:13 | 2026-10-30 | agent | requirement | "An absent or unresolved project identity is recorded explicitly rather than filled with a guessed repository." | n/a |
| DR/README.md:17-25 | 2026-10-30 | unknown | donor-selection | Current assignment table: INITE Brain, Taro, Synapse, RAGFlow, SurrealFS (reviewers/status); SBV = one canonical entry; "Other historical references: No automatic assignment - Recover actual owner selection before adding work" | Brain, Taro, Synapse, RAGFlow, SurrealFS, SBV |
| DR/README.md:29-37 | 2026-10-29 | owner(assignment) | requirement | Required report contents 1-9: exact identity/pin; feature inventory from implementation not marketing; reuse/adapt/omit/missing tied to upstream symbols; examples/cookbooks/plugins/add-ons; existing duplicates keep/extend/replace/retire; data/identity/API/auth/workflow/UI requirements + licensing; one cohesive app on existing infra and hosted DBs; minimal preflight + concrete live acceptance ("local tests never establish deployed integration"); gaps/open decisions, with "Source inspected, code adapted, wired, deployed and accepted are separate states." | all |
| DR/README.md:41 | 2026-10-29 | unknown | requirement | "Preserve original packages, source/version identity and all unrelated uncommitted work. Do not delete files, apply database changes, install, deploy or alter host lifecycle during this audit." | n/a |
| DR/README.md:42 | 2026-10-29 | unknown | requirement | "The existing original-file catalog remains active. Canonical originals belong in the B2 Case Vault; a unit is a logical package, not a Docker container." | n/a |
| DR/README.md:43 | 2026-10-29 | unknown | requirement | "Use the existing hosted SurrealDB infrastructure. Embedded tests do not prove hosted integration, and no embedded application fallback is intended." | SurrealDB |
| DR/README.md:44 | 2026-10-29 | unknown | requirement | "Derived works are stored directly in SurrealDB and accessible through SurrealFS. Analyze the actual donor schema before choosing how to avoid duplicate canonical payloads." | SurrealFS |
| DR/README.md:45 | 2026-10-29 | owner | open-decision | "PostgreSQL canonical application records and retention of processed outputs were tentatively reopened by the owner's latest comment. Document the alternatives and affected records; do not silently execute either the earlier deletion plan or a retention migration." | n/a |
| DR/README.md:46 | 2026-10-29 | unknown | requirement | "No Neo4j or Weaviate reintroduction. No new containers. Agent-memory redesign remains deferred." | Neo4j, Weaviate |
| DR/README.md:47 | 2026-10-29 | unknown | requirement | "Donors feed one Propria application. Inspect actual source before promising an embed, a ready-made connector or complete application reuse." | all |
| DR/README.md:48 | 2026-10-29 | owner | acceptance | "The owner requests minimal tests and acceptance through deployed behavior." | n/a |
| DR/README.md:56 | 2026-10-30 | agent | acceptance | "Successful source tests and commits are not live delivery"; Workbench still serves `6818b9dc...`; unit-list API Not Found at 30 Oct check | n/a |

## 2. DR/CHOSEN-DONORS-20261030.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :5 | 2026-10-30 | owner | ruling | "The owner corrected the previous list: a historical mention is not a selection." 152-entry export "do not authorize 152 integrations"; three new Surreal tooling links "remain candidates pending review, not adopted runtime components." | all |
| :9 | 2026-10-30 | owner | donor-selection | INITE Brain: "Explicitly requested in the current conversation"; retained helpers (68e829f6d) | INITE Brain |
| :10 | 2026-10-30 | owner | donor-selection | Taro: "Explicitly requested in the current conversation"; existing scoped reader retained | Taro |
| :11 | 2026-10-30 | owner | donor-selection | Synapse: "Explicitly requested as an actual donor integration in the current conversation" | Synapse |
| :12 | 2026-10-30 | owner | donor-selection | RAGFlow: "Explicitly requested as an actual donor integration"; retained donor manifest; "compare retained Go backend rather than describing it as new" | RAGFlow |
| :13 | 2026-10-30 | owner | donor-selection | SurrealFS: "Explicit owner requirement: derived payloads stored in hosted SurrealDB and accessible through SurrealFS" | SurrealFS |
| :14, :18-24 | 2026-10-30 | owner | ruling | SBV: "owner explicitly identified the duplicate SBV entries"; canonical ID `sbv`, upstream `lowcarbdev/sbv`, private fork `Cursedpotential/sbv-forensic`, code `modules/Probata/probata/modules/forks/sbv/`; `legacy-102` and `later-SBV` are aliases "not separate work items"; "do not launch duplicate ports"; preserve native reader, attachment/original navigation, provider-version fixes; "Historical forensic gates do not override the owner's current context-first ingestion rule." | SBV |
| :28 | 2026-10-30 | owner(assign) | requirement | Every chosen-donor review: inspect implementation, features, official examples/cookbooks, hooks, add-ons, dependency contracts; tie each reuse/modification/exclusion to upstream symbols + Propria files; recover incomplete work first; small file-scoped tasks with live acceptance action. | all |
| :30 | 2026-10-30 | owner | requirement | Target: one cohesive app: catalog discovery + Temporal; originals in canonical B2 Case Vault; logical unit identity + categories; hosted SurrealDB derived payloads via SurrealFS; selected-unit readers. "No new containers, embedded application database fallback, restored Neo4j/Weaviate dependency or agent-memory application project." | all |
| :32 | 2026-10-30 | owner | donor-selection | "Evidence.dev remains an owner-mentioned visualization option. SurrealDB Studio is an administration surface. These references do not choose a graph library or establish an embeddable Studio graph. Recover the actual graph-library decision before changing the workspace renderer." | Evidence.dev, SurrealDB Studio |
| :36 | 2026-10-30 | owner | ruling | "The owner subsequently chose to leave the Studio desktop package installed on the devbox and retire the old Surrealist container. This supersedes the earlier demand to remove the desktop substitution." | SurrealDB Studio, Surrealist |
| :37-39 | 2026-10-30 | agent | acceptance | Surrealist service `jxh28zhi8i1o94wcznpvhjbn` exited, config preserved; Docstore six sources published, indexing failed ("publication is not searchability"); Workbench shell live does not establish package-to-unit journey (unit list `Not Found`). | Surrealist |

## 3. DR/MEMORY-CORRECTIONS-20261030.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :7-9 | 2026-10-30 | owner | ruling | Five exact owner messages persisted to Engram `conv_vzAuzfkBnPvVdpp7dG7i4` seq 37-41 (chosen donors; donors before workflow; excessive barely-mentioned options; duplicate SBV; Studio reversal). | n/a |
| :11 | 2026-10-30 | owner | ruling | "Reconcile explicitly chosen donors before further workflow implementation. The 152-entry export is historical reference provenance containing aliases, candidates and incidental mentions, not an approved integration backlog. The owner's exact complaint says '157'; preserve the quote without changing the known inventory count." | all |
| :12 | 2026-10-30 | owner | donor-selection | "Current bounded donor review: INITE Brain, Taro, Synapse, RAGFlow and SurrealFS. This does not claim that all earlier selections have been recovered. Three new Surreal tooling links remain candidates." | Brain, Taro, Synapse, RAGFlow, SurrealFS |
| :13 | 2026-10-30 | owner | ruling | "SBV is one canonical donor: `sbv`, upstream `lowcarbdev/sbv`, retained fork `Cursedpotential/sbv-forensic`. `legacy-102` and `later-SBV` are historical aliases, not duplicate port tasks." | SBV |
| :14 | 2026-10-30 | owner | ruling | "Leave the installed Studio desktop package on the existing devbox. Retire obsolete Surrealist." Studio installed but launch failed; Surrealist service stopped. | Studio, Surrealist |
| :15 | 2026-10-30 | agent | contract | Devbox endpoint = standalone KasmVNC; HTTP/WebSocket checks "do not establish rendered desktop acceptance". | n/a |
| :17 | 2026-10-30 | owner | requirement | "Preserve originals, retained worktrees, dirty work and the single backup slot. Keep catalog discovery active; originals in canonical B2 Case Vault, derived payloads in hosted SurrealDB through SurrealFS. A unit is logical, not a new Docker container. No new Neo4j/Weaviate/embedded-production fallback or agent-memory application lane." | n/a |
| :18, :56-69 | 2026-10-30 | agent | contract | Persistence receipt: Engram appended 6 msgs (42 total); readback exact for owner msgs; assistant summary has 3 auto-redactions (not exact). Memsearch journal SHA-256 `E406F52E...7E6F`, collection `agent_session_memory_nemotron3`. | n/a |

## 4. DR/RECONCILED-DONOR-ROUTES-20261030.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :3 | 2026-10-30 | agent | acceptance | "The fresh Intake-to-Probata workflow is not verified live." Preserve recovered implementation and finish missing connections. | n/a |
| :23-29 | 2026-10-30 | agent | contract | State: main `410a3915f`; Workbench Coolify `xjbuo6drbwjfby75lalk8bk7` at `6818b9dc3...` (`/api/proffer/workspace/units` = Not Found); Superindex `f12skzwshwp85b1k4lbgm0pp` at `76ae74ea...` (retained runtime branch). | n/a |
| :27 | 2026-10-30 | agent | ruling-attrib(owner target) | Studio: "The requested target is the existing server/Docker portal. Official FAQ says a self-host alternative is under development; no official Studio Docker image was established." (superseded by owner's later Studio reversal, CHOSEN-DONORS:36) | SurrealDB Studio |
| :35 | 2026-10-30 | owner | requirement | "Preserve originals, sidecars, versions, package membership, provenance, and uncommitted work. Resume useful existing work; never reset, clean, stash, broadly stage, or replace entire old branches by assumption." | n/a |
| :36 | 2026-10-30 | owner | requirement | "A unit container is a **logical package boundary**, not a Docker container. Reuse the existing applications, workers, database servers, dev box, and checkout. No duplicate donor applications or new containers." | n/a |
| :37 | 2026-10-30 | owner | requirement | "Keep the original-file catalog active. It locates existing material and supports canonical placement; it is not the normalized application record model." | n/a |
| :38 | 2026-10-30 | owner | requirement | "Canonical originals belong in the B2 Case Vault. Verify all members, destination versions, and placement receipts. Extracting files and leaving them beside the old source is not successful placement." | n/a |
| :39 | 2026-10-30 | owner | requirement | "Intended derived works live directly in hosted SurrealDB and are accessible through SurrealFS as the same payload. Do not introduce an embedded production database or a second canonical derivative copy." | SurrealFS |
| :40 | 2026-10-30 | owner | requirement | "Do not reintroduce Neo4j or Weaviate into the new route. Existing adapter logic and graph semantics can be adapted without restoring those stores." | Neo4j, Weaviate |
| :41 | 2026-10-30 | owner | open-decision | "The owner initially required a fresh processing slate with references/settings retained, then tentatively reopened wording allowing PostgreSQL canonical application records and retention of processed outputs. **The affected record classes and retention boundary remain unresolved.** ... authorizes no purge or retention migration." | n/a |
| :42 | 2026-10-30 | owner | requirement | "Agent-memory product redesign remains deferred." | n/a |
| :43 | 2026-10-30 | owner | requirement | "Donors contribute functional internals to one cohesive application. No fabricated source results or placeholders. Minimal focused checks plus real deployed behavior are the acceptance method." | all |
| :47-57 | 2026-10-30 | agent | contract | Implementation route stages: discover package -> mark unit (`unitcontainers` contracts) -> placement (`OrdinarySourcePlacementWorkflow` resolve->copy->verify->finalize) -> categorized list -> processing (Go/Temporal) -> one canonical payload in Surreal via SurrealFS -> readers -> Brain/Taro/Synapse -> graph/timeline. | all |
| :59 | 2026-10-30 | agent | open-decision | "The uncertain donor name beginning with 'AD' has not been reliably identified. Do not invent its identity or claim it creates units." | unknown "AD" donor |
| :63-83 | 2026-10-30 | agent | contract | 17 registered worktrees / 18 unregistered dirs; "presence is not deletion authority." | n/a |
| :87-94 | 2026-10-30 | agent | requirement | Retained changes "must not be rebuilt": `68e829f6d` (Brain/Taro/graph adapter; "must not restore Neo4j storage"); `4203a5fd1`, `64326b4f6` keep stronger reader; `unitcontainers` Go exists; SQL `source_placement_unit_containers.sql` is "draft: do not apply" (binding, JSON slice, pin defects). | Brain, Taro, SBV |
| :102-113 | 2026-10-30 | agent | donor-selection | INITE Brain @ `5ee96b159f31d3830187c4e784bc5acbe763ba17` (newer v2.6.0 / `8fc353d6` seen, "not automatic upgrade approval"): Reuse `select_fact_centric`; Adapt `visible_at` (`validTo`/`known_at`/`valid_at` not proven mapping to donor `validUntil`/`asOf`); Qualify `competing_assertions` ("not a contradiction detector"); Do not import separate Brain service/store or autonomous memory product. | INITE Brain |
| :117-128 | 2026-10-30 | agent | donor-selection | Taro @ `5dbe31de0419aae2692bc4a447fde9b7b45a607c`: reuse/adapt scoped inspection, RRF, stateless file-like tools; map `ls/cat/grep/find/tree` to units; Exclude root/localhost defaults, unauthenticated routes, mock fallback, automatic judge/memory writes, process-memory checkpoint fallback; nine actual tools vs demo's thirteen; contract issue `inspect_generation` vs `explicit_assertions`. | Taro |
| :132-145 | 2026-10-30 | agent | donor-selection | SurrealFS @ `0b031af1d26248117a9776d37e0702f33fb61684`: reuse `SurrealFs` with caller-owned authed `AsyncSurreal`; expose canonical derived payload through API "rather than retaining a second copy"; concurrency gap (host-based lock); dependency gap Py3.12+/SDK `3.0.0b8`; UI "not a drop-in replacement"; add-ons to review: Raw JSON, PydanticAI, Hermes, MCP, Claude/plugin, browser; memory plugins deferred. | SurrealFS |
| :149-153 | 2026-10-30 | agent | donor-selection | Synapse @ `e0be1ca5...`: reuse bounded extraction + source-supported graph mechanics inside Temporal Activities; adapt therapy/demo ontology; exclude therapy assumptions, default paid-model routing, automatic factual promotion, `MemorySaver`, standalone service. | Synapse |
| :157-161 | 2026-10-30 | agent | donor-selection | RAGFlow @ `bcbfc676f32168aa16ee9f25231231d31d70b69c` (Apache-2.0): reused txt/Markdown previews, file decoding, dataflow chunk card, chunker composition; "A wholesale RAGFlow backend replacement is not an accepted decision." | RAGFlow |
| :165-167 | 2026-10-30 | agent | requirement | Reuse `OrdinarySourcePlacementWorkflow` "instead of another mover"; reconcile `retain_ai_context_package_activity`/`catalog_ai_context_package_activity` with intended derived storage. | placement |
| :171-175 | 2026-10-30 | agent | requirement | "Preserve **37 graph families, 462 family entries, and 432 unique predicates**"; disputed links remain attributed/source-linked assertions; retained projection adapter supports only six candidate families; Studio/Evidence.dev options; "Preserve Timesketch's previously selected primary timeline role". | Timesketch, Evidence.dev, Studio |
| :179 | 2026-10-30 | agent | donor-selection | New owner-supplied candidates surreal-codegen, surrealdb-client-generator, LangChain loader URL (HTTP 404): compare with SurrealKit; "Do not run the temporary-container quickstart." | surreal-codegen, surrealdb-client-generator |
| :183-193 | 2026-10-30 | agent | donor-selection | Capability table of retained donor routes (Discovery: catalog/B2/OpenList/Xplorer; Native reading: SBV, Messenger/Instagram candidates, chatminer, Docling, Unstructured, MarkItDown, html2text, BeautifulSoup/lxml; Extraction: Chonkie, Semantica, LangExtract, Retab, Extend, xberg, chunklet comparison; Tables: TanStack/Glide/resizable panels/shadcn, Sanity/Directus refs; Retrieval: CocoIndex, Surreal indexes, Brain/Taro, RAGFlow inspection; Analytics: Dremio, DuckDB/Quack, Surqlize, surrealdb_extra - "Preserve prior Dremio Spaces/folders/VDS; no invented Hive/Polaris prerequisite"; Visuals: Studio, Evidence.dev, Timesketch, Vestigia; Execution: Temporal, ContextForge, LiteLLM; "Historical Portkey row is not current gateway proof"; UI references "adopt only for an actual feature gap, no fabricated live data"). | many |
| :195 | 2026-10-30 | agent | open-decision | "Exact repository identity remains unresolved for `morluto`, `Psst.js`, `Oculus II`, `goin18`, and `naufal`." | those 5 |
| :205 | 2026-10-30 | agent | requirement | Next free-agent tasks must have exact files/excerpts, narrow ownership, hard read/output limits, independent checking of missing-path claims. | n/a |
| :209-220 | 2026-10-30 | agent | acceptance | Required next delivery 1-8: reconcile source; unit persistence/list API (fix SQL draft); place one real package in B2 and verify; persist derived to Surreal and read same payload through SurrealFS; expose unit API in deployed workspace; add Brain/Taro/Synapse feature by feature; resolve Studio portal route against upstream distribution; publish handoff via Docstore and verify. "Completing every UI reference audit is not a prerequisite for the first real package journey." | n/a |
| :222-379 | 2026-10-30 | unknown | donor-selection | Inventory appendix (152 rows `legacy-001..127`, 4 chosen, 8 `later-*`, 13 `reconciled-*`) each with "Retained target; full audit pending" (R1..R6 lane codes). Notable per-row targets: legacy-047 amCharts "(owner 23:33 EDT)" retain for chronology; legacy-088 react-beautiful-dnd "Preserve owner reference; ... retired/archived"; legacy-102 SBV "R4 SMS native viewer"; legacy-106 RAGFlow "R1/R4 ... no RAG runtime replacement"; legacy-107 Surrealist "R5 scoped record/graph viewing"; legacy-110 Timesketch "P1 R1/R4 automatically populated context timeline ... VIP account conflicts and relative times ... Hindsight and Surreal selection"; legacy-108/109 timeline libs "Supporting ... only; Timesketch fork is primary P1 timeline application"; legacy-111 Xplorer "R2 folder/package navigation; browser-first release"; legacy-121 chatminer "no human normalization of AI"; legacy-122 goin18 "POST /preview non-persisting offset-bearing chunks"; legacy-123 naufal "no source-code copy without a suitable verified license"; legacy-127 regl-scatterplot "U09 synchronized visual embedding map ... source return"; Synapse/Brain/Taro/SurrealFS "adopt valuable internals as unified Propria modules; no automatic standalone donor service". See also full per-row prior dispositions in section 6. | many |

## 5. DR/CHOSEN-SURREALFS-AUDIT.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :3 | 2026-10-30 | owner | ruling (mode) | "**Owner correction, 2026-10-30:** SurrealFS is an application/library to install and use as supplied, not a donor whose internals should be transplanted. The selective-transplant recommendations below are historical analysis, not the implementation plan." Later live check found exact package already installed in both Superindex containers with hosted text/binary write + fresh-connection readback; see `docs/handoffs/HANDOFF-2026-10-30-SURREALFS-INSTALLATION.md`; "No reinstall was necessary." | SurrealFS |
| :7 | 2026-10-30 | agent | acceptance | "fresh hosted derivative workflow is not implemented or accepted by this audit." | SurrealFS |
| :13-14 | 2026-10-30 | agent | contract | Pin `0b031af1...` pkg 0.2.0; newer `1fce4753...` differs by `uv.lock` only (2 dependabot commits). | SurrealFS |
| :27-39 | 2026-10-30 | agent | donor-selection | Capability dispositions (agent): caller-owned connection = direct reuse; write/read text/bytes = reuse with immutable generation publication; hierarchy/metadata = adapt, "never use path as the source identity"; list/glob = reuse bounded internals; `child_unique` index = direct reuse; permissions = retain plus entitlement; record auth = "exclude automatic adoption"; text/vector/hybrid search = adapt (filter before ranking/limit); embedding hook = adapt in Temporal Activities (no daemon); edit/copy/move = adapt to working overlays; `rm` = "Exclude hard-delete operation from exposed tools/UI"; B2/package/parser/graph authority "Missing from donor by design". | SurrealFS |
| :44-48 | 2026-10-30 | agent | requirement | Py 3.12 + exact SDK `surrealdb==3.0.0b8` + donor commit; do not enable all extras; schema DDL `OVERWRITE` hard-coded `file` table - "Inventory collisions ... before an explicit additive migration; do not invoke donor schema setup on an ordinary request." | SurrealFS |
| :50-59 | 2026-10-30 | agent | contract | Provisioning grants vs runtime grants; system roles bypass table perms; HNSW 1536-dim cosine; content `hash` = MD5 not custody hash; "Do not add a hashing admission gate to context ingestion." | SurrealFS |
| :63-72 | 2026-10-30 | agent | requirement | Four files under `P/` identical to retained (`surrealfs_runtime.py` etc., SHA-256 listed): "Do not create replacement implementations of these files." | SurrealFS |
| :76-88 | 2026-10-30 | agent | requirement | Retained chain reconcile: `381523204` (SDK3/lock; main lock still resolves surrealdb 2.0.0), `8cf586d22`, `b27111c32`, `e279e4f6e`, `884a20809`, `a8115ea41`, `76ae74eaa` (workspace binds `intake/workspaces` vs context `intake/context` - "implicit shared-payload claim across them is false"). Preserve `third_party/surrealfs/NOTICE.md`. | SurrealFS |
| :94-100 | 2026-10-30 | agent | requirement | Concurrency: `fcntl.flock` lock host-bound; "Prefer database transaction/CAS to a newly deployed lock helper"; embedding reindex race inferred (guard update against selected content digest). | SurrealFS |
| :102-109 | 2026-10-30 | agent | open-decision | Two representations (context_record.payload vs file.content): recommendation "preserve existing normalized context records as the canonical payload ... resolve typed context-record/artifact reference on read ... never leave both copies authoritative." SCHEMAFULL: typed metadata for matter/unit/occurrence/version/generation/locator needs reviewed schema extension. | SurrealFS |
| :113-131 | 2026-10-30 | agent | donor-selection | Examples/plugins reconciled: Raw JSON tools = "Best minimal adaptation"; 15 tools (`ls glob cat read_bytes tail write_file write_bytes edit touch mkdir cp mv rm chmod search`) - adapt five reads + scoped search first, exclude `rm`; PydanticAI wrapper optional; MCP adapt but disable agent-memory mirroring (`run_tool`) and `serve` schema-apply; Claude plugin "do not install as the Propria storage integration"; Hermes plugin adapt only if existing caller; Hermes memory provider "Reviewed and deferred in full with the owner's memory redesign"; MCP agent_memory deferred; Browser server adapt patterns not mount unchanged; Browser UI behavior reuse selectively (React19/Mantine9 not drop-in); `build_chat_agent` exclude; examples (`anthropic_loop.py`, `chat_agent.py`, `semantic_search.py`) adapt cookbook patterns not defaults. | SurrealFS |
| :135-149 | 2026-10-30 | agent | acceptance | Seven next coding tasks with acceptance (converge retained source; one payload/view contract; publish via Go/Temporal idempotent; scoped retrieval/indexing; categorized selection via BFF; register read tools; deploy and read back). "Exclude `rm`, broad chmod, raw SQL, actor selection, automatic schema apply, transcript mirroring and memory provider. Accepted deletion behavior must be reversible quarantine with owner-only final deletion." Tool docstring contract (description/inputs/outputs/effects/selection). | SurrealFS |
| :159 | 2026-10-30 | agent | open-decision | Attribution unresolved: pinned tree has no LICENSE/NOTICE although manifest declares MIT; "do not invent an upstream copyright/permission text". | SurrealFS |
| :161 | 2026-10-30 | agent | open-decision | Still missing: one-payload implementation, unit-list/enrollment, real B2 package acceptance, parser-generated derivative publication, scoped search/tool registration, multi-writer proof, browser acceptance, notice closure. | SurrealFS |

## 6. DR/CHOSEN-BRAIN-AUDIT.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :18 | 2026-10-30 | agent | donor-selection | "INITE Brain is an explicitly chosen donor." Strongest additional contributions: predicate/domain-pack validation, external extraction candidate contracts, source revision tracking, bounded provenance traversal, scoped retrieval; "Installing the donor as another application is not a prerequisite for using them." | INITE Brain |
| :20 | 2026-10-30 | agent | requirement | "Do not replace Propria's graph vocabulary with Brain's seed vocabulary, equate donor facts with established evidence, introduce embedded production SurrealDB, add a separate Brain container, or install automatic session-capture hooks." | INITE Brain |
| :24-30 | 2026-10-30 | agent | contract | Pin `5ee96b15...` v2.5.1 AGPL-3.0-or-later; upstream `8fc353d6`; recovered `investigation/brain.py` untracked in main, AST-equal to `68e829f6d`; no caller found (not wired). | INITE Brain |
| :36 | 2026-10-30 | unknown | open-decision | "later discussion reopened some PostgreSQL custody/record retention wording. This document does not settle that ambiguity or authorize a database purge." | n/a |
| :42-52 | 2026-10-30 | agent | contract | `select_fact_centric`, `visible_at` (rejects naive timestamps; preserves unknown bounds), `competing_assertions` (conservative presentation helper, not port of resolver); Taro `_record` omits `native` -> `explicit_assertions` loses spans. | INITE Brain, Taro |
| :54 | 2026-10-30 | agent | requirement | Graph requirements: 37 families/432 predicates; "Brain's pack identifiers must map to that vocabulary rather than silently replacing it." | INITE Brain |
| :62-85 | 2026-10-30 | agent | donor-selection | Feature table dispositions: global fact selection reuse; temporal visibility adapt; hybrid retrieval adapt later; multi-hop retain later; synthesis adapt after retrieval; predicate registry/packs "High-value port"; extraction profiles adapt; external candidate intake "High-value adaptation"; grounding reuse algorithm; provenance closure "High-value port"; conflict supersession/trust scoring "Exclude automatic adjudication"; scenes adapt read surface; beliefs deferred agent-memory lane; connector sync adapt onto existing catalog; per-connector audit outstanding; SDK/MCP adapt not public endpoint defaults; memory files deferred (not SurrealFS); background jobs reuse Temporal; dreams/dedup/auto-resolution "Exclude automatic case-evidence mutation"; tenant lifecycle/erasure/marketplace "Exclude". | INITE Brain |
| :91-95 | 2026-10-30 | agent | requirement | Keep both time axes (valid-time vs knowledge-time); scope filters before every read (donor DB permissions inert for system user); provenance walk must authorize edge endpoints and preserve multiple exact spans. | INITE Brain |
| :99-101 | 2026-10-30 | agent | contract | Builtin pack list = only `CODE_MEMORY_PACK`; 13 pack modules, only legal inspected; existence "not approval to install all". | INITE Brain |
| :103-114 | 2026-10-30 | agent | requirement | Extension treatment: preserve Propria predicate names with explicit mapping/collision checks ("do not prefix or rename all 432 predicates implicitly"); seed docs "do not seed demonstration evidence"; don't claim signature verification from manifest; no marketplace/billing. | INITE Brain |
| :120-124 | 2026-10-30 | agent | requirement | Legal pack (v0.4.0, 5 predicates): pattern not custody ontology; don't import state names as legal conclusions; OCR comment/declaration discrepancy (executable wins). | INITE Brain |
| :132-143 | 2026-10-30 | agent | requirement | Source plane: keep original catalog active; "gone at provider" separate from "delete original"; keep per-item failure status visible; connectors are "available donor candidates, not individually source-audited". | INITE Brain |
| :147-153 | 2026-10-30 | agent | requirement | External extraction work identity `(document, pack ID, pack version)` extended to matter/unit/occurrence/version/generation; grounding does not prove relationship support; final `candidate-commit.service.ts` not audited. | INITE Brain |
| :157-177 | 2026-10-30 | agent | donor-selection | Examples/clients/plugins: reference-indexer reuse shapes only; SDK `Brain` = REST client (default `https://brain.inite.ai` must be replaced); `tools.ts` omits provenance - preserve IDs/source pin/locator/attribution; `BrainStore`, memory-tool, plugin hooks "Do not install these by default"; local-agent redaction conflicts with exact original preservation. | INITE Brain |
| :183-193 | 2026-10-30 | agent | acceptance | Port tasks B0-B6 (retain+expose reader; pack contract/predicate mapping `brain_packs.py`; candidate validation `brain_candidates.py`; provenance closure `brain_provenance.py`; source revision adapter; retrieval completion; SDK/tool presentation) each with live completion evidence; "Do not dispatch all seven coding tasks simultaneously." | INITE Brain |
| :209-222 | 2026-10-30 | agent | acceptance | Required narrow follow-ups (candidate writer, retrieval, pack integrity, connector, scene/asset processors, hooks); "Do not silently upgrade the donor"; acceptance = live path (select real unit/version; retrieve stored assertion; inspect status/time; follow provenance; persist across requests). | INITE Brain |

## 7. DR/CHOSEN-RAGFLOW-AUDIT.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :5 | 2026-10-30 | agent | donor-selection | "RAGFlow contributes retained reader/result code and useful structured-document, retrieval-inspection, and citation mechanics. Its backend has not been adopted... Do not import RAGFlow's deployment or treat the historical donor archive as an implementation queue." | RAGFlow |
| :11-14 | 2026-10-30 | agent | contract | Apache-2.0; retained pin `bcbfc676...`; observed main `94369fc2...` (359 commits ahead; 432 added/1186 modified/112 absent paths). "not a recommendation to float dependencies on main". Preserve license/copyright headers. | RAGFlow |
| :26-37 | 2026-10-30 | agent | contract | Five retained upstream files (txt-preview, md/index, file-util, chunk-card, chunker) SHA-256 match `UPSTREAM.json`; "There is no separate adapted Markdown renderer ... 'Markdown preview reused' must not imply a complete Markdown renderer was integrated"; `unit-workspace/page.tsx` RAGFlow Chunks card is static - "donor label is not integration evidence." | RAGFlow |
| :42-52 | 2026-10-30 | agent | open-decision | "The retained pin already includes the Go rewrite"; "review the newer backend rewrite" corrected; new upstream agentic decision model/Categorize "observed additions, not a reviewed or approved decision-model integration." | RAGFlow |
| :62-73 | 2026-10-30 | agent | donor-selection | Parsing: adapt structure preservation (block type, order, page/bounds, sheet/cells, tables, media); existing Docling extract emits single Markdown page (gap); keep ContextStore identity (not RAGFlow `doc_id`); "Exclude silent opaque-binary-as-text success"; DeepDoc CGO deps need measured gap; no Docling HTTP endpoint authorized. | RAGFlow, Docling |
| :79-83 | 2026-10-30 | agent | donor-selection | Chunking: "**Keep existing Chonkie.**" Adapt document heading/table/media context onto existing chunk envelope; store original contributing spans separately; generated questions/keywords/summary marked derived; "Do not import generic donor chunking as an AI-chat replacement". | RAGFlow, Chonkie |
| :89-95 | 2026-10-30 | agent | donor-selection | Retrieval: adapt observable retrieval contract (scope, window vs page, ranking method, scores, explicit empty/partial/failure); gap: Citation/Scope lack unit/occurrence/generation; "Do not reintroduce the old Weaviate/Neo4j readers". | RAGFlow |
| :101-107 | 2026-10-30 | agent | requirement | Citations/viewers: borrow individual missing renderers with injected authorized bytes; PDF `[page,left,right,top,bottom]` and spreadsheet positions are different typed locators, not code-point spans; citation compaction "not verification that a passage supports a claim"; `EvidenceRegistry` "must not become evidence promotion or custody authority". | RAGFlow |
| :113-117 | 2026-10-30 | agent | requirement | Workflow: keep Go/Temporal; "No payloads in Temporal history"; donor stack (Gin/Gorm/ES/MySQL/Infinity/NATS/Kvrocks) "Exclude"; "No new containers, databases or helper servers". | RAGFlow |
| :123-139 | 2026-10-30 | agent | donor-selection | Examples/recipes: HTTP retrieval/chunk examples adapt inspection (do not run create/delete); pinned Python retrieval example absent in current tree; laws/advanced ingestion/title chunker templates adapt recipe shapes; session_graph/timeline recipes adapt, exclude reduced ontology/fabricated dates/`-1` sentinels; deep_research not ingest as facts; Go plugin service exclude demo `bad_calculator`; tool registry adapt only missing contracts; native MCP adapt schema/failure discipline, not "all-accessible-datasets default"; parallel-search MCP config only; memory/wiki/mindmap compile deferred. | RAGFlow |
| :143-149 | 2026-10-30 | agent | contract | Required native contracts 1-7 (selected unit pin; structured output; chunk output; hosted persistence one canonical payload; retrieval request/result scope before ranking; reader and corrections; atomic named Activities + docstrings). | RAGFlow |
| :155-163 | 2026-10-30 | agent | acceptance | Port tasks R1-R7 (R1-R2 first; R3-R4 measured gaps; R5-R6 retrieval-to-source; R7 optional citations). "R7 and memory/agent extensions must not delay the basic workflow." | RAGFlow |
| :171-179 | 2026-10-30 | agent | acceptance | Acceptance journey steps 1-5; "Record source-reviewed, adapted, wired, deployed, indexed and owner-accepted separately." | RAGFlow |

## 8. DR/CHOSEN-SYNAPSE-AUDIT.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :7 | 2026-10-30 | agent | donor-selection | "Adopt those capabilities inside existing Propria modules. Do not deploy its journaling application as another service or replace retained extraction, graph, readers, auth, or original-file catalog work." | Synapse |
| :9 | 2026-10-30 | owner | donor-selection / ruling | "Owner-selected donor: jawciu/synapse at e0be1ca5...". "The owner clarified during this audit that this is a personal project and license concerns must not hold up the work; license metadata is informational, not a prerequisite." | Synapse |
| :11 | 2026-10-30 | owner | requirement | "original packages remain in canonical B2, the original-file catalog stays active, derived payloads belong directly in hosted SurrealDB and are exposed through SurrealFS, Go/Temporal owns durable orchestration, and AI chats remain context. Preserve source-linked disputed assertions and all 37 graph families/432 unique predicates. No new services, worktrees, containers, or databases." | Synapse |
| :36 | 2026-10-30 | agent | contract | No LICENSE in pinned tree; recorded "for provenance only"; "No license investigation is a next coding task." | Synapse |
| :44-60 | 2026-10-30 | agent | donor-selection | Capability dispositions: staged agent work adapt, exclude LangGraph/MemorySaver orchestration; retrieval-before-extraction adapt; batch embedding "Direct reuse of batch/distribution algorithm"; upserts adapt, "exclude last-write-wins factual updates"; theme dedup adapt candidates, "exclude automatic semantic identity collapse" (threshold 0.42 not portable); `create_edges` adapt, "exclude automatic causal/psychological edges"; graph query ops adapt; temporal evolution adapt (preserve occurred/known/raw time); emotion triggers "exclude causal inference from co-occurrence"; people/part/schema/body overviews adapt, "Exclude forced IFS/Schema diagnosis and therapy defaults"; hybrid_graph_search adapt (scope before traversal); streaming adapt; chat agent adapt, exclude default Claude/OpenAI and MemorySaver; React UI adapt into existing chrome "No second React app or auth surface". | Synapse |
| :62 | 2026-10-30 | agent | contract | 16 graph tools accounted (2 extraction + 14 chat); LangChain tools not MCP; "do not hand-maintain a parallel MCP catalog." | Synapse |
| :66-76 | 2026-10-30 | agent | donor-selection | Parts: langchain example reference only; seed data not production; `evals.py` reuse categories; tests evidence only; telegram bot excluded; `dedup_themes.py find_clusters` direct reuse candidate, "Exclude apply path"; `delete_reflections.py` excluded; `.claude/skills` not plugins; auth/Render excluded. | Synapse |
| :80-86 | 2026-10-30 | agent | requirement | Seven source-verified defects (retries change meaning; streaming reruns; scope filter fallback (`filter` not `custom_filter`) - "no unscoped fallback"; Cartesian-product edges overstate support; failure becomes empty extraction; therapy ontology/`created_at` defaults; hard-coded 1536-dim OpenAI embeddings/monkeypatches). Use `ai_conversation` not `ai_chat`; never stamp `known_at` from ingestion. | Synapse |
| :100 | 2026-10-30 | agent | contract | Retained vocabulary file embeds only two families / 32 entries vs 37 / 432; "expose coverage honestly". | Synapse |
| :110-114 | 2026-10-30 | agent | contract | Derived-assertion envelope required fields (matter/unit, occurrence/version/source ref, parser generation, analysis run/generation, extractor/model/prompt/vocab revisions, candidate identity, support quote and spans, literal endpoints, predicate, qualifiers, review state, coverage/failure); deterministic identity; actual payload in hosted Surreal exposed via SurrealFS. | Synapse |
| :127 | 2026-10-30 | agent | requirement | "Every new tool, Activity, workflow or route needs the owner-required docstring: one-sentence description plus inputs, outputs, side effects and sibling-selection guidance." | n/a |
| :131-136 | 2026-10-30 | agent | acceptance | Six bounded port tasks with acceptance (bridge contracts; immutable hosted derivative persistence; batched embeddings + grounded context; read-tool families in slices; bind workflow/UI; deploy + real journey). "Retain validation data/receipts; no cleanup deletion is authorized." | Synapse |
| :144 | 2026-10-30 | agent | requirement | Free Ultra comparison output rejected where wrong (`custom_filter`, etc.); report depends on inspected source, not on that response. | Synapse |

## 9. DR/CHOSEN-TARO-AUDIT.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :7 | 2026-10-30 | agent | donor-selection | "Keep Taro as the donor for a scoped investigation toolset inside Propria... Retain the existing `investigation/taro.py`; it ... does not implement the donor's complete nine-tool harness. Do not deploy the ecommerce application, its database, or another frontend." | Taro |
| :9-11 | 2026-10-30 | agent | requirement | Reads via hosted SurrealDB; Taro "does not create the canonical package, establish custody, or move original files"; "The owner-required memory integration remains deferred. Taro's customer memory, distillation, and self-learning writes are not part of this port. No Neo4j projection is reintroduced." Taro does not decide graph renderer. | Taro |
| :17-24 | 2026-10-30 | agent | contract | Pin `5dbe31de...` (MIT, `investigation/licenses/taro-MIT.txt`); upstream `ec3c1ea8...` 3 commits ahead (gitlinks, `.gitignore`, `langgraph-checkpoint<4.1.0`, test selector) - "wholesale donor upgrade is unnecessary". | Taro |
| :30-42 | 2026-10-30 | agent | donor-selection | Nine tools: `ls`, `cat`, `grep`, `find`, `tree`, `explore_schema`, `graph_traverse`, `surrealql_query`, `web_search`. Dispositions: ls/cat/tree adapt to semantic unit/source/generation (paths cannot choose scope); grep adapt keyword behavior with bound values (not SQL string interpolation); find reuse RRF (key by full context-record identity, no mutation); explore_schema adapt allowlisted view only; graph_traverse reuse registry, replace ecommerce patterns, bind IDs; `surrealql_query` "Exclude this implementation from normal agent tools. ... A denylist is not a read-only authorization boundary"; `web_search` exclude (lookfantastic.com). | Taro |
| :48-61 | 2026-10-30 | agent | donor-selection | Remaining: ReAct orchestration adapt only if useful; checkpoints (`MemorySaver`/silent fallback) "not acceptable durable production persistence"; conversation storage adapt with auth/matter/unit; SSE/tool traces reuse, "Do not expose the donor's raw model reasoning/thinking stream"; judge/learning "Defer"; customer context/distillation exclude; prompt registry reuse small pattern; API/server exclude; frontend mock fallbacks "Exclude"; mini graph renderer "Exclude as the workspace graph library"; ecommerce handlers excluded; db setup reuse lifecycle only via `context/runtime.py`. | Taro |
| :65-77 | 2026-10-30 | agent | contract | `inspect_generation` scan 500/return 50; composition gap `_record` omits `native` so `explicit_assertions(inspect_generation(...))` drops assertions - fix with bounded assertion envelope. | Taro |
| :85-94 | 2026-10-30 | agent | contract | Examples/cookbooks: README/DEMO read (DEMO's 13-tool count stale; offline mock mode not live proof); extension recipes (`@tool`, prompts, provider) are source extension points not plugin ecosystem; LangGraph Studio different from Surreal Studio; `requirements.txt` add-ons need compatibility checks; no cookbook package or plugin manifest. | Taro |
| :100-109 | 2026-10-30 | agent | acceptance | Port tasks T1-T6 with exclusive file ownership and completion checks; minimal acceptance journey (choose real unit, list/read derived records, search known phrase, open original locator, follow one actual source-linked relation); "A restart must not silently replace required persistence with process memory." | Taro |

## 10. DR/STUDIO-STATUS-20261030.md, DEVBOX-ACCESS-20261030.md, SURREAL-TOOLS-AND-SKILLS-20261030.md

| file:line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| STUDIO-STATUS:7 | 2026-10-30 | owner | ruling | "The owner subsequently authorized leaving Studio installed in Kasm while downloading the Windows desktop edition, and requested retirement of the old Surrealist container plus repair of devbox login. This supersedes the earlier rejection of retaining the Kasm installation below." | SurrealDB Studio, Surrealist |
| STUDIO-STATUS:17 | 2026-10-30 | owner (earlier, superseded) | ruling | "The owner wants **Docker-hosted SurrealDB Studio as a server portal**, using the existing admin service. A desktop installation in Kasm does not satisfy that request." (superseded by :7) | SurrealDB Studio |
| STUDIO-STATUS:19, :32-37 | 2026-10-30 | agent | requirement | "Do not rename the old Surrealist portal and report that as Studio"; "Do not invent `surrealdb/studio`, Dockerize a desktop application as a substitute, expose private databases publicly". No official Studio image found (Docker Hub orgs: 5 repos). | SurrealDB Studio |
| STUDIO-STATUS:11 | 2026-10-30 | agent | acceptance | Studio 1.11.0 installed; launch failed; no `--no-sandbox` workaround; "Installed software, HTTP access, WebSocket access and a usable desktop/application are distinct acceptance states." | SurrealDB Studio |
| DEVBOX-ACCESS:5-9 | 2026-10-30 | agent | acceptance | Homepage correction deployed (Devbox tile -> `https://devbox.tilapia-skilift.ts.net/`; obsolete Surrealist tile removed; commit `61fa7576...`); "a usable browser desktop is not accepted yet" (KasmVNC WebSocket auth failed in automated browser). | n/a |
| DEVBOX-ACCESS:25-39 | 2026-10-30 | agent | contract | Endpoints: devbox URL, Basic auth realm `Websockify`, user `kasm_user`, credential in `C:/Users/matts/.secrets/devbox.env` `VNC_PW`; "kasm.env / historical Workspaces username `msalem` does not describe the live KasmVNC route". | n/a |
| DEVBOX-ACCESS:58 | 2026-10-30 | agent | requirement | "Do not reset credentials, disable authentication, alter shared SSO, or redeploy the devbox to compensate for an unproven cause." | n/a |
| SURREAL-TOOLS:7 | 2026-10-30 | owner | requirement | "Owner direction: Use the existing hosted SurrealDB servers. Original packages belong in the canonical B2 Case Vault; derived works belong directly in SurrealDB and are exposed through SurrealFS... One cohesive application, existing containers, preserved originals and unfinished work. Do not start the deferred agent-memory implementation." | SurrealFS |
| SURREAL-TOOLS:13-19 | 2026-10-30 | owner (candidates) / agent (assessment) | donor-selection | Owner supplied 3 candidates: surreal-codegen (Rust, WIP, SCHEMAFULL only) -> dev-time generation, compare with SurrealKit; surrealdb-client-generator (Zod/TS) -> external-server mode only, "do not introduce the temporary Docker path"; LangChain loader URL = HTTP 404, "Do not replace the native context reader based on a dead documentation link." | surreal-codegen, surrealdb-client-generator, LangChain SurrealDB loader |
| SURREAL-TOOLS:25-42 | 2026-10-30 | agent | requirement | 14 installed Surreal skills mapped; "Installing a skill is not installing its application"; `surrealkit` candidate "avoid three competing generation pipelines"; `surrealfs` skill is stale snapshot (2026-02-22, Rust/embedded) - verify against pinned source; `surreal-sync` "do not bulk-copy rejected processed data or add another normalization store"; `surrealism` optional, no decision; `surrealdb-agent-memory-docs` deferred. | SurrealKit, surreal-sync, Surrealism |
| SURREAL-TOOLS:46-54 | 2026-10-30 | agent | acceptance | Delivery order 1-5 (preserve/reconcile worktrees; placement/list contract + real B2; hosted Surreal + SurrealFS; workspace API; source-backed Brain/Taro/Synapse/RAGFlow in bounded increments, graph 37-family/432-predicate). "This order records the technical route, not a new approval gate." | n/a |

## 11. DR/SYNAPSE-DUCKDB2-DEPLOYMENT-20261030.md, WORKSPACE-CHUNKS-RELEASE-20261030.md, WORKTREE-RECONCILIATION.md, FREE-AGENT-REVIEW.md, FREE-PLACEMENT-REPORT.md

| file:line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| SYNAPSE-DUCKDB2:3 | 2026-10-30 | owner | requirement | "Owner scope: move retained DuckDB extraction out of PostgreSQL into a dedicated system, preserve parser output, orchestrate with Temporal, and persist extraction results in hosted SurrealDB rather than beside source originals." | DuckDB |
| SYNAPSE-DUCKDB2:7-9 | 2026-10-30 | agent | contract | Released: dedicated DuckDB `a6d4c407...` (app `6xjiaoeqy5czdag6dkltdixr`, 2.0.0, ports 9495 HTTP/9494 Quack); Go worker `c6aafd09...`; backend `7e82c1b3...` (app `f12skzwshwp85b1k4lbgm0pp`). | DuckDB |
| SYNAPSE-DUCKDB2:13-17 | 2026-10-30 | agent | contract | `DuckDBContextWorkflow` -> `duckdb_extract_context_activity` -> `duckdb_verify_context_activity`; writes complete native output columns into hosted Surreal `intake/workspaces` context records; originals unchanged; eleven templates (ChatGPT current/legacy, Claude, CSV, NDJSON, SMS XML, iMessage text, Facebook Messenger JSON/HTML, generic HTML, plain text); retain canonical JSON text alongside object projections. | DuckDB, Synapse |
| SYNAPSE-DUCKDB2:29 | 2026-10-30 | agent | acceptance | Scope limit: "does not claim all historical PG extraction callers have been migrated. Workbench UI wiring and the full donor Synapse model/retrieval/tool suite are separate." | Synapse, DuckDB |
| SYNAPSE-DUCKDB2:35-37 | 2026-10-30 | agent | acceptance | Final deployed acceptance recorded (plain text 1 record, ChatGPT 11 records; Synapse projection two grounded assertions; wrong-actor 404; DEV-write 409; unauthenticated 401). | Synapse, DuckDB |
| WORKSPACE-CHUNKS:3 | 2026-10-30 | owner | requirement | "Owner request: wire the retained chunk reader into Unit Workspace, use the real selected source and hosted data, deploy, and verify the actual workflow." | RAGFlow |
| WORKSPACE-CHUNKS:7-15 | 2026-10-30 | agent | contract | Release `5b104242...` on Workbench app `xjbuo6drbwjfby75lalk8bk7`; five product files; ChunkResults via `chunk-reader.tsx`; "Dev mode does not silently query Live." | RAGFlow |
| WORKSPACE-CHUNKS:19-28 | 2026-10-30 | agent | acceptance | "The requested **populated fresh-hosted-chunk workflow is not established by this release**"; 18 rows none with chunk preview; Super Index container lacks `PROPRIA_CONTEXT_SURREAL_URL`; `intake/workspaces` has SurrealFS `file` table not context schema; `/api/context/categories` 404. | RAGFlow |
| WORKSPACE-CHUNKS:57, :61 | 2026-10-30 | agent | acceptance | Delivery states: reader connection deployed; "populated chunk rendering, fresh hosted Surreal/SurrealFS payload readback and owner acceptance remain unverified." Rollback: set `git_commit_sha` back to `6818b9dc...`. | RAGFlow |
| WORKTREE-RECONCILIATION:7-13 | 2026-10-29 | agent | requirement | Never merge/copy a branch wholesale on diff counts; 17 worktrees + 18 unregistered; "Their presence is not deletion authorization." Main `410a3915f` contains `a41de3f3a`, `aba98beab`, `3c1e8e01e`. | n/a |
| WORKTREE-RECONCILIATION:25-34 | 2026-10-29 | agent | requirement | Retained work table: `68e829f6d` (Brain helpers, Taro reader, graph adapter, licenses), `4203a5fd1`/`64326b4f6`, `e8f31f132`, `76ae74eaa`, `e66f83600`, `25fcda7c5`, `ee88374fd`, `dd18a59e8`; "do not restart old harness work merely because it exists". | Brain, Taro, SBV, SurrealFS |
| WORKTREE-RECONCILIATION:38-42 | 2026-10-29 | agent | requirement | "Preserve the existing graph design": 37 family rows; `GRAPH-ROUTING-AND-HINDSIGHT.md` has older Neo4j/Weaviate routing - reconcile with hosted SurrealDB "Do not silently restore old stores or invent a replacement ontology." | n/a |
| FREE-AGENT-REVIEW:7-15, :19-25 | 2026-10-29/30 | agent | requirement | Super placement report "partially rejected" (false claims of missing files); Ultra stopped after 33 commands; "Do not implement the report's proposal to recreate those files"; next free-agent tasks need exact excerpts, structured comparison, cap. | n/a |
| FREE-PLACEMENT-REPORT (whole) | 2026-10-29 | agent (rejected) | n/a | Raw model response; its claims that `unitcontainers` Go files and SQL draft are absent are FALSE (FREE-AGENT-REVIEW:9-15). Useful only: `placement` package members: `CopyMember/VerifyMember/Finalize`, `Config{Bucket,Prefix}` requires `path.Base(Prefix)=="SourceCorpus"`, `validCategory` list (social, sms, calls, email, screenshots, photos, video, audio, geospatial, financial, public-record, documents, exports), `validBoundary` (`independent`/`atomic-package`), `validateUnit` rejects `PackageFormat` containing `ai-context`. | placement |

## 12. DR non-md files

| path | content | normative? |
|---|---|---|
| DR/DONOR-BASELINE-152.md | 152 historical rows (+3 new owner-supplied candidates `owner-20261030-001..003`); header lines 3,5: "Owner correction, 30 October: this is not the chosen-donor build queue"; "152 retained inventory entries, not 152 unique, approved, audited, or integrated donor applications." Per-row "Prior disposition" column recorded in section "Prior dispositions (152-row register)" below. | yes (register) |
| DR/DONOR-BASELINE-152.csv, .html | Spot-checked: CSV 152 data rows w/ same ids/columns (+`source_record`,`status_qualification`); HTML = searchable rendering of same table. Duplicates of .md. | duplicate |
| DR/INVENTORY.json | 155 entries (keys id, donor, source_url, source_record, prior_disposition, target, audit_status, coverage, report). Owner-bearing fields: legacy-110 source_record "Owner confirmed 2026-10-18 11:00 EDT; ADR-0060; modules/forks/timesketch/personal_case_authority/README.md; server/timeline/AGENTS.md"; legacy-122/123 "Claude 158b0721-...jsonl:6001,6014; owner-pasted recommendation"; legacy-123 "owner reference says no license"; legacy-127 "Recovered owner-discussed candidate"; 13 `reconciled-*` rows "current owner conversation and pasted prior-chat handoff; Additional owner-discussed coverage; not yet audited"; `owner-20261030-001..003` "Owner chat 2026-10-30". | yes (register) |
| DR/DOCSTORE-PUBLICATION-20261030.json | Receipt: six sources published, 1651 retained, zero retractions, hashes; indexing run `b07ad897...` failed `WorkerExitedBeforeReceipt`; "index_status: failed-before-worker-receipt; source publication verified; search indexing not established". | receipt only |
| DR/UNREGISTERED-DIRECTORIES.json | 18 retained dirs (`_worktrees/_transfer` etc.), "Unregistered directory; inspect retained work before any disposition". | artifact |
| DR/WORKTREE-PATCH-STATUS.json | 16 entries: path, head, patch_equivalent, patch_unique, tracked_dirty, classification. | artifact |
| DR/WORKTREES.json (1.7MB), `*.events.jsonl`, `*.exit.txt`, `*.stderr.log`, `*.ps1`, `publish_reconciliation.py` | artifact, no requirements. | artifact |
| DR/free-placement.prompt.txt, free-unit-workspace.prompt.txt | Agent task prompts (parent -> free agent). Restate rules: read-only, no edits/SQL, "Existing original-file catalog stays active. PostgreSQL catalog/control authority is retained for analysis; final processed-record retention is an open owner clarification. Derived content targets hosted SurrealDB. No new container, worktree, database or second placement writer." No new owner quote. | restates |

### Prior dispositions (152-row register), DR/DONOR-BASELINE-152.md (attribution unknown; carried from older registers)

| rows | disposition text | donors |
|---|---|---|
| 1 | "Comparison/reference; preserve selected Chonkie path" | chunklet-py |
| 2,3,5 | "Reference only in this stage" | RAGHub, code-graph-rag, Kuzu |
| 4,31,45 | "Unresolved project identity" | morluto, Psst.js, Oculus II |
| 6 | "Evaluate adapter for demonstrated format gaps" | xberg |
| 7,8 | "Fork/adapt compatible source; patterns-only work is not completed adoption" | Weavit UI, turbopuffer-gui |
| 9,10 | "Priority viewer donor" | Messenger viewers |
| 11,12 | "Evaluate/adapt bounded donor" | Gemini data-extractor, instagram_json_parser |
| 13-18, 25 | "Priority compatible chrome donor" | shadcn Charts, Origin/COSS, ReUI, Shadcnblocks, shadcn.io, 21st.dev, MynaUI |
| 19 | "Selection-aware assistance reference" | Cult UI |
| 20-24, 30, 32-33, 35, 38-40, 44 | "Retain; outside first intake/review slice" | Magic UI, Aceternity, Tailark, Velora, Skiper, Two.js, Raphael, Anime.js, Trading Vue, Pixi, Three.js, Zdog, Alpine radial |
| 26-29, 34, 36-37, 41, 43 | "Bounded visualization candidate" | FusionCharts, D3, Chart.js, Taucharts, Recharts, Highcharts, Chartkick, ApexCharts, Plotly container-aware |
| 42 | "Retained reference; fit pending" | CanvasJS |
| 46,47,91-101 | "Retain for later chronological/calendar surface" | TimelineJS, amCharts Serpentine (owner 23:33 EDT), FullCalendar and calendar libs |
| 48-77, 79-86 | "Retained reference; use only for a demonstrated viewer/interaction gap" | JS libs (amcharts... zim.js) |
| 78 | "Controlled fixture generation only" | faker.js |
| 87,89,90 | "Retained interaction candidate" | TodoMVC, Pragmatic DnD, dnd-kit |
| 88 | "Historical reference; not selected for new implementation" | react-beautiful-dnd |
| 102 | "Retain and extend existing integration" | SBV |
| 103,104,105 | "Retain existing target / stack / compatible existing component" | Glide, TanStack, react-resizable-panels |
| 106 | "Adapt inspection interaction after pin/license review" | RAGFlow |
| 107 | "Retain advanced operator tool; inspect reusable graph/record patterns" | Surrealist |
| 108,109 | "Retained engine candidate; declaration is not delivered UI" | react-calendar-timeline, vis-timeline |
| 110 | "Core maintained fork; primary timeline application, not merely a pattern donor" (INVENTORY: "Owner confirmed 2026-10-18 11:00 EDT") | Timesketch |
| 111 | "Preserve existing fork and native adapters" | Xplorer |
| 112,113 | "Retained form/admin reference; no store/runtime replacement" | Sanity, Directus |
| 114 | "Reuse only existing authorized bounded video tool where needed" | TwelveLabs |
| 115-118 | "Reuse existing bounded tool before writing another parser / conversion tool" | Docling, Unstructured, html2text, MarkItDown |
| 119,120 | "Preserve existing parser utility" | BeautifulSoup, lxml |
| 121 | "Preserve, test native-format compatibility" | chatminer |
| 122 | "Specific pattern recovered; exact repository/commit/license still unresolved" | goin18 |
| 123 | "Borrow stage-ladder interaction idea only; owner reference says no license" | naufal |
| 124 | "Retain admin-layout reference; not selected to replace React shell" | Modernize |
| 125,126 | "Existing tool to preserve; not a newly selected replacement" | Semantica, LangExtract |
| 127 | "Recovered owner-discussed candidate; verify source/license/fit before adoption" | regl-scatterplot |
| 128-131 | "adopt valuable internals as unified Propria modules; no automatic standalone donor service" (conversation/reflection extraction...; bitemporal...; SurrealDB search harness...; logical unit and agent working files with hybrid search) | Synapse, Brain, Taro, SurrealFS |
| 132-139 | "Retained target" (needs source reconciliation) | SBV, Retab/Extend, doc/media/geodata readers, Dremio, DuckDB/Quack, CocoIndex, B2/OpenList, Portkey |
| 140-152 | "Selected donor, existing module, or integration dependency; verify exact source" | Surqlize, surrealdb_extra, Vestigia, Evidence.dev, Chonkie, Retab, Extend, OpenList, Backblaze B2, SurrealDB Studio, LiteLLM, ContextForge, Temporal |

---

## 13. WR/TASKS.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :3-4 | 2026-11-16 | unknown | requirement | Scope: research increment then owner-authorized frontend wiring; "Claude owns backend gaps and every deployment. Dawarich is deferred for later discussion." | Dawarich |
| :6 | 2026-11-16 11:34 EST | owner | ruling | "Owner request: analyze entry points, chosen donors, cards and backend outputs; fit cards to code and the existing design system. Owner clarification at 11:34 EST: some donors may provide inspiration or direction; avoid as much hand-rolled code as possible. This clarification governs the recommendations; transplantation is not required for every donor." | all donors |
| :20 | 2026-11-16 12:47 EST | owner | ruling | Dawarich: "integration deferred by owner 12:47EST". | Dawarich |
| :25 | 2026-11-16 13:18 | owner | ruling | "Package-owned drafts, owner 13:18 correction": per-package tab storage; "No workflow-owned draft identity". | n/a |
| :29 | 2026-11-16 | owner(agreed contract) | ruling | F2B: "Journaled speaker/date/conversation-label/relevance choices + G2 readback are the agreed contract; no in-place plan rewrite required." | n/a |
| :19 | 2026-11-16 | agent | contract | Register doc coverage: DONORS-001-025/026-085/086-127 cover 127 rows; REGISTER-152-SUPPLEMENT maps 25 later rows; DONOR-BOUNDARIES adds later UI kits. | all |
| :34 | 2026-11-16 | agent | requirement | Preflight limitations (CCC refused protected-run guard "left intact"; Memsearch internal error; Docstore partial) "are research coverage limits, not permission to change the services." | n/a |

## 14. WR/HANDOFF.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :5 | 2026-11-16 12:46-12:50 EST | owner | ruling | Matt's continuation: "commit the main review and all Research reports/analysis, send Claude the handoff using Agent-to-Agent Bridge, and defer Dawarich. Matt confirmed the division: Codex frontend wiring using the review's order and card handoffs, reporting each card ready for deployment; Claude backend gaps and all deploys." | Dawarich |
| :11 | 2026-11-16 | agent | requirement | "Every executable check ran in the existing VPS devbox, not the workstation." | n/a |
| :13 | 2026-11-16 | owner | ruling | "The owner clarified that drafts belong to a package, with file/revision and delivery coordinates inside. Case data is allowed in this chat/transcript for discussion and strategy. The private dev-resources publication restriction remains." | n/a |
| :15 | 2026-11-16 | agent | contract | F2B label "blocker" corrected: handoff keeps original plan immutable and stores explicit owner choices; relevance readback does not establish analysis move/hiding; created-work targets and Brain consumers remain backend work. | n/a |
| :17 | 2026-11-16 | agent | open-decision | F3/F4 blocked until held-candidate/Conflicts/batch-ID and work-product row/horizon contracts exist; "No browser call directly to Brain and no invented dataset/route is selected." | INITE Brain |
| :37 | 2026-11-16 | agent | donor-selection | "No 127/152-library install is requested. Retab UI/Extend UI public frontend kit identities are resolved; hosted extraction is not selected. Dremio/RAGFlow/SBV retain real source reuse. Weavit/turbopuffer inspection remains Storybook-only. Timesketch follows later option B, vis-timeline plus current Surreal/Activities." | Retab UI, Extend UI, Dremio, RAGFlow, SBV, Weavit, turbopuffer, Timesketch |
| :41-49 | 2026-11-16 | agent | requirement | Work order F0..F4; Codex frontend scope = Workbench client + receipt docs; "Codex does not deploy or submit ordinary review decisions as Matt." | n/a |
| :51 | 2026-11-16 | agent | requirement | Claude-owned: canonical P2 plan read route, applied-decision readback, agent-start/held-draft/commit/restart-stage backend, review authorization, Brain/view-route gaps, deployment, initial real E1 chatgpt run identity; "the frontend does not invent endpoints." | n/a |
| :59 | 2026-11-16 | agent | requirement | "No file move/rename, detector extraction, automatic evidence promotion or Dawarich implementation is part of this frontend lane." | Dawarich |
| :61 | 2026-11-16 | agent | acceptance | Each card receipt records state per exit (checked live / built not checked / blocked with exact prerequisite / failed with actual output). "A build does not become owner acceptance." | n/a |

## 15. WR/REVIEW.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :7 | 2026-11-16 12:46-12:50 | owner | ruling | Owner continuation: commit review, A2A handoff to Claude, defer Dawarich; Codex owns frontend wiring, Claude backend gaps and every deployment. | Dawarich |
| :15 | 2026-11-16 | agent | requirement | "Keep Propria's approved shell, token system and source identity... Transplanting every donor is not a requirement." | all |
| :17 | 2026-11-16 11:34-11:36 EST | owner | ruling | "Matt's clarification in this chat on November 16 at 11:34-11:36 EST prioritizes minimizing hand-rolled code and drawing on existing, tested shapes and formats. Evaluate the total code and maintenance burden, including adapter code. A superficially reusable application that needs a second router, controller, store and API can cost more than a focused component. Conversely, do not rebuild a mature capability because its first wrapper is disconnected." | all |
| :19 | 2026-11-16 | agent | ruling-attrib | "The practical order is: existing connected Propria component; compatible maintained package; isolated donor internals; donor interaction/data pattern; custom implementation only for the remaining product-specific gap. This review's recommendation, not a newly invented global rule." | all |
| :24 | 2026-11-16 | unknown | contract | "The owner's new donor clarification was saved and read back in the same donor conversation, sequences 9-11" (Engram `conv_ijQJ3txhfp5dMcu3t5Sov`). | n/a |
| :37-45 | 2026-11-16 | agent | contract | Entry points: twelve overview cards + Context and Document Reader as extra expanded destinations; selected-source nav; one Platform app (`server/api/main.py:73,116,125`); aliases `/api/context-reader`, `/api/unit-catalog`, `/api/intake/packages`; container overview `server/api/intermediate_routes.py:169`; "Do not introduce a donor-specific service or another relay". | n/a |
| :47-59 | 2026-11-16 | agent | contract | Identity set: `container_id + membership_revision`; `package_id (unit_id in canonical reader)`; `occurrence_id + version_id + generation_id`; `conversation_id + ordinal/native locator`; `item_id + revision_id + publication_id`; `workflow_id + file_key`; `plan_ref + plan_revision` (P2); `batch_key + revision` (P3). "A display name, path or list index never substitutes for stable identity." | n/a |
| :61 | 2026-11-16 | agent | requirement | TanStack Router owns shareable selection/view/filter state; Query owns remote reads; identity in cache keys; "no framework migration is recommended." | TanStack |
| :67 | 2026-11-16 | agent | donor-selection | Sources/Dremio: port pinned `799ccbda47e6f2e1bfacf1ccbded174e00d4150a`; keep tree->list->details; "The container is the full dataset under current owner rules; do not inherit the port's older package-as-dataset assumption. Wiki/label writes remain unavailable." | Dremio |
| :68 | 2026-11-16 | agent | donor-selection | Messages/SBV: actual SBV-derived `MessageBubble` in use; "Bubble reuse alone is not full fork parity." Preserve holder-relative direction and format fields. | SBV |
| :70 | 2026-11-16 | agent | donor-selection | Knowledge Processing/RAGFlow: pin `bcbfc676...`; one card with Proposed/Completed; "Reuse RAGFlow result/preview composition rather than restoring a separate datasets app." | RAGFlow |
| :71 | 2026-11-16 | agent | donor-selection | Weavit `VectorView` + turbopuffer `PropertyInspector`: "Secondary inspectors inside chunks/search detail... Do not create new primary cards, vector databases or controllers." | Weavit UI, turbopuffer-gui |
| :74 | 2026-11-16 | agent | donor-selection | Timeline: Timesketch fork retained, `vis-timeline` installed but no runtime import; "The basic existing package timeline is not full Timesketch adoption. Keep message posting times separate from asserted event dates and discovery times." | Timesketch, vis-timeline |
| :75 | 2026-11-16 | agent | donor-selection | Graph: bounded graph + relationship list; "do not turn structural package links into interpersonal claims." | graph |
| :76 | 2026-11-16 | agent | donor-selection | Geo: "Evaluate keeping Dawarich's Ruby HTTP backend ... versus adopting its plain-JS MapLibre units" - "Owner subsequently added Dawarich as a serious functional foundation"; decisions explicit in DAWARICH-COMPATIBILITY.md; no integration. | Dawarich |
| :77 | 2026-11-16 | agent | donor-selection | Documents: Retab UI -> `sacha-ichbiah/retab-ui`, Extend UI -> `extend-hq/ui`; evaluate their viewer/citation/OCR/field-review before custom review machinery. | Retab UI, Extend UI |
| :80 | 2026-11-16 | agent | donor-selection | Agent Chat: Ant Design X + TanStack AI "strongest existing example of package reuse"; preserve "owner's compact composer/model-picker exception and top-middle placement". | Ant Design X, TanStack AI |
| :82-84 | 2026-11-16 | agent | contract | Pins from manifests: `src/donors/{dremio,weavit-ui,turbopuffer-gui}/UPSTREAM.json`, `src/platform-ui/donors/ragflow/UPSTREAM.json`, SBV/Timesketch `UPSTREAM.md`; `docs/DONORS.md` "currently understates the newer RAGFlow product consumers and says Weavit/turbopuffer are unpinned"; "Xplorer remains the separate file-management project, not the Sources picker." | RAGFlow, Weavit, turbopuffer, Xplorer |
| :88 | 2026-11-16 | agent | requirement | Display: "use semantic `--pw-*` roles and the existing shared grid theme; do not import a donor's global theme or introduce another palette. The older root `design-contract` is not the current Workbench theme authority." | n/a |
| :92 | 2026-11-16 | agent | requirement | "Preserve the owner's Agent Chat placement and separate Messages/Context domains... do not add empty cards or silently replace an approved domain." | n/a |
| :112 | 2026-11-16 | agent | requirement | Counts must reflect actual contract; overview bounded (20 packages, truncation); "never turn a returned-page length into a total or a caught read failure into zero results." | n/a |
| :114-116 | 2026-11-16 | agent | requirement | Reuse shared registry/generated contracts; format inspector "without becoming a second parser configuration system"; "Synapse/Taro remain selected investigation references in the donor register ... complete current runtime consumption remains unverified." | Synapse, Taro |
| :120-123 | 2026-11-16 | agent | open-decision | Integration findings: (1)(2) resolved concurrent-source observations; (3) P2 persisted plan lacks browser GET -> authorized read of existing plan ref; (4) search backend registered but `page.tsx` disables Search. | n/a |
| :127-134 | 2026-11-16 | agent | acceptance | Suggested implementation order 1-6 with observable checks; "All later installs, builds, lint, tests and browser checks belong in the existing VPS devbox... The decisive acceptance is the real source-linked workflow in the served application, followed by owner review of the appearance." | n/a |

## 16. WR/DONOR-BOUNDARIES.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :6 | 2026-11-16 | owner(attrib.) | ruling | "Matt's governing direction is to fit cards to actual backend output, minimize hand-rolled code, and reuse established shapes, formats and functionality. A donor can contribute an intact application, a library, real component code, or a useful pattern. The amount must be explicit." | all |
| :19 | 2026-11-16 | agent | contract | Source register `docs/planning/workbench-rebuild-20261018/DONOR-ADOPTION.csv` (127 rows); "Coverage ... does not mean all 127 are distinct applications". | all |
| :27-42 | 2026-11-16 | agent | donor-selection | Later UI/agent families: Cloudscape = pattern inspiration, no theme migration; Carbon data table = interaction inspiration, "Keep Glide for heavy editable grids"; CopilotKit = conditional integration, "No second chat history/controller"; Prompt Kit = part/reference; assistant-ui = conditional; AI Elements = part only, deprecation end Nov 2026 (resolve successor before adoption); Vercel AI SDK = alt runtime only for named gap; TanStack AI = retain installed; Ant Design X = retain; OpenAI SDK = whole official client if needed; Claude Agent SDK = bounded agent-service if needed; BoardUI = pattern + one block; AdminLTE roundup = reference; Ginexys Table IDE / Construct / Document Workbench = deferred part/reference. | CopilotKit, Prompt Kit, assistant-ui, AI Elements, Vercel AI SDK, TanStack AI, Ant Design X, OpenAI SDK, Claude Agent SDK, BoardUI, Cloudscape, Carbon, Ginexys |
| :48-54 | 2026-11-16 | agent | donor-selection | MapLibre plugins: geocoder = whole UI plugin; Nazka spiderfy = whole selected plugin; WaterGIS export = whole installed control; Temporal control = whole selected playback control; MapLibre theme = selected CSS/theme bridge scoped to maps. | MapLibre plugins |
| :58-64 | 2026-11-16 | agent | donor-selection | Reconciled boundaries 1-7: Sources keep Dremio-derived path; Metadata reuse Retab/Extend viewer/field components; Knowledge Processing "retain Chonkie/engine ownership and current RAGFlow preview/results subset", vector/property viewers secondary; Investigation: "Timesketch/Synapse/Taro provide domain behavior to preserve selectively"; Geo: Dawarich deferred 12:47 EST; Agent Chat Ant X + TanStack AI; Processing tools: "Detector candidacy never triggers extraction, and adopting a converter does not select its whole orchestration/server stack." | multiple |
| :66 | 2026-11-16 | agent | requirement | Smallest useful review record per selected unit: "exact upstream/pin and files, retained capability list, required dependencies, source/output/selection mapping, token/lifecycle mapping, observed parity and upgrade owner." | all |
| :72-85 | 2026-11-16 | agent | contract | Data/display shape table (container/package catalog tree/list/detail; native conversation virtualized messages; P1 field comparison; P2 source-aligned boundaries; P3 selectable queue; timeline event time vs posting vs discovery; geo synchronized map; documents overlay; media player+transcript; run progress stage ladder). "The custom work left is principally these adapters, exact identities, state/lifecycle composition and Propria's review decisions." | n/a |

## 17. WR/DAWARICH-COMPATIBILITY.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :4 | 2026-11-16 12:47 EST | owner | ruling | "**deferred by Matt on 2026-11-16 at 12:47EST for later discussion**. Retain this source-backed research; no implementation choice or architecture exception is approved." | Dawarich |
| :8 | 2026-11-16 | owner | donor-selection | "Matt describes its basic functionality as about 85% of the desired experience. That is the owner's assessment of fit, not a measured implementation-completeness percentage... evaluate Dawarich as a Geo foundation rather than treating it only as visual inspiration. It is not a replacement for Propria's document, messaging, legal, intake or case-wide review platform." | Dawarich |
| :6 | 2026-11-16 | agent | open-decision | "retaining the whole backend does not preserve Propria's present SurrealDB-only domain-data rule automatically"; PostGIS ownership. | Dawarich |
| :12-14 | 2026-11-16 | agent | contract | Pin `f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe`; existing Coolify app `dwarich` UUID `qydeoikhl57nxtqyepn05gyz` `running:healthy`, image `freikin/dawarich:latest`; running revision not checked. | Dawarich |
| :21-28 | 2026-11-16 | agent | contract | Stack comparison (Rails 8.1/Ruby, Turbo/Stimulus, MapLibre 6.16.0 vs Workbench 5.21.1, PostGIS, Sidekiq/Redis, `/api/v1`). | Dawarich |
| :36-42 | 2026-11-16 | agent | donor-selection | Functionality worth preserving: points API paginated/scoped; MVT tile layers; visits/places/trips ("visit status is a domain label; cannot confer Propria analysis/evidence approval"); daily chronology (31-day API limit); replay manager; route segmenter/flight arcs; `Points::Move` + edit history ("Propria must preserve the recorded value and record a correction separately"). | Dawarich |
| :50-58 | 2026-11-16 | agent | open-decision | Integration directions table; recommendation "evaluate the first two options as the leading reuse paths. Keep Ruby intact during the evaluation. The next decision is whether Dawarich may retain a PostGIS working projection, or whether Propria's existing storage rule must remain literal... No architecture exception is approved." | Dawarich |
| :76-80 | 2026-11-16 | agent | requirement | Linkage: carry container/package/member/version/generation + native occurrence locator; donor IDs as mapping only; one-to-many occurrence mappings; "Keep context/analysis/evidence stage in Propria"; `VisitsController#update_visit` auto `status='confirmed'` is donor rule not P3 tick; "No import or derivation starts before package adoption"; same-origin scoped MVT, no broad API key in browser. | Dawarich |
| :84-90 | 2026-11-16 | agent | acceptance | Next proof steps 1-5 (identify running version; capability checklist from owner's actual screens + operational definition of "85%"; bounded read through adapter; one JS map/replay unit in React lifecycle incl. empty range/failed/repeated timestamp/cross-midnight/antimeridian; reviewed correction w/ stale-revision handling). "Do not install a second test service or use production as a test sandbox." | Dawarich |

## 18. WR/DONORS-001-025.md (agent matrix; "Recommendations are agent inferences ... not new owner adoption decisions", :5)

All rows who=agent, kind=donor-selection, 2026-11-16. Row number (register row) | donor | recommended mode/amount | key exclusion.

| line | donor | agent mode | boundary |
|---|---|---|---|
| :9 | 1 chunklet-py | Reference for P2 boundary inspection; library adapter only for measured Chonkie gap | no second default chunker |
| :10 | 2 RAGHub | Discovery/reference only | no engine/index/card |
| :11 | 3 code-graph-rag | Reference/defer for dev tools | no competing case index/graph |
| :12 | 4 morluto | Unresolved (profile, not repo); no recommendation | "do not silently choose a current project" |
| :13 | 5 Kuzu | Reference/defer (README announces archival) | no SurrealDB replacement |
| :14 | 6 Xberg | Conditional whole library behind existing Activity for demonstrated format/OCR gap | no standalone server/second owner |
| :15 | 7 Weavit UI | Part: existing VectorView; reference for search inspection | exclude store/auth/admin; no new Weaviate |
| :16 | 8 turbopuffer-gui | Part: existing read-only property inspector | exclude Electron/store/writes/deletes |
| :17 | 9 Messenger viewer topic | Reference/alias group | not a codebase |
| :18 | 10 FB-Messages-Archive-Explorer | Select media/navigation logic for demonstrated SBV gaps; reading workflow inspiration | no second folder intake/archive deletion |
| :19 | 11 data-extractor (Gemini) | Narrow native-field mappings if existing parser lacks; else reference | no inactivity heuristic replacing subject segmentation |
| :20 | 12 instagram_json_parser | Selected format mappings; report/navigation inspiration | no extraction inside detection/hash gate |
| :21 | 13 shadcn Chart | Composition inspiration first; code only for current chart gap | prefer current ApexCharts |
| :22 | 14 Origin->COSS | Part: one missing primitive | no wholesale replacement |
| :23 | 15 ReUI | Part: filters, stage/trace detail, controls | preserve Glide |
| :24 | 16 Shadcnblocks | Inspiration; one concrete block | no template migration |
| :25 | 17 shadcn.io | Part after selecting compatible variant | - |
| :26 | 18 21st.dev | Discovery/inspiration | - |
| :27 | 19 Cult UI | Inspiration + one control | no Next/Vercel AI runtime |
| :28 | 20 Magic UI | Inspiration/defer | - |
| :29 | 21 Aceternity | Inspiration; selective | - |
| :30 | 22 Tailark | Reference/defer | not a Workbench solution |
| :31 | 23 Velora UI | Inspiration + narrow component | no Glide replacement |
| :32 | 24 Skiper | Inspiration/defer | - |
| :33 | 25 MynaUI | Part: Metadata form/header/empty-state | preserve tokens, Lucide, grids |
| :39 | Dremio | Part: already ported tree/list/details; "Map container to full dataset. Exclude engine, reflections, another catalog and imitation Dremio REST domain. Wiki/tag writes need actual platform support." | Dremio |
| :40 | RAGFlow (also row 106) | Part: existing copied previews/results; bind P2 stored plan + completed generations to Propria locators; "Exclude full server, duplicate dataset/parser/vector authority." | RAGFlow |
| :41 | SBV (also row 102) | "Complete selected parser capability through current fork/engine; Part UI. Use full native/media/call workflow as parity list. Exclude SQLite/auth silo and applying XML schema to AI/native source types." | SBV |
| :42 | Retab UI | Part: FileViewer/SourcesViewer/field/OCR units with backend DTO adapters; exclude hosted extraction, new schema authority | Retab UI |
| :43 | Extend UI | Part: viewer, citation/box, structured-review; exclude hosted processing/fraud/e-signing/store, "automatic acceptance on visual edits" | Extend UI |
| :45 | (note) | Retab/Extend public frontend kit identities resolved (stale "unresolved" statement corrected) | Retab, Extend |

## 19. WR/DONORS-026-085.md (agent, 2026-11-16; "proposed boundaries, not new installation choices", :5; R/P/U read depth)

| line | rows / donor | agent amount |
|---|---|---|
| :11 | 26 FusionCharts | Reference; whole module only for named chart gap |
| :12 | 27,51 D3 | Selected modules (chiefly existing d3-force); no hand-built charts |
| :13 | 28,50 Chart.js | Reference/alternative only for demonstrated gap |
| :14 | 29 Taucharts | Reference |
| :15 | 30 Two.js | Reference |
| :16 | 31 Psst.js | Unresolved; "Do not substitute a similarly named pub/sub library" |
| :17 | 32 Raphael | Reference |
| :18 | 33,61 Anime.js | Reference or scoped for approved transition; "Choose one animation owner" |
| :19 | 34 Recharts | Whole components if demonstrated gap; keep Apex |
| :20 | 35 Trading Vue | Historical reference only (not maintained) |
| :21 | 36 Highcharts | Reference; Gantt = scheduling not forensic time |
| :22 | 37 Chartkick | Reference |
| :23 | 38 Pixi | Reference; whole renderer only for measured large viz |
| :24 | 39,83,84 Three.js / games | Reference; model viewer preferred for 3D |
| :25 | 40 Zdog | Visual reference only |
| :26 | 41,49 ApexCharts | "Retain installed chart library and complete supported chart components" |
| :27 | 42 CanvasJS | Reference/alternative only |
| :28 | 43 Container-Aware Plotly | Resize inspiration; no code-copy/new dependency (primary code unavailable) |
| :29 | 44,52 Alpine / radial demo | Pattern inspiration; no Alpine island |
| :30 | 45 Oculus II | Composition inspiration only (primary code not retrieved) |
| :31 | 46 TimelineJS | Reference or widget for curated presentation chronology; no replacement of Timesketch-derived behavior |
| :32 | 47,48 amCharts Timeline/Serpentine | "Actual selected module/series if the registered serpentine presentation is pursued"; "No hand-drawn curved imitation" |
| :33 | 53 Tippy | Only if existing tooltip cannot meet requirement |
| :34 | 54 Swiper | Whole React component for real sequential media-preview need |
| :35 | 55 Fancybox | Potential complete media viewer pending comparison |
| :36 | 56 lightGallery | Whole React/headless viewer w/ needed plugins for missing attachment capability |
| :37 | 57 Dragula | Reference/compatible library; "Provide non-drag route" |
| :38 | 58 Hammer | Reference |
| :39 | 59 flip.js | Unresolved |
| :40 | 60 Lenis | Reference for readers |
| :41 | 62 Motion | Selected React hooks as first animation candidate if needed |
| :42-55 | 63-76 Lottie, polymorph, Splitting, VFX, tsParticles, GSAP + plugins (CustomEase, Draggable, DrawSVG, Observer, ScrambleText, ScrollTrigger, SplitText), TweenMax | Reference/conditional; "Presentation DOM splitting is not Chonkie/semantic segmentation"; exclude source text/names/citations/counts from scramble; no scroll controller without benefit |
| :56 | 77 date-fns | Selected functions alongside existing time helpers; "Never infer dates/zones or merge happened/discovered/recorded clocks" |
| :57 | 78 Faker | Dev-only generator; "No canonical case data, fake card metrics" |
| :58 | 79 rgba.js | Unresolved |
| :59 | 80 Leaflet | Alternative/reference; preserve MapLibre |
| :60 | 81 Howler | Whole playback library for actual unmet audio-player need |
| :61 | 82 model-viewer | Whole viewer only for supported 3D original |
| :62 | 85 p5 | Future prototype/reference |
| :64 | summary | "Keep ApexCharts, MapLibre, Glide and TanStack where already selected and connected. D3 is a toolbox... Select one animation owner for an interaction." |

## 20. WR/DONORS-086-127.md (agent, 2026-11-16; "Recommendations are proposals under current owner rules", :5)

| line | rows / donor | agent amount |
|---|---|---|
| :9 | 86 ZIM | Reference/defer |
| :10 | 87 TodoMVC | Reference for compositional state |
| :11 | 88 react-beautiful-dnd | Historical behavior reference; archived; no new dependency |
| :12 | 89 Pragmatic DnD | Whole library for real file-drop/complex-drag need |
| :13 | 90 dnd-kit | Selected library for concrete React sorting; "choose it or Pragmatic per interaction" |
| :14 | 91 FullCalendar | Whole calendar for actual appointments; no investigative-timeline substitution |
| :15-25 | 92-101 Calendar.js, TOAST, jsCalendar, EventCalendar, Caleandar, Evo, CalenStyle, DHTMLX, calendar-javascript-lib, jquery-calendar-bs4 | Alternatives/inspiration; "select one calendar"; no jQuery |
| :26 | 103 Glide | "Retain whole library and shared grid theme" for large/editable tables |
| :27 | 104 TanStack Table/Router/Query | Retain |
| :28 | 105 react-resizable-panels | Retain for panes |
| :29 | 106 RAGFlow | Part selected previews/results; no server/store/processing engine |
| :30 | 107 Surrealist | "Operator application and inspection inspiration; no direct DB commands/credentials as ordinary card interface" (now superseded by SurrealDB Studio) |
| :31 | 108 react-calendar-timeline | Alternative/reference; no silent substitution for selected vis-timeline |
| :32 | 109 vis-timeline | "Selected renderer library; Propria supplies source/time/review/persistence semantics" |
| :33 | 110 Timesketch | "Part behavior/analyzers plus vis-timeline under later owner option B. No OpenSearch or whole Vue app adoption" ("Later option B supersedes old whole-app CSV wording") |
| :34 | 111 Xplorer | "Retain separate file-management/sorting scope; Dremio remains picker. No Tauri runtime in Workbench" (source: later owner clarification from Engram donor conversation) |
| :35 | 112 Sanity | Typed-form/patch/diff inspiration; no runtime/second schema authority |
| :36 | 113 Directus | Editing/field/scope/revision inspiration; exclude backend |
| :37 | 114 TwelveLabs | Bounded provider API via Activities; no corpus-copy |
| :38 | 115 Docling | "Whole selected conversion library/tool behind existing Activity. Preserve original plus structure; exclude independent chunking/server/model pipeline by default" |
| :39 | 116 Unstructured | Selected partitioner for format gaps |
| :40 | 117 html2text | Whole small converter; "Conversion is not reversible span mapping" |
| :41 | 118 MarkItDown | Bounded library; no pre-intake conversion, "Markdown-as-original" |
| :42-43 | 119,120 BeautifulSoup, lxml | Existing utility |
| :44 | 121 chat-miner | Selected parser modules via current adapters; preserve extra native fields; no generic human dataframe for AI |
| :45,46 | 122 goin18, 123 naufal | Unresolved inspiration only; no code |
| :47 | 124 Modernize | Density/navigation inspiration; no Bootstrap |
| :48 | 125 Semantica | Part existing extractors + provenance mechanics; local `server/vendored/semantica/UPSTREAM.md` pin `fcaebe9b...` |
| :49 | 126 LangExtract | "Whole selected extractor library plus grounded inspection patterns"; no automatic commit |
| :50 | 127 regl-scatterplot | "Whole renderer through current adapter for expanded embedding-neighborhood inspection"; "Proximity is not factual support"; package 1.16.0; runtime consumption unverified |
| :56 | INITE Brain | "Whole selected existing service behind unified API, current clean brain namespace and approved P3 held-output boundary. Exclude upstream auto-promotion/forgetting/redaction/independent pipeline assumptions and new frontend." |
| :57 | Synapse | `jawciu/synapse` pin `e0be1ca5...`; "Part useful extraction/graph mechanics as existing Activities; source-grounded investigator interaction inspiration. Exclude psychotherapy/demo ontology, automatic factual claims, its auth/standalone service, default models and second loop." |
| :58 | Taro | "Part registered Investigate/tool/query mechanics and trace presentation. Keep current engine/authorization/state; no new LangGraph runtime, ecommerce app, sample data or separate search store." |
| :59 | SurrealFS | "Whole selected filesystem/access abstraction for container-derived data. No source catalog replacement, per-container infrastructure or bypass of package identity." (upstream beta, Surreal 3.x; "a specific upstream status, not a new global gate") |
| :60 | OpenList | Existing secondary access service when useful; no catalog/processing replacement |
| :61 | DuckDB | "Whole existing server/library capability through registered format templates. No browser parser, parallel store or pre-intake normalization." |
| :62 | Chonkie | "Whole selected chunking capability behind engine; neural for AI under owner rule." Exclude API/SQLite pipeline store. |
| :63-65 | MapLibre plugins, Vestigia, Xberg row 6 | See DONOR-BOUNDARIES; "Vestigia is existing Propria product code"; "aliases do not authorize duplicate integrations." |

## 21. WR/REGISTER-152-SUPPLEMENT.md

| line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| :3 | 2026-11-16 | agent | requirement | "its CHOSEN-DONORS document explicitly says historical mention is not selection and does not authorize 152 integrations. These entries are documentation/role recommendations, not new runtime choices." | n/a |
| :10 | 2026-11-16 | agent | donor-selection | DuckDB/Quack: "Existing server/query capability behind registered operations. No browser DB or new general store." | DuckDB, Quack |
| :11 | 2026-11-16 | agent | donor-selection | CocoIndex: "Existing bounded indexing implementation; current private fork where required. No pre-intake text processing or second case index." | CocoIndex |
| :12 | 2026-11-16 | agent | donor-selection | B2/OpenList: "Keep B2 originals/versioned locators and existing secondary access. They do not confer catalog membership or processing state." | OpenList, B2 |
| :13 | 2026-11-16 | agent | donor-selection | Portkey: "Historical reference under the current LiteLLM direction; no gateway cutover is implied." | Portkey, LiteLLM |
| :14-15 | 2026-11-16 | agent | donor-selection | Surqlize conditional server/dev library for measured typed-query gap; surrealdb_extra reference/defer. | Surqlize, surrealdb_extra |
| :16 | 2026-11-16 | agent | donor-selection | Evidence.dev reference/conditional reporting framework; "No case-evidence store or React graph renderer implied by its name; no extra BI stack now." | Evidence.dev |
| :18 | 2026-11-16 | agent | donor-selection | SurrealDB Studio existing operator tool/reference; "no supported embed or self-hosted-image claim." | Studio |
| :19-21 | 2026-11-16 | agent | donor-selection | LiteLLM "Whole existing model gateway; no new agent loop"; ContextForge "Whole existing tool gateway plus selected plugins only; no duplicate platform domain APIs or workflow engine"; Temporal "Whole existing execution substrate". | LiteLLM, ContextForge, Temporal |
| :25-27 | 2026-11-16 | agent | donor-selection | Three tooling leads (surreal-codegen WIP dev-only; surrealdb-client-generator external-server mode only, schema-file mode creates temporary Docker database "outside this project's test rule"; LangChain loader 404, "no substitute ... is selected"). | surreal-codegen, surrealdb-client-generator, LangChain loader |
| :29 | 2026-11-16 | agent | requirement | "Later owner store/engine/routing decisions override old snapshot dispositions. Full primary manuals and runtime parity are required only for the exact unit selected for implementation." | n/a |

## 22. WR/RESEARCH-DONOR-SOURCE-AUDIT.md (agent, source snapshot 861db9edd)

| line | quote | donor |
|---|---|---|
| :12 | Dremio `dremio/dremio-oss` 26.0.5 pin `799ccbda...`: "Keep actual navigation. Wiki/label writes explicitly unavailable. Older capability document maps virtual dataset to package, conflicting with current container=full dataset. Correct interpretation/adapter; exclude engine, Redux/router, SQL editor and catalog authority." | Dremio |
| :13 | RAGFlow active pin `bcbfc676...` (old register pin `94369fc`); "No new chunker/model call/synthetic preview or separate datasets/backend application." | RAGFlow |
| :14-15 | Weavit `98eb44474fda494c9fb1ac595bc4113e74bfce39`; turbopuffer `395c98f3b435327cb99254aa164cc874650f6e23`: Storybook-only consumer; use as secondary inspector; "No primary vector card, Weaviate store, desktop/admin host or fixture-as-product data." | Weavit, turbopuffer |
| :16 | SBV: UPSTREAM.md lowcarbdev/sbv + `Cursedpotential/sbv-forensic`, tag v0.1.11; "Bubble reuse is not full fork parity"; "A pulled tag is not a pin for every current fork addition." | SBV |
| :17 | Timesketch fork tag 20260630 `10dd077c6fe3b5e74fd9e28cd3ac1ef6c7c85849`; "Do not report fork/package timeline as completed Timesketch integration... Later owner option B controls the old whole-app description." | Timesketch |
| :18 | Retab/Extend frontend kits resolved; "does not establish installed code or public hosted extraction engines." | Retab, Extend |
| :19 | Brain/Claims: "Do not reuse historical authority model [PostgreSQL/partition]". | Brain |
| :20 | Ant X + TanStack AI installed (Markdown 2.10.0, AI 1.4.0, ai-client 1.1.0, ai-react 1.0.2). | Ant X |
| :43 | "The register understates newer RAGFlow consumers and incorrectly calls Weavit/turbopuffer unpinned. Reconcile current owning edits before changing docs/DONORS.md." | RAGFlow |
| :45 | "Dawarich implementation is deferred by the owner on November 16 at 12:47EST ... This report authorizes no integration architecture." | Dawarich |

## 23. WR/RESEARCH-BACKEND-SOURCE-AUDIT.md (agent)

| line | quote | donor |
|---|---|---|
| :6 | "Reuse the existing Platform app, canonical reader selection and per-file E1 contracts. ... A backend/store/processing path per card duplicates existing ownership." | n/a |
| :13-21 | Feed table: unified backend `server/api/main.py`; `/api/studio`, `/api/live`, `/v1/studio`; `/api/context-reader`,`/api/unit-catalog`,`/api/intake/packages`; overview `container-context-overview/v1`; shared search; "Evidence search ... returned explicit 501 ... Unsupported capability differs from successful empty results". | n/a |
| :25 | Identity list (same as REVIEW.md:47-57); "Names and physical paths are display/location attributes; rename/consolidation does not change original identity." | n/a |
| :33-39 | Review contracts: P1 (`routes.py:256`, request_key/file_key/proposal revision/approved_fields/corrections/relevance); P2 (`:270`, file_key/plan_revision/approval/scoped corrections/relevance; "Boundary corrections cannot accompany approval: they re-chunk and return for review"); P3 (`:280`, batch/revision/ticked & rejected IDs/corrections/flags/relevance/conflicts; "Unticked stays held"). "Decisions persist before Temporal Update delivery"; "Ordinary decisions are owner-only; signed-in agents may read pending"; "Pauses do not time out, with reminders 24h"; disabled Brain = `held_brain_stages_off`. | n/a |
| :43-49 | Output meaning: activity progress must not use a single complete badge; native range = message posting time not event/discovery time; created works retain full text/digest/immutable revision; chunk plan `package_chunk_plan.payload_json` + `PlanStore.get`; overview bounds 20 packages / 50,000 records / 5,000 conversations / 100 work previews. "Unavailable/no output/waiting/failed/unsupported are different." | n/a |
| :54 | Plan reader route assigned to Claude's builder. | n/a |
| :58 | First connected slice: container -> package/occurrence -> conversation/record -> saved work revision -> original return; then P1/P2/progress, then P3; Timeline/Graph consume same identities. | n/a |

## 24. WR/RESEARCH-F0-OWNERSHIP.md, F1-BACKEND-CONTRACTS, F1-CODE-REVIEW, F1-UI-MAP, F2-READINESS, F2A-CODE-REVIEW, F2B-CODE-REVIEW, F2B-CONTRACTS, F2B-DONOR-COMPOSITION, HISTORICAL-CONTEXT

| file:line | date | who | kind | quote | donor |
|---|---|---|---|---|---|
| F0-OWNERSHIP:7 | 2026-11-16 | agent | requirement | "Codex owns frontend wiring in F0-F4 order; Claude owns backend gaps and all deployments." | n/a |
| F0-OWNERSHIP:11-28 | 2026-11-16 | agent | contract | 12 overview cards + Context and Document as expanded destinations (not extra cards); card->compact/expanded renderer map; Timeline not mounted (no Timesketch workspace); Claims fallback; Media "Common not-connected fallback"; Document "not a complete Retab/Extend implementation". | Timesketch, Retab/Extend |
| F0-OWNERSHIP:65-67 | 2026-11-16 | agent | requirement | Agent Chat local contract does not extend mutation scope to other compact cards; Geo local contract distinguishes persisted report runs vs session analysis; "Metadata's source annotation editor must not be relabeled P1." | n/a |
| F1-BACKEND:11-55 | 2026-11-16 | agent | contract | Full TS wire shapes: `ReviewPause` P1/P2/P3, `StoredPause` metadata/chunks/candidates, `Relevance` relevant/irrelevant/unmarked, 17 `P1Field` names, `SourceType` messaging/ai_chat/document/media/other, `SourceParty` first/second/third/unresolved, `MetadataDecisionBody`, `DeliveryState` stored/applied/rejected/send_failed, `DecisionResult` outcome released/rechunk/committing. Limits: request_key 1..256, file_key 1..1024, approved_fields<=64, corrections<=1000. | n/a |
| F1-BACKEND:61-63 | 2026-11-16 | agent | requirement | Pending read: `GET /api/review/pending?workflow_id=&limit=1..200`; filter by `pending.package_id` vs `containerView.packages[].unit_id`; "Never compare container ID or path"; truncated empty page does not establish no reviews. | n/a |
| F1-BACKEND:65 | 2026-11-16 | agent | contract | `file_created_at` proposed from B2 last-modified, "not established native creation truth"; no per-field approved status; no conflict marker. | n/a |
| F1-BACKEND:69-82 | 2026-11-16 | agent | contract | Metadata decision rules: accept or correct a field never both; identifier correction target must be advertised; `source_party: unresolved` requires raw_id; empty choice refused unless relevance changes; any accepted decision releases the whole file; response table 200/403/422/409/404-503/500 semantics; `POST /api/review/decisions/{id}/send` no body, body-free retry; reserve Retry for stored/send_failed. | n/a |
| F1-BACKEND:84-86 | 2026-11-16 | agent | contract | `GET /api/review/decisions/{id}` (sign-in; 404/503); payload without request_key; no decision-history list; stored-but-unapplied decisions absent from `members[].decisions`. | n/a |
| F1-BACKEND:90-96 | 2026-11-16 | agent | contract | Progress: `POST /api/intake/packages/{package_id}/process`, `GET .../process/{workflow_id}`; no process-list GET ("Do not invent one"); 14 stages enumerated (parsing, ended_at_parse, proposing_metadata, awaiting_metadata, chunking, awaiting_chunks, held_brain_stages_off, brain_documents, extracting_held, awaiting_candidates, committing, committed, failed, cancelled); preserve unknown future values. | n/a |
| F1-BACKEND:100 | 2026-11-16 | agent | requirement | "Do not mirror allowlists in TypeScript or assume read success means ownership"; owner determination via Studio `is_owner`, `CS_OWNER_SUBJECTS`; "agent never sends as Matt." | n/a |
| F1-BACKEND:102 | 2026-11-16 | agent | contract | Plan reader `/api/review/runs/{workflow_id}/chunk-plan`: validate returned package/file/reference/revision pins. | n/a |
| F1-BACKEND:106 | 2026-11-16 | agent | ruling-attrib | "Later Engram assignment supersedes throwaway parity runs/test-client/purge instructions: real live app/data, chatgpt first, Matt alone ordinary decisions." | n/a |
| F1-BACKEND:108 | 2026-11-16 13:07 | owner (UNVERIFIED relay) | ruling | "Coordinator-received recent owner memory reports 13:07 semantics: Relevant moves into analysis; Not relevant hides while retained/reversible. The child could not independently locate that exact message ... Attribute it to received owner memory until its root record is pinned. Do not label successful P1 as 'Moved to analysis'/'Hidden' without actual persisted effect." Baseline: P1 only stores relevance and releases to chunking. | n/a |
| F1-BACKEND:110 | 2026-11-16 13:18 | owner | ruling | "Package-owned drafts are independently confirmed in donor Engram 18-19, 13:18. Package ID anchors source file/revision drafts; workflow is delivery/execution... Initial shorthand workflow/file/revision is superseded." | n/a |
| F1-CODE-REVIEW (whole) | 2026-11-16 | agent | requirement | Six UI + five backend-contract defects found and fixed by root (frozen body after non-durable 422/409; receipt revision/workflow matching; URL receipt cleanup; per-package/file recovery refs; persist frozen attempt before POST; body-less 403 on `/send` cannot prove nothing stored). Storage key `propria:package-review:<packageId>`; "Storage is tab-local recovery, not a server draft journal." | n/a |
| F1-UI-MAP:36 | 2026-11-16 13:18 | owner | ruling | "At 13:18 Matt corrected that drafts are tied to a package; package ownership supersedes earlier workflow/file shorthand... Applies to created-work drafts as well as staged review choices; a workflow is not their owner." | n/a |
| F1-UI-MAP:28-34 | 2026-11-16 | agent | requirement | Start with no approval ticks; correcting removes acceptance; preserve JSON types; one three-state relevance control; refetch pending before Send; freeze request body/key; "Never label a local draft independently read-back applied metadata." | n/a |
| F2-READINESS:16 | 2026-11-16 | agent | requirement | Stage terminality: `committed, ended_at_parse, failed, cancelled`; "`ended_at_parse` is not success of later work; `held_brain_stages_off` is held, not complete/failed." | n/a |
| F2-READINESS:24-27 | 2026-11-16 | agent | open-decision | G1 plan reader closed in source; created_work correction target/value validation undefined; F3 blocked: no registered Platform proxies for Brain `/v1/review/held`, `/v1/documents/:id/held`; no batch_key->Brain document/candidate-ID mapping or Conflicts queue read; "never derive IDs or call Brain directly from browser"; F4 blocked: no B11 row/horizon read contract; "WP3 placement/old-view fate remain owner decisions". | INITE Brain |
| F2A-CODE-REVIEW:5-13 | 2026-11-16 | agent | requirement | Three defects fixed (held+failed mixed runs; waiting stages not "active work"; legacy `context_products_error` omitted in compact); positives: Activity starts nothing; waits use observed read time. | n/a |
| F2B-CODE-REVIEW:9-19 | 2026-11-16 | agent | requirement | Defects fixed (undefined `containerId`; paging selection; overly certain empty message); rules: package/file owns draft identity; native turn order preserved "without numeric interval expansion, timestamp sorting or JavaScript substring reconstruction"; assistant turns have no speaker editor; initial plan approval false; boundary edits clear approval and force rechunk; label choices do not approve plan. RAGFlow adaptation: optional `renderContent`/`textLabel` slot; upstream manifest keeps pin/license/hash. | RAGFlow |
| F2B-CODE-REVIEW:31-33 | 2026-11-16 | agent | contract | P1 prefix `propria:package-review:` contract `propria.package-review-drafts/v1`; P2 prefix `propria:package-chunk-review:` contract `propria.package-chunk-review-drafts/v1`. | n/a |
| F2B-CONTRACTS:5 | 2026-11-16 | agent | ruling-attrib | Superseding reconciliation: immutable plan is intentional; "F2 handoff lines 113-120 explicitly require stored owner choices alongside the immutable plan"; original "block" recommendation retained as history. | n/a |
| F2B-CONTRACTS:9-46 | 2026-11-16 | agent | contract | `GET /api/review/runs/{workflow_id}/chunk-plan?file_key=&plan_ref=&revision=`; chain max 100 revisions; `ChunkPlanRead` contract `package-chunk-plan/v1`, `PlanTurn/PlanSegment/PlanChunk/CorrectionTrace` shapes; "No turn text/full source locator is stored. Geometry uses explicit turn_ordinals". | RAGFlow(display) |
| F2B-CONTRACTS:49-51 | 2026-11-16 | agent | contract | Source-link: `retainedReaderHref(params,{unit_id:plan.package_id,occurrence_id,version_id,generation_id},turn.ordinal,turn.conversation_id)`; canonical unit binding verified (SourceVersion(unit_id=package_id)). | n/a |
| F2B-CONTRACTS:55-69 | 2026-11-16 | agent | contract | `POST /api/review/runs/{workflow_id}/chunk-decision` body only request_key, file_key, plan_revision (>=1), approve (strict bool), corrections<=5000, relevance<=5000; operations table (chunk boundary `split_before:turn:<n>`/`merge_next:true`/`end_after:turn:<n>`; speaker override precedence item>identifier>P1; date; route label keep/leave_behind; relevance; created work blocked); "Boundary edits must send approve:false; approve+boundary is 422". | n/a |
| F2B-CONTRACTS:71-75 | 2026-11-16 | agent | requirement | "Never add a dummy boundary edit"; non-boundary choices require explicit approval; "does not claim that canonical source labels changed"; relevance readback does not establish analysis move/hiding. | n/a |
| F2B-DONOR-COMPOSITION:9-25 | 2026-11-16 | agent | donor-selection | RAGFlow `chunk-results.tsx` `ChunkCard`/`ChunkResults` (pin `bcbfc676...`) + `datasets/chunks.tsx` (pin `94369fc289e61be2f7e43bd0c65862269207d9c4`, `donor-provenance.json`, `LICENSE.ragflow`): minimal adaptation = optional `renderContent(item)` + `textLabel`; "Custom content replaces packageTextBlocks entirely; no metadata fallback as text. Hide Full text/Preview unless renderer actually implements them."; `lib/datasets-client.ts` says `/api/datasets` removed - "Never wire P2 to those historical mutations"; "Keep both provenance layers". | RAGFlow |
| HISTORICAL-CONTEXT:5 | 2026-11-16 | agent | requirement | Publication-safe: private `dev-resources` scan content not copied, quoted or committed (owner restriction retained). | n/a |
| HISTORICAL-CONTEXT:7-19 | 2026-11-16 | agent | donor-selection | "A donor can supply functionality, a component, interaction shape or direction; minimizing custom implementation does not mean transplanting every reference." Pragmatic DnD / dnd-kit / react-resizable-panels = existing packages "for a demonstrated need, not everywhere"; FullCalendar vs vis-timeline distinct jobs; MarkItDown/html2text/Unstructured "select a missing format function, not a whole competing pipeline"; LangExtract grounding vs approving interpretation; regl-scatterplot "visual proximity is not factual support"; Directus editing reference only. | multiple |

---

## OWNER-ATTRIBUTED DONOR SELECTIONS (the only owner-attributed ones, consolidated)

| donor | picked / deferred / rejected | adoption mode | exact quote / location | who |
|---|---|---|---|---|
| INITE Brain | PICKED (chosen) | not stated by owner; agent: reuse existing recovered helper, adapt/port selected capabilities, no separate service | DR/CHOSEN-DONORS-20261030.md:9 "Explicitly requested in the current conversation"; DR/MEMORY-CORRECTIONS:12 "Current bounded donor review: INITE Brain, Taro, Synapse, RAGFlow and SurrealFS." | owner |
| Taro | PICKED | not stated by owner | DR/CHOSEN-DONORS-20261030.md:10; MEMORY-CORRECTIONS:12 | owner |
| Synapse | PICKED ("as an actual donor integration") | not stated by owner; owner: "personal project and license concerns must not hold up the work" (DR/CHOSEN-SYNAPSE-AUDIT.md:9) | DR/CHOSEN-DONORS-20261030.md:11 | owner |
| RAGFlow | PICKED ("as an actual donor integration") | not stated by owner | DR/CHOSEN-DONORS-20261030.md:12 | owner |
| SurrealFS | PICKED; owner requirement "derived payloads stored in hosted SurrealDB and accessible through SurrealFS" | **owner mode: "install and use as supplied, not a donor whose internals should be transplanted"** (DR/CHOSEN-SURREALFS-AUDIT.md:3) | DR/CHOSEN-DONORS-20261030.md:13 | owner |
| SBV | PICKED; one canonical donor `sbv`; aliases legacy-102/later-SBV not separate | retained fork `Cursedpotential/sbv-forensic`; "Preserve the native reader, attachment/original navigation work and provider-version selection fixes" (CHOSEN-DONORS:24) - attributed via "owner explicitly identified the duplicate SBV entries" | DR/CHOSEN-DONORS-20261030.md:14,18-24; MEMORY-CORRECTIONS:13 | owner |
| SurrealDB Studio | PICKED/KEPT: leave desktop package installed on devbox; Surrealist RETIRED. (Earlier owner target "Docker-hosted Studio as server portal" superseded) | desktop package install | DR/STUDIO-STATUS-20261030.md:7 (reversal); :17 (earlier); DR/CHOSEN-DONORS:36; MEMORY-CORRECTIONS:14 | owner |
| Surrealist | REJECTED/retired (container stopped; Homepage tile removed) | n/a | DR/STUDIO-STATUS:7 "requested retirement of the old Surrealist container" | owner |
| Evidence.dev | DEFERRED option ("owner-mentioned visualization option"); does not choose a graph library | n/a | DR/CHOSEN-DONORS-20261030.md:32 | owner |
| surreal-codegen, surrealdb-client-generator, LangChain SurrealDB loader | CANDIDATES supplied by owner; "no adoption decision" | n/a | DR/CHOSEN-DONORS-20261030.md:5; DR/SURREAL-TOOLS-AND-SKILLS-20261030.md:13-19; DONOR-BASELINE-152.md rows owner-20261030-001..003 | owner supplied |
| Timesketch | PICKED (owner confirmed) as primary timeline application | "Core maintained fork; primary timeline application, not merely a pattern donor" (register); WR/DONORS-086-127:33: "Part behavior/analyzers plus vis-timeline under later owner option B. No OpenSearch or whole Vue app adoption" (agent reading of owner option B) | DR/INVENTORY.json legacy-110 source_record "Owner confirmed 2026-10-18 11:00 EDT; ADR-0060"; DR/RECONCILED-DONOR-ROUTES:337 | owner (2026-10-18; indirect) |
| amCharts 5 Serpentine/CurveColumnSeries | owner-supplied reference (retain for chronological/calendar surface) | n/a | DR/DONOR-BASELINE-152.md row 47 "(owner 23:33 EDT)" | owner (indirect) |
| react-beautiful-dnd | owner reference preserved but "not selected for new implementation" | n/a | DR/RECONCILED-DONOR-ROUTES:315 "Preserve owner reference; source list marks retired/archived" | agent/owner mix |
| naufal | owner reference, "borrow stage-ladder interaction idea only; owner reference says no license" | idea only | DONOR-BASELINE-152.md row 123 | owner (indirect) |
| regl-scatterplot | "Recovered owner-discussed candidate; verify source/license/fit before adoption" | candidate | DONOR-BASELINE-152.md row 127 | owner (indirect) |
| goin18 | owner-pasted recommendation (specific pattern recovered); repo unresolved | pattern only | DR/INVENTORY.json legacy-122 source_record | owner (indirect) |
| Dawarich | DEFERRED by owner 2026-11-16 12:47 EST; owner assessment "about 85% of the desired experience"; "serious functional foundation" | NOT decided: agent leading options = retain Ruby backend + show Geo in React, or extend Dawarich app; "No architecture exception is approved" | WR/DAWARICH-COMPATIBILITY.md:4,8; WR/REVIEW.md:76; WR/HANDOFF.md:5 | owner |
| Retab UI / Extend UI | agent resolved public kit identities; owner selection not quoted | agent: Part (viewer/field/citation units) | WR/DONORS-001-025.md:42-45; WR/REVIEW.md:77 | agent |
| Xplorer | "later owner clarification changes older picker target" - separate file-management project; Dremio remains picker | Retain separate scope, no Tauri in Workbench | WR/DONORS-086-127.md:34 (sourced to "Current owner clarification from full Engram donor conversation"; README not independently read) | owner (relayed by agent) |
| Dremio | existing port retained; container = full dataset "under current owner rules" | Part (already ported tree/list/detail) | WR/REVIEW.md:67 | agent (owner rule referenced, not quoted) |
| all UI/library donors (shadcn, charts, animation, calendar, etc.) | owner 2026-11-16 11:34 EST clarification: "some donors may provide inspiration or direction; avoid as much hand-rolled code as possible ... transplantation is not required for every donor" | per-donor mode left to agent matrices | WR/TASKS.md:6; WR/REVIEW.md:15-17; WR/DONOR-BOUNDARIES.md:6 | owner |
| Historical 152 / 127-row register (general) | NOT selections: "a historical mention is not a selection" | n/a | DR/CHOSEN-DONORS-20261030.md:5 | owner |

Note: owner statement of the 2026-10-30 donor ruling (transplant with upstream pin / rebuilt UI uses donor source as specification / never reduced imitation under donor's name) NOT FOUND in these folders (see Key Finding 1).

## Files with no normative content

- `DR/free-placement.events.jsonl`, `free-placement-retry.events.jsonl`, `free-unit-workspace.events.jsonl`, `free-unit-workspace-retry.events.jsonl` (agent run logs)
- `DR/*.exit.txt`, `DR/*.stderr.log`, `DR/run-free-placement.ps1`, `DR/run-free-unit-workspace.ps1`, `DR/publish_reconciliation.py` (not opened beyond `run-free-placement.ps1`; artifacts)
- `DR/WORKTREES.json` (1.7 MB data inventory), `DR/UNREGISTERED-DIRECTORIES.json`, `DR/WORKTREE-PATCH-STATUS.json` (inventories; classification fields only)
- `DR/DONOR-BASELINE-152.csv`, `DONOR-BASELINE-152.html` (duplicates of the .md; CSV adds columns `source_record`, `status_qualification`)
- `DR/FREE-PLACEMENT-REPORT.md` (rejected raw agent output; contents false per FREE-AGENT-REVIEW.md:9-15)
- `DR/DOCSTORE-PUBLICATION-20261030.json` (receipt)

## Not read / could not read

- `DR/free-placement-retry.events.jsonl` (217 KB), `free-unit-workspace-retry.events.jsonl` (2.7 MB), `free-placement.events.jsonl`, `free-unit-workspace.events.jsonl`: not opened (agent event logs; listed as artifact, no requirements).
- `DR/WORKTREES.json` (1.7 MB): not opened beyond size/listing; `WORKTREE-PATCH-STATUS.json` and `UNREGISTERED-DIRECTORIES.json` only first element inspected.
- `DR/publish_reconciliation.py`, `run-free-unit-workspace.ps1`: not opened (only `run-free-placement.ps1` read).
- `DR/INVENTORY.json`: parsed programmatically for owner-bearing fields and keys, not each entry read in full.
- `DONOR-BASELINE-152.html`: only first ~1.2 KB read (styles/title); CSV row count 152 and header confirmed.
- Linked external docs, Engram conversations, and cited handoffs (`HANDOFF-2026-10-30-SURREALFS-INSTALLATION.md`, `docs/DONORS.md`) not in my scope and not read. The verbatim owner 2026-10-30 donor ruling may live there.
- Per instruction nothing under `docs/private/` was read.
