# Sources membership API: implementation and integration contract

Byline: Codex backend membership chat `01a1ac26-d372-73f3-9fe7-8f384ab194cb`, 2026-11-05. **Backend implemented; local real-engine verification recorded below. Not deployed or accepted in the live Workbench.** Parent: `01a1a9be-ae35-7531-9c9c-2674d738437b`; Sources UI: `01a1ac07-5a99-7310-af8f-577441e35712`. After the initial plan, the owner directly instructed: "Once you have all the necessary plans, begin coding." Parent owns deployment and has coordinated native processing consumption separately. No source movement or production schema application was performed here.

## Session task list and controlling scope

No TaskCreate/TaskUpdate tool is exposed in this session; this list records the assigned work and its verification status.

| Task | Status / evidence |
|---|---|
| Read controlling workflow, module instructions and related decisions | Source review complete; recall limitations recorded below |
| Trace discovery, existing records, bundle, publication and revision seams | Source review complete; exact paths/symbols below |
| Reconcile UI proposal and write concrete routes/records | Proposed vocabulary reconciled; implemented wire contract below supersedes illustrative design shapes |
| Incorporate owner correction about shared JSON/archive cases | Applied: preserve native locators; no special shared-object placement subsystem or acceptance gate |
| Parent/UI reconciliation before implementation | Parent reviewed source grounding; owner subsequently authorized coding. General authoritative source-ID resolution remains a named integration seam |
| Check overlap with native ingest | Parent/native owner informed; native starter, direct registration, normalization, workflow and reader files untouched |
| Implement membership persistence, complete enumeration and HTTP routes | Implemented in the existing Studio app/store; source tested, production acceptance pending |
| Verify retries, stale heads, persistence, reassignment and scan protection | Real embedded-engine and actual HTTP checks; final receipt below |
| UI, platform projection, frozen native-run integration and deployment | Separate coordinated owners; not claimed complete by this backend change |
| Owner follow-up: fix errors and deploy membership | Deployment held by the owner's later explicit choice: **"Wait and deploy with redesigned UI."** Safe merge `b94718cc7` preserves membership, the deployed duplicate-Temporal-key repair `5c2db1612`, and reader fix `3ae77a959`; the latter remains subject to the UI design hold. Use the tagged Coolify Write plugin for the coordinated release, then verify live create/save/reload/stale-revision/manifest behavior. No deployment triggered by this chat. |
| Owner follow-up: take another useful task | Source implemented and VPS-verified: retained rescan proposals and exact definition differences are exposed through read-only routes. New `membership_proposals.py`, additive `membership_api.py` routes, `tests/test_membership_proposals.py` and this receipt only. Final actual server run: 28 tests passed in 14.70s; Ruff passed. Production deployment remains held; no desktop tests, live acceptance mutation or UI change. |

## Implemented wire contract (current authority for integration)

Routes are mounted by the existing Studio `create_app`. Standalone prefix is `/api`; the existing Platform mount makes it `/api/studio/api`. Actor is the existing trusted `request.state.subject_uid` in hosted mode, or `desktop-owner` for embedded mode. Body-supplied actors, paths or source-version pins are not accepted. Extra body fields return 422. Errors are `{ "error": { "code": "...", "message": "...", ... } }` for domain failures; FastAPI request validation uses its normal `detail` shape.

| Route | Implemented request / response |
|---|---|
| `POST /membership/enumerations` | `{request_key, root_id, subpath?: "", scope: "direct"|"recursive", include_hidden?: false}`. Root must already be authorized by Studio. Returns first page, enumeration ID, exact observed count, `coverage=complete|partial`, findings and cursor. No content reads or detector run. |
| `GET /membership/enumerations/{id}` | `after`, `limit` (1–1000, default 250); saved rows only. Entries carry `unit_id` for later `entry_id`, `path`, `uri`, `kind`, `selectable`. Directories and symlinks cannot be accepted as files. Hidden entries are included only when enumeration requested them. |
| `POST /containers` | `{request_key, label, basis_enumeration_id?}`. 201 and an empty logical working container at revision 1. The basis selects nothing implicitly. |
| `GET /membership/proposals/{package_id}` | Exact current saved package, `proposal_id`, **string SHA-256 metadata fingerprint** `proposal_revision`, and current owner when present. This fingerprint hashes proposal metadata, never source bytes. |
| `GET /membership/proposals/{package_id}/rescans` | Read-only saved proposal summaries with `after`/`limit` (1–1000, default 250). Returns `rescan_proposal_id`, exact string `proposal_revision`, last observation time, member count, label and package-bound `next_cursor`. Lists retained detector records; no directory listing or source read. |
| `GET /membership/proposals/{package_id}/rescans/{proposal_id}` | Read-only, paged member/definition differences against the exact accepted revision. Returns baseline container/package/revision references and definition digest, candidate fingerprint, comparison ID, changed top-level fields, complete counts, member changes and comparison-bound cursor. A cursor from a changed accepted baseline returns 409; another package's proposal returns 404. |
| `GET /containers/{id}/membership` | Optional `revision`, `after`, `limit`. Exact revision, package summaries/revisions, counts/findings and membership entries. Cursor bound to revision. |
| `POST /containers/{id}/accept-packages` | `{request_key, expected_membership_revision, packages?: [{proposal_id, proposal_revision}], member_decisions?: [...], edits?: [...]}`. Proposal revision is the string returned above. |
| `POST /containers/{id}/membership` | Same envelope except no `packages`; `member_decisions` names exactly one `association_id` or saved observation `entry_id`, and `decision=include|exclude`. `edits` supports `remove_package` + `package_id`, `set_relative_path` + `association_id` + explicit `path` (null clears), and `create_package` + `label` + unique `member_entry_ids`. Manual packages are explicitly unresolved; no parser is guessed. |
| `POST /packages/{id}/reassign` | `{request_key, source_container_id, target_container_id, expected_source_revision, expected_target_revision, expected_package_revision, reason?: ""}`. One atomic owner transfer and two new membership heads. |
| `GET /containers/{id}/membership/{revision}/bundle` | Complete JSON for that committed revision, with `contract=container-studio.membership/v1`, package definitions/revisions, included associations, physical source refs, exclusion revision, counts/findings, membership digest and recomputable manifest digest. No dispatch. |

Example acceptance, after fetching the exact proposal fingerprint:

```json
{
  "request_key": "client-command-uuid",
  "expected_membership_revision": 1,
  "packages": [{"proposal_id": "saved-package-id", "proposal_revision": "fingerprint-returned-by-proposal-route"}],
  "member_decisions": [{"entry_id": "saved-observation-id", "decision": "exclude"}]
}
```

Successful writes return `container_id`, `membership_revision`, `membership_revision_id`, `parent_revision_id` (empty string for the first revision), `package_revisions: [{package_id, revision}]`, `counts`, `findings`, `heads` (both for reassignment), `receipt_id`, `idempotent`, `source_files_modified: false`, and **`projection: {state: "not_requested"}`**. A matching retry returns the original receipt with `idempotent: true`, even after the head advances. Request keys are scoped to command kind/target in the selected Studio workspace; actor participates in the request fingerprint. Different input under one key conflicts.

Each entry carries `association_id`, nullable `package_id`, `source`, `role`, `required`, `decision`, `decision_origin`, and nullable `container_relative_path`. Package revisions are supplied in the header's package summary, rather than duplicated in every entry. Source refs preserve upstream occurrence/version identifiers when available. Otherwise `source_occurrence_id` is explicitly prefixed `studio-observation:` and `identity_basis=studio_observation`; this is a provisional observation identity, **not a claim that Unity registered it**. `version_state=observed_unpinned` stays visible. An available provider version yields `pinned`; no missing provider version is invented. Native/internal pointers remain alongside the physical source locator.

Persistence uses additive `cs_membership_revision` and `cs_membership_entry` tables in the existing workspace; preparation pages are read back before an atomic Surreal transaction publishes all container heads, affected package owners and the command receipt. Exact decisions and package definitions are serialized into JSON fields to retain nullable source metadata through the pinned SDK. Historical revisions are immutable. Accepted package rows retain `accepted_revision_id` so remove/re-adopt and rescans cannot silently refresh their source pins or manual exclusions. `owner_container_id` is authoritative for working ownership; existing `container_id` remains the discovery/source association for legacy readers. Revisioned consumers must read the membership endpoints, not old container/package lists or graph edges.

Legacy move-first bundle/Accept rejects working containers. Legacy triage and detector replacement cannot overwrite a previously revisioned package, including after it is removed from its current container. Changed detector proposals for such packages are retained separately in `cs_meta`. When a discovery container contains protected packages, older detector observations can remain; new acceptance resolves only the members named by the selected proposal, not every retained observation.

**Integration work still open:** authoritative Unity source-ID resolution; provider-version revalidation at execution; UI wiring and live HTTP acceptance; platform catalog/outbox projection; native consumption of a frozen revision; adoption commands/UI for retained rescan proposal deltas (read-only comparison API now implemented); detector-backed `all_detected_packages` selection; paged/streamed execution manifests and package-definition storage for very large inputs; Seal and Move. The API currently supports explicit saved selections, not an implicit "all" mode or future-file wildcard. `bundle` returns a whole JSON response, not a stream. Source file enumeration is a live listing saved for selection, not an atomic filesystem snapshot. These are material limits; sections below retain the broader design target, not claims of implemented capability.

Rescan comparisons use `accepted_revision_id` and its immutable package definition, including when the package has since been removed from its working container. Same filenames at different URIs remain different members. Optional nullable fields omitted by the SDK normalize consistently; duplicate exact records retain multiplicity. Comparison groups use exact URI, internal pointer and role; changed paths or metadata are shown as changes, while a different locator/role is an added/removed reference. `removed` means absent from that detector definition, **not absent from disk, excluded from context, or noncanonical**. No folder name/prefix determines authority. Lists are current retained-proposal observations, not atomic snapshots of future scans. Comparison responses explicitly state `stored_definitions_only_no_provider_version_revalidation`; this API does not infer a source-version change that was never retained in the proposal metadata. Both routes report `membership_modified=false` and `source_files_modified=false`.

Rescan verification receipt, 2026-11-05: existing `ovh-files-ts` devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-20261104T061320`, UID 1000, retained snapshot `/home/kasm-user/workbench-audit/membership-rescan-a2417d6ad171a55f`. All 68 source files (516,896 bytes) passed SHA-256 readback before execution. Manifest SHA-256 `a2417d6ad171a55fd6a325cb6fba27807c2ef82324e65d9445ffa88c6c67ffd3`; archive SHA-256 `ab35511739a71768f2eb16493fa460f390e79d6f634e22764affef7849647c03`. Reused the native owner's offline uv dependency cache: Python 3.12.3, SDK `3.0.0-beta.10`, embedded `3.0.0b10`, FastAPI 0.162.0, pytest 9.2.0. This is server-side embedded-engine/HTTP validation, not production hosted-3.3.4 acceptance or a production FastAPI dependency-parity claim. No new service or live catalog/schema was created.

The final 28-pass suite comprises four new rescan cases plus all nine membership and fifteen workspace regressions. New cases prove HTTP list/delta paging, unchanged exact accepted snapshot and manual exclusion after rescan, foreign-package rejection, stale comparison rejection, removed-package baseline retention, duplicate multiplicity, same-name source separation and nullable-field normalization. Final Ruff passed on both affected API/modules and the new test file. One upstream Starlette TestClient warning recommends `httpx2`; no assertion failed. Local raw logs are `.runtime/rescan-review/vps-release-tests.log` and `vps-release-lint.log`; all server test state remains retained. Release/adoption/UI work stays separate.

Owned source paths: `modules/Consignatio/ContainerStudio/src/propria_containerkit/{membership.py,membership_api.py,membership_enumeration.py}`, focused `tests/test_membership_engine.py`, additive `api.py` router registration and `workspace.py` persistence/protection. No frontend, native worker, runtime configuration or deployment file belongs to this change.

**Final source verification, 2026-11-05:** `tests/test_membership_engine.py` (9 cases) plus existing `tests/test_workspace_engine.py` (15 cases): **24 passed in 21.10s**, using the existing Probata Python 3.13 environment with `surrealdb[embedded]==3.0.0b10`. Actual embedded SurrealKV and FastAPI HTTP requests were exercised; no mocked database. Ruff passed on all three new modules and the new test file; owned diff whitespace checks passed.

The checks cover exact pins for same-name sources, explicit exclusion, immutable earlier bundles, retry after head advance, process close/reopen readback, atomic reassignment, rescan preservation, real scoped enumeration/HTTP acceptance, manual package removal/re-adoption, malformed requests returning 422 without head changes, 601-member completeness/cursors, database CAS rejecting a prepared stale writer, and latest-proposal selection despite retained older observations. Existing relation/triage/bundle/locking regressions also passed. This does not establish 30,000+ scale, cross-process production load, upstream-provider freshness, or deployed UI/native consumption.

One intermediate native process ended with Windows exit `-1073740791` after one test and no pytest failure report. A verbose diagnostic rerun completed; its single failure was a frozen test-fixture assignment, corrected with `dataclasses.replace`. The final complete run above passed. The interrupted native run remains an environment observation, not a resolved root-cause claim. Final local log: `modules/Consignatio/ContainerStudio/.runtime/membership-regression-final.log`; test workspaces retained under `.runtime/membership-tests/<unique-id>/`, excluded from this commit's explicit path list. No production acceptance is implied.

Deployment follow-up diagnostics: a later verbose rerun, with unrelated pytest plugins disabled, reported **`memory allocation of 1073741824 bytes failed`** in the embedded engine. Read-only Windows memory inspection then showed `FreeVirtualMemory=2189888` KiB and `FreePhysicalMemory=3108916` KiB. This identifies a resource allocation failure in that rerun, not a membership assertion failure; it does not prove the earlier unreported exit has the same cause. Further embedded runs were stopped, without killing host processes or changing power state. Hosted/Linux verification is still required for the release.

Release reconciliation: merge-tree first proved committed histories merge cleanly. Git then refused the original merge over three concurrent reader files, without overwriting them. Their owner published/fixed the reader, passed its production build, and committed the local bridge. The subsequent no-autostash merge succeeded; its staged tree was verified identical to Git's computed merge before commit `b94718cc7`. A committed-source YAML check passed with a duplicate-key-rejecting loader, exactly one `platform-api` service, all three required Temporal settings, and ancestry checks preserving membership `2df9a8a7f`, deployment repair `5c2db1612`, and reader fix `3ae77a959`.

Live read-only check: `https://workbench.tilapia-skilift.ts.net/api/studio/api/health` returned ready/connected on hosted SurrealDB 3.3.4 with SDK 3.0.0-beta.10. Coolify's latest observed deployment was `ywztj3fx7jbola5mnnjhmtqg`, finished at `2026-11-05T15:44:57Z` on `5c2db1612e5c564636ebda88bd2b66b779699821`. This is the older app, not proof that membership is deployed. Discovery used the tagged Coolify Write 1.4.3 plugin's own `scripts/server.py` implementation after the exposed connector returned a metadata-depth error and the tagged Codex MCP map proved empty. The user rejected use of the Propria wrapper; no deployment went through it.

## Design rationale and remaining target behavior

The following sections preserve the original proposal and broader integration target. For exact current requests, response fields and limits, use the implemented contract above.

The controlling workflow is [SOURCES-WORKFLOW-PLAN-2026-11-05.md](SOURCES-WORKFLOW-PLAN-2026-11-05.md): **Discover -> Create container -> Accept packages -> Seal -> Move**, with processing/review workable throughout. [MEMBERSHIP-SOURCES-FINDINGS-2026-11-05.md](MEMBERSHIP-SOURCES-FINDINGS-2026-11-05.md) supplies the UI owner's independently inspected seams and proposed route vocabulary; this proposal adopts that vocabulary.

Latest direct owner correction in this chat: a shared JSON file or archive belongs in the container; do not focus on hypothetical sharing problems for this data. Retain exact internal record locators where already supported. Do not add a shared-object placement subsystem, split-file workflow, or new dependency gate for that hypothetical case.

Container identity is logical and persists independently of source folder, displayed name, and destination. A directory can seed a container or merely supply selected packages/supporting files to another container. Excluded loose items stay physically at source. Later script scope is **accepted members of selected containers**. The container-level directory is the top under its selected new parent home; old source ancestors above that level are not reproduced. Further discoveries can revise intended structure. Only verified-empty physical source directories may later be removed non-recursively under the separately authorized placement task; hidden files, sidecars, excluded members and other contents prevent that cleanup. Nothing moves now.

## 1. Source findings and reusable implementation

Inspection baseline: shared `main`, observed HEAD `8a34435d3be978322b111dc4d8a5073599014ed6`. Concurrent edits exist; this is a source inspection baseline, not a deployed SHA. Paths below are repository-relative.

| Existing owner / symbol | Observed behavior | Required change in the later implementation |
|---|---|---|
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py:598`, `save_report`, `_clear_container_rows` | Rescan replaces package/occurrence/finding/edge rows and overwrites container payload. It preserves only triage `selection` by package ID. | Separate replaceable detector proposals from accepted membership and manual exclusions. A scan must never rewrite a committed membership revision. |
| Same file, `cs_container`, `cs_package`, `cs_occurrence`, `cs_audit`, `cs_edge` | Container/package working records, source references, triage audit and native graph relations already exist. | Extend their ownership/version semantics in the same workspace. Do not create another source catalog or backend. |
| Same file, `triage` at line 863 | Validates IDs then writes package rows and audit one at a time; no expected revision or persisted request-key replay. | Membership mutation needs one atomic head/ownership/receipt commit. Keep triage priority/review distinct from membership acceptance. |
| Same file, `unit_bundle` at line 900; `container_manifest` at line 732 | Includes all `package_id=None` occurrences and retains discovered container members, even with kept-package filtering. | Build executable membership from an explicit saved revision only; no implicit loose-member inclusion. |
| Same file, `_cap_members`, `container_view`, `unit_bundle` | UI caps inline members at 500; bundle reads packages at 10,000 and occurrences at 30,000. | These are presentation/read limits, not complete selection or execution boundaries. Page authoritative sets to completion. |
| Same file, `stage_platform_bundle`, `cs_outbox`, `acknowledge_outbox` | Canonical serialization, immutable bundle identity, deterministic outbox ID, exact hash/record acknowledgement. | Reuse this frozen handoff pattern with explicit membership/package revisions and purpose; preserve existing v1 rows. |
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/api.py`, `tree`, `scan`, `accept_container` | Tree is a bounded live directory listing; scan persists detector output; `/api/platform/accept/{id}` calls host Accept. | Add complete scoped enumeration and membership commands. Do not wire Accept packages to old Accept. |
| `modules/Probata/probata/server/studio/__init__.py`, `mount.py`, `live.py` | Studio is mounted in the existing Platform API at `/api/studio`; working workspace and platform catalog are separately scoped. | Keep one backend and existing connections; UI uses `/api/studio/api/...`. No new service/token layer. |
| `modules/Probata/probata/server/studio/accept.py`, `AcceptService`; `modules/Probata/probata/modules/engine/superindex/container_accept.go`, `ContainerAcceptWorkflowV2` | Existing Accept retains a B2 bundle and dispatches mark/move/publication. | Preserve existing workflow/history. New membership Accept has no move/transfer-receipt dependency. |
| `modules/Consignatio/Intake/backend/src/casebible_index/investigation/container_accept.py`, `member_rows`, `package_members`, `accept_container_rows` | Physical rows keyed by path; package references deduplicated by path; publication requires transfer receipt. | New membership projection must key by exact member/association identity and register unmoved references independently of this old publisher. |
| Same directory, `container_catalog.py`, `write_container`, `write_package_row`; `unit_catalog.py`, `register_declaration` | Existing compare-and-set transactions and request fingerprint/receipt checks. Container-backed declarations have empty inline members. | Reuse these patterns, but compare referenced membership digest/revision, not just empty inline member arrays. |
| Same directory, `native_chatgpt_api.py`, `_selection` | Native starter/reader currently resolves a declaration; this file is owned by the native implementation chat. | Coordinate frozen references through that owner. Do not edit the running first-export work in this task. |

`models.py` already preserves `InventoryRow.version_id`, `archive_uri`, `record_pointer`, and `PackageMember.record_pointer`. Package occurrence IDs currently derive from package ID, URI, pointer and role, without an explicit source version; physical occurrence IDs include container, URI, path and version. Neither is a safe universal logical identity. Keep existing IDs as aliases and retain old receipts; do not reinterpret them silently.

## 2. Authority and record ownership

**Proposed decision:** the existing Studio workspace owns editable authoring intent and immutable membership revisions. Source identity/version resolution remains with the existing source adapter, moving toward the Unity authority described in the build kit. The platform catalog consumes committed membership by reference. These are authoring and consumption roles, not two independently writable source catalogs.

The build kit's [DATA-CONTRACT.md](DATA-CONTRACT.md) proposes Unity source/membership table families; [EXECUTION-MAP.md](EXECUTION-MAP.md) explicitly identifies source identity/revision adapters as unfinished. This document does not claim those tables are deployed or apply a catalog cutover. At reconciliation, bind the reference shape below to the native/infra owners' actual source registration adapter. Never start an independent Unity membership writer alongside Studio. A future authority transfer must preserve the same IDs/revisions and switch the writer explicitly.

Parent review clarification, 2026-11-05: the native first draft uses an explicit pinned source; it does **not** establish a general Unity source-ID resolver. The durable occurrence/version resolver remains an open integration seam. The initial document-only hold was superseded by the direct owner's coding instruction. Implementation preserves the explicit distinction between upstream source identity and provisional Studio observations.

| Record | Proposed ownership and fields |
|---|---|
| Existing `cs_container` | Stable logical ID; `record_kind=proposal|working`; display label; optional `basis_enumeration_id`; current committed `membership_revision_id`, monotonic `membership_revision`; independent latest seal reference and placement summary. A directory basis is provenance, never a recursive live binding. |
| Existing `cs_package` | Stable logical package ID; explicit `owner_container_id` (nullable for a proposal); `package_revision`; immutable proposal ID/revision references; current accepted definition pointer. Existing `container_id` becomes a compatibility projection of ownership for working packages; discovery uses separate `proposed_container_id`. A package has at most one current owner. |
| Existing `cs_occurrence` | Source observations/proposal references. Preserve exact original locator, version and native/internal locator. Accepted snapshots retain all required reference values even if a later observation is missing. Do not overwrite or delete observations referenced by committed revisions. This is not a second file inventory. |
| Existing `cs_audit` | Append-only membership command receipts, actor from trusted host identity, request fingerprint, old/new heads, affected packages, reason and result. Same key/input retrieves the same saved result. Reuse this record family, with an explicit event kind and unique scope/key index. |
| Existing `cs_edge` | Navigable current ownership/member relations, tagged with committed revision. Historical membership is read from revision records; graph queries must not combine edges from several heads. |
| **Proposed extension** `cs_membership_revision` | Immutable header for a complete membership snapshot: container, revision, parent, schema version, counts, digest, package snapshots/references, dependency findings, command ID, committed time. Build state is `preparing|committed|abandoned`; only committed revisions are consumable. |
| **Proposed extension** `cs_membership_entry` | Paged immutable decisions belonging to a revision: package acceptance with its exact definition snapshot, included/excluded member association or supporting member, source reference, decision origin, package revision, role, requiredness and container-relative path. Deterministic `(revision_id, entry_id)` key. No original payload bytes. |
| Existing `cs_meta` / `cs_occurrence` | Typed enumeration header and its observation refs: scope, provider/catalog generation or observation basis, counts, cursor progress, coverage, errors and completion time. Enumeration is a concrete selection snapshot, not another continuously maintained inventory. |
| Existing `cs_outbox` | Frozen manifest handoff with purpose, membership revision, selected package revisions, digest, exact storage ref, acknowledgement/projection status. Existing v1 move/publication outbox rows remain unchanged. |

The two proposed revision tables extend the already selected Studio store; no new database/container is proposed. Table names and migration are subject to coordinator reconciliation, not implemented DDL. Package definition refs resolve to immutable snapshots in revision entries, never mutable `cs_package` payloads. For a large revision, materialize bounded pages, validate all pages and counts, then atomically publish its head. Never expose a partly written snapshot as current membership.

Draft, processing, seal, and placement are separate dimensions. Empty working containers are valid. Accepted packages and support can be saved while other candidates remain unresolved. A processing failure does not revert membership. A new edit after sealing advances the head; the older sealed snapshot stays immutable.

## 3. Identity and selection shape

All IDs are opaque API values, scoped by the existing matter and active scope resolved on the server. Clients never generate IDs from names or paths, supply a substitute matter, or invent source pins.

```typescript
type SourceRef = {
  source_occurrence_id: string; // stable copy/history from the source adapter
  source_version_id: string | null; // exact registered version, never a guessed pin
  source_locator: string; // original URI at this observation
  provider_version: string | null; // e.g. exact B2 VersionId
  observation_id: string;
  version_state: 'pinned' | 'observed_unpinned' | 'missing' | 'unreadable';
  internal_locator: null | {
    kind: 'archive_entry' | 'json_pointer' | 'record_range';
    value: string;
    entry_ordinal?: number; // distinguishes repeated names inside an archive
  };
};

type MemberDecision = {
  association_id: string;
  package_id: string | null; // null = container supporting member
  package_revision: number | null;
  source: SourceRef;
  role: string;
  required: boolean;
  decision: 'include' | 'exclude';
  decision_origin: 'owner' | 'adopted_proposal';
  proposal_id?: string;
  proposal_revision?: number;
  container_relative_path: string | null; // layout proposal, never source identity
};
```

Association identity distinguishes package, exact source occurrence/version, internal locator and role. A physical-file manifest key uses the exact source occurrence/version; multiple associations can reference it without being collapsed. Two files named `conversations.json` in different folders remain distinct even when their relative paths match. Package IDs survive explicit reassignment. Legacy detector IDs that depend on container/path remain aliases to the adopted logical package; a later scan cannot create a second owner by emitting a new detector ID.

Explicit exclusions are preserved as decisions tied to the stable occurrence and prior exact version. A later version is a new observation requiring review; it is not automatically included, and the exclusion is not widened to every file with the same name. A missing file stays represented with a finding. Source pinning problems are visible metadata at assembly time. A particular execution must resolve immutable input references before dispatch, while unrelated packages remain workable.

Required-member exclusion saves successfully and marks only the affected package incomplete, naming its missing dependency. A package that can produce partial context may run with the supported partial-input policy; a parser that cannot run returns its specific dependency error. There is no whole-container completeness, hash, seal, placement or evidence-admission gate.

## 4. Route contract

All routes below are **proposed**, under the existing `/api/studio/api` prefix. UI and desktop calls share the same implementation seam. Existing routes are preserved until their callers are migrated. New commands resolve actor/matter from the host; no service-to-service bearer layer is introduced.

| Method and suffix | Input | Result / side effect |
|---|---|---|
| `POST /membership/enumerations` | `request_key`, authorized `root_id`, `subpath`, explicit `scope: direct|recursive`, `include_hidden` | `202` while enumerating, or `200` complete; enumeration ID, status and first page. Persists scope/observations only. No adoption. |
| `GET /membership/enumerations/{id}?after=...&limit=...` | Enumeration ID and opaque cursor | Stable entries, candidate package refs, counts, findings, `coverage`, `next_cursor`. No live-folder expansion on subsequent pages. |
| `POST /containers` | `request_key`, `label`, optional `basis_enumeration_id` | `201`; stable working container ID and empty committed revision. Creates no members merely because a directory is supplied. |
| `GET /containers/{id}/membership?revision=...&after=...&limit=...` | Omit revision for head lookup; response always names exact revision | Header/counts, package summaries and paged decisions. Cursor is bound to that revision, even if head changes. |
| `POST /containers/{id}/accept-packages` | `request_key`, expected container revision, exact package proposal revisions, optional explicit member/support decisions and enumeration selection | Atomic adoption into target, revision receipt; no move, seal, processing or evidence effect. |
| `POST /containers/{id}/membership` | Same command envelope; typed edits `include_member`, `exclude_member`, `remove_package`, `set_relative_path`, `create_package` | New committed revision, changed package revisions and findings. Removal is association-only; create-package uses an existing detector/handler or explicit unresolved state. |
| `POST /packages/{id}/reassign` | Request key; expected package revision, old owner + expected head, new owner + expected head; explicit reason | Atomic two-container head change and one package-owner change. Exact package/source identity survives. |
| `GET /containers/{id}/membership/{revision}/bundle` | Explicit committed revision; optional exact package subset for processing | Complete immutable manifest, streamed or paged with terminal counts/digest. Read-only; excludes unaccepted/explicitly excluded members from execution. |
| `POST /containers/{id}/seals` | Request key, expected head, exact revision | Later implementation: immutable seal reference only. No movement or processing dispatch. |

Enumeration rules:

- `coverage=complete` means every page of the declared scope was visited with no unreported errors. A catalog snapshot must state generation/freshness; catalog coverage alone is not proof that the physical source is unchanged.
- For live providers without snapshot listings, persist observations and report their time basis. A changed/unreadable listing cannot be advertised as an atomic filesystem snapshot. Revalidate selected versions before execution.
- Parent selection uses an enumeration ID plus `selection_mode=all_detected_packages` or an exact set of entry IDs, and explicit exceptions. It never means all future files, hidden filtered rows of unknown scope, or a recursive wildcard.
- An incomplete enumeration may supply individually identified visible items, but a complete-scope selection is rejected with `409 enumeration_incomplete`. Continue paging; do not silently accept the loaded subset.
- Hidden-file visibility, file/archive/folder filters and preview focus do not alter saved membership. The response counts allow the UI to show selected-but-hidden items.

Illustrative Accept request (opaque IDs are examples, not real source IDs):

```json
{
  "request_key": "client-command-uuid",
  "expected_membership_revision": 7,
  "packages": [{"proposal_id": "proposal-A", "proposal_revision": 3}],
  "enumeration_id": "enumeration-17",
  "member_decisions": [
    {"entry_id": "observation-support", "decision": "include", "role": "support"},
    {"entry_id": "observation-loose-note", "decision": "exclude", "role": "support"}
  ]
}
```

The server expands the exact proposal revision into explicit associations, applies explicit exceptions, resolves source references, validates ownership and commits one revision. It does not trust client-supplied paths, counts, pins, or actor as authority. Existing draft target, proposals and exclusions are returned after refresh; pending unsent checkbox selections are UI state until saved by a command.

Every successful membership write returns:

```json
{
  "container_id": "container-A",
  "membership_revision": 8,
  "membership_revision_id": "revision-8",
  "parent_revision_id": "revision-7",
  "package_revisions": [{"package_id": "package-A", "revision": 1}],
  "counts": {"packages": 1, "included_associations": 4, "included_objects": 4, "excluded": 1},
  "findings": [],
  "receipt_id": "command-receipt",
  "idempotent": false,
  "source_files_modified": false,
  "projection": {"state": "pending", "membership_revision_id": "revision-8"}
}
```

Counts must be derived from committed records. The numbers above illustrate shape only. `projection` distinguishes saved membership from availability in the platform catalog; the API must not report a successful projection before readback.

## 5. Transactions, retries and errors

1. Scope request key by matter, command kind and target identity. Canonicalize the normalized semantic request, including expected revisions and exact proposal/selection refs; persist its fingerprint. Identical retry returns the original result **before** rejecting a now-old expected head. Same key with different input returns `409 idempotency_key_reused`.
2. Validate all selected references and package ownership before mutation. Already-owned-by-target identical adoption is a no-op receipt; ownership by a different target returns `409 package_owned_elsewhere` with the explicit reassign operation. No partial success hidden inside a bulk command.
3. Build a candidate snapshot from the parent plus edits. For large snapshots, write deterministic pages under a preparing revision and verify their counts/digest. Interrupted preparation remains invisible and resumable. Retain abandoned preparation records; this task does not authorize deletion.
4. In one database transaction, recheck expected container/package heads and relevant proposal revisions, publish the revision, update head/owner records, and save command receipt. Reassignment does this for both container heads and the package owner. An in-process lock alone is insufficient for concurrent API/worker writers.
5. Resume an uncertain acknowledgement by looking up the request receipt and revision state. Do not blindly replay side effects. Retry a storage conflict only against the same expected heads; never silently rebase user intent.
6. Publish platform/Unity projections through the existing outbox/worker mechanisms after the authoring commit. No distributed transaction across Studio, Unity/Delta, platform Surreal, B2 and Temporal is assumed. A failed projection leaves saved membership and a retryable receipt visible.

Error body: `{ "error": { "code", "message", "container_id", "expected_revision", "current_revision", "conflicts", "retryable" } }`, with absent fields omitted. Use `404` for unknown IDs, `403` for unauthorized roots/scope, `409` for stale membership/proposal/source observation, ownership conflict or idempotency conflict, `422` for invalid selection/locator/path, and `503` for unavailable source/workspace dependencies. `409 stale_membership_revision` returns the current head and affected IDs so the UI can show a change review; it must not discard the user's pending selections.

## 6. Rescan, legacy compatibility and migration

`save_report` becomes a proposal-generation write. It may supersede detector proposals, but not committed ownership, accepted definitions, manual decisions, sealed manifests or prior audit. Findings name their scan/proposal generation. Rescan result includes `added_candidates`, `changed_versions`, `missing_observations`, `changed_package_definitions`, and `retained_manual_decisions`.

Matching an existing package requires established source/native identity or a retained alias, never just a basename or relative path. A changed candidate is presented for adoption. A manual exclusion remains effective until explicitly changed. If a detector stops proposing an accepted item, show that fact; do not remove it from the head.

Legacy `keep` is a triage choice, not automatic proof of membership acceptance or a completed move. Existing retained v1 receipts/bundles remain readable with their original semantics. No bulk enrollment or reinterpretation of old rows is part of this task. The first conversion uses an explicitly selected existing container/proposal set, preserving its IDs as aliases and recording a revision-zero basis before acceptance. Legacy v1 mutators must reject attempts to overwrite a revisioned working target and direct the caller to the membership endpoint.

`unit_bundle`, `container_manifest`, `container_files` and export/sidecar callers must distinguish observed source inventory from accepted membership. The file browser can still show all discovered files; an execution bundle cannot use that broader view. New revisioned targets must never fall through to the old automatic loose-member builder or move-first Accept. Define `container-studio.membership/v1` for the new manifest; do not silently send it as `container-studio.unit/v1` to the legacy move workflow.

## 7. Frozen processing input and later placement

A committed revision can immediately produce a processing manifest for an explicit package subset. Minimum header:

```text
contract, schema_version, matter/scope, container_id,
membership_revision_id, membership_revision, manifest_digest,
packages[{package_id, package_revision, definition_ref}],
included_associations, physical_source_refs, exclusions_ref,
counts, dependency_findings, source_observation_basis
```

The complete manifest uses immutable source-version/internal locators and stable association IDs. Its digest identifies manifest metadata for replay; it does not impose content hashing on every source. Large manifests are paged/streamed and frozen into the existing outbox/B2 versioned handoff before dispatch. The worker receives the manifest ID/digest/exact storage version, package revisions, parser/policy/schema versions and processing generation, not the current folder or mutable head.

A draft edit after dispatch cannot change an existing run. Readback/result navigation uses the same membership/package/generation references. Package changes advance only affected package revisions; adding an unrelated supporting file does not invalidate every package's processing. Unchanged package input manifests may reuse an existing generation when parser/policy versions match, while recording the new container revision's reference to that result. Native starter integration remains with the native implementation owner; no changes to its ongoing first-export proof here.

Later placement uses a separately reviewed manifest for the accepted members of selected containers. It carries `container_relative_path` per included physical object and a separate chosen `parent_home`/container directory. Validate traversal, absolute paths, destination collisions, reserved sidecar locations and destination-version changes. Source ancestors are not destination structure. Equal relative names require explicit different mappings; no silent overwrite or filename-based deduplication. Layout edits create a new revision and stale an older placement plan; processing need not wait for a collision-free final layout.

Seal/Move implementation, script generation and empty-directory cleanup are later tasks. Preserve exact old/new locators, copy/verify receipts and resumability when those tasks are authorized. This contract neither triggers the legacy Accept workflow nor implements source removal.

## 8. Planned write paths and implementation sequence

The initial task wrote only this Markdown file. The owner subsequently authorized coding; the implemented paths and remaining separately owned integrations are recorded above. The following table preserves the broader staged design and its exit proofs.

| Stage | Planned files / seam | Exit proof |
|---|---|---|
| 1. Membership core | `modules/Consignatio/ContainerStudio/src/propria_containerkit/membership.py` (new typed command/snapshot logic); `workspace.py`, `models.py` (existing persistence/model extensions); focused `tests/test_membership*.py` | Real existing-store transaction/readback: immutable revision, exact occurrence IDs, one package owner, retry/CAS |
| 2. Discovery and enumeration | Existing `api.py`, `catalog.py`, `workspace.py`; add `membership_enumeration.py` only if needed to keep complete paging isolated | Complete direct/recursive selection, >500 and >30,000 member coverage, retained exclusions after rescan |
| 3. API/UI integration | Backend `api.py`; UI owner exclusively owns `modules/Probata/probata/modules/workbench/web/src/lib/studio-client.ts`, Workbench `src/components/studio/studio-adapter.ts`, `src/components/studio/intake-mode.tsx` and selection composition | Both assembly paths save/reload; same-name sources distinct; stale conflict shown without losing user selection |
| 4. No-move platform projection | `modules/Probata/probata/server/studio/membership.py` (new host adapter); existing `studio/mount.py` wiring; Intake `investigation/container_catalog.py`, `unit_catalog.py` revision/reference handling | Catalog reflects exact committed revision without a transfer receipt; failed projection resumes without duplicate units |
| 5. Frozen processing integration | Native owner's `investigation/native_chatgpt_api.py` and existing generation/worker contracts; infrastructure owner owns corresponding Go workflow inputs | Process an unsealed/unmoved accepted package; edit draft while running; results still open at original revision/generation |
| 6. Later Seal/Move | Separate assignment; reuse `cs_outbox`, existing manifest/placement/receipt adapters after v2 reconciliation | Explicit scope/script preview and eventual owner-selected move; no execution in this task |

Read current nested instructions before implementation. Coordinate edits to `api.py`/`workspace.py` with the Sources owner and any active detector work. Do not edit deployment configs, native worker files, or the old movement implementation in this planning task. Parent alone consolidates rz41 deployment; main-only explicit-path commits after implementation authorization. No broad staging or concurrent-index sweep.

Binding constraint: every consumer must use the same committed membership revision instead of rebuilding it from a folder or current detector rows. Estimated later work: core transactions/identity 2-3 blocks, enumeration/rescan 1-2, API/UI reconciliation 1-2, no-move projection/frozen processing 2-3, live failure proof 2; total **8-12 blocks**, plus **50% contingency (4-6 blocks)** for legacy path keys and writer conflicts. This is a scope estimate, not a delivery promise. Parent reconciliation precedes coding; deployment and any eventual move follow the existing owner/parent authorization, with concrete targets and readback.

## 9. Required verification before runtime acceptance

These are planned live checks, not test results:

1. Create empty target; adopt two packages from a directory and one support file; explicitly exclude another file. Reload and verify exact counts/source refs and excluded file still readable at source.
2. Add another package from a different directory into the same target. Confirm neither directory becomes an implicit recursive membership source.
3. Use a directory as a starting basis, direct versus recursive enumeration, paging beyond presentation limits and hidden-entry counts. An incomplete listing cannot become a complete-scope acceptance.
4. Rescan with one new candidate, a changed source version and a missing old member. Preserve accepted identities/exclusions, report delta, and change no membership until explicit adoption.
5. Accept two same-name relative paths from different source occurrences; preserve both, plus distinct internal record locators already supported by the detector. Display layout collision independently of processing.
6. Two competing writers use the same expected head: one commits, one gets a stale conflict. Same request/input after a lost response returns the first receipt; changed input under the same key fails.
7. Reassign a package with both expected container heads and package revision. Stale input changes neither head nor ownership; success leaves exactly one current owner and old snapshots readable.
8. Interrupt snapshot preparation and later projection. No partial head is visible; retry reconciles exact pages and receipt, without duplicate logical rows.
9. Exclude a required member: save succeeds, affected package is visibly incomplete, unrelated available package processes.
10. Process an accepted unsealed/unmoved package, change the draft during execution, and read the resulting conversation/message at the original manifest/generation and exact source locator.
11. Inspect the later placement preview for selected containers: only accepted members, container directory as top, explicit path collisions, exclusions remain outside execution. No move is performed as part of membership acceptance proof.

## 10. Review questions for the coordinator

The default proposal is concrete: UI route vocabulary above; revision headers/entries in the existing Studio workspace; source IDs resolved through the reconciled source adapter; no-move projection into the existing platform catalog; frozen manifest handed to the native workflow. Reconcile only these seams before authorizing implementation:

- Confirm the native/infra adapter that supplies durable `source_occurrence_id`/`source_version_id` and aliases; do not invent a parallel source registry while Unity cutover is incomplete.
- Confirm the two revision tables as an extension of the existing Studio authoring store and a single writer, with Unity/platform projections consuming revisions rather than independently editing them.
- Assign transaction/enumeration and host projection paths; coordinate shared `api.py`/`workspace.py` and native starter edits with their current owners.

## Preflight and evidence limits

Read workspace/project/module instructions, donor/ADR definitions, the scoped workflow plan, UI findings, build-kit source/data/execution handoff, and current owning source files. Parent recent turns supplied the direct owner workflow corrections. CNF was injected as historical context; its older architecture is superseded by the current task documents. `.remember/now.md` and the November 4 note did not supply a newer membership decision.

Docstore `docstore_related_updates(term="container", limit=15)` and `term="membership", limit=10` returned partial literal coverage; ADR lookup reported incomplete coverage. Read `document:g3dad9986rrea60csrb9` through `docstore_get`: the October 31 Container Studio specification preserves logical containers and exact occurrence/internal locators, but its old standalone-repository/store directions are superseded by the November import and current workflow. No Docstore record was written by this task.

Memsearch failed with `meta_data exceeds maximum nesting depth (2)` through both exposed routes. CCC semantic search was stopped by an existing safety fault; no restart or fault-record changes attempted. Structural search reported an October 24 index and did not cover current Container Studio symbols; bounded direct-file reads/search were used. A dedicated `/read-memories` provider was not exposed and the full last-week history was not exhaustively rescanned; the explicitly scoped current handoff and owner messages were read instead. These limitations are not evidence of absence.

Applied codebase design and Karpathy guidance, plus the installed Thinking router's integrated plan workflow: source-grounded first principles and dependency checks, focused revision/authority constraint analysis, small effort/buffer estimates and failure cases. Legacy thinking skill names resolve through the installed registry to graph-thinking, systems and Socratic references. This produces a task-specific proposal, not a new global rule.
