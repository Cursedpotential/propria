# U11 - Probata — contact mapping and device ownership

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Contacts import workflow and Activities, case identity contact writer, contact-resolution UI and source ownership adapters. No new universal identity gate or real registry relink.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/engine/activities/contacts_import.go`
- `modules/Probata/probata/modules/engine/postgres/case_identity_contacts.go`
- `_worktrees/contacts-fix-20261002`
- `_worktrees/case-identity-page-20261001`
- `docs/planning/workbench-rebuild-20261018/evidence/contact-pipeline-diagnosis-2026-10-15.md`

## Functional deliverable

Repair the observed parsed-candidate versus rolled-back dry-run visibility gap. Show held/simulated/materialized mapping states, suggestions from imported cards and precise labels for person, speaker, phone/device/account/address-book owner. Use existing governed caseidentity.Store and reversible attributed corrections. Provide bulk confirmation/correction with affected records preview.

## Required proof

Synthetic imported contact -> candidate -> controlled registry write -> associated message -> UI reopen; dry-run remains explicitly unsaved; shared number, first/third party and ambiguous participant cases; no owner entity chained to contacts. Read real trace only, omit private bodies.

Acceptance: A12, A13, A14, A15, A11, A24. Dependencies: U01, U10.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing ContactsImportWorkflow
- caseidentity.Store
- Imported contact registry
- Case identity page

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-contact-mapping-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
