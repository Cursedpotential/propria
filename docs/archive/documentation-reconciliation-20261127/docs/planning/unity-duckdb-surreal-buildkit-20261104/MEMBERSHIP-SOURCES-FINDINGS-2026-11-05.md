# Sources findings for the membership API contract

Byline: Codex Sources UI chat, 2026-11-05. Source investigation and proposed interface only; no Stage 3 implementation or live acceptance is claimed. Backend contract owner: chat `01a1ac26-d372-73f3-9fe7-8f384ab194cb`. Sources UI remains owned by chat `01a1ac07-5a99-7310-af8f-577441e35712`. This input does not replace the backend owner's `MEMBERSHIP-API-CONTRACT-2026-11-05.md`.

## Controlling workflow

Read [SOURCES-WORKFLOW-PLAN-2026-11-05.md](SOURCES-WORKFLOW-PLAN-2026-11-05.md). Owner wording: **Discover -> Create container -> Accept packages -> Seal -> Move**, workable throughout. Physical folders and logical container identity are separate. Accept packages saves explicit membership without movement; the current backend Accept must not be reused unchanged. Processing/review do not require a seal or move. Later placement scope is the accepted members of selected containers, from exact frozen references, never every physical sibling in a directory. No movement is selected now.

Both assembly paths are required: (A) use a concrete directory enumeration as the basis of a container, select several packages and exclude unrelated loose items; (B) add selected packages/supporting items across locations to an existing or new target. A directory can contribute to several containers. A package retains one explicit container owner.

## Source-verified constraints

Paths below are relative to the Propria repository root. These findings were inspected in the shared checkout; concurrent native-reader work continues independently.

| Seam | Existing behavior | Contract consequence |
|---|---|---|
| `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py`, `_clear_container_rows`, `save_report` | Rescan deletes/replaces working packages, occurrences, edges and findings; only package triage selection is retained by ID. | Accepted member decisions and exclusions need durable revision history separate from replaceable detector observations. Rescan must present a proposal delta rather than overwrite accepted intent. |
| Same file, `unit_bundle`, `container_manifest` | Kept-package filtering still includes every loose occurrence with no package ID; container payload retains complete discovered membership. | Execution/export must use the requested membership revision. Existing builders would silently restore excluded loose members. |
| Same file, `container_view`, `_cap_members`, `unit_bundle` | Inline package members are capped at 500; bundle occurrence read at 30,000. | UI rows cannot define select-all or complete execution scope. Authoritative enumeration and manifest reads must page to completion and verify counts. |
| Same file, `stage_platform_bundle`, `cs_outbox` | Existing immutable serialized bundle handoff with content identity. | Reuse the handoff mechanism after building from a frozen revision; do not substitute mutable current rows. |
| `modules/Consignatio/Intake/backend/src/casebible_index/investigation/container_accept.py`, `member_rows`, `package_members` | Publication helpers key/deduplicate by relative path. | Cross-location equal names and multiple record pointers must remain distinct source occurrences/associations. Destination/display path conflicts cannot overwrite identity. |
| `modules/Consignatio/Intake/backend/src/casebible_index/investigation/unit_models.py`, `UnitDeclaration`; `unit_catalog.py`, `register_declaration` | Container-backed declarations have empty inline members; existing membership-change comparison examines inline members. Registration already has request-key/revision machinery. | Reuse compare-and-set/idempotency patterns, but include frozen referenced membership in revision comparisons. |
| `modules/Probata/probata/server/studio/accept.py`, `AcceptService`; `modules/Probata/probata/modules/engine/superindex/container_accept.go`, `ContainerAcceptWorkflowV2` | Existing Accept starts move-first processing and expects a transfer receipt. | New Accept packages is a membership command with no physical move, not an alias for this route. |
| `modules/Consignatio/Intake/backend/src/casebible_index/investigation/native_chatgpt_api.py`, `_selection` | Inspected version resolves current declaration for generation and reads. Native implementation owns this changing file. | Coordinate an explicit frozen membership/package/generation reference for processing and readback; draft edits must not redirect an existing run. |

## Proposed minimal server contract for reconciliation

Extend existing Studio working records rather than introducing a source catalog. Proposed current fields: container membership head/revision and independent assembly state; stable package identity/owner plus package revision. Add append-only membership revision history with complete, paged association records. Backend owner should confirm the exact schema and existing transaction primitives before choosing names.

Each association preserves source occurrence ID, exact source version, original locator, internal record pointer, package association or loose-support role, include/exclude decision and decision origin. Preserve explicit exclusions as decisions, including when later discovery finds a changed source version. The revision records counts, dependency findings, prior revision and request receipt. Unresolved references remain visible; do not invent a pin or impose an unrelated whole-container processing gate.

All routes below are proposals under the existing `/api/studio/api` mount, not implemented endpoints:

| Route | Input / behavior |
|---|---|
| `POST /membership/enumerations` | Authorized root/subpath, explicit direct or recursive scope, request key. Returns a concrete enumeration reference, count and pagination; no membership adoption. |
| `POST /containers` | Name, request key, optional basis enumeration reference. Creates an editable working target, not a recursive folder binding. |
| `GET /containers/{id}/membership?revision=...&after=...` | Reads an explicit revision with package/member decisions, counts, dependency findings and cursor. Current-head lookup returns its explicit revision ID. |
| `POST /containers/{id}/accept-packages` | Request key, expected membership revision, exact selected package/proposal revisions and individual include/exclude/support decisions. Adopts those references atomically; no move, seal or processing side effect. |
| `POST /containers/{id}/membership` | Revisioned edits such as include/exclude member, remove package association or explicitly create a package. Remove means association-only. Required-member exclusion makes the affected package visibly incomplete. |
| `POST /packages/{id}/reassign` | Request key plus expected source-container, target-container and package revisions. Atomically changes the single owner while preserving package/source identity and history. |
| `GET /containers/{id}/membership/{revision}/bundle` | Complete execution manifest for explicit package/membership revisions. Excluded references remain in history but are absent from executable membership. |

Write replies should return container/revision IDs, affected package revisions, included/excluded counts, concrete incomplete-package findings, an idempotency indicator and `source_files_modified: false`. Same request key and identical input replays its original result; changed input or stale revisions returns 409. Revision append, head transition and receipt must commit atomically. Incomplete uploaded/paged manifests cannot become visible heads.

Seal is a separate immutable snapshot of one revision, not acceptance or placement. Later Move generates one complete reviewable/resumable script for accepted members of selected containers, with exact catalog versions, intended destinations, per-object progress, verification and old/new locators. It must not claim atomicity across B2 objects, recursively move a source directory, include excluded siblings, or gate ongoing work. No Seal/Move implementation is part of this contract-investigation handoff.

## UI integration seams and acceptance

Reuse `modules/Probata/probata/modules/workbench/web/src/donors/dremio/tree-node.tsx` `TreeSelection` (`true`/`false`/`mixed`, checkability and toggle callbacks). Row focus/preview, pending checkbox selection, saved membership and placement intent remain separate. Persist the target container and pending selections across navigation/filter changes; display selected-but-hidden counts. Parent folder selection requires a declared enumerated scope, not unseen rows or future files.

Required proofs before the backend/UI contract is called complete: both assembly paths; individual exclusions survive save/reload and rescan; excluded source remains readable at its original locator; equal relative names from different locations retain separate occurrence identities; stale revision/retry behavior; complete manifest pagination; partial required-member exclusions are visible; processing uses frozen references without Accept-move/Seal dependencies.

## Stage 2 status and ownership

Stage 2 source commit: `b55c6a965cb06ced8da651884dd94554c10b23c7`, observed included in `origin/main` at `6dac4983ed18ebf075f1c570b5056fd4dc1b22f5`. Contains browsing checkboxes, direct authorized previews, parent-prefix resolution and root loose-file visibility. Production build passed; focused checks: 12 UI, 9 root/mapping, 23 preview API. Coordinated live deployment/acceptance remains pending. Sources UI owns those paths; backend contract work must not modify them before coordination. No Stage 3 implementation is authorized by this document itself.

Docstore related-update preflight queried `membership` on 2026-11-05. It returned partial literal coverage and older records, not a current implementation of this contract. The current owner workflow plan above controls; older custody, move-first and retired-store material was not adopted.
