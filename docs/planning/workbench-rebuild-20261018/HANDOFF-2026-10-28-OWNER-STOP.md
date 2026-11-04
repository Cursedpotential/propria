# Propria rebuild — owner stop and transfer handoff

Updated 2026-10-28, approximately 18:04 UTC. Author: Codex, parent chat `01a13a49-2627-7e40-809e-7d71d43177b6`.

## Stop and governing correction

The owner requested this handoff at about 1% remaining weekly usage so another harness/application can take over. New implementation, research, tests, builds and deployment requests are STOPPED. Existing managed deployment jobs were left to finish naturally; no live service or unrelated work was stopped. The supervision heartbeat `supervise-probata-rebuild` is PAUSED, independently read back from its automation configuration. Related implementation chats acknowledged the stop.

**The original assignment was a GUI AND WORKFLOW REBUILD FROM THE GROUND UP, reusing useful functional code underneath. It was not an instruction to keep patching the old Sources layout.** The parent followed the wrong implementation direction. Existing three-pane navigation, three inspector cards and legacy processing workflows are NOT the accepted design or a completed rebuild. This is the owner's original requirement, not a newly introduced scope change.

The exact visual target is `f:/Users/matts/Downloads/Propria Intelligence Workspace Dashboard.png`, preserved under `.local/owner-buildkit-20261028/`. Use the full-width selected-unit workspace, charcoal/slate/blue, coherent navigation and functional Source Package, Metadata, Provenance, Conversation/Viewer, Chunks, Timeline, Claims/Knowledge, Graph and Workflow cards. Cards expand into actual complete modules and return to the same source/version, selection, focus and scroll. Example names, messages and counts in the image are illustrative. Do not populate fake data or disconnected controls to imitate the picture.

Retain the existing React/Vite/TanStack/Storybook/Glide technology and reusable SBV/parsers/readers/services; that does NOT require retaining their old GUI or workflows. The intended flow opens a package, reads its messages/content, processes it, inspects derived results and original locators, investigates qualified assertions, and supports the owner's court preparation.

## Actual outcome — substantial requested work is unfinished

| Capability | Actual state at stop |
|---|---|
| Screenshot dashboard and rebuilt coherent workflows | NOT implemented. The live UI still uses the old Sources layout with three compact/expanded panels. No full-width nine-card rebuild was completed. |
| Message reader | Selected-provider-version bug fixed; original preview now reuses the actual SBV bubble/body expansion component. Frontend deployed. Actual two-message preview was NOT completed because the worker was unavailable. |
| Source processing | Worker restoration underway. No new end-to-end processing success established. Do not equate source inspection, a healthy API or a finished build with processing. |
| SurrealFS | Actual SDK/API/Activity/BFF/client/explicit upload-workspace source implemented. Superindex deployment just finished; complete production upload/register/prepare/open/original/reopen journey remains UNVERIFIED. Workbench workspace UI branch is NOT deployed. |
| Normalization to SurrealDB | NOT migrated. No new normalization implementation or schema was written. Existing Go/PostgreSQL normalization remains. Latest owner expressly requires moving normalization to Surreal, while preserving originals and existing canonical control/identity/accepted-membership data. |
| Synapse | NO integration implementation; source inspection only. |
| INITE Brain | Two partial, uncommitted Python files in U05; untested and disconnected. Not an integrated application. |
| Taro | NO adapter, API, UI or runtime integration completed. |

Do not call donor references, dependency installation, preserved source branches, isolated fixture proofs or a tool register completed application integration.

## Live applications and outstanding managed jobs

App URL: https://workbench.tilapia-skilift.ts.net/sources

- Workbench UUID `xjbuo6drbwjfby75lalk8bk7`: independently read `running:healthy`, exact pin `e237240efcad2f3b44d16e040bde15db5e46fae5`, branch `codex/wb-message-reader-20261028`. Deployment `iskjol5fpm8baq2pn3zooaq2` FINISHED. Contains selected-version fix and shared SBV presentation, not the requested dashboard/Surreal integrations.
- Starter UUID `r1084s1lsm80fsv4ol9ocij0`: independently read `running:healthy`, exact pin `a3b5453f39bcef6a0485378ccbbf9ed64343cc8b`, recovered branch `codex/proffer-reader-starter-20261028`. Deployment `levbnh4b3rpwwblqvdvvydp0` FINISHED. Queue configured `proffer-desktop-v1`.
- Worker UUID `d24bb9eoo47qtw9eq1xc6u64`: exact source `b9ec9c6138f38a9929f46ecbd25963fc5721c8d3`, recovered branch `codex/proffer-reader-worker-20261028`. First restored container crash-looped: **`toolkit sync requires proffer-v1 task queue`**. Existing opt-in `TOOLKIT_LIBRARY_SYNC_BACKEND_URL` was set empty for the desktop worker. Corrective deployment `pja2rslw3ozr4qbzsh2vfzye` was still IN_PROGRESS in its existing Dockerfile's Go tests at final parent read. Last observed desktop poller count was zero BEFORE this correction. Running/polling after correction is NOT verified.
- Superindex UUID `f12skzwshwp85b1k4lbgm0pp`: exact pin `76ae74eaa09c1785ad0f472ef6c23c01d58c3f3c`, branch `codex/pivot-surrealfs-runtime-20261028`. Deployment `dzp2kmzlvbd3axbkgc6us7qg` changed to FINISHED at final parent read. This is deployment status only: new container health, authenticated workspace behavior and complete UI flow were not independently accepted.

The old starter/worker configured Git branches had been deleted. Their exact prior reviewed commits were republished to the recovered branches above; initial attempts `vva5ojrbxse8vy7ajweidzzo` and `qiuxqcjecjf5l5k3dsvllnqd` failed at clone. No unreviewed main was deployed. Five old RUNNING `proffer-v1` workflows remained held; the separate desktop queue avoids draining them. Do not silently resume them or re-enable unrelated toolkit sync on the desktop queue.

## Exact source and ownership for continuation

All paths below are under `E:/AI_Workspace/Projects/Propria/_worktrees/`:

| Worktree / branch | Exact HEAD and contents |
|---|---|
| `wb-unit-workspace-20261028` / `codex/wb-surrealfs-desktop-20261028` | `e8f31f1322c6a79bdd999c8cb4a18fd7169b7350`, clean. Pushed, NOT deployed. Includes H04 explicit signed upload -> SourcePlacementPanel -> UnitWorkspacePanel, selected-source exact locator resolver, workspace BFF routes, token mount, and reader fix. Parent integration `64e9a7e69d5fee56241fccdc05cc680cb0e03b00`; H04 UI `76b7a1a6`, `4bc702756`, `1a9e574a`; donor reader cherry-pick `e8f31f132`. |
| `pivot-surrealfs-runtime-20261028` / `codex/pivot-surrealfs-runtime-20261028` | `76ae74eaa09c1785ad0f472ef6c23c01d58c3f3c`, pushed. Actual SurrealFS runtime source; parent fixed successful-start placement route mounting and `PrepareUnitWorkspaceWorkflow` registration in `884a20809`; H04 exact source lookup `a8115ea4181ba9d96bfe39951715ceb9a3cb8d32`; existing service manifests in `76ae74eaa`. Only untracked file is `docs/handoffs/HANDOFF-2026-10-28-H04-OWNER-STOP.md`. |
| `wb-sbv-messaging-20261026` / `codex/wb-sbv-messaging-20261026` | `64326b4f67d84bca219f03fc0ba8c80610f44c16`. Preserve existing `.local/` and NEW UNCOMMITTED `modules/Consignatio/Intake/backend/src/casebible_index/investigation/__init__.py` and `brain.py`. Brain file adapts fact-centric selection/temporal visibility and competing-assertion grouping; untested, no query wiring/API/UI. AGPL-3.0-or-later attribution present, full donor license not yet added: do not publish it as complete integration. |
| `surreal-upgrade-20261028` / `codex/surreal-upgrade-20261028` | `a5ac14559eccc51a07d4a7c8165dae191b2b7109`, clean. Infrastructure owner source. |

Existing related chats, local host: H04 `01a18259-689b-7812-a006-f688a238ed7e`; infra `01a18259-68a7-7621-8356-c86b7ed29fce`; U05 `01a17836-7bdc-73d3-bf2c-3e69e4216629`. All acknowledged stop. Parent alone owned integration/release/shared dispatch. Do not duplicate chats, recreate removed worktrees, overwrite dirty work, broad-stage, reset, clean or delete anything.

## Actual storage and remaining integration seams

- SurrealDB existing instance `ws://100.91.190.107:8473/rpc`, version 3.3.4 independently verified by infra. Namespace `intake` currently has production `workspaces` and retained fixture DB. Production user `propria_workspace`; password mount `/data/probata/secrets/workspace/password`, UID10001/mode0400. **New namespace `analysis` does not exist.** Legacy `consignatio/intake` and `fct/analysis` are not substitutes for the requested new normalization/analysis targets.
- Real source-placement PostgreSQL authority is existing **CaseBible port5433** (Tailscale forwarding to host5475), not the empty port5432/casebible database. Additive placement schema/lookup applied: 12 tables, 12 API functions, zero units/receipts/source rows. Runtime login `source_placement_runtime` inherits only restricted `source_placement_writer`, no direct table grants. Runtime URI file `/data/probata/secrets/source-placement/database-url`, UID10001/mode0400. Prior 163 `raw_duck` tables retained; schema backup `/data/probata/backups/source-placement-before-20261028.sql`.
- Existing scratch `/data/probata/volumes/proffer/derive-scratch/source-placement`, owner10001/mode0700. Workspace token exists on both hosts, bytes matched; Workbench runs root. New mounts/configuration are in the source branches above, not proof all active containers received them.
- Actual workspace creation must use the existing explicit signed complete-package upload/register/plan/execute/receipt flow. Read-only lookup against an empty placement catalog returns unmapped; never invent legacy unit/receipt identities or repoint production at fixture credentials.
- Verify `SOURCE_PLACEMENT_PREFIX` against actual configured Workbench roots before activating writes. Current source uses `SourceCorpus/`; default case-vault root is `consignatio/casevault/`, while `b2-salem-data` also exists. Do not broaden roots blindly.
- Normalization/Synapse table and citation contracts are NOT implemented. U05 deliberately did not invent them. Current graph projection still targets legacy `consignatio/intake`; no new Brain/Taro analysis contract exists.

## Available proof and its limits

The older H04 synthetic API/Temporal/PG/B2/SurrealFS fixture journey passed with exact original/version/receipt readbacks; it did not establish the production GUI or migrate normalization. Preserved in `.local/pivot-runtime-20261028/api-run2/` and `.local/wb-supervision-20261028/`.

An authenticated desktop journey on earlier Workbench `c08346767` passed original/metadata/workflow expand/return/reload and exact original/download/range reads. This is source-specific proof for three panels, not acceptance of the requested GUI. New reader code compiled through actual production `tsc`/Vite builds; its two-message live rendering was not exercised before stop. New workspace/mapping tests exist but were not all executed. One bounded Go command passed the registration package and timed out compiling later packages; do not call that an all-package pass.

Only live SMS proof achieved: normal OAuth HTTPS source-inspection200, correct XML format and exact source metadata. NO SMS preview POST/poll result or complete source-processing result established. Synthetic source: root `b2-salem-data`, key `validation/propria-pivot-20261028/desktop-reader/sms.xml`, 680 bytes, ETag `7aadcff05c4ad4e83b30d8673400268f`, version `4_z114e88e7f165bde198f00913_f107986a4e0aedd43_d20261028_m174120_c004_v0402009_t0001_u01793209280262`. Two explicit synthetic messages, no private case content.

## Donors, boundaries and transfer

Owner kit: `f:/Users/matts/Downloads/propria-unified-buildkit-2026-10-27.zip`; review: `f:/Users/matts/Downloads/propria_codebase_review_2026-10-26 (2).zip`. Preserved kit/image under `.local/owner-buildkit-20261028/`. Reference H07 transplant brief and `dispatch/UNIFIED-TOOLSET-20261028.json`; registration there is not implementation.

Pinned donors: SurrealFS `0b031af1d26248117a9776d37e0702f33fb61684` (MIT declaration); Synapse `e0be1ca519c48cb294e6f62a4c11b69244d1c280`; INITE Brain `5ee96b159f31d3830187c4e784bc5acbe763ba17` (AGPL-3.0); Taro `5dbe31de0419aae2692bc4a447fde9b7b45a607c` (MIT). Preserve actual license/notices on adopted code; no full transplant completion claimed.

All sources enter context without custody/hash/approval admission gates. Preserve complete originals/packages/native locators. AI bodies remain outside human PostgreSQL normalization and permanently context, never evidence. Scan/tag -> split -> Chonkie; Go/Temporal durable bounded operations; actual donor code inside the unified app. No private-case runs, evidence promotion, expensive model work, destructive cutover, permanent deletion, Windows browsers, host power actions, held Context_Files/private-seven resumption or other-owner cleanup. Do not remove legacy Neo4j/Weaviate data as part of this transfer.

The next harness needs the owner's continuation instruction; this handoff is not a claim of completion or permission to resume stopped work automatically. Refresh the two outstanding runtime outcomes, then complete the actual GUI/workflow rebuild, normalization migration and four donor integrations. No owner acceptance has been obtained.
