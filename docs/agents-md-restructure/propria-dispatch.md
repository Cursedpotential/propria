# Propria — Dispatching Agents (imported from root AGENTS.md)

## Establish the Lane Before Writing the Brief

A defect report, receipt, ADR or memory note describes the code as of its own date. It does not establish which orchestrator drives the work, which stage it belongs to, or which store it writes. Before briefing a fix, grep for the nearest thing that already does that job correctly, read it, and **name it in the brief**. If no sibling exists, that absence is the finding: usually a new seam, which is the owner's design decision.

## Use the Right Agent for the Question

Map an unfamiliar area first with a read-only explorer (`feature-dev:code-explorer`, `Explore`, `Architect`, `Smart Explore`), then dispatch a builder with what it found. A general-purpose builder handed an architectural question implements confidently in the wrong place.

## Every Brief Carries These

| Item | Content |
|------|---------|
| Explicit `model` | Never inherit. Cheapest tier that does the job correctly: mechanical passes cheap, reasoning and design strong. A model too weak for the task is not a saving. |
| Verification clause | "Before writing code, confirm this brief against the code. If what you find contradicts it, stop and report instead of proceeding." |
| One tree | Work on `main`; no new branch, no new worktree (owner 2026-11-24 12:35). Small commits, explicit-path staging only; never `git add -A`. Inspect fresh remote main before every commit; integrate it without overwriting shared dirty work. One writer per file at a time. |
| Live machine constraints | Read/Write/Edit refuse paths outside allowed working directories; no browser launches on this desktop; long jobs and databases live on the VPSs. |
| Follow-up channel | Corrections arrive by `SendMessage` from the parent session by name. Without that, an agent may treat a mid-task message as untrusted injection. |
| Validation, concrete and scoped | Name the existing VPS host/service, authorized operation, normal entry point and expected readback. Distinguish narrow source/fixture checks from live acceptance. Specify cleanup only for disposable data created by the authorized run. Use existing infrastructure; do not create test-only databases, containers or helper systems, or mutate source data merely to prove a documentation change. |
