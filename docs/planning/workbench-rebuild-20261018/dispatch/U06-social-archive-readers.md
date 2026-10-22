# U06 - Probata — Messenger and Instagram archive readers

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Messenger and Instagram native archive adapters/viewers with distinct type handling. Shared host owned U04, identity U11, mutations U10.

## Existing implementation to reconcile

- `modules/Probata/probata/server/vendored/chatminer`
- `_worktrees/extracted-package-web-20261012`
- `docs/planning/workbench-rebuild-20261018/evidence/historical-complaint-ledger-2026-08-31--2026-10-15.md`

## Functional deliverable

Adapt useful FB-Messages-Archive-Explorer viewing and Instagram parser functionality to existing backend parsers. Preserve multipart message files, reactions, attachments, native IDs and account context. Retain partial failure/attempt history; the older chat reported a possibly message_4.json failure and a separate successful message_1.json run, so verify identities before diagnosing. Do not copy deletion controls.

## Required proof

Controlled multipart export, missing media, source-owner versus correspondent distinction, Unicode repair with original preserved, paging/back, retry doesn't duplicate displayed records, per-part failure visible. Browser proof on VPS.

Acceptance: A04, A05, A11, A13, A15, A23, A24. Dependencies: U04, U10, U11.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing Messenger/Instagram parsers
- Existing package-member previews
- D009: facebook-messenger-json-viewer topic - Priority viewer donor. https://github.com/topics/facebook-messenger-json-viewer
- D010: serogee/FB-Messages-Archive-Explorer - Priority viewer donor. https://github.com/serogee/FB-Messages-Archive-Explorer#31-offline-use
- D012: cifuentesedw/instagram_json_parser - Evaluate/adapt bounded donor. https://github.com/cifuentesedw/instagram_json_parser

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-social-archive-readers-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
