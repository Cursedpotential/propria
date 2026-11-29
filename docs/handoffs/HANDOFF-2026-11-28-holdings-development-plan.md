# Holdings — integrated application delivery

**Active correction: November 28, 2026 (Eastern). Status: in progress; the integrated application is not complete.**  
**Canonical coordination:** [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69), under [TASK-24](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24).

This section updates the existing shared plan in place. The owner now requires usable, complementary **native Spacedrive and Filestash applications, integrated with the existing Holdings catalog and Tantivy search**, with owner-authorized file management. It supersedes the earlier completion criteria allowing only a read-only sample, CLI/daemon, API-only search or an undeployed build. The original design and receipts remain below as history and implementation context. Their unchanged identity, provenance and package-integrity contracts still apply.

## 1. One system, explicit responsibilities

| Component | Responsibility in the integrated application |
|---|---|
| Filestash | Native browser, previews, requested connectors/plugins and owner file operations. Preserve the owner's requested SQLite FTS functionality and complete plugin manifest in the existing Filestash release plan. |
| Spacedrive | Actual upstream graphical interface, indexed navigation, file intelligence and supported native operations. Deliver its web/server application from the pinned upstream source; a daemon/CLI receipt is insufficient. |
| Holdings / DuckLake | One authoritative external inventory, provider/account/root registry, native identity, observations, versions, location history, quality and package membership. Existing PostgreSQL metadata and designated B2 Parquet remain the storage contract. |
| Tantivy | Shared lexical projection for Holdings. Both native applications and the existing API/MCP use the same source-linked search contract. Index coverage and freshness must be explicit. |
| Existing Go/Temporal and PostgreSQL | Durable operation execution, retries and receipts where needed. Reuse the established operation infrastructure; native app jobs remain linked execution references. |
| Existing ContextForge and Logto | Shared authenticated access and coherent tools. Extend the established deployment and identity mapping. |

The apps operate on the same registered source files. Opening a file in either application must not create a second managed copy, catalog or account registration. Native Spacedrive/Filestash stores remain application-local projections. Keep provider credentials on the existing managed servers.

## 2. Current baseline to reuse

Source was reviewed at `231a5bde570632c55542378bedd7748fdac31c48`. Re-read current main before each change.

- The existing catalog implements immutable observations, idempotent replay, exact native resolution and history. Its Tantivy projector already replaces an occurrence's current entry and removes unavailable/deleted entries. Retain these implementations.
- Filestash's owner-facing route is `https://filestash.int.mitechconsult.com/`. The latest recorded deployed tree contains B2 Holdings, salemnet and salemnma behind the existing owner login. That receipt proves the previous read scope, not completion of this corrected target.
- Reuse the completed Filestash image `propria-filestash:8a85e85b-fts5`, image ID `sha256:682314fd537b8aa7fcaee55261a4a46b177e250f756275ec4ca1eda4a1c49d7e`, recipe commit `2033939e1d6221afb3fe0b26fb1ebe43b21a7a90`. TASK-68 records a successful native SQLite FTS build; deployment and runtime acceptance of that image are still separate work. Do not rebuild that checkpoint independently.
- Spacedrive is pinned at `7c080dc2709a0c866f66f6475af2219aa0114234`. The canonical recipe currently builds only `sd-cli` and `sd-daemon`; the upstream checkout also contains `apps/web` and an `sd-server` that embeds it. Package those existing components and persist their real state.
- The current provider broker passes `--read-only`; Drive configuration requests `drive.readonly`; the native B2 reader currently requires exactly read capabilities. These are implementation and credential constraints to correct in the owner write lane. Removing one command-line flag alone cannot supply missing provider permissions.
- The exposed Holdings operations currently cover search, browse/read, metadata, copies, history, duplicates and migration preview. General mutation/change publication is missing. The existing `HoldingsTask67CopyCanary` workflow is a fixed three-member operation, not a general owner file-management API.
- Full-corpus recovery under TASK-24 remains separate from the small deployed catalog. Reuse its existing imports, index job and receipts; inspect their current state before starting anything. A staged full index is not automatically the index the applications query.

## 3. Ownership and acknowledgment

Use the original disjoint source allocation. A task claim or message delivery is not an acknowledgment of a new interface.

| Lane | Existing task and write scope | Current coordination |
|---|---|---|
| Catalog/search | TASK-66 and TASK-24 continuation; `deploy/duckdb-elt/holdings/` | Existing owner to acknowledge the reconciliation writer/projection contract before changes are assigned. Earlier completed sample work is retained. |
| Spacedrive | TASK-67; `deploy/spacedrive/` and its isolated pinned upstream build | This coordinating session owns the reopened native application delivery. No Filestash edits in this lane. |
| Filestash | TASK-68; `deploy/filestash/` and the existing native release plan | Existing builder retains ownership, completed image and plugin work. Integration acknowledgment is pending. |
| Integration/release | TASK-69; this shared plan, ELT transport/release packaging, existing Workbench caller, ContextForge and Coolify wiring | This coordinating session has claimed the reopened integration task. Coordinate existing Go/Temporal file ownership before editing it. |

TASK-25 retains destination taxonomy/bulk migration; TASK-35 retains its existing auth assignment. This correction does not take either task or the separate Workbench redesign.

Each owner returns its exact source, deployed revision, files being edited, accepted contract, next concrete change and remaining blocker on TASK-69. Use A2A for direct messages, Stele for the shared assignment/acknowledgment record, Engram for verbatim owner decisions and Git for this one plan and code. Link those records instead of maintaining competing plan copies.

## 4. Identity and navigation contract

Reuse the existing `occurrence_ref`: `occurrence_id`, `observation_id`, `provider`, `account`, `root`, `native_id`, `version`. Existing source aliases and unknown values remain explicit. A path or UI display name is never a replacement identity.

D owns one resolver in the existing Holdings boundary. It maps the authorized occurrence to each application's registered root and native locator/ID. B and C provide their native URL/navigation templates and provider-root mappings; the resolver does not guess paths or put provider credentials in a URL. Native application IDs are aliases, not a newly authoritative inventory.

Two actions have different semantics:

1. **Open/manage current file:** resolve the native object to its current location and version, then open the actual native application. Preserve selection and return navigation. Same-name siblings must stay distinct.
2. **Read recorded version:** retain the exact observation and immutable provider version. Use the exact-version reader where supported. A historical result must not silently open newer bytes through a current-path viewer.

The current Drive reader checks the path's current head revision before opening a revision. Historical opens after rename/version change therefore need a deliberate resolver change; their support is not implied by the existence of the provider revision endpoint.

The resolver is a required addition, not an endpoint already shipped. D publishes its typed request/result in the existing transport schema; B/C confirm native locator behavior before wiring UI actions.

## 5. Shared search and native SQLite FTS

Retain the existing Holdings query contract: `query`, `mode=name|body|both`, `quality=good|bad|all`, cursor and bounded result count. Results retain occurrence/observation references, snippet coordinates, generation and coverage. Authorization comes from the trusted caller's registered roots.

C owns the native Filestash integration at `ISearch.Query(ctx, basePath, term)`. Filestash has one active `SearchEngine` registration. Importing SQLite, stateless and Holdings plugins together does not make three engines cooperate; registration order must not choose product behavior.

Use one explicit composition point in the native search integration:

- Shared Holdings search calls the existing Tantivy API and resolves results through the shared identity mapping.
- The requested native SQLite FTS remains available for its documented connection/folder search scope. Reuse its upstream implementation.
- C returns the exact native scope selection and indexing boundary to D before committing the adapter. Do not silently replace the owner's SQLite request or launch an independent second full-corpus content crawler.
- A search failure or incomplete coverage remains visible. Do not silently substitute filename-only results and report shared body search as complete.

B wires the same Holdings search and resolver into the upstream Spacedrive interface through its existing client/query boundary. Keep native navigation and file intelligence. No replacement generic frontend is authorized or needed.

## 6. Owner operations and change propagation

The owner target includes upload/create, edit, rename, move/copy and delete through the applications' ordinary authenticated controls for their authorized roots. Remove application-imposed read-only restrictions in that scope and bind actual write-capable provider credentials. Preserve normal authentication and source/version conflict semantics. Enabling the requested operation does not itself initiate bulk deletion or migration.

C supplies successful native operation/change hints and root capabilities; B supplies the corresponding Spacedrive operation IDs/results. A owns the single catalog/projection writer; D owns the handoff and existing operational state.

Required flow:

1. Resolve source/destination native identity and the requested operation under the authenticated owner.
2. Execute once through the chosen native app/provider or existing durable workflow. Reuse the operation's idempotency and provider/job IDs.
3. Treat app hooks as change hints until provider metadata establishes the successful result. A pre-operation authorization hook, queued job or crawler hint is not a completed mutation.
4. Persist a retryable reconciliation record in existing operational state: operation/job ID, provider/account/root, native object ID, prior observation/version where applicable, resulting native version/location or verified deletion, event/cursor identity and observed time. Pass references, not source bytes.
5. Append through existing `import_observations`, then apply existing `project_batch`. Retry each idempotently. Rename retains occurrence identity and prior locations; cross-provider copy produces the destination occurrence linked to the source; deletion changes current availability while retaining history.
6. Invalidate affected native listings/search projections and return the observed generation/freshness. Report a completed provider write with pending indexing accurately; do not present the old search state as current.
7. Reconcile changes made outside either app through supported provider change feeds or bounded incremental scans. Reuse a durable cursor/checkpoint and the same writer.

The typed operation/reconciliation interface and service wiring still need implementation. Do not claim that the current read-only HTTP service or fixed copy workflow already implements this sequence.

## 7. Execution order

1. Publish this correction in the existing plan and record actual lane acknowledgments. Preserve each builder's current source and image.
2. B finishes the native Spacedrive release packaging. Use pinned Bun `1.3.4`, the existing lockfile and Rust cache. Bind server and daemon to the same persistent state, RPC secret, instance and network namespace, and verify authenticated daemon RPC; the server can otherwise serve a page while its daemon connection fails. Reuse the explicitly configured daemon: automatic server startup currently enables default-source indexing and needs a narrow startup-option change if used. Verify actual cloud UI listing/open behavior through the supported native or registered mount route.
3. C continues its existing Filestash build/configuration work, resolves its full requested plugin manifest, and supplies the explicit search composition, native root mapping and owner write capability.
4. D and A connect the shared resolver, successful-change reconciliation and Tantivy publication in their existing source locations. Extend the existing package workflow only after its owner and parameterized contract are confirmed.
5. Deploy the resulting production revisions through the existing Coolify services and authentication. Publish real application URLs and access instructions. An image on disk or a temporary devbox process is not the delivered application.
6. Activate the verified catalog/index coverage intentionally and report its actual scope. Keep full metadata coverage, body-extraction coverage, historical-only records and live provider availability distinct.

These are implementation steps toward the actual release. The user has rejected test-build-only delivery. Verification uses the deployed application and ordinary user actions; it does not create another test stack.

## 8. Integrated completion criteria

Completion requires one recorded owner journey across the delivered applications:

- Sign in and open both native graphical applications at their actual persistent URLs.
- Browse the same approved provider roots and resolve the same file/native ID in both.
- Search by filename and a body-only term through the shared Holdings/Tantivy path; open the intended current file or explicitly recorded version.
- Create/edit, rename, move/copy and delete owner-created disposable verification material through actual native controls. Confirm provider results and their corresponding catalog observations.
- Observe the changed file identity/location/content or deletion in both applications and shared search after reconciliation. Preserve source history and distinguish pending work from completed propagation.
- Restart the managed application components and confirm the roots, links, operations and search state persist.
- Record source/image/deployment IDs, actual URLs, catalog/index generation and coverage, observed operation/propagation results, and any unmet native plugin or provider capability.

These checks establish delivery of the integrated application. They do not substitute a tiny sample for full catalog coverage, silently retire historical inventories, or authorize bulk file disposition. TASK-69 remains in progress until this experience works; TASK-24 retains the broader recovery/parity obligations.

---

# Original implementation plan and scoped release history

The material below records the original dispatch and implementation contracts. The active correction above governs delivery scope and completion wherever the original first-release wording differs.

# Holdings — integration and release plan

**Date:** 2026-11-28 (Eastern)
**Parent:** Stele [TASK-24](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24) (already claimed); related TASK-25, TASK-26, TASK-11, TASK-35, TASK-36.
**Status:** implementation design and dispatch-ready handoffs; not a deployed release.
**Objective:** deliver a single usable Holdings application through ContextForge and Workbench, adopting mature components and preserving historical catalog and provider identity. Prioritize a working, read-only/canary integrated release and verified migration pilot in the current work session. A full multi-million-record import, corpus transfer and destructive retirement are not promises or prerequisites for the first usable release.

## Run order

1. Read `01_APPLICATION_DESIGN.md` (shared contract) and `02_RELEASE_AND_ACCEPTANCE.md` (release checks). Coordinator reconciles actual local and GitHub main, active agents, governing specs, existing service names and relevant files. Freeze the narrow contract, assign exact write scopes, record claims under existing tasks.
2. Four agents work in parallel on the attached handoffs. Codex A: catalog and search. Codex B: Spacedrive. Claude A: Filestash/access. Claude B: integration, deployment, ContextForge and acceptance. Do not give the same file, deployment or schema to two agents. Agents may read any applicable source. No other agent changes the shared API/contract or production gateway configuration.
3. All agents return their real test receipts and commits. The integration lead runs the joint tests, resolves defects in the responsible lane, then deploys the smallest working release. Keep native Spacedrive adapter repairs parallel to mount-backed operation; do not block first delivery on them unnecessarily.
4. Only after verified catalog coverage, package/identity integrity, consumer parity, authorization, rollback and owner-approved cutover may the old catalog or gateway retire. Retain historical snapshots. No automatic source deletion.

| File | Who |
|---|---|
| 01_APPLICATION_DESIGN.md | Everyone; shared contract |
| 02_RELEASE_AND_ACCEPTANCE.md | Everyone; integration lead owns release |
| HANDOFF-A-CATALOG-SEARCH.md | Codex A |
| HANDOFF-B-SPACEDRIVE.md | Codex B |
| HANDOFF-C-FILESTASH.md | Claude A |
| HANDOFF-D-INTEGRATION-DEPLOYMENT.md | Claude B / integration lead |

## Baseline evidence

- Original decision: `docs/decisions/2026-11-27-holdings-storage-boundaries.md`, commit `8b482487c`.
- Provider evaluation: `docs/handoffs/HANDOFF-2026-11-28-holdings-adoption-evaluation.md` / supplied file. **Read the provider acceptance retest at the top first**; it supersedes the initial recommendation and provider/credential cells. Retest repo baseline `7dfc7ed228d7f7bc612ed14a00a5384de255b03b`, not necessarily current HEAD.
- Engram `conv_WF-N9RtotWOGX9SOlcd6N` (owner clarifications, especially PG correction), `conv_JnJGNdelQ_lwxoY1i6Z6f` (evaluation and retest). Stele KNOW-6, KNOW-7, KNOW-14 and TASK-24 comments. TASK-25 remains the broader taxonomy/migration assignment; TASK-26 remains deferred workspace bridge; TASK-11 handles repository-wide spec consolidation. Do not absorb other assignments.
- Upstream Spacedrive tested binary/CLI source `7c080dc2709a0c866f66f6475af2219aa0114234`; handoff also inspected newer source `2606546e4e04e2798299a3408ebbfafdf8505b3f`. Pin exact source and artifacts, distinguish build from source. Filestash tested AGPL source/build `f8b026614643161be867838fe4dee4e1a797c8e4`. OpenList v4.2.6 working baseline. No public Git uploads of private corpus, credentials or sensitive test material.
- Public scratch corpus (already authorized and retained): `b2://salem-data/holdings-evaluation-task24-20261128-51cebd16bb/package/` and Drive `holdings-evaluation-task24-20261128-51cebd16bb/package/` under tested `matt.salem85` root; three public members, 19,454,693 bytes, SHA-256 parity. This does **not** confirm the final Drive account or taxonomy. Use a distinct authorized test target for writes; do not overwrite this evidence.
- Actual retest: native B2 and Drive IDs and HTTP 206 reads; B2 S3 works on test route; rclone FUSE seek passes both; Filestash free REST and authenticated MCP read both (Drive via existing OpenList DAV); Spacedrive mount-backed lexical search both and verified mount-to-local copy. rclone interruption/replay preserves completed native Drive IDs; partial package visible, so no atomic-publication proof. Spacedrive native Drive token conflict and native B2 listing/serving failure; cross-source duplicate query misses one-copy-per-source. No corpus-scale benchmark.
- Previous pilot: 1,000 records in isolated `holdings_ducklake` PG-backed DuckLake, local Parquet; 10,000-record embedded SurrealKV pilot; Tantivy 0.27.0 metadata-only pilot, 1,000 records / 233,396 bytes. These are not production deployments. The current retest reports `/data/probata/secrets/casebible-b2.json` exists on host, not mounted inside devbox; earlier absent report is superseded for the retest, verify latest. Reuse managed secrets and existing services, never print secrets.

## Engineering constraints

One main working tree at `E:\AI_Workspace\Projects\Propria`; verify HEAD and remote main before editing, inspect applicable AGENTS.md and doc routing. No branches/worktrees, no overlapping writes, explicit-path commits only. All build/install/test/processing on existing VPS devbox; Coolify manages deployments. Never route corpus through Windows. Do not manually replace Coolify-owned containers. No production changes by the plan alone outside the authorized implementation scope. Reuse existing auth (Logto), ContextForge and PostgreSQL. No per-agent duplicate provider secrets, hardcoded shared settings or fallback literals. Verify source + runtime; statuses are not proof. Stele owns task status/decisions/gaps; Engram stores verbatim owner instructions and dated handoffs; Git owns code and approved specifications. Each agent updates existing task with scope, what changed/passed/remains, commit and receipt; don't close TASK-24 before its full criteria pass. No new tasks unless no existing scope covers the work and coordinator agrees.

**Distribution:** Give each agent this entire package plus its own handoff. Only the lead owns shared contracts, deployment and release; agents do not re-litigate the architecture. Do not assume assignment has been dispatched merely because this package exists.


---

# Application design — Holdings

## 1. Product and scope

Holdings is the one logical discovery and file-management application for the external corpus. It presents stable references, search, browsing, copy quality, duplicate candidates, structural relationships, and resumable package-preserving migrations. Adopt existing software for generic storage and filesystem intelligence; implement Propria-specific identity reconciliation, authorization, package policy and integration only. This is not another ingest engine, second case workspace, or replacement for the ingested SurrealDB. No SuperIndex revival. One virtual MCP endpoint exposes coherent operations, not hundreds of unrelated raw tool names.

## 2. Selected design and alternatives

- **Selected:** Filestash access/gateway + Spacedrive intelligence/jobs + shared Holdings backend (DuckLake, DuckDB, Tantivy, conditional embedded SurrealKV), existing PG and ContextForge. Keep adopted upstream components pinned and separately updateable. One Holdings catalog/search/API runtime is the deployment target; ideally package Spacedrive alongside that runtime if supported without fragile supervision. Filestash is a gateway. Physical processes/containers may differ: the initial release may run pinned Spacedrive and Filestash as independently managed services with shared auth/network/storage, not a new service per feature. Do not call a multi-container canary final consolidation; document and get agreement on the exact topology before permanent deployment. The one-application requirement is satisfied through shared contracts, namespace, and virtual server, not merely a common URL.
- OpenList + rclone only: fastest verified transport today, but leaves most intelligence and integration to custom development. Retain as working baseline/fallback until parity. rclone remains a transport/mount utility; no separate authoritative inventory. No long-term reliance on OpenList if Filestash replacement is proved.
- Spacedrive only: potential smaller topology but native writable cloud and provider metadata parity remain unproven. Filestash gateway may cover the missing filesystem access rather than rebuilding a protocol layer. OpenDAL is an existing Spacedrive dependency, not a separate mandatory service.
- Filestash only: mature access/MCP but no verified cross-provider content identity or durable package operations. Use existing search plugin hook if available free/compilable; otherwise shared MCP/API search for first release. Do not build another crawler just to populate its UI.

## 3. Logical architecture and runtime

```mermaid
flowchart TB
  U[Workbench / agents / filesystem clients] --> CF[Existing ContextForge: Holdings virtual MCP]
  U --> FS[Filestash access UI and protocol gateway]
  CF --> HA[Holdings API / integration boundary]
  CF --> FR[Curated Filestash read tools]
  CF --> SR[Curated Spacedrive read/job tools]
  HA --> DL[DuckDB / DuckLake]
  HA --> TT[Tantivy lexical projection]
  HA -. conditional .-> KV[Embedded SurrealKV structural projection]
  HA --> SD[Spacedrive identity and operations]
  HA --> FS
  HA --> W[Existing Go / Temporal package workflow]
  W --> SD
  W --> RC[rclone verified transport where needed]
  DL --> PG[(Existing PostgreSQL metadata / state)]
  DL --> B2[(B2 platform data / Vault / Parquet)]
  W --> PG
  FS --> GD[(Google Drive bulk holdings)]
  FS --> B2
  SD --> M[Native providers or proven read-only rclone mounts]
  M --> GD
  M --> B2
  RC --> GD
  RC --> B2
  HA -->|platform scope only| S[Existing SurrealDB target: one v4 instance]
  TT --> V[(Persistent local volume)]
  KV --> V
  SD --> V
```

Direct provider API paths for stable native IDs, versions, checksums, change feeds, B2 Parquet and transfers are permitted internal exceptions to the gateway; don't chain every byte through two proxies. Expose stable logical provider roots through existing approved mounts; map by registry, not path guesses. Filestash native B2 and OpenList-backed Drive read paths passed, kernel mount via Filestash untested. Use verified rclone native read-only mounts for parser/Spacedrive access initially. One authorized writer per operation; Filestash browse/read for general users, mutations only through governed operation path. Use writable gateway/working folders only where required and explicit. Do not place DB engines or indexes on FUSE, Drive or object storage mounts. Bound caches, file handles, concurrency, network retries and disk use, not arbitrary corpus/file-size admission caps.

## 4. Domain and shared contract

These are logical types; map to existing schemas/identities first, not instructions to create new competing tables or mint identifiers for migrated rows. Retain all legacy aliases and original source refs. Lead locks the contract; all adapters translate vendor-specific data at the boundary.

| Type | Required meaning / fields |
|---|---|
| ProviderRef | Registered provider/account/root key; capabilities, access mode, secret reference (never value), native-ID support |
| OccurrenceRef | Stable occurrence ID; provider/account/root, native object ID, exact version/revision if available, original and current locator, observed time, availability; path is not identity |
| ContentRef | Existing canonical content ID/alias, byte length, list of digests (algorithm, value, scope full vs sampled, source, verified time); unknown stays unknown |
| QualityObservation | Occurrence/version, condition (unknown/empty/zero-filled/scrambled/suspect/verified-good), reason, evidence, observed time; no folder-derived condition |
| PackageRef | Existing package/candidate identity, manifest, required member occurrence/version + relative path, expected count/bytes, completeness and policy; retain original structure |
| SearchHit | Scope, occurrence/content/record IDs, provider/native locator, quality, path/display label, snippet and source coordinates, engine, revision/generation, score, availability, access decision; never expose inaccessible hits/snippets |
| MigrationPlan | Stable plan ID/idempotency key, source manifest snapshot, destination root native ID, member-level reuse/copy/conflict actions, expected bytes, digest evidence, policy version |
| JobRef | Existing workflow/run and vendor operation IDs, stable request key, state/attempt, checkpoints, progress counts and bytes, error class, receipt references |
| Receipt | Plan and source/destination occurrence/native-version IDs, actual paths, per-member digest/size verification, completeness/publication decision, timestamps and errors |

Avoid path-only dedupe. Google Drive can contain same-name siblings; native file IDs and revisions are required where available. For cross-provider matching, only compare digests of the same algorithm and scope with byte length; sampled IDs or name+size are candidates. When compatible full-byte evidence absent, compute a common full digest once on server as needed and retain evidence. Historical hashes are not discarded, rehashed wholesale or mistaken for mandatory per-message cryptographic requirements. Separate source occurrence from content: moving across providers creates a new occurrence linked to the old one, with the same content identity; renaming updates location history. For package dependencies, same bytes elsewhere do not justify dropping required member paths.

## 5. API/MCP surface

Reuse existing API names and signatures where feasible; table describes semantics, not a mandate to rename. Lead confirms transport and schemas (JSON Schema/OpenAPI as appropriate) before concurrent edits. Example workflow:

```
results = holdings.search(query, scope="external", quality="usable")
metadata = holdings.metadata(results[0].occurrence_ref)
body = holdings.read(metadata.occurrence_ref, range=...)
plan = holdings.plan_migration(package_ref, target_root_ref)
job = holdings.execute_plan(plan.id, idempotency_key)
status = holdings.jobs(job.id)
receipt = holdings.verify(job.id)
```

| Public operation | Owning implementation | Contract |
|---|---|---|
| search | Shared Holdings backend | Scope external vs platform/analysis/evidence/code as existing; external lexical Tantivy plus catalog filters; existing ingested Surreal search unchanged. Cursor/limit, source-linked hits, explicit backend failure or incomplete coverage. Preserve quality views. |
| browse / read / preview | Filestash/access adapter | Resolve authorized occurrence/native ref to provider; range/stream with bounded buffering; expected version checks; native Google docs exported with explicit representation and lineage. Do not inject paths into arbitrary reads. |
| metadata / copies / history | DuckLake + native metadata adapter | All occurrences and version evidence, quality, source aliases, member paths. Stable resolution of exact native object IDs; no ambiguous path silently picked. |
| duplicates | DuckDB reconciliation + Spacedrive candidate inputs | Cross-source grouping including one copy per source; separate candidate and verified groups, evidence and member constraints. No automatic deletion. |
| plan_migration | Holdings package policy using Spacedrive plan where appropriate | Read-only preview with reused vs copy vs conflict decisions; destination native root, bytes/counts, expected version/quality, structure. |
| execute_plan | Existing Go/Temporal workflow | Authorization from normal approved flow, stable idempotency key; calls Spacedrive or proven rclone transfer adapter; no duplicate orchestration. |
| jobs / verify | Existing PG operational state + Temporal + Spacedrive | Progress, attempts and actual receipts, resumable state, terminal success only after full checks. |

ContextForge aggregates actual supported tool transports, maps tool names and authorization. It cannot by itself normalize identity, validate package operations, or automatically coordinate multi-tool actions. Expose curated reads directly only if they enforce the same scoped identity/access semantics; use shared Holdings adapter for composite/mutating operations. Do not expose raw provider credentials, arbitrary SQL, daemon admin tools or unrestricted destructive operations. Use existing Logto principal mapping and narrow service permissions. Verify public tool schemas, unauthorized read/write rejection, errors, source links, and routing in actual ContextForge client. No second MCP gateway.

### TASK-69 integration contract for the canary

- An occurrence reference carries `occurrence_id`, `observation_id`, `provider`, `account`, `root`, `native_id` and `version`. Use the catalog's stable occurrence and observation IDs and native locator components verbatim. An unknown provider version is explicit. An operation that requires an exact version reports `unsupported_capability` when the provider cannot establish it. A changed version reports `stale_version`. Paths are display labels and package member locations. Resolve them through the authorized occurrence before provider I/O.
- Search takes a query, a bounded limit, an optional opaque cursor, and a quality view. Preserve Workbench's `good`, `bad` and `all` filters, including unknown quality in `good`. Holdings supplies filename and lexical body matches. Preserve each Workbench index's score and match meaning. Search returns `items`, `next_cursor`, `coverage` and `generation`. The Workbench adapter preserves its existing display fields and populates `source_ref` and stable row identity from the occurrence. Two providers or same-name siblings may produce separate hits.
- Search, metadata, copies, history and duplicates receive the authenticated operation's authorized provider/account/root scope from trusted server context. Client filters can narrow it. Catalog rows, counts, snippets and duplicate membership are filtered before response construction. Browse/read and search hits use the same occurrence reference. Read returns the actual native version and the requested range when supported. Fail explicitly when scope, provider or required version cannot be established.
- Duplicate results return occurrence references and the underlying digest evidence. Verified matches require compatible full-byte evidence and length. Sampled or incomplete evidence is a candidate. Migration plans carry the exact source manifest and authorized destination native root, with one action per required member path. Existing workflow/run identifiers, idempotency keys and verified member receipts comprise job status. Expose dry-run separately from execution, and keep provisional transfers out of completed package results.
- Workbench's current `/api/intake/discovery/search` maps IDs from paths and clears `source_ref`. Its `file_system`, `platform`, `analysis`, `evidence` and `code` callers stay on their existing routing during the canary. Integrate explicit `external` scope only through the authenticated Workbench route. ContextForge exposes the curated Holdings operations after permission and transport readback. Provider or backend failure returns a typed failure, including for an explicitly routed external search.
- The Workbench transport posts `subject`, `query`, `mode`, `limit`, `quality` and `cursor` to `/v1/holdings/search`. Modes are `name`, `body` and `both`. The backend accepts the asserted subject only from the dedicated Workbench service credential and resolves that subject's grants before querying. A search item has `match` (`name` or `body`), `path`, `filename` and `occurrence_ref`. Coverage describes the indexed scope (`complete`, `partial` or `unknown`) independently of pagination. Backend errors carry a stable `code` alongside the HTTP status.
- The private ContextForge virtual server uses its own service credential and a fixed canary subject resolved from the same grant table. Clients cannot supply a subject to the gateway operations. The initial catalog tool schemas are in `modules/Probata/probata/deploy/duckdb-elt/holdings-contextforge.json`. Register those as scoped REST tools on the existing server, and attach only the verified Holdings tool IDs. Broader provider grants require a trusted per-user identity contract end to end.

| Lane | Write paths in `modules/Probata/probata/` |
|---|---|
| A / TASK-66 | `deploy/duckdb-elt/holdings/` catalog and index implementation. Coordinate any compatibility change to `modules/workbench/api/app/service/search_catalog.py` before editing. |
| B / TASK-67 | `deploy/spacedrive/` upstream pin, integration, patches and operation validation. |
| C / TASK-68 | `deploy/filestash/` upstream pin, gateway and provider access integration. |
| D / TASK-69 | `deploy/duckdb-elt/server.py` and associated release packaging, Workbench external search caller, scoped ContextForge registration and Coolify wiring. Coordinate existing Go/Temporal workflow files with their owners before writing. |

Use the retained public provider package from the baseline for shared read acceptance. Record exact observed source references in VPS receipts. Coordinate the destination before any new transfer so each run can identify its own outputs.

## 6. Data and index lifecycle

Catalog source-of-truth: DuckLake inventory tables and snapshots, with existing PG catalog metadata; Parquet on designated B2 operational prefix (separate from existing Unity tables). Existing PG owns process state/checkpoints/receipts, Temporal owns workflow history/scheduling/retries. Reconcile prior operational tables; no new competing state journal. Tantivy, Spacedrive stores, conditional embedded SurrealKV are rebuildable projections, not authority. Index unique verified content where possible; link all occurrences; if unverified keep separate records until reconciled. Spacedrive's own SQLite indexes necessary for its operations remain internal; do not run an independent document-content crawler in both runtimes after shared Tantivy parity. Reuse extraction outputs and registry; do not duplicate raw corpus or chunk/embedding pipelines. Content indexing is external discovery, not platform ingestion; no detector splitting, extraction of adopted messages as platform records or implicit adoption. Respect existing source-specific processing boundaries and exact source pointers. Rebuild only relevant projections and use durable generation/cursor/checkpoint. Reconcile native change feeds and provider/locator mapping; if unavailable use bounded incremental scan and explicit freshness, not full rescans on every restart. Track tokenizer/schema/extractor generation and file version; stage index segments and commit before publishing generation. No stale hit returned as current without version label.

## 7. Package transfer / failure semantics

```mermaid
stateDiagram-v2
  [*] --> Planned
  Planned --> Transferring: existing authorized workflow
  Transferring --> Verifying: all members copied or reused
  Transferring --> Retryable: interruption / provider unavailable
  Verifying --> Retryable: transient read failure
  Retryable --> Transferring: reconcile completed members / resume
  Verifying --> Conflict: bytes, version, member or locator mismatch
  Verifying --> Committed: every member verified; publish manifest and catalog state
  Planned --> Conflict: stale source or destination conflict
  Conflict --> Planned: revised plan
  Committed --> [*]
```

Use existing lifecycle names if equivalent. Record intent before writes; checkpoint only verified members. Stage package in a controlled destination location or uncommitted logical state; consumers see complete only after membership verification. Do not promise physical multi-object atomicity on Drive/B2. If partial objects are visible outside Holdings, label them uncommitted; never silently present them as complete. Rerun same plan safely without replacing existing valid destination IDs. Conflict (mismatch/version change) is explicit, not overwrite. Verify source and destination bytes, native IDs/version, exact member paths and counts before committing; adoption follows existing Container Studio contract. Source removal is separate authorized retention action, not implied by copy/commit. Deduplication during migration uses already present Drive files only where content and package structure are verified. Include archive + sidecars, duplicate filenames, provider-native files, corrupt copies, unique members. No mass move/deletion in first release.

## 8. Error, configuration and access contracts

Use shared config/secret registry, one value per provider/endpoint/bucket/namespace, fail clearly when missing. Classify errors: auth_required/forbidden, unavailable, stale_version, ambiguous_identity, conflict, not_found, unsupported_capability, retryable_io, incomplete_index, invalid_package, internal. Adapters return typed errors, never empty success for a failed provider. Bound concurrent I/O, memory and scratch; record actual limits and health. Cache/provider outages must not leak other principals' data. No credentials or private document text in receipts/logs. Use server-side managed secret mount; no direct credential forwarding from workstation. Verify B2 native + S3 route in service environment using approved scope and known bytes; host file presence alone does not prove mount/access. Keep live read service working; shadow import and feature route, rollback by reverting route/config to previous working path, preserving new receipts.

## 9. Existing source anchors and ownership

Fetched at retest baseline 7dfc7ed... (revalidate current main): `modules/Probata/probata/modules/workbench/api/app/service/search_catalog.py` (`_table_location`, `_delta_options`, `name_rows_sync`, `quality_by_key_sync` as applicable; existing Unity file-side logic); `search_core.py` (`copies`, `quality_by_key`, `_code_rows_sync`, `_platform_rows`, `search`); `modules/Probata/probata/deploy/duckdb-elt/server.py` (`_b2_credentials`, `_locator_url`, `connect`, `Handler`); `modules/Probata/probata/deploy/contextforge.yaml`. Workbench code scope also depends on Unity `platform_bldr.code.entries`; preserve entries/calls/runs and commit lineage; do not silently drop code search. Actual source placements for new integration chosen after scoped inventory, not invented module trees. Catalog lane owns backend/catalog/index and associated tests; Spacedrive lane owns upstream integration/pins, Filestash lane owns gateway/plugin, lead owns shared contracts, Workbench caller changes, ContextForge/deploy manifests and final cross-lane tests. Coordinate original ELT templates and consumers before any consolidation, no breaking extraction API. TASK-11 owns broader specs, TASK-26 deferred SurrealFS bridge, TASK-16 ingested schema and one SurrealDB consolidation. Do not modify them in this release.

## 10. Risks and design decisions still requiring proof

Native Drive OAuth correction likely localized but must also cover credential restoration/renewal; B2 path/listing cause not proven. Filestash free protocol/plugin compilation and unified auth not guaranteed. Source store identities may not support full verified digest export at scale; use catalog reconciliation rather than full rehash. Spacedrive nightly has schema-change risk; pin and test upgrade/restore. Tantivy body extraction and long-term index footprint not tested at scale. Embedded graph need not duplicate relational traversal; preserve existing pilot and materialize only demonstrably needed edges. Physical runtime co-location vs supported independent containers is a packaging decision for lead to verify. Final Drive account, taxonomy and retention remain TASK-25; no unauthorized cleanup. Scope-based ranking and exact native file/revision compatibility require end-to-end proof. No new persistent storage service solely to fill a theoretical gap.


---

# Implementation, acceptance and deployment sequence

## 1. Critical path — current work session

| Phase | Parallel work | Exit condition |
|---|---|---|
| 0. Reconcile and freeze | Lead checks latest local/GitHub main, applicable specs, active agent assignments, receipt baseline, provider access, VPS free disk and services. Share exact contracts and file ownership. | No overlapping writes; actual paths/config owners recorded; common scratch/test IDs and fixtures agreed. |
| 1. Parallel builds | A catalog/search; B Spacedrive runtime and native repairs; C Filestash/access; D gateway, deployment and tests. | Each lane produces a runnable version-pinned component with a minimal contract test and source/commit receipt. |
| 2. Integration | D integrates read-only external scope, mounted access, shared search and job status. A migrates only bounded sample and preserves exact IDs; B/C verify adapters against same fixtures. | One ContextForge virtual server and Workbench/API path can browse, find by body, resolve exact source and inspect duplicates; no private exposure. |
| 3. Canary deploy | Deploy via existing Coolify flow with persistent volumes, secret refs, read-only scopes and existing auth. Keep OpenList/Unity routes untouched for fallback; avoid automatic reroutes. | Health plus real MCP calls, actual provider reads, restart/readback and rollback exercise. |
| 4. Migration pilot | Existing approved workflow runs one bounded, representative package plan against explicitly authorized destination; reuse already verified members. Interrupt/replay, verify full membership and IDs; catalog update. | Complete receipt, no loss, no duplicates of already verified targets, partial state not presented as complete. |
| 5. Scale and cutover | Reconcile all historical snapshots and code-index consumers; staged incremental migration to approved Drive taxonomy. Compare old/new read and quality results, measure resource use, restore backups. | TASK-24 full parity and owner-approved cutover; TASK-25 handles bulk transfer/retention. No cleanup before proof. |

**Tonight's minimum viable outcome:** working deployed read/browse/search/metadata/duplicates and dry-run migration through one Holdings interface, plus representative verified transfer when the normal authorization and test destination permit it. Native Spacedrive direct Drive/B2 fixes can land separately while proven mount-backed reads serve the initial integration. Do not call the entire corpus migrated or Unity retired merely because the canary passes. If a mandatory gate fails, keep baseline active, ship the verified subset under explicit canary scope, return a specific blocker. Do not invent a deadline guarantee or spend the whole session on another evaluation.

## 2. Acceptance matrix

| Gate | Pass evidence | Owner |
|---|---|---|
| G1 Provider access | Both Drive/B2 browse, exact ID/version reads, known range bytes, streamed/seek read, explicit error on invalid auth or stale ref. Compare direct vs mount/gateway. | C + B |
| G2 Catalog parity | Replay same representative rows twice with stable identity; compare counts, source IDs, historical locators, compatible digests, quality and memberships. Preserve unknown/unmatched. Attach/reopen PG-backed DuckLake with B2 operational Parquet; no Unity mutation. | A |
| G3 Duplicate correctness | Single copy in each provider found by verified content identity; same-size different bytes not grouped; candidate vs full digest distinction; duplicate filenames with distinct native IDs; independent packages sharing bytes preserve membership. | A + B |
| G4 Full-text and search routing | Known body-only terms, filename, phrase/filter and exact IDs; index version/content update and replay; quality and access filters; source snippets; both provider occurrences; existing ingested and code scopes not silently degraded. | A + D |
| G5 Package transfer | Real archive and dependent sidecar tree; destination already has one verified member; interrupt/retry; exact paths, bytes, hashes, native destination IDs and expected membership, replay idempotent; conflict refuses overwrite; uncommitted not displayed complete. | B + D |
| G6 MCP and permissions | Existing Logto identity maps to authorized tools. One virtual server discovers curated tools and performs actual browse/search/read/duplicates/plan/jobs; denied source path and unauthorized writes reject; no credential exposure; stable refs usable across tools. | D + C |
| G7 Persistence and resources | Restart adopted daemons and catalog; exact results persist, no rescan of all holdings; checkpoint replay; bounded scratch/cache, RSS/disk/network observations, backup/restore check of sample metadata/index. No corpus-wide scale claim from small fixture. | All / D |
| G8 Deployment and rollback | Pinned image/source, version/config manifest and actual health/authorization checks on VPS through ContextForge; route back to previous working baseline without losing receipts; service and consumer dependency inventory before retirement. | D |
| G9 Scale/migration | Full archived inventory scope and Unity v7 + R2/code consumers verified, no additive miscount; representative pilot then bounded batches; actual target account/structure approved; plan, count/size, receipts and protected retention. | A + D; TASK-25 continuation |

Tests must run VPS-side; use public scratch already authorized for reads, unique test outputs only under normal authorization, no source overwrite. The retest's 3-member public package is useful but supplement with synthetic edge cases and permitted representative formats. File digest validation is not a mandatory per-message cryptographic hash. Keep original observed/expected values and failures, not raw private contents. At least one actual client readback must exercise full chain; mock-only success is not deployment proof.

## 3. Deployment checklist (lead)

- Inspect actual existing Coolify deployments, build context and watch paths; existing ELT routes and auth integrations remain compatible. Pin versions/images, no ambient `latest`. Use approved managed secret mounts, actual service principal, private network, existing auth and gateway routes; verify file permissions. No direct public open ports or anonymous broad access.
- Prefer a single Holdings runtime for catalog/search/API and necessary embedded libraries; adopt upstream Filestash/Spacedrive packaging without rebuilding unnecessary systems. Mount persistent volumes for index/source stores; never use object storage for live database files; B2 Parquet only via S3-compatible object access. Resource limits from measured tests; health checks include catalog reopen, index ready and provider scope readiness separately.
- Build remote, run tests on exact release revision, commit only explicit paths; check current main before push; coordinate concurrent commits and approval/ready status with their owners, do not force push or overwrite. Deploy using Coolify, not manually modifying owned containers. If connector unavailable, use supported existing deployment channel or record blocker; do not circumvent denied actions.
- Canary separate logical route/namespace or existing staging scope; no duplicate permanent stack. Keep current OpenList/Unity active. Verify actual client operations and restart. Record release commit, deployment identity, tool names/scopes, versions, secret references (not values), mounts, counts, timings, resource budget, exact readback and rollback procedure.
- Rollback: switch callers/gateway registration to previous known-good config, stop only failed candidate through deployment manager, preserve new catalog/checkpoints/receipts and originals, rebuild derived projections from catalog if needed. No destructive downgrade of source stores. Test restore of representative snapshot before retirement. Do not drop Unity or B2 legacy copies until full consumer parity, preserved history and approved cutover.

## 4. Coordination protocol

Stele TASK-24 is the parent and remains claimed; record lane claims as scoped updates/comments or existing linked tasks, not four duplicate parent tasks. TASK-25 owns broader destination/migration; TASK-26 deferred bridge; TASK-11 docs. Check current status before changes. Engram stores dated handoff and actual verbatim owner directions; link from task. Each agent reports exact file scope, upstream pin, commit, VPS test commands/results, limitations, blockers and next step. Lead takes integration errors back to owning lane. All agents read shared contract first. No scope creep, parallel edits to same files, branches/worktrees, secrets in Git, or live destructive actions. Deliver working functionality, not speculative build claims.


---

# Agent A — Codex: catalog, identity reconciliation and search

**Objective:** Deliver the shared Holdings backend's external inventory, historical reconciliation, and Tantivy lexical retrieval. Read 00, 01, 02 and provider retest. Parent TASK-24; coordinate TASK-25. No separate catalog authority or independent service per library.

## Scope and ownership

Claim backend/catalog/index source and its tests after lead assigns exact paths. Existing anchors: `modules/Probata/probata/modules/workbench/api/app/service/search_catalog.py`, `search_core.py` (lead owns caller integration; agree interfaces before editing), existing recovered inventory, DuckDB ELT and catalog adapters. Coordinate changes to existing catalog adapter with D; do not edit `search_core.py`, deployment config, Filestash or Spacedrive code. Preserve all existing consumers, code index and ingested scopes. Do not change shared contract alone.

## Execute

1. Reconcile current HEAD, historical manifests and existing pilots. Reuse `holdings_ducklake` PG pilot and prior Delta v7 snapshot replay; use existing managed B2 S3 route in service environment, designated operational prefix, not Unity paths. Verify actual service mount. Attach DuckLake; import bounded representative rows/occurrences with lineage, preserve IDs and aliases, idempotent replay; table/snapshot readback and counts. Preserve original data and source schemas; build full migration plan from historical datasets without blindly flattening/adding counts. Identify all Unity consumers including code `entries/calls/runs`; provide mapping/parity plan. No retirement.
2. Implement or adapt existing catalog queries: native ID/version resolution, historical locator, copy quality, copies, candidate/verified duplicates, structural membership. Aggregate cross-source compatible digests in DuckDB; consume Spacedrive records through shared contract with explicit full vs sampled identity. Never equate filename/size, MD5/SHA-1 or sampled hash alone. Verify necessary pairs once; no wholesale rehash or per-message crypto rule. Reuse existing structural data, materialize embedded SurrealKV only for demonstrated traversal gap; preserve prior pilot, no full duplicate inventory replay.
3. Reuse existing Tantivy 0.27.0 pilot and extraction registry where applicable. Index content and names with stable content/occurrence refs, snippets and generation; select one lexical index writer with resumable checkpoints, no duplicate document crawler. Support index update/remove on version change without destroying historical occurrence. Query authorized scopes and copy-quality views; do not expose raw path access. Implement backend functions for search, metadata, duplicates, copies and history. Share schema/contract with B/C/D.
4. Run VPS tests G2/G3/G4/G7. Include real 1,000-row sample replay, one copy per provider, same-name IDs, equal size/different bytes, unknown quality, exact native versions, package member aliases, body-only term, update/restart and stale index state. Measure bytes, RSS, throughput; no scale claim from sample. If S3 service route fails, preserve local smoke, return exact blocker and keep baseline active.

## Return

Explicit-path commits on main, actual DuckLake table snapshot/version and counts, catalog crosswalk, index receipt, API examples, known errors, storage footprint, unresolved Unity consumers and next batch plan. Provide backend service entrypoint to D, no gateway/production changes. Update TASK-24 lane progress and Engram dated handoff with links. Do not close parent task.


---

# Agent B — Codex: Spacedrive runtime, provider repairs and operations

**Objective:** Adopt Spacedrive's existing file intelligence, content identity and operation engine. Do not reimplement a filesystem manager. Read shared plan and retest; parent TASK-24, coordinate migration with D and TASK-25.

## Scope and ownership

Own pinned Spacedrive upstream source/patches, runtime build definition and adapter tests (exact Propria paths allocated by D after current-tree audit). Do not edit shared catalog schema, Filestash, Workbench caller, gateway or live deployment config. Use existing repo donor conventions and one main working tree; upstream build/test isolated on VPS, no public upload of private material.

## Execute

1. Reuse tested nightly build/source `7c080dc2709a0c866f66f6475af2219aa0114234` or a newer explicitly pinned, tested revision; retest also inspected `2606546e4e04e2798299a3408ebbfafdf8505b3f`. Verify exact binary/source mapping and checksum; alpha server missing `libavcodec.so.61` is a packaging issue, not reason to abandon. Use pinned working daemon to unblock integration via proven native rclone read-only FUSE mounts; track both sources, confirm restart/index/search and operation discovery. Test write workflow only through authorized scratch target, not read-only mount. Native repairs run in parallel with usable mount-backed runtime.
2. Fix root cause of native Drive OAuth conflict: `core/src/ops/volumes/add_cloud/action.rs` requires both tokens, `core/src/volume/backend/cloud.rs` passes both into OpenDAL. Inspect current pinned OpenDAL contract; configure refresh-token + client creds mode for durable access, access-token-only for ephemeral as supported. Cover attach, reload/credential restoration and renewal with tests, not a one-off patch or weakening authentication. Don't print credentials. Retest default/path root and exact bytes.
3. Diagnose native B2 attachment/list zero and unserved path. Check native root, prefix/trailing slash and volume registration/routing, streaming and range; compare exact known object read against already working native B2 S3 route. Cause not assumed. Avoid destructive version probes outside scoped scratch. If native fix remains blocked, report mount-based read coverage and use existing verified transport for writes.
4. Inspect `core/src/ops/files/query/duplicates.rs`: source-local duplicate seeding misses one occurrence per source, documented lines 1–11. Export/consume stable content identities and verified full vs sampled evidence through A's contract. Prefer DuckDB grouping of all compatible identities, not a second duplicate catalog; extend vendor query only if required for runtime. Test one-copy-per-source, same-size different bytes and stable source IDs. Do not trust sampled identities to authorize deletes.
5. Reuse existing job/copy-plan/verification APIs. Test package plan, native/direct or approved destination operations, interruption/replay and exact per-member receipt. Use rclone transfer adapter if Spacedrive native write not yet reliable, not a second custom copy engine. Propria's package publication remains owned by existing Go/Temporal path and PG state; vendor job IDs are references, not independent canonical state. No raw destructive MCP operations exposed. Return scoped tool/operation discovery, status, job/read contract and required runtime dependencies to D.

## Acceptance and return

G1/G3/G5/G7: pinned build, actual mount-backed Drive+B2 read/search, native defect tests and retest (or specific blocker), byte-verified package transfer in scope, exact operation/job replay evidence and measured footprint. Return explicit-path commit, source anchors, build/runtime config, callable adapter contract and status mapping. Report native vs mounted capability separately. Update TASK-24; no production cutover or full corpus scan/delete.


---

# Agent C — Claude Code: Filestash and unified storage access

**Objective:** Adopt Filestash as the unified storage-access layer, with existing provider connections and narrow shared search integration. Read plan and retest; parent TASK-24, coordinate TASK-25/26 but do not start deferred SurrealFS work.

## Scope and ownership

Own Filestash pinned image/build, configuration adapter, access and search plugin integration, provider capability tests (paths allocated by D). No changes to shared Holdings search/index schemas, Spacedrive, global auth/gateway, or live service routing. Do not add paid plugins or subscription without approval. OpenList remains functional baseline until verified replacement.

## Execute

1. Reuse tested free AGPL build `f8b026614643161be867838fe4dee4e1a797c8e4` or explicitly pinned verified replacement. Existing retest passed authenticated native B2 and OpenList-backed Drive REST/MCP, nested listing and HTTP range read. Reproduce against same public scratch. Verify supported free VFS/protocol gateway features in actual distribution; distinguish source, free stock build, buildable plugin and paid entitlement. Native Drive requires OAuth code exchange; use existing authorized integration and proper provider flow, not forwarding unrelated tokens. If native Drive login cannot complete, use proven OpenList DAV connection for canary and report exact gap; no duplicate independent accounts. Ensure no hidden full-corpus copies or credentials in logs.
2. Design stable provider root mapping and scoped access contract with D. Use exact native provider identity/version metadata where gateway normalizes or loses them; A owns catalog authority. Test path ambiguity and unauthorized reads. Do not treat gateway path as canonical identity. Provide bounded streaming, range and seek; kernel filesystem mount via Filestash not yet tested, prove where free gateway permits. Existing rclone native FUSE passes, keep it for parser access when needed. No extra provider gateway chain merely for architectural purity.
3. Search: inspect compiled plugin list and existing `ISearch`/SQLite FTS source. Prefer a small search plugin/adapter calling shared Holdings/Tantivy API and resolving canonical hits to authorized Filestash paths; do not crawl/index same document bodies twice. Verify interface/plugin licensing and actual free build before modifying. If plugin not practical tonight, expose shared full-text through Holdings MCP/API while keeping filename browse; not grounds to discard Filestash. Do not add an independent search engine.
4. Prove authenticated MCP initialization and real `ls`/`cat`/read over both roots, including fully qualified backend path for B2; provide curated read tools to D and actual transport requirements (SSE/HTTP, session/auth). Existing ContextForge handles virtual server exposure; do not register overlapping tools or raw write methods. Check read-only scopes and controlled write capability separately. Prevent unauthorized file access or provider metadata disclosure.

## Acceptance and return

G1/G6/G7: live provider list/read/range with known bytes, stable locator mapping or explicit native adapter requirement, auth deny tests, actual free features and build version, search adapter or explicit fallback, no extra copies. Return config/interface examples without secrets, version pins, test receipts, exact source commits and next steps. D owns live deployment and route changes; no OpenList retirement. Update TASK-24 lane progress and Engram handoff.


---

# Agent D — Claude Code: integration lead, virtual MCP and release

**Objective:** Make A/B/C work together as one Holdings application, deploy a verified canary and run the bounded migration acceptance. Lead owns shared contracts, integration paths and release. Parent TASK-24 remains active; coordinate TASK-25, TASK-11, TASK-35 and TASK-36; TASK-26 and platform consolidation remain deferred/other owners.

## Start before the other lanes edit

Read actual current Stele claims, Engram discussion and provider retest, latest local and remote main, applicable AGENTS/specs. Reconcile exact files and live components, assign each lane disjoint write scope, declare shared identity/result/job contract and fixtures in `01_APPLICATION_DESIGN.md` (map to existing types). Keep one canonical main; coordinate adjacent agents before push. Existing source anchors: `modules/Probata/probata/modules/workbench/api/app/service/search_core.py`, `search_catalog.py`, `modules/Probata/probata/deploy/duckdb-elt/server.py`, `.../deploy/contextforge.yaml`. A owns backend/catalog adapter, D owns caller/API/MCP and release wiring, B upstream Spacedrive, C Filestash. Identify actual paths before creating files; no independent module tree if existing appropriate location.

## Execute in parallel

1. Read existing shared search result contract and scope routing (including code index); freeze compatible external adapter functions for A and vendor contracts for B/C. Search hits carry exact occurrence/version refs; access checks at backend, not just gateway. Existing ingested SurrealDB paths unchanged. Avoid duplicating core logic in wrappers. Use existing shared config/secret definitions, no per-caller hardcoded fallback.
2. Integrate existing ContextForge virtual-server config, authentication/Logto mapping and tool registry. Register selected Filestash read and Spacedrive read/job tools only after actual protocol compatibility and scopes are tested; otherwise thin transport adapters. Expose one virtual server with coherent names and typed inputs/outputs; shared search/catalog/duplicate/migration tools resolve same stable refs. Do not expose all 227 raw operations or unrestricted mutation. Verify MCP discovery, actual calls, authorized and denied use, errors and source links. Use existing Workbench entrypoint, no new UI needed for first release.
3. Implement/reuse package-level operation in existing Go/Temporal workflow (not a new scheduler). Persist application state/receipts in existing PG, reference vendor jobs; plan/reuse/copy/checkpoint/verify/publish completeness. Preserve original structure and source history. Use verified rclone transfer path if Spacedrive native not ready; same contract, no hidden overwrite, no raw source deletion. Require normal authorized target scope, no new user-facing gate. If transfer authorization or destination taxonomy absent, ship dry-run and read canary only. Verify conflict and interruption cases.
4. Integrate and deploy through existing Coolify managed routes; do not manually replace Coolify-owned containers. Preserve existing ELT operations and consumers. Prefer consolidated Holdings backend runtime; adopted services pinned, minimum necessary topology, no permanent parallel stack. Confirm B2 S3 access in actual service, secret mount, existing PG, persistent local index/store mounts, bounded scratch and resource controls. Use existing baseline as rollback; no destructive cutover. If connector unavailable use existing authorized deployment channel, not a bypass. All builds/tests on VPS, no corpus through workstation. Verify actual end-to-end G1–G8, not merely health. Canary available through one endpoint, with explicit incomplete capabilities. Record deployment ID, revision, route, rollback, access checks and resource use.
5. For full cutover, reconcile historical and current Unity inventories and code scopes (A), all active callers, rollback/restore and destination migration policy (TASK-25). Preserve snapshots, do not retire OpenList/Unity or source B2 until approved cutover and data proof. Report native provider repairs and scale findings separately from first release. Coordinate documentation agent TASK-11; do not overwrite shared specifications unilaterally.

## Return / release gate

One integrated runtime receipt: exact commits from all four lanes, actual deployment and tool call results, pass/fail G1–G9 with evidence, remaining blockers, tested rollback, safe next batch. Update Stele TASK-24 with what shipped, passed, remains and links to dated Engram handoff. Do not close task before full parity/cutover. If no deployment, say so and distinguish verified build/canary from production. Do not claim agents are dispatched without their actual acceptance. Do not wait for native repairs if proven mount-backed read and verified fallback transport meet current scope.
