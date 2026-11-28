# Review handoff and active frontend ownership

2026-11-16, Codex `/root`, chat `01a1e504-2443-74e2-bf4c-3c57a81257b0`. Research is source/doc evidence, not live card acceptance.

Matt's12:46–12:50EST continuation: commit the main review and all Research reports/analysis, send Claude the handoff using Agent-to-Agent Bridge, and defer Dawarich. Matt confirmed the division: Codex frontend wiring using the review's order and card handoffs, reporting each card ready for deployment; Claude backend gaps and all deploys. Engram donor topic `conv_ijQJ3txhfp5dMcu3t5Sov`, sequence14 contains Claude's matching assignment.

## Ready source increments and current acceptance boundary

The research is pushed as `50614744d`; F0 and its follow-up analyses as `92ced8933`. Metadata/P1 is pushed as `c295d041b`; Activity/per-file stages as `305347b78`. Proposed/P2 source and all final independent reviews are pushed as `3fd8edbe5`, with [the F2B receipt](../../receipts/2026-11-16-codex-frontend-F2B.md). Their source files were compared against the exact VPS check manifests before landing. All three card increments are ready for the coordinator's deployment; populated E1 review is not accepted live.

F2B final checks: focused lint, TypeScript/Vite, Storybook and seven model checks pass. Full smoke is 302 passed, one unchanged token-projection failure, eight skipped; global lint retains its two existing consolidation errors and 47 warnings. Real authenticated API browser checks pass for compact → Proposed → Completed and Metadata empty-state navigation, with zero runtime errors/overflow. The actual pending queue has no E1 file. F2A separately proved an actual legacy member and exact Context Reader navigation. Every executable check ran in the existing VPS devbox, not the workstation.

The owner clarified that drafts belong to a package, with file/revision and delivery coordinates inside. Case data is allowed in this chat/transcript for discussion and strategy. The private dev-resources publication restriction remains: none of its original contents is included in these Git documents.

The initially proposed F2B label blocker is corrected: the handoff intentionally keeps the original plan immutable and stores explicit owner choices; G2 provides their readback. The frontend displays those separately. Relevance readback still does not establish an analysis move/reversible hiding; undefined created-work targets and missing Brain consumers remain backend work. See [the corrected contract report](RESEARCH-F2B-CONTRACTS.md).

F3/F4 cannot proceed to populated UI binding until their actual held-candidate/Conflicts/batch-ID and work-product row/horizon contracts exist. Those prerequisites were checked in source and are detailed in [readiness](RESEARCH-F2-READINESS.md). No browser call directly to Brain and no invented dataset/route is selected.

Micah took the E1/backend/deploy coordination handoff while Claude was rate-limited. Micah acknowledged the original handoff in full through A2A; later readiness messages to Claude may be queued without a peer acknowledgment. Engram remains the read-back coordination record. The initial real E1 start is owner/coordinator work; Codex has not submitted it.

## Publication readback

Git remote `main` independently matched source commit `3fd8edbe504a95a124dfc099cd07f8ed5a6bceb4` after push. The final combined A2A handoff is task `01a1e616-527b-7b22-8670-eb5346b8b301`, context `01a1e586-ac19-7c56-b3fa-748319c3c54b`, sent to the original Claude peer. GetTask returned `TASK_STATE_WORKING` at `2026-11-16T20:39:45.026Z` with no reply artifact; transmission is confirmed, peer acknowledgment is not. Earlier Micah acknowledgment is a separate completed handoff.

Engram donor topic `conv_ijQJ3txhfp5dMcu3t5Sov` is saved/read back through sequence 36, including the final source/check handoff. Native Engram readback masked some long hexadecimal strings/URLs; sequence 36 retains the short commit IDs. Git and Docstore retain exact revision/hash authority. This lane did not alter identifying case details.

F1, F2A and F2B receipt bodies were captured through the governed Docstore connector. Revision metadata and content hashes were independently read back and matched local files. F2A key `document:docs_receipts_2026_11_16_codex_frontend_f2a_md`, generation 1, hash `262689ff6f7068db6c56f7416f6f9b1ca835a4d0d14108869480e54c1528a538`; F2B key `document:docs_receipts_2026_11_16_codex_frontend_f2b_md`, generation 1, hash `5f08b7259c9ff7a96892d1f25bd0bc58880287344cbb4dde5aebf94b7cad143a`. Capture did not trigger indexing and does not establish owner approval or a verified search projection. All reports remain committed in their owning documentation folder.

## Saved research

- [REVIEW.md](REVIEW.md): actual entry points, outputs, selection/linkage, card fit, source-backed changes and checks.
- [DONOR-BOUNDARIES.md](DONOR-BOUNDARIES.md): amount/mode/use/exclusions and established display shapes; links to the127-row matrix and152-entry reconciliation supplement.
- [RESEARCH-DONOR-SOURCE-AUDIT.md](RESEARCH-DONOR-SOURCE-AUDIT.md), [RESEARCH-BACKEND-SOURCE-AUDIT.md](RESEARCH-BACKEND-SOURCE-AUDIT.md), [RESEARCH-HISTORICAL-CONTEXT.md](RESEARCH-HISTORICAL-CONTEXT.md): every Research lane's source findings and analysis; publication-safe historical report preserves the private-resource restriction.
- [DAWARICH-COMPATIBILITY.md](DAWARICH-COMPATIBILITY.md): actual pinned clone and both integration directions, **deferred**. No exception, install or integration selected.
- [TASKS.md](TASKS.md): current states and evidence limits.

The docs matrices distinguish a substantive primary read, partial overview, failed URL, alias and unresolved identity. No127/152-library install is requested. Retab UI/Extend UI public frontend kit identities are resolved; hosted extraction is not selected. Dremio/RAGFlow/SBV retain real source reuse. Weavit/turbopuffer inspection remains Storybook-only in the source snapshot. Timesketch follows later option B, vis-timeline plus current Surreal/Activities.

## Work division and order

Codex uses `docs/planning/intermediate-intelligence-20261113/codex-frontend/` as the implementation contract:

1. F0: exact-source VPS baseline, card ownership, live read-only screen/API/OpenAPI check. No product changes in this step.
2. Existing source-reading/navigation path plus F1: container/package→exact conversation/record→full saved work→original return; Metadata/P1 with proposed fields/basis/ticks/corrections/relevance, revision handling and persisted-decision readback.
3. F2: truthful per-file stage states; Proposed plan read/review and Completed retained chunks, preserving current RAGFlow composition and native source locators.
4. F3 only when prerequisites exist: Brain held-candidate reads, conflict queue and exact batch mapping; ticked IDs/review semantics under current backend contracts.
5. F4 only with actual view routes: source-linked Timeline/Graph/Claims/work-product views. No inferred data or extra card.

Frontend-owned scope: Workbench client/React bindings and scoped receipt/task docs. Reuse existing controls, `--pw-*`, TanStack state and approved compact-card behavior. Work in isolated `_worktrees/` from current origin/main, preserve concurrent work, commit explicitly to main. Every executable check runs in an isolated directory of the existing VPS devbox. Codex does not deploy or submit ordinary review decisions as Matt.

Claude-owned scope: canonical P2 plan read route, applied-decision readback, agent-start/held-draft/commit/restart-stage backend, review authorization/configuration, Brain/view-route gaps, deployment and initial real E1 chatgpt run identity. Backend contract changes must be sent with actual route/payload/revision semantics; the frontend does not invent endpoints.

## Backend readback to reconcile

Claude reports S2 review routes and pending queue live, plus shared search/code scope and template naming on main for the next deploy. Earlier card handoff G9 says none deployed; that dated statement must not override the12:50 update or a current live read.

The two earlier concurrent-source findings (absent intermediate_chunk_activities import, chunk_receipts/frontend mismatch) were removed on root's final readback. They are **resolved observations**, not current blockers. The canonical plan reader was a real gap and is now assigned to Claude's builder. Applied-decision values after reload remain an explicit contract/acceptance item.

Request to Claude with the committed review: reconcile the research with builder outputs, supply final read schemas and actual E1 run identity, and deploy each card after its ready-to-deploy report. Keep owner-initiated adoption/review/commit controls explicit. No file move/rename, detector extraction, automatic evidence promotion or Dawarich implementation is part of this frontend lane.

Each card receipt records source revision/edited paths, host/devbox/lane, lint/build/smoke/Storybook results, observed API/screens and one state per exit: checked live, built not checked, blocked with exact prerequisite, or failed with actual output. A build does not become owner acceptance.
