# U05 - Probata — SBV and human-message review

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

SBV fork and human SMS/iMessage reader adapters and their type-specific previews; no AI decoder, common package host, identity registry or production ingest changes.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/forks/sbv`
- `_worktrees/workbench-sms-viewer-20261011`
- `_worktrees/source-read-preview-20261011`
- `_worktrees/starter-source-preview-20261011`

## Functional deliverable

Reconcile preserved SBV/native-human previews into a usable source-specific reader with attachments, thread paging, original record navigation and editable derived annotations. Display source/device/account ownership separately from speakers and use U11 identity suggestions. Retain timestamp alternatives and repeated real records.

## Required proof

Synthetic SMS/iMessage export: large bounded paging, outgoing/incoming attribution, shared phone ambiguity, missing attachment, exact source locator, correction reopen, keyboard/mobile. No automatic suppression based on repeated text and no real SMS run.

Acceptance: A04, A11, A13, A14, A23, A24, A25. Dependencies: U04, U10, U11.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing native human preview and normalization
- Preserved SMS release pins
- D102: SBV / Cursedpotential/sbv-forensic - Retain and extend existing integration. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-sbv-messaging-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
