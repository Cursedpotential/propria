# H04 owner-stop handoff — 2026-10-28

Owner explicitly stopped this chat because account usage is down to one percent and requested a status update for another implementer. No further implementation, tests, builds, deployments, SSH, model calls or schema changes are authorized by this handoff. Resume only under subsequent owner direction. This file is a status checkpoint, not a claim of completion.

## Coordination and ownership

- This H04 chat: `01a18259-689b-7812-a006-f688a238ed7e`.
- Release coordinator: `01a13a49-2627-7e40-809e-7d71d43177b6` (Audit Probata Workbench UX). Owns shared Go starter/worker registration, compose, integration branches, deployments and live desktop verification.
- Infrastructure: `01a18259-68a7-7621-8356-c86b7ed29fce` (Rebuild Intake and Probata). Owns existing service credentials, production PG/Surreal binding and runtime readback.
- U05: `01a17836-7bdc-73d3-bf2c-3e69e4216629`. Latest assignment: actual INITE Brain/Taro integration, NEW `casebible_index/investigation/` files, Workbench intelligence service/runtime and React component. Asked H04 for the new normalization schema; **no such schema has been implemented yet**.
- No new agents, containers, databases, helpers or independent release pipelines. Existing services and originals remain preserved. No destructive move, purge or cutover authority.

## Exact source state

H04 runtime worktree:
`E:/AI_Workspace/Projects/Propria/_worktrees/pivot-surrealfs-runtime-20261028`
Branch: `codex/pivot-surrealfs-runtime-20261028`.
Last observed HEAD: `76ae74eaa` (parent's existing-service compose configuration), after these commits:

- `a8115ea4181ba9d96bfe39951715ceb9a3cb8d32`: exact selected-source lookup, Go/PG/HTTP adapter, Workbench BFF/types/client/panel, focused tests.
- `884a20809`: parent fixed placement route mounting and registered `PrepareUnitWorkspaceWorkflow` in the existing Go worker.
- `9afc74868bddb110b115e554498076e6cef7e144`: prior actual workspace application source, exercised successfully through the real API fixture journey.
- `e5341a54cd97a669d5cfdd4537e3c5e9371c1e0c`: prior API harness correction, not new application behavior.
- `e38f11f8ee27d7c6bff3f34f4840dbd8b2115286` and `fb44435d0a614d85fd7dada6ceb242f6ed7abeeb`: extra browser proposal/source handoff. **Preserved, unexecuted, superseded by owner's instruction to use existing infrastructure. Do not run this extra stack.**

Workbench integration worktree:
`E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`.
Workspace branch: `codex/wb-surrealfs-desktop-20261028`.
H04 committed directly to this parent-authorized checkout:

- `76b7a1a6afc2e9542b20472996029bc867170760`: SourcesScreen real cached upload → Prepare workspace; saved package reopening; preserve `acquisition_id`/`validation_ref` in API and TS upload response; export existing `apiFetch`.
- `4bc7027561f381158312009b8178a99d1b2502e5`: actual SourcePlacementPanel imported; new upload skips restoring unrelated remembered package on mount.
- `1a9e574a34052291ebb98f94473b6f69346808b3`: optional processing callback; hide processing-selection controls when no callback is supplied. No placeholder callback. Workspace preparation stays separate from existing context processing.

**Important:** Parent subsequently switched this worktree to `codex/wb-message-reader-20261028`, observed HEAD `e237240ef`. Do not assume its current checkout contains workspace source. Workspace commits remain on their branch. Coordinate with parent before switching or editing; never reset/stash/clean shared work.

## Implemented workspace integration

`modules/Consignatio/casebible/tools/source_placement_selection.sql` adds read-only `source_placement_api.resolve_source(jsonb)`. It matches exact provider/bucket/key/version against received or finalized members of current finalized packages. It returns separate candidates with revision strings; no SHA identity matching, invented IDs, implicit registration or relocation.

Go files:
- `modules/Probata/probata/modules/engine/placement/selection.go` and `_test.go`.
- `.../engine/postgres/source_placement.go`: restricted read-only function call.
- `.../engine/runtimeapi/source_placement.go`: authenticated GET `/reference-import/placement/selection`.

Workbench files under `modules/Probata/probata/modules/workbench/`:
- `api/app/service/workspace_selection.py`, `api/app/types/workspace_selection.py`.
- `api/app/runtime/unit_workspace.py`, `api/app/service/unit_workspace.py`.
- Existing placement runtime/service/types and `placement_revisions.py` were selectively imported by parent; proffer router gets two imports and two router inclusions only.
- `web/src/lib/workspace-selection-client.ts`, `placement-client.ts`, `placement-preparation.ts`.
- `web/src/components/sources/selected-source-workspace.tsx`, `unit-workspace-panel.tsx`, `source-placement-panel.tsx`.
- SourcesScreen upload/reopen seam is in the three UI commits above. Parent owns the selected-object caller in metadata/overview.

Caller contract: `SelectedSourceWorkspace({source:{root_id,source_ref,key,expected_byte_length,expected_etag?,expected_provider_version_id?},mode})`. It calls authenticated POST `/api/proffer/workspaces/selection?mode=LIVE`, body `{source,candidate?}`. This POST performs reads only. Results are unmapped, ambiguous or resolved; resolved returns exact unit/receipt. Source reading remains usable when mapping is absent.

Actual new-upload route: Add file → Prepare workspace → signed upload receipt → explicit catalog registration/category/package boundary → plan → execute/recover → receipt → prepare/open/reopen workspace → original preview/download. Existing Process remains independent. Reopen saved package restores unit/operation identifiers and rereads backend authority.

Production has **zero placement units and receipts** at infrastructure readback. Existing legacy files therefore remain unmapped until a verified legacy occurrence mapping exists. No trusted legacy-import bridge was implemented in this increment. The real new-upload path avoids pretending those old mappings exist.

## Runtime and verification state

Infrastructure reported production placement schema applied to the **actual existing Case Bible PostgreSQL on port 5433**, not the empty similarly named database on 5432. Baseline 163 raw_duck tables preserved; 12 additive placement tables and 12 API functions; zero source/case row writes. Restricted login `source_placement_runtime` inherits `source_placement_writer`, no direct table privileges. Real missing-source lookup returned empty candidates/truncated false.

Runtime DSN file: `/data/probata/secrets/source-placement/database-url`, owner UID10001/mode0400. Mount read-only at `/run/secrets/source-placement-database-url`; env `SOURCE_PLACEMENT_DATABASE_URL_FILE`. Do not print credentials. Existing-schema backup: `/data/probata/backups/source-placement-before-20261028.sql` (202905 bytes, infrastructure report).

Parent reported Workbench selected-version reader fix `75a4e2e7049022c8c8dd32780eca037f9f23ee3c` deployed, followed by SBV presentation reuse `e237240ef`. Starter restoration deployed. Infrastructure read exact synthetic SMS object through normal Workbench auth with HTTP200, expected length/ETag. Complete message processing and workspace desktop acceptance were **not confirmed in this chat**.

**Latest concrete failure, immediately before owner stop:** restored worker repeatedly exits with:
`proffer worker: toolkit sync requires proffer-v1 task queue`
Infrastructure observed restart count11/exit1 and zero desktop workflow/activity pollers. The five held old `proffer-v1` jobs remain held. Parent deliberately configured new work on `proffer-desktop-v1`; toolkit-library sync must be omitted/disabled on this desktop queue using the existing configuration or correctly bounded composition. Do not switch back to the held queue or drain old jobs. Parent owns lifecycle changes.

Superindex existing-app workspace build reported in progress: deployment `dzp2kmzlvbd3axbkgc6us7qg`, source `76ae74eaa`, at dependency installation. Do not report it deployed without new readback. Workbench SurrealFS source was prepared/pushed by parent, not live-verified here.

Additional configuration concern sent parent: placement prefix is bucket-root `SourceCorpus/`, whereas Workbench default root is `b2://salem-data/consignatio/casevault/`. Existing Go compose also permits a whole-bucket root; Workbench compose uses `SOURCE_ROOTS_JSON`. Verify actual Workbench root configuration covers the approved final home, or align prefix with the approved root. Otherwise workspace source authorization will correctly reject final pointers. No blind root broadening.

Tests: new source Ruff and diff checks passed. New mapping tests (`api/tests/test_workspace_selection.py`, three cases) and Go `TestResolveSourcePreservesOccurrences` were written but **not executed by H04**. Parent was asked to include them with existing `test_unit_workspace.py` and affected frontend build on existing infrastructure. Do not infer these new tests passed from the older worker build.

Prior real API fixture journey passed at source9af/application + e534/harness: 20 authenticated HTTP calls through BFF → Go/PG/B2/Temporal → SurrealFS; register, plan, execute, receipt, workspace POST/GET/repeated POST; original200 and range206; DEV write409. Exact PG/B2/Surreal readback and three completed Temporal histories verified. API receipt SHA256 `f717eefb8a20c45967ff546142596a1f382502c624b511f2ab59c883e0d31215`. This was an isolated synthetic API journey, **not production UI acceptance**. Runtime closed afterward. Eleven backup artifacts under B2 `db_backups/propria-pivot/20261028-first-workspace-api/` were download/hash verified; full restore not performed.

## Newly assigned work — NOT implemented

Immediately before owner stop, parent relayed the latest owner requirement: actually integrate Synapse, INITE Brain and Taro, and move context normalization persistence to SurrealDB. PostgreSQL still owns canonical controls/accepted metadata. Preserve existing PG data and services; no unapproved migration cutover.

H04 was assigned Surreal normalization plus Synapse conversation-core integration in existing services. U05 was assigned Brain/Taro. **Only bounded source reading occurred. No new normalization table, schema contract, Activity, endpoint, donor adaptation or model call was written or executed.** U05 must not code against an invented H04 schema.

Relevant existing sources inspected:
- `modules/Consignatio/Intake/backend/src/casebible_index/conversation_chunks.py` (shared Chonkie integration, not storage).
- `.../projections/surreal.py` (existing Surreal projection/query client).
- `modules/Probata/probata/modules/engine/activities/normalized_pipeline.go` and PostgreSQL normalized pipeline repository (legacy human normalization persistence still PG).
- Existing human context modules: `server/context_chunks/native_human.py`, `server/temporal/native_human_chunks.py`.
- Existing AI conversation modules: `server/analysis/ai_context.py`, `ai_context_native.py`, `ai_context_segments.py`; complete AI packages must remain context, with branches/tools/attachments/created works preserved and no human-SMS normalization or evidence promotion.

Exact owner kit exists at `.local/owner-buildkit-20261028/unified/propria-unified-buildkit-2026-10-27/`, including `HANDOFFS/H07-synapse-inite-brain-taro-surreal-application-transplant.md`. Current donor pins are in root `docs/planning/workbench-rebuild-20261018/dispatch/UNIFIED-TOOLSET-20261028.json`.

Synapse pin: `jawciu/synapse@e0be1ca519c48cb294e6f62a4c11b69244d1c280`. Official GitHub connector fetched README, pyproject, `reflect/extraction.py`, `reflect/graph_store.py`, `reflect/service.py`. Python donor uses LangGraph/LangChain and SurrealDB. Existing extraction calls Anthropic directly and returns empty extraction on failures; do not adopt those provider/failure semantics unchanged. Propria requires Portkey, explicit errors, exact provenance and separate claims/support. Root listing had no LICENSE and no license declaration was found in the inspected README/pyproject. **License compatibility was not established; no donor code was copied.** Fetched tool results are transient, not a saved vendor package.

Brain pin: `inite-ai/inite-brain-service@5ee96b159f31d3830187c4e784bc5acbe763ba17`. Taro pin: `j-d0g/taro@5dbe31de0419aae2692bc4a447fde9b7b45a607c`. U05 owns their adaptation; coordinate exact shared normalization/citation/time fields before editing overlapping seams.

## Resume priorities

1. Read parent/infra/U05 latest messages before any action; this checkpoint may predate their ongoing work.
2. Resolve actual worker queue/toolkit-sync startup failure without consuming held workflows.
3. Finish existing-service workspace release, run focused tests, and exercise real upload → explicit preparation → workspace → original → reopen/retry through normal desktop auth. Report failures honestly.
4. Resume the newly assigned normalization/Synapse implementation only after establishing actual shared schema/dispatch ownership with U05 and resolving donor adoption terms. No implementation exists to pick up beyond the source observations above.
5. Keep reference data, originals, legacy services and prior receipts untouched. Do not spend remaining usage on more inventory documents or a new test stack.
