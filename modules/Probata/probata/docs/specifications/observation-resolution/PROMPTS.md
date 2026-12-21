# Implementation prompts for future phases

**Codex · 21 December 2026 · Use after research and approval.** Each prompt is scoped to one phase. Paths are relative to `modules/Probata/probata/`. Resolve current owning files before editing. A listed directory is a starting point, not blanket ownership.

## Phase 0 — Establish the baseline

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R1, R9, R10 · G1 G9 G10. Read only. Trace a real selection through Workbench, its API, workflow receipt and stored spans. Record drift and proposed changes.

Start in server/api/chat_claim_review.py, server/studio/chat_passage_source.py, docs/contracts/analysis-schema.md Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Use read-only requests. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — One approved passage and both neighbors reopen under the original pin. The recorded baseline distinguishes pending, kept and published rows, lists model and workflow revisions and records missing fields without changing data.

## Phase 1 — Capture initial sentiment

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R2, R3, R10 · G2 G3 G9. Design the approved source-specific sentiment step and a limited backfill. Check the native messaging contract before sharing code.

Start in modules/engine/chatshistory/claims_workflow.go, server/analysis/message_sentiment.py, server/analysis/chat_claim_runs.py, modules/workbench/web/src/components/chats/ Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — A real passage with mixed or reported speech shows the correct speaker, target, cues and uncertainty after reload. Backfill and replay preserve every earlier candidate ID and disposition. A missing check remains visibly missing.

## Phase 2 — Verify and retain individual observations

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R1–R4, R10 · G1 G2 G3 G9 G10. Preserve atomic details and exact occurrence identity. Keep the source-bound reread separate from cross-source judgment. Measure raw and corrected results.

Start in server/analysis/chat_passes.py, server/analysis/chat_semantic.py, server/analysis/chat_claim_runs.py, server/api/chat_claim_review.py Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — A repeated real detail at different positions survives twice, an identical replay adds zero rows, and a verified correction retains the initial interpretation. The report counts missing details, unsupported readings, wrong roles, false alarms and absent checks against reviewed labels.

## Phase 3 — Preserve temporal and disclosure history

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R5, R8 · G2 G6. Trace temporal fields into the current timeline reader. Verify each clock independently and retain literal anchors through changes.

Start in server/analysis/chat_semantic.py, server/analysis/claim_assessment.py, modules/workbench/web/src/ Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — For an authorized real account with multiple time expressions, the owner can reopen each expression and compare an earlier knowledge view with hindsight. A later correction stays absent from the earlier view and an unknown day remains unknown.

## Phase 4 — Resolve people, identifiers and places

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R6, R9 · G4 G7 G8. Locate the live registry writer and consumer from the schema index. Reuse reviewed identities and verify both resolved and unresolved paths.

Start in server/analysis/chat_claim_runs.py, server/analysis/claim_assessment.py, docs/contracts/analysis-schema.md, modules/workbench/web/src/ Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — A case-only variant retrieves the same eligible identity, a genuine namesake stays separate, and an ambiguous mention remains unresolved. A reviewed alias finds prior and later references within scope. Reopening a historical source shows the original spelling.

## Phase 5 — Find and compare candidate events

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R7, R8 · G5 G6 G7. Implement the approved event shortlist and comparison route within existing authority boundaries. Include a manually selected pair and a missed-match report.

Start in server/analysis/, server/api/chat_claim_review.py, modules/workbench/web/src/ Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — The reviewer can compare real paraphrased accounts, preserve a distinct recurrence and defer an ambiguous pair. Every proposed match exposes supporting and conflicting signals and source links. No score alone changes the graph.

## Phase 6 — Apply and reverse reviewed resolutions

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R6–R9 · G4 G5 G7 G8 G10. Use the approved versioned decision design. Prove the impact preview, graph readback, split and undo. Keep unapproved publication tests explicitly open.

Start in server/analysis/claim_assessment.py, server/analysis/chat_claim_runs.py, modules/engine/chatshistory/, modules/workbench/web/src/ Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — On authorized records, merge then replay then reverse without losing any original span, relationship, decision or later independent edit. Old identifiers remain navigable. A stale decision cannot partially apply. Read both directions of published relations after owner approval.

## Phase 7 — Reconcile iterative disclosures

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R4, R5, R7–R9 · G1 G5 G6 G7. Connect versioned relationship proposals to the existing Event Reconciliation Record. Demonstrate bounded re-evaluation and a source-by-source disclosure history.

Start in server/analysis/, modules/engine/chatshistory/, modules/workbench/web/src/ Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — A reviewer can trace multiple independently stored accounts of one event, identify what each added, see a contradiction without losing either account and distinguish repeated disclosure from independent support. Running reconciliation again with unchanged inputs creates no new decisions.

## Phase 8 — Verify the complete Workbench journey

Read `docs/specifications/observation-resolution/{README,GRAPH,PHASES,GOTCHAS}.md` and scope R1–R10 · G1–G10. Run the full acceptance matrix, report the denominators for each metric and leave unsupported checks open. Update the task and source-traced handoff.

Start in modules/workbench/web/src/, server/api/, docs/specifications/observation-resolution/ Follow existing contracts and concurrent ownership. Use authorized real material only. Keep private receipts outside Git. No inferred owner decisions.

Verify with `git rev-parse HEAD`, `git diff --check` and the deployed Workbench. Read the approved candidate with `GET /v1/review/candidates/{id}`, inspect `GET /v1/review/candidates/{id}/conversation-coverage` and check the relevant receipt with `GET /v1/extraction/runs/{run_id}`. Use authenticated calls and reviewed IDs. Discover additional operations in the deployed OpenAPI. Repeat the phase-specific UI action after reload and compare with authoritative readback. Report gaps explicitly.

**Exit criterion** — A reviewer can start from a person or event, inspect individual observations, original wording, initial sentiment and chronological changes, then reopen the same state after reload. The report separates measured coverage, semantic errors, unverified decisions, live deployment and owner acceptance.
