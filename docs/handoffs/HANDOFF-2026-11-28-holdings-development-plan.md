# Holdings — integrated application delivery

**Active correction: November 28, 2026 (Eastern). Status: in progress; the integrated application is not complete.**  
**Canonical coordination:** [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69), under [TASK-24](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24).

This section updates the existing shared plan in place. The owner now requires usable, complementary **native Spacedrive and Filestash applications, integrated with the existing Holdings catalog and Tantivy search**, with owner-authorized file management. It supersedes the earlier completion criteria allowing only a read-only sample, CLI/daemon, API-only search or an undeployed build. The original design and receipts remain in the immutable source revision linked below. Their unchanged identity, provenance and package-integrity contracts still apply.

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
- Spacedrive is pinned at `7c080dc2709a0c866f66f6475af2219aa0114234`. Compiler source `82133371595974e244015a9fcca599843bf136a8` includes native web/server packaging, OAuth-mode and cloud-volume preservation, authenticated existing-daemon startup, and native cloud directory/preview support. Packaging source `cc7aa5b1dbb6c94813239ebcc7d2b360f3a46da4` defines one shared native image and owner login proxy. The first concurrent build was OOM-killed; the current single-job release is progressing in the existing devbox and must be checked by its final status and artifact hashes. Coolify service `oefstafq2omphvua9ezulstf` (`propria-spacedrive`) has been created in the existing production environment, with persistent state and loopback ports. Its dedicated Logto client is provisioned. Planned native URL `https://ovh-files.tilapia-skilift.ts.net:8446/` is not serving yet. Native cloud card/deep-link reachability is receiving a narrow upstream UI patch; source, image, startup and owner-journey evidence remain separate.
- The current provider broker passes `--read-only`; Drive configuration requests `drive.readonly`; the native B2 reader currently requires exactly read capabilities. These are implementation and credential constraints to correct in the owner write lane. Removing one command-line flag alone cannot supply missing provider permissions.
- The exposed Holdings operations currently cover search, browse/read, metadata, copies, history, duplicates and migration preview. General mutation/change publication is missing. The existing `HoldingsTask67CopyCanary` workflow is a fixed three-member operation, not a general owner file-management API.
- TASK-24's existing v7 metadata index has completed: 65/65 partitions, 3,191,407 eligible indexed documents from 3,204,376 physical rows, with 12,969 unresolved/unavailable rows excluded. Reopening and six stored Tantivy segments independently match the count. The 1,576,362,113-byte index is explicitly private staging for filenames and exact identity; no serving activation is recorded. It does not establish document-body coverage or replace the small live catalog by itself. Reuse this completed work; do not launch a duplicate full index.

## 3. Ownership and acknowledgment

Use the original disjoint source allocation. A task claim or message delivery is not an acknowledgment of a new interface.

| Lane | Existing task and write scope | Current coordination |
|---|---|---|
| Catalog/search | TASK-66 and TASK-24 continuation; `deploy/duckdb-elt/holdings/` | Existing owner to acknowledge the reconciliation writer/projection contract before changes are assigned. Earlier completed sample work is retained. |
| Spacedrive | TASK-67; `deploy/spacedrive/` and its isolated pinned upstream build | This coordinating session owns the reopened native application delivery. No Filestash edits in this lane. |
| Filestash | TASK-68 broker/provider work remains with C. The existing D builder retains `deploy/filestash/{Dockerfile.fts,service.compose.yaml,ingress.traefik.yaml}` and its existing ingress handoff/application. | C and D acknowledged on TASK-69 comments `4db43365-0de2-4b48-a0f0-86ac0a1f24f6` and `6fb3f60c-e0b7-45de-bd2d-34ba6a21e920`. The coordinator replied with exact scopes and requested release continuation using the existing image. |
| Integration/release | TASK-69; this shared plan, ELT transport/release packaging, existing Workbench caller, ContextForge and Coolify wiring | This coordinating session has claimed the reopened integration task. Coordinate existing Go/Temporal file ownership before editing it. |

TASK-25 retains destination taxonomy/bulk migration; TASK-35 retains its existing auth assignment. This correction does not take either task or the separate Workbench redesign.

Each owner returns its exact source, deployed revision, files being edited, accepted contract, next concrete change and remaining blocker on TASK-69. Use A2A for direct messages, Stele for the shared assignment/acknowledgment record, Engram for verbatim owner decisions and Git for this one plan and code. Link those records instead of maintaining competing plan copies.

The A2A bridge delivered the engineering request, but its attempted response returned `task not found`; the durable C/D comments above are the actual acknowledgment. A single follow-up in the existing D context references coordinator reply `5e911983-f4b8-403b-8d31-12b9e3e0a2e9`. The coordinator retains the single-writer role for shared ELT, Workbench, ContextForge and integration state; the D builder handles its existing Filestash application release. The owner's later integrated-production instructions supersede the old build-only review pause. Actual missing provider OAuth grants or credentials must still be reported precisely.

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

C and the existing Filestash builder coordinate the native integration at `ISearch.Query(app App, path string, keyword string) ([]IFile, error)`. Filestash has one active `SearchEngine` registration. Importing SQLite, stateless and Holdings plugins together does not make three engines cooperate; registration order must not choose product behavior.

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
2. B completes the artifact build and runtime wiring from the committed native Spacedrive release recipe. Use pinned Bun `1.3.4`, the existing lockfile and Rust cache. Bind server and daemon to the same persistent state, RPC secret, instance and network namespace, and verify authenticated daemon RPC; the server can otherwise serve a page while its daemon connection fails. Reuse the explicitly configured daemon: automatic server startup currently enables default-source indexing and needs a narrow startup-option change if used. Verify actual cloud UI listing/open behavior through the supported native or registered mount route.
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

## 9. Existing data and operation invariants

These requirements from the original design remain active:

- Preserve original source schemas, aliases, native IDs, observation/version lineage, quality evidence, package memberships and unmatched records during import. Reconcile overlapping snapshots and legacy consumers instead of adding their row counts together. Unity code-index callers and unrelated ingested search scopes need their own verified parity before retirement.
- Separate an occurrence from content identity. Compare duplicate evidence only with compatible digest algorithm, scope and byte length. Sampled digests, filenames and size matches establish candidates; necessary full-byte verification is performed once and retained. Do not infer source deletion from duplicate grouping.
- Keep package member paths and completeness independent of content deduplication. Transfers reuse verified destination members, preserve structure, record conflicts and retry without replacing valid target IDs. Only complete verified membership can publish a package as committed; do not promise physical multi-object atomicity on Drive/B2.
- Preserve extractor/schema/tokenizer generations and source coordinates. External indexing does not adopt material into Propria or run the platform's source parsing/analysis workflow implicitly. Reuse extracted content instead of creating competing crawlers.
- Keep PostgreSQL operational state, Temporal execution history and DuckLake inventory authority distinct. Tantivy, Spacedrive and conditional embedded SurrealKV are rebuildable projections. Keep their active database/index files on persistent local volumes, with resource bounds and existing managed secrets.
- Use explicit existing error semantics: auth_required/forbidden, unavailable, stale_version, ambiguous_identity, conflict, not_found, unsupported_capability, retryable_io, incomplete_index and invalid_package. A provider failure cannot be reported as an empty successful result.
- Normal owner authorization covers the requested application work. Source disposition, broader taxonomy and unrelated provider accounts remain tied to their actual scope. Do not create an extra approval step for ordinary already-authorized owner operations.
- Verify source, runtime and actual user behavior separately. Record the exact deployed revision and preserve rollback data/receipts. Historical source inventories or working services retire only through their existing verified cutover obligations.

## 10. Sources and continuation

This is the single current execution plan. The unchanged original dispatch, application design, G1–G9 checkpoint matrix and four handoffs are preserved in the [immutable pre-correction revision](https://github.com/Cursedpotential/propria/blob/231a5bde570632c55542378bedd7748fdac31c48/docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md). Consult that historical source only for specific implementation context; its first-release read-only/canary completion target is superseded.

The current native Filestash plugin manifest and lane-specific requirements remain in [the existing Filestash release plan](HANDOFF-2026-11-28-filestash-native-release-plan.md), reconciled with the owner's later integrated-application direction and the lane owner's latest acknowledgment. Original uploaded handoffs also remain preserved.

TASK-69 records current claims, A2A delivery and actual acknowledgments. TASK-68 owns Filestash implementation; TASK-67 owns Spacedrive; TASK-24 retains full inventory recovery and parity. Record later source/runtime evidence in those existing records and update this plan in place when the accepted interface changes.
