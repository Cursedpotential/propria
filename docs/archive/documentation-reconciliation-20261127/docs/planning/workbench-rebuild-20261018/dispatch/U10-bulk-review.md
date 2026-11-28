# U10 - Probata — bulk metadata, review marks and saved selections

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Shared selection manifest and typed bulk correction APIs, metadata overlay writer composition, review marks and reusable bulk-edit UI. Surreal transfer itself U17; contact identity mutation U11.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/workbench/web/src/components/metadata/file-metadata-screen.tsx`
- `modules/Probata/probata/modules/workbench/api/app/types/source_metadata.py`
- `modules/Probata/probata/modules/workbench/api/app/service/source_metadata.py`
- `_worktrees/extracted-package-web-20261012`

## Functional deliverable

Implement exact cross-page/query-snapshot selection and leave/set/clear metadata edits over existing writers. Support independent Hindsight, Known original, Evidence candidate and Send to Surreal marks at source/passage/result scope with saved revisions. Build reusable grid/editor controls; U02/U04 host them. AI evidence candidate must be rejected without blocking other review.

## Required proof

Selection beyond loaded page, filtered exclusions, tri-state fields, zero/false/null distinction, stale revision, partial write and timeout reconciliation, retry without duplicate applied writes, saved marks/reopen/filter. Controlled backend writes only.

Acceptance: A08, A09, A10, A11, A17, A34, A41, A42, A43, A44, A49. Dependencies: U01, U18.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing metadata and correction writers
- Existing package grid and typed editors
- D103: Glide Data Grid - Retain existing target. 
- D104: TanStack Table / Router / Query - Retain existing stack. 
- D112: Sanity - Retained form/admin reference; no store/runtime replacement. 
- D113: Directus - Retained form/admin reference; no store/runtime replacement. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-bulk-review-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
