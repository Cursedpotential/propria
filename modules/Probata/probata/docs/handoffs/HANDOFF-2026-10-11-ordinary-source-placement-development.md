# Ordinary-source placement development receipt — 2026-10-11

Byline: Codex · GPT-6 · 2026-10-11. Development chat 01a12983-e4c1-7cb3-934b-f3247e6225e6.

The ordinary-source development slice now includes native Intake placement controls and the active native/hosted Rust bridge at code commit **ed45c73d381b08218ce27f16ee5897d0eb072af3**. It is reviewable source, with partial G01–G07 coverage. It is not live closure or a release/deployment receipt. PostgreSQL execution, complete cross-client user journeys, native AI compatibility and the wider processing gate remain open.

## Authority and integration boundary

The frozen authority is development-batch-01/DEVELOPMENT-HANDOFF.md in E:/AI_Workspace/2026-10-11/referenced-chatgpt-conversation-this-is-an-2/outputs/probata-remediation-plan. Its SHA-256 is 29f5050637375f24d7fa646d5a67ede6d8bef328c5aef673c60a0976dec75897. All eight files listed in that folder's INPUT-MANIFEST.json match their exact byte counts and SHA-256 hashes at receipt time.

The current [R3 machine-readable receipt](PLACEMENT-DEVELOPMENT-2026-10-11-R3.json) pins the 20-file Intake continuation, its exact source commit, freshly verified frozen inputs, focused validation logs and Rust harness. R3 SHA-256: **9dbb4a4e3ba787006a819d9e53d7d4a8f896ffc3fd279e7e0fc4e9290be6616a**. The [R2 receipt](PLACEMENT-DEVELOPMENT-2026-10-11-R2.json), SHA-256 391e36f605f075136632bbe512a1e46e15722cffa4cb4cbcb137062617e233ce, retains the earlier 73-file implementation and Go/BFF/SQL evidence; those suites were not rerun in this Intake-only continuation. R1/R2 receipts and readback sidecars remain byte-for-byte preserved. No private corpus content or credentials are included.

Case Vault package v1.1.1 remains pinned to ZIP SHA-256 0600edd27011cdf8b878b198ddba2fa376c9e88754f430f315a7905684c8f518; the derived envelope remains 1.1.0. No new category, subtype, graph vocabulary or native AI schema was introduced.

Branch: codex/probata-placement-g01-g07-20261011. Isolated worktree: E:/AI_Workspace/Projects/Propria/_worktrees/probata-placement-g01-g07-20261011. Base: origin/main at 9399c24824e3e0d8d83643f8ae69a41a9f019d56. The shared primary checkout and unrelated work were not edited.

The requested native baseline 059c8aa5f943f6c186658a12aad1bde5aeb6169f contains native AI files absent from this origin/main base. They were not restored by replacing a branch, prefix-swapping paths or inventing v2. Metadata-only preview files were selectively recovered in the Sources change; this does not establish native v1 replay compatibility. The later planning notice reports G08 acceptance and an external infrastructure access dependency, but does not expand this batch to G08 implementation or recovery operations.

## Reconciliation compatibility update (R01)

The fresh planning report describes a healthy but partial temporary recovery catalog and retired member paths with candidate copies. This task read and hashed RECONCILIATION-UPDATE.md/.json; it did not repeat live B2/catalog queries or inspect private source bodies. The prior connection timeout concerns the selected old endpoint and disposable provisioning attempt, not every possible catalog. Original OVH recovery remains unknown.

Commit 63e1ea2c adds synthetic cases for a healthy current reader missing a unit present in a published snapshot, an absent retired exact pin with two equal candidate copies, and sixteen required native parts with only part001 retained at the final home. A self-consistent partial ledger receipt also remains incomplete. No loader, alias update, historical repair or data write follows these fixtures.

That review exposed and fixed a receipt-admission gap: completed proof now also rechecks current identity verification/reference, boundary, package format and exact member facts against the immutable plan. Incompatible later facts return invalid_receipt before processing; category-only correction still leaves the physical home unchanged. These service checks do not close parent planned AT56/AT57 or authorize G08 implementation.

The first validation receipt and Docstore readback sidecar remain retained unchanged. This revision references a new R2 receipt rather than replacing its bytes.

## Implemented source behavior

The Go placement package defines stable unit identity, received content/member revisions, separate boundary/category facts, exact provider locations, immutable operation plans, durable per-member results, completed receipts and selected-member admission. It runs on the existing Go/Temporal worker with separately named resolve, copy, verify and finalize Activities. Workflow history carries operation/member references.

The additive raw_duck catalog SQL and PostgreSQL adapter preserve source provenance and versioned declarations, reject stale revisions/changed replay, reserve destinations, record attempts and member results, and finalize only complete snapshot agreement. Restricted SECURITY DEFINER functions and a separately provisioned writer role replace direct runtime DDL/table writes. The existing read-only catalog pool is not repurposed. The SQL is authored and syntax-checked, but has not been installed or executed in a database by this task.

The version-aware provider reads existing upload seals or exact object versions, verifies source digest/length before a bounded PUT, and independently re-reads retained bytes through the service. It preserves originals and quarantines generated transport scratch. Shared destinations use cross-process destination locks and committed append-only write intents. Separate bounded connection pools prevent copy locks from consuming every connection needed to commit intents.

A timed-out PUT is reconciled by operation ownership and exact version metadata. SDK PUT retries are disabled. An absent owned version after a committed intent produces an explicit uncertain-write blocker instead of another PUT. This deliberately also blocks the crash window after committing intent but before issuing PUT; a governed reconciliation path is still required to release or resolve such uncertainty. The provider supports single PUTs up to the explicit configured limit of 5 GB; multipart is not implemented. No claim is made that external B2 writers obey these reservations or that live provider CAS semantics were verified.

Upload responses now include independent server-minted acquisition IDs and authenticated receipts. Two equal uploads retain separate acquisition identities. Every newly associated received upload member must authenticate its exact digest/length/landing pin before catalog registration; an unresolved member slot cannot confer root identity. The signing key currently comes from the existing mounted service credential. Rotation policy for unregistered landing receipts is a remaining integration consideration; preserve the relevant validation key rather than inventing replacement identities.

The starter mounts authenticated shared unit/edit/plan/status/execute/recover/receipt/admission routes. Sources, Intake's HTTP relay and agents use the same Go service. Preparation routes do not require matter/court IDs. Explicit DEV canonical uploads and placement writes fail before body consumption or dispatch.

Sources keeps upload as landing/preparation and presents separate boundary/category editing, required native member association, exact plan review, status, same-operation recovery, receipt reads and explicit Process selection. Its local navigation context stores only IDs and reloads backend authority. The cross-language contract now uses exactly **independent** and **atomic-package** in Go, Python and TypeScript. Missing required preparation slots survive the BFF without fabricated hashes or source coordinates.

New ordinary Proffer histories run exact placement admission before the first processing Activity. HTTP and direct starter requests require complete selected-member proof; the worker independently revalidates catalog/provider proof and matches the exact final B2 version. Folder-listing processing and legacy Python start/retry entry points fail closed rather than infer proof from listings. Existing historical command sequences use the explicit Temporal version marker; simulated historical-marker tests do not substitute for a native v1 replay.

Intake now exposes permanent placement in its active Metadata panel, including when no local file is highlighted. It loads an explicitly selected existing unit, independently edits boundary/category/format with optimistic revision and a reason, reviews exact native-member destinations, dispatches a deliberate placement action, resumes the same operation, and independently reads status and a completed receipt. Only navigation IDs and operating mode persist locally; reloads re-read backend records. A lost execution response blocks another action until a fresh read, and a lost plan response preserves the same operation ID and in-memory request for exact retry. Partial or mismatched required-member receipts fail validation.

Highlighted file names provide context only. The active catalog occurrence model has no verified local-file-to-placement-unit mapping, so Intake requires the existing unit ID rather than deriving identity from a path or equal bytes. Native upload/acquisition association from the selection remains open. Processing stays a separate Sources action. An explicitly configured public Sources URL carries the unit, operation and mode into Sources.

The SDK sends one exact DTO through intake_placement_request. Native Tauri and active hosted Rust command routing both reach the shared Go placement service. The command route is strictly allowlisted; only that exact hosted command bypasses filesystem-path confinement. Unknown fields, unsupported routes, invalid IDs or bodies, operating-mode query/header/DTO disagreement and DEV writes fail before credentials or dispatch. Native endpoints follow the existing Tailnet URL/DNS policy and carry no service token; only hosted Intake reads its mounted credential. Both hops are bounded to 1 MiB requests, 2 MiB responses and two concurrent actions, with redirects, ambient proxies and automatic retries disabled. Full application composition remains uncompiled because an offline dependency is missing.

The existing native organizer retains its local filesystem behavior. Its label now says Local file organization, and its completion message reports actual moved/planned/skipped counts and that permanent B2 placement was not checked. It cannot mint a placement receipt or substitute for permanent placement.

## Validation evidence

| Check | Result and scope |
|---|---|
| Parent integrated Go run | 12 affected packages passed with -count=1; 619 top-level tests and 550 subtests passed; 7 database-dependent tests skipped; zero failures. |
| Parent recovery compatibility | Four additional synthetic tests and five mutation subcases passed in the final uncached Go run; zero live loads, repairs or provider writes. |
| Parent Go static checks | go vet passed for the same 12 packages. |
| Parent integrated BFF placement suite | 19 passed, including Go/Python/TypeScript boundary agreement, unresolved required companion forwarding, exact admission and legacy start/retry denial. The enum test read this integrated checkout's Go source; no sibling override or skip. |
| Parent integrated Intake relay | 5 passed. Initial collection lacked backend/src on PYTHONPATH; corrected invocation then passed. |
| Parent frontend | TypeScript --noEmit passed; changed placement panel/client ESLint passed; Vite production build passed with --emptyOutDir false. Existing chunk-size advisory remains. |
| Parent SQL syntax | pglast v8.5 parsed 36 SQL statements and 12 PL/pgSQL units. This is syntax evidence, not database/type/privilege execution. |
| Sources worker checks on integrated agent commits | Metadata-only preview/source-browser tests: 20 passed with lightweight fixture; browser-free smoke: 153 passed, 4 browser cases skipped; Storybook build passed. No browser launched. |
| Full frontend lint | Worker reported the pre-existing context-search.tsx:29 React effect rule failure. That file was unchanged; changed-file lint passed. |
| Disposable PostgreSQL | No confirmed DSN. Bounded connection and SSH checks timed out before CREATE. Guarded TestSourcePlacementDisposable skipped. No database was provisioned and no schema/data write ran. |
| Live provider/Temporal/deployment | Not run. Synthetic object/fault adapters only; no live B2 mutation, workflow dispatch, deployment or schedules. |
| Native AI v1 | Exact native files absent from the integration base; native contract/replay tests not executed and compatibility not claimed. |
| R3 parent Intake focused tests | 19 passed across four files: panel actions/reload/recovery/lost responses, exact member/receipt validators, SDK DTO/no retry, and local organizer moved/skipped reporting. All calls were mocked; no browser or local file move. |
| R3 parent integrated Rust tests | 18 passed offline. Direct production bridge module compiled through tauri-headless; exact hosted routing/HTTP helper additions were extracted into the harness. No actual HTTP dispatch. This does not compile the complete Axum handler or application crates. |
| R3 parent Intake frontend checks | TypeScript --noEmit and production Vite build passed. Changed-file ESLint passed with zero errors and five existing MetadataPanel warnings; new files have no warnings. Old Browserslist/PURE/chunk-size build advisories remain. |
| R3 full Rust application checks | Native --lib and hosted --bin intake-engine both stopped before application compilation: adler2 v2.0.1 is absent from the offline cache. No dependency download attempted. |
| R3 test setup limits | Node 25/jsdom storage was replaced with a memory fixture. The isolated organizer test passed after concrete icon exports replaced the shared Proxy fixture. A broader existing PerformanceDashboard run did not complete and was stopped; no full dashboard-suite pass is claimed. |

The full Go JSON event log is retained locally at modules/Probata/probata/tests/_reports/placement-20261011/engine-tests-r2.jsonl. Its hash and every skipped test name are in the paired receipt. Synthetic landing/provider fixtures remain preserved on E:. Generated build artifacts and dependency links remain ignored.

R3 logs are retained under modules/Probata/probata/tests/_reports/placement-20261011-r3. The isolated Rust harness is E:/AI_Workspace/.intake-dev/placement-transport-20261011; its manifest/lockfile/helper hashes are in R3. Rust 1.91.1 and direct reqwest 0.12.28 match the selected production direct dependency. Its injected sender exercises no server, DNS or network request. Full checks, focused checks and exact error logs were independently repeated against this integrated source. Build/cache/temp writes stayed on E:. Existing C: runtimes and a bounded read-only dependency-cache copy supplied existing tools; no download or toolchain installation occurred.

The final R2 Go command from modules/Probata/probata/modules/engine was:

```text
go test -count=1 -json ./sourceidentity ./placementio ./sourceplacementconfig ./acquisition ./sourceformat ./placement ./postgres ./runtimeapi ./proffer ./temporal ./temporal/cmd/starter ./profferworker
go vet ./sourceidentity ./placementio ./sourceplacementconfig ./acquisition ./sourceformat ./placement ./postgres ./runtimeapi ./proffer ./temporal ./temporal/cmd/starter ./profferworker
```

Build/temp/cache paths were explicitly on E:/AI_Workspace/.cache. BFF tests used a bounded uv environment with pytest, FastAPI, httpx, Pydantic and python-multipart, avoiding unrelated heavy application startup:

```text
python -m pytest -c placement_tests/pytest.ini placement_tests -q
PYTHONPATH=<Intake backend>/src python -m pytest tests/test_shared_placement.py -q -o addopts=
node node_modules/typescript/bin/tsc --noEmit
node node_modules/eslint/bin/eslint.js src/components/sources/source-placement-panel.tsx src/lib/placement-client.ts
node node_modules/vite/bin/vite.js build --emptyOutDir false
```

## Coverage ledger against the frozen acceptance matrix

“Locally exercised” below means supported seams with synthetic adapters. It never means the full acceptance case or live workflow is closed.

| Cases | Local evidence | Remaining limit |
|---|---|---|
| AT01–AT03 | Signed upload retained; document/package service fixture; final retain/no-recopy and exact admitted pins. | Browser-to-real-catalog/provider journey and complete landing-byte viewer not demonstrated. |
| AT04–AT05 | Outages differ from absence; independent equal uploads have distinct acquisition IDs; foreign equal-byte destination rejected. | Legacy coverage reconciliation and complete comparison UI remain open. |
| AT06–AT07, AT13 | Mixed exports and native subpaths preserved; missing slots/required members block; package members keep one planned home. | Actual Takeout parser/archive/split-part discovery and cross-client parent search links not demonstrated. |
| AT08, AT11–AT12 | Approved independent boundary/category can be explicitly saved. | Full incidental-folder comparison and screenshot-specific preparation/OCR/visual paths are not new implementations here; no subtype was invented. |
| AT09–AT10 | Synthetic SMS+attachment and calls fixture placement preserves exact paths/pins. | Real message/call semantic extraction, clocks and downstream fan-out belong to later reviewed processing work; no claim from filename-only placement fixtures. |
| AT24–AT31 | Exact replay, lost response/journal, competing ownership, collisions, portable paths, partial transfer and independent finalize/readback failure seams exercised. | Real SQL constraints/concurrency and live B2 crash boundaries remain unexecuted. |
| AT32 | Explicit bounded single-PUT size; exact length/hash rather than ETag. | Multipart and complete native metadata preservation are not implemented. |
| AT33–AT34 | New Proffer gate before all its processing stages; direct start proof validation; folder and legacy start/retry blocked; exact final refs retained. | Wider entity/conversation/repair and other processing entry points still need verified source-version-to-unit lineage and gate integration. Full parser-failure retry journey not demonstrated. |
| AT35 | Existing final retain/no-op and historical exact pins exercised. | Authorized relocation API, full prior run/review/derived-link lineage preservation and legacy reconciliation remain unimplemented. |
| AT48 | Shared preparation/catalog/placement request contracts impose no matter/court IDs; personal listings scope removed; processing keeps its own scope. | Whole-estate live inventory/indexing coverage is unverified and outside this bounded write implementation. |
| AT49–AT50 | Explicit received member association and incomplete-package blockers. | Payload/metadata quality comparison, carved reconstruction and fragmented legacy-entity reconciliation are not implemented. |
| AT51–AT53 | Separate boundary/category fields, CAS declarations, required member preservation, category correction without relocation and immutable plan snapshots exercised. | Real PostgreSQL persistence across client reloads and derivative membership scenarios not fully demonstrated. |
| AT54 | Sources exposes edit, companion upload/association, recheck, plan, same-operation recovery and receipt admission; context preserved by IDs. | Every linked resolution journey, detailed comparison, restricted uncertain-write reconciliation and native/legacy resolution remain partial. |
| AT55 | Active Intake Metadata renderer, SDK, native Tauri and hosted Rust relay now expose initiation/status/same-operation recovery/receipt reads and explicit Sources resume context. Nineteen frontend and eighteen Rust synthetic tests pass; local organizer reports actual local counts separately. | Existing unit ID is required until a verified selection/acquisition mapping exists. Explicit endpoint/token/link configuration, complete application compilation and real native/Intake-to-Sources journey remain unverified. |

G02's ordinary upload/no-auto-start behavior is implemented and locally exercised. G01/G03/G04 have substantial source implementations whose complete persistence/user-journey proof remains pending. G05/G06/G07 remain partial for the specific gaps above. No G01–G07 item is marked live-closed by this receipt.

## Integration dependencies and safe continuation

The new runtime service is opt-in through SOURCE_PLACEMENT_DATABASE_URL_FILE plus explicit SourceCorpus bucket/prefix, max bytes, scratch root, upload root and existing object-store credential files. Startup performs capability reads and never installs schema. The writer role/functions must be provisioned in an independently confirmed disposable database for testing before any separately authorized runtime rollout. The ordinary Proffer gate fails closed when placement is unconfigured; a release must compose starter, worker, catalog role/functions and provider together.

Before wider application gates, establish the exact stored source-version/native-member-to-unit lineage and reuse verified catalog identity mappings. Do not fabricate unit IDs or treat equal bytes/current paths as identity. Finish the verified Intake selection/acquisition-to-unit mapping and Sources grouping/comparison/parent links using the shared contract. Implement authorized relocation only with explicit lineage preservation, and add a governed uncertain-write reconciliation path without blind recopy.

Intake composition is explicit and was not changed in a running environment: native INTAKE_PLACEMENT_API_URL targets the hosted engine base (preserving any prefix and appending /api/intake_placement_request); hosted PROFFER_PLACEMENT_URL targets the Go base (appending /reference-import/placement) and PROFFER_PLACEMENT_SERVICE_TOKEN_FILE names its bounded absolute mounted token file. VITE_PROBATA_SOURCES_URL is the public full Sources page URL, without a query, fragment or embedded credentials. Missing configuration returns a clear blocker; no local file fallback is used. DEV permits reads and blocks canonical writes.

The planning chat's infrastructure dependency is external. Actual surviving services, volumes, databases and backup state are unknown; an unreachable endpoint is not evidence of loss. Recovery, provider actions, rebuild, migration, deployment and schedules remain separately scoped. Native AI v1 compatibility must be checked on an explicitly reconciled integration base; none of the pending native schemas/destinations were settled here.

A later planning coordination notice reports separately authorized metadata-pointer/history repair in another chat, which owns its live Case Bible tools and temporary catalog. This continuation made no live repair or source movement and does not add G09 or pending image/classification/LangExtract/provider decisions to G01–G07.

## Reviewable commits

- 80f5d4de — shared recoverable placement contracts and atomic workflow.
- 8885f036 / 5c8fbfaf — restricted catalog adapter and boundary-race guard.
- bf433930 — Sources preparation, BFF admission, metadata preview and Intake relay.
- 7d9c7c94 — new-history Proffer placement gate.
- 8489676b / 65620d41 — competing final-home guard and contextual provider blockers.
- fe8a84ca — committed uncertain-write intents.
- 409f6a5c — exact cross-language boundary values and unresolved preparation slots.
- a1d55482 — signed acquisitions, versioned provider, shared HTTP routes and starter/worker composition.
- 63e1ea2c — current catalog identity/boundary/member revalidation and R01 compatibility fixtures.
- dcade1ec — active native/hosted Rust placement bridge, exact dispatch validation and synthetic fault checks (integrated from agent 883ef87a).
- ed45c73d — native Intake Metadata placement controls, shared SDK, exact receipt validation, Sources resume context, local organizer labels/counts and nineteen focused frontend tests.

No push, merge to main, production source/catalog mutation, deployment, schedule, evidence promotion, permanent deletion or host lifecycle action occurred. Only this isolated worktree's explicit files were staged.
