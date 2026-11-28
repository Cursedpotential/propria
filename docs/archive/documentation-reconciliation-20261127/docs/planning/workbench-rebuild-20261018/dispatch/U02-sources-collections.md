# U02 - Probata — Sources, permanent placement and collections

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Sources components, source-browser selection integration, and collection/placement UI adapters. Existing Case Vault catalog and G01-G07 mechanics remain their established modules; no wholesale rewrite or real move.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/workbench/web/src/components/sources/sources-screen.tsx`
- `modules/Consignatio/Intake/xplorer-copilot-buildkit/xplorer-copilot/apps/client/src/pages/HomePage.tsx`
- `_worktrees/probata-placement-g01-g07-20261011`
- `_worktrees/ai-source-unit-placement-20261007`

## Functional deliverable

Make indexed files/folders/packages and collections usable with honest counts, bulk selection and permanent-home preview. Reconcile the old Sources comment allowing arbitrary processing with the newer owner instruction: discover/sort/place once, then process in place; already placed sources do not move again. Adapt Xplorer navigation without bringing desktop IPC into browser code. Use U10's selection contract through an explicit adapter.

## Required proof

Synthetic package membership preserved, all-matching versus loaded selection explicit, saved collection/filter/back position survives reopen, already-placed source has no move, unavailable placement shows precise reason. No B2 mutation.

Acceptance: A08, A11, A15, A16, A24, A25, A30. Dependencies: U01, U10.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing G01-G07 placement
- Case Vault catalog
- Consignatio discovery
- D111: Xplorer / xplorer-copilot - Preserve existing fork and native adapters. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-sources-collections-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
