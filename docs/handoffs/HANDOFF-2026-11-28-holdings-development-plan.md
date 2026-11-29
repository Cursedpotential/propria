# Holdings — integrated application delivery

**Status as of November 29, 2026 (Eastern). Managed releases are in service; the complete integrated application remains in progress.**  
**Canonical coordination:** [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69), under [TASK-24](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24).

The owner requires usable, complementary **native Spacedrive and Filestash applications integrated with the existing Holdings catalog and Tantivy search**, with owner-authorized file management. The original design and receipts remain in the immutable revision linked below. Their identity, provenance, and package-integrity contracts still apply.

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

## 2. Current deployments and receipts

Current source was reviewed on main through `d867461e1c6e3e3f084522a48b1988d6469073df`. Use [TASK-67](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-67), [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68), and [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) for later live readbacks and acknowledgments.

- **Spacedrive is deployed.** The existing ovh-files Coolify service `oefstafq2omphvua9ezulstf` (`propria-spacedrive`) runs the native daemon and web server from `propria-spacedrive:0d8e31439cf3`, image `sha256:09b92cdf679ac4413848f1c3b885e22adf392d18bc6682865c75f1c04eeddf79`, with a dedicated Logto owner proxy. The upstream pin is `7c080dc2709a0c866f66f6475af2219aa0114234`. The production artifact contains the upstream embedded web application and the shared owner-gateway search and recorded metadata client. The daemon and server are healthy, with authenticated RPC. The old daemon shut down gracefully before migration. Its 275 files and 17,440,399 bytes hash-matched the persistent host state at `/data/probata/volumes/spacedrive/state`, preserving device, library, and cloud volume identities. The quiesced state manifest SHA-256 is `5adbc5837e87966fdd2feff350d832e5c70f2d3ccf7e911b240c3a6e017aca0a`. Verified binary hashes are recorded in `/data/probata/artifacts/spacedrive/native-0d8e31439cf3-artifact-receipt.json`. Daemon, server, and proxy readiness are recorded in `/data/probata/config/spacedrive/native-startup-receipt.json`. [Release source](https://github.com/Cursedpotential/propria/commit/0d8e31439cf31941a4aedd0b78a55db526d3aa9b).
- **Spacedrive owner acceptance.** The persistent tailnet HTTPS URL reaches normal Logto sign-in. One login with the documented owner credential was rejected as an incorrect account/password. A read-only management check matched the credential record's account identifier, username, and email to the active account. A separate GUI input check confirmed both actual form values exactly matched the documented credential; it performed no second sign-in attempt. Native authenticated RPC listed the mapped B2 root. The existing native Google Drive attachment returned `deleted_client` for its saved OAuth client, so native Drive listing and opening await registration using the already approved, account-matched provider grants. This evidence covers B2 RPC and sign-in reachability. The end-to-end ordinary owner browser journey remains open. [Native Spacedrive](https://ovh-files.tilapia-skilift.ts.net:8446/).
- **Spacedrive navigation follow-up.** Patch `0007` adds provider-current resolution and native containing-folder navigation from a Holdings result, plus native Cloud Quick Look. Its source and the dependent-patch resume recipe are published. These changes await the next production build alongside the narrow Drive OAuth request/error handling and account identifier correction. The deployed `0d8e31439cf3` image remains the current runtime. [Navigation patch](https://github.com/Cursedpotential/propria/commit/7ea507145df95131ff9f8616f973f6a17a974bf9) · [Build recipe](https://github.com/Cursedpotential/propria/commit/d7b29d37844e7b64d939402c94e810bbbf799a21).
- **Filestash is running on D's expanded image.** The existing ovh-app Coolify service `rde5k1xdda3q5fb73o8r9if5` runs `propria-filestash:8a85e85b-plugins-3e9a7d6cb66e`, image `sha256:3e9a7d6cb66e7f474b6e52c3c1aab8e73a57d52ac4d869cf24e5d3d4c28533b4`. The canonical and live managed Compose reference that image with `pull_policy: never`. The 05:14:09 UTC runtime readback found zero restarts for Filestash and its Logto proxy. D's same-image release receipt records six owner CRUD and readback sequences across Filestash browser REST and native MCP on B2 Holdings, `salemnet`, and `salemnma`. D removed the verification files and matched full provider hashes and byte sizes for one live filename result per root through both transports. SQLite is registered, with dispatch and body-only acceptance pending. Ordinary browser Office/widget acceptance and the remaining plugin artifacts are open. [Filestash](https://filestash.int.mitechconsult.com/) · [Canonical release](https://github.com/Cursedpotential/propria/commit/253a202f2e44fd485ba253688aaf494bef68049b) · [TASK-69 release receipt](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69).
- **The existing ELT and broker are deployed together.** Coolify job `xpas8fskxcnrqlcca7ykszlz` finished on source `f99d15f42e0c6d85881347827c9fcc67ea40848f` in the existing ELT application `6xjiaoeqy5czdag6dkltdixr`. ELT health returned HTTP 200 and both ELT and broker reported zero restarts in the release readback. The separate private owner DAV writer on port `8316` is ready. Authenticated `PROPFIND` returned 207. The writer denied anonymous and reader credentials, and the existing reader on `8315` denied the writer credential. Selected files from all three registered production roots matched their full provider hashes. D verified owner mutations on all three roots through Filestash. Spacedrive owner mutations and mutation-to-catalog publication remain open. [Managed release source](https://github.com/Cursedpotential/propria/commit/f99d15f42e0c6d85881347827c9fcc67ea40848f).
- **The shared resolver is deployed.** The coordinator's ELT resolver consumes C's private verified current-provider endpoint and preserves selected recorded references. Direct authenticated readback for `salem-data`, `salemnet`, and `salemnma` returned current native ID, version, and locator matching the retained provider receipts. The apps still need current-file user-journey acceptance through their native routes. [Resolver implementation](https://github.com/Cursedpotential/propria/commit/1c10e0431245a9e0ccd5002ac49f46f03f766eb6).
- **Current-path lookup and native mappings are deployed.** Follow-on Coolify job `tsf70xrtezip2efywalkddsf` finished at 05:19:38 UTC on November 29 in the same ELT application. It deploys C's `9124af032` source for private `POST /lookup-current` on the existing internal broker port `8314`; this port remains unpublished. The existing owner writer remains on private port `8316`. ELT is healthy, both containers have zero restarts, and actual authenticated B2 and Drive current-path lookups returned matching native identities. The resolver mounts the dedicated host directory `/data/probata/config/holdings/resolver` at `/app/holdings-resolver` read-only. Its `bindings.json` contains the verified production and fixture B2 aliases. This fixes the old single-file bind's stale inode after atomic replacement. The live resolver returned `provider_current` navigation, and actual native Spacedrive directory listing at that exact parent path found the selected file with the same Cloud path. Drive aliases await native registration. Receipt: `/data/probata/config/holdings/live-lookup-bindings-d867461e1c6e.json`. [Current shared release source](https://github.com/Cursedpotential/propria/commit/d867461e1c6e3e3f084522a48b1988d6469073df).
- The catalog implements immutable observations, idempotent replay, exact native resolution, and history. Its Tantivy projector replaces an occurrence's current entry and removes unavailable entries. General mutation publication still needs a durable operation receipt from the provider lane. The existing `HoldingsTask67CopyCanary` workflow covers its fixed three-member transfer.
- TASK-24's existing v7 metadata index has completed: 65/65 partitions, 3,191,407 eligible indexed documents from 3,204,376 physical rows, with 12,969 unresolved/unavailable rows excluded. Reopening and six stored Tantivy segments independently match the count. The 1,576,362,113-byte index is explicitly private staging for filenames and exact identity; no serving activation is recorded. It does not establish document-body coverage or replace the small live catalog by itself. Reuse this completed work; do not launch a duplicate full index.

## 3. Ownership and acknowledgment

Use the original disjoint source allocation. A task claim or message delivery is not an acknowledgment of a new interface.

| Lane | Existing task and write scope | Current coordination |
|---|---|---|
| Catalog/search | TASK-66 and TASK-24 continuation; `deploy/duckdb-elt/holdings/` | The existing catalog and projector are the single publication path. The coordinator owns the shared ELT interface and writer release. TASK-24 retains the private full-index checkpoint and cutover scope. |
| Spacedrive | TASK-67; `deploy/spacedrive/` and its isolated pinned upstream build | This coordinating session owns the reopened native application delivery. No Filestash edits in this lane. |
| Filestash | TASK-68 broker/provider work remains with C. The existing D builder retains `deploy/filestash/{Dockerfile.fts,service.compose.yaml,ingress.traefik.yaml}` and the existing managed Filestash app. | C and D acknowledged on TASK-69. C supplies the private provider, reader/writer DAV, and current-provider contracts. D owns the one-image Filestash release and native UI receipts. The latest A2A reply is C forwarding the deployment information to D. |
| Integration/release | TASK-69; this shared plan, ELT transport and resolver, existing Workbench caller, ContextForge, managed shared-service release, and cross-app acceptance | The coordinator owns the deployed shared resolver, the ELT writer contract, and managed shared-service rollout. Coordinate existing Go/Temporal ownership before editing or extending that workflow. |

TASK-25 retains destination taxonomy/bulk migration; TASK-35 retains its existing auth assignment. This correction does not take either task or the separate Workbench redesign.

Each owner returns its exact source, deployed revision, files being edited, accepted contract, next concrete change and remaining blocker on TASK-69. Use A2A for direct messages, Stele for the shared assignment/acknowledgment record, Engram for verbatim owner decisions and Git for this one plan and code. Link those records instead of maintaining competing plan copies.

TASK-69 holds the durable C/D acknowledgments and A2A handoff. C forwarded the shared ELT and owner DAV readiness to D. D recorded release provenance and owner REST/MCP CRUD in receipt `a9b66503`, and reported its native search dispatcher work in `0f7fc24c`. The coordinator confirmed the scope fits the existing contracts in `a8223ea0` and retains shared ELT, resolver, Workbench, ContextForge, and integration-state responsibilities. Verify the remaining native behavior at the actual deployed entry points.

## 4. Identity and navigation contract

Reuse the existing `occurrence_ref`: `occurrence_id`, `observation_id`, `provider`, `account`, `root`, `native_id`, `version`. Existing source aliases and unknown values remain explicit. A path or UI display name is never a replacement identity.

The coordinator owns the deployed resolver in the existing Holdings boundary. It maps authorized occurrence references to configured native root and locator candidates. C verifies provider state through its private current-provider endpoint, and B and D own their native application controls. Provider credentials stay on the managed servers. Native application IDs are aliases attached to Holdings identity.

Two actions have different semantics:

1. **Open/manage current file:** resolve the native object to its current location and version, then open the actual native application. Preserve selection and return navigation. Same-name siblings must stay distinct.
2. **Read recorded version:** retain the exact observation and immutable provider version. Use the exact-version reader where supported. A historical result must not silently open newer bytes through a current-path viewer.

The current Drive reader checks the path's current head revision before opening a revision. Historical opens after rename/version change therefore need a deliberate resolver change; their support is not implied by the existence of the provider revision endpoint.

The deployed resolver returns the selected recorded observation separately from provider-verified current state. Stable Drive file IDs can carry verified current locator changes. A changed B2 native version ID does not silently replace the selected recorded identity. Source `0007` consumes the resolver for Spacedrive current-file navigation, with production build and owner UI verification pending. D supplies the corresponding native Filestash integration receipt.

## 5. Shared search and native SQLite FTS

Retain the existing Holdings query contract: `query`, `mode=name|body|both`, `quality=good|bad|all`, cursor and bounded result count. Results retain occurrence/observation references, snippet coordinates, generation and coverage. Authorization comes from the trusted caller's registered roots.

C and the existing Filestash builder coordinate the native integration at `ISearch.Query(app App, path string, keyword string) ([]IFile, error)`. Filestash has one active `SearchEngine` registration. Importing SQLite, stateless and Holdings plugins together does not make three engines cooperate; registration order must not choose product behavior.

Use one explicit composition point in the native search integration:

- Shared Holdings search calls the existing Tantivy API and resolves results through the shared identity mapping.
- The requested native SQLite FTS remains available for its documented connection/folder search scope. Reuse its upstream implementation.
- C returns the exact native scope selection and indexing boundary to D before committing the adapter. Do not silently replace the owner's SQLite request or launch an independent second full-corpus content crawler.
- A search failure or incomplete coverage remains visible. Do not silently substitute filename-only results and report shared body search as complete.

The deployed Spacedrive `0d8e31439cf3` native interface includes the shared Holdings search and selected-recorded-metadata client. The `0007` current-file navigation integration is source-published and awaits the updated managed build. D is implementing one path-scoped dispatcher in the same Filestash image. It preserves the vendor filename engine and enables native SQLite hints and body queries within a bounded, approved real subtree. D will verify a body-only result there. Filestash filename and SQLite responses retain their own coverage and keep the shared Tantivy generation reserved for the shared path. D and C retain the Filestash integration with the shared resolver. Verify both app paths in the ordinary authenticated browser.

## 6. Owner operations and change propagation

The owner target includes upload/create, edit, rename, move/copy and delete through the applications' ordinary authenticated controls for their authorized roots. Remove application-imposed read-only restrictions in that scope and bind actual write-capable provider credentials. Preserve normal authentication and source/version conflict semantics. Enabling the requested operation does not itself initiate bulk deletion or migration.

C supplies provider capabilities and the verified operation receipt from the broker boundary. B and D supply the corresponding native application job or operation references. The coordinator owns the existing ELT publication boundary, with the existing PostgreSQL and Temporal operational infrastructure carrying durable operation state.

Required flow:

1. Resolve source/destination native identity and the requested operation under the authenticated owner.
2. Persist a stable operation ID, request fingerprint, and expected before state ahead of provider I/O. Execute through the chosen native app/provider or existing durable workflow, and reconcile any uncertain prior result before performing another provider write.
3. Treat app hooks as change hints until provider metadata establishes the successful result. A pre-operation authorization hook, queued job or crawler hint is not a completed mutation.
4. Persist a retryable reconciliation record in existing operational state: operation/job ID, provider/account/root, native object ID, prior observation/version where applicable, resulting native version/location or verified deletion, event/cursor identity and observed time. Pass references, not source bytes.
5. Append through existing `import_observations`, then apply existing `project_batch`. Retry each idempotently. Rename retains occurrence identity and prior locations; cross-provider copy produces the destination occurrence linked to the source; deletion changes current availability while retaining history.
6. Invalidate affected native listings/search projections and return the observed generation/freshness. Report a completed provider write with pending indexing accurately; do not present the old search state as current.
7. Reconcile changes made outside either app through supported provider change feeds or bounded incremental scans. Reuse a durable cursor/checkpoint and the same writer.

The owner DAV listener is available and the reader boundary remains separate. D verified owner CRUD through Filestash REST and native MCP on all three registered roots. The remaining producer seam is a durable pre-effect intent plus a provider-verified post-effect receipt. Stock rclone DAV has no such receipt, and Filestash's browser authorization hook runs before the backend effect while native MCP goes directly through the backend. C and D are evaluating that common writer boundary. The shared writer still needs immutable event normalization and a retryable append-to-projection checkpoint. Keep the existing fixed-copy receipt and current index while that lane is implemented.

## 7. Execution order

1. Keep the live Spacedrive service and its verified durable state. Finish normal owner Logto access, repair the native Drive OAuth binding, and build the next production revision from the ordered canonical recipe in the existing devbox. Deploy and verify native B2/Drive browse, current-file navigation, and exact preview through the owner's ordinary controls.
2. D continues the existing Filestash one-image release from the verified image and three-root CRUD baseline. Finish its SQLite and filename dispatcher, bounded body-only acceptance, and remaining ordinary browser/plugin checks. C verifies provider operation semantics for the registered roots.
3. The coordinator has verified the current-path lookup and B2 native mapping in the existing ELT deployment. B, C, and D finish native client use of the authorized mappings and exact current versus recorded-version semantics. Keep existing catalog and index readers live.
4. C and D define the durable successful-operation producer at the existing writer boundary. The coordinator connects the verified receipt to the single ELT append and incremental Tantivy projection path using existing operational state. An uncertain provider write is reconciled before retry, and a successful provider write can be shown as indexing pending until publication is observed.
5. Complete the integrated owner journey below through the existing managed services. Record the exact source, image, deployment, and coverage used by each native application. Keep the completed private v7 filename index available for its deliberate serving and cutover work under TASK-24.

## 8. Integrated completion criteria

Completion requires one recorded owner journey across the delivered applications:

- Sign in and open both native graphical applications at their actual persistent URLs.
- Browse the same approved provider roots and resolve the same file/native ID in both.
- Search by filename and a body-only term through the shared Holdings/Tantivy path; open the intended current file or explicitly recorded version.
- Create/edit, rename, move/copy and delete owner-created disposable verification material through actual native controls. Confirm provider results and their corresponding catalog observations.
- Observe the changed file identity/location/content or deletion in both applications and shared search after reconciliation. Preserve source history and distinguish pending work from completed propagation.
- Restart the managed application components and confirm the roots, links, operations and search state persist.
- Record source/image/deployment IDs, actual URLs, catalog/index generation and coverage, observed operation/propagation results, and any unmet native plugin or provider capability.

Record the actual coverage alongside the integrated journey. TASK-69 remains in progress through that verification, and TASK-24 retains full catalog recovery, coverage, and verified legacy cutover.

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
