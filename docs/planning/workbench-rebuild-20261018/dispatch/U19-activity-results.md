# U19 - Probata — Activity, truthful progress and opening results

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Activity/result-resolution UI and BFF adapter, truthful counts and per-attempt error presentation. U01 owns shared execution contract; no fabricated receipts or automatic job retry.

## Existing implementation to reconcile

- `_worktrees/workbench-activity-20261006`
- `_worktrees/workbench-flow-20261006`
- `docs/planning/workbench-rebuild-20261018/evidence/Probata-live-browser-audit-2026-10-14.md`

## Functional deliverable

Fix completed-result navigation and distinguish source present, searchable, extraction partial/complete, review state and per-sink state. Reconcile observed HTTP409 missing-mode-receipt versus available Read result. Preserve actual attempts, errors and partial success; unknown counts stay unknown. Adapt the naufal stage-ladder idea only, no unlicensed source copy. Details remain secondary to the actual result.

## Required proof

Controlled complete/partial/dry-run/failed/unknown jobs, actual result resolution or exact missing-result explanation, no fabricated receipts, retry after commit not repeated writes, back navigation intact, API failure isolated from readable source. VPS click proof.

Acceptance: A01, A10, A15, A20, A21, A23. Dependencies: U01, U04, U18.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing Temporal receipts
- Existing Activity and result resolution
- Preserved error/attempt history
- D123: naufal - Borrow stage-ladder interaction idea only; owner reference says no license. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-activity-results-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
