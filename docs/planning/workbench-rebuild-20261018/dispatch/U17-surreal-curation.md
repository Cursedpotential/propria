# U17 - Probata — Surreal selection queue and curated graph view

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Exact selected artifact transfer contract/writer adapter, cross-source curation queue and Surreal read/view surface. U10 owns persisted selection marks, U16 broad graph. Sole writer for use-conversation-actions.ts and conversation_actions API files; U19 uses read-only result-resolution adapters.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/engine/surrealsink/writes.go`
- `modules/Probata/probata/modules/workbench/api/app/types/conversation_actions.py`
- `modules/Probata/probata/modules/workbench/api/app/runtime/conversation_actions.py`
- `modules/Probata/probata/modules/workbench/web/src/app/surreal/page.tsx`

## Functional deliverable

Replace stale synthetic-only/Graphiti-oriented assumptions in the existing Surreal surface after verifying current routes. Build a final selection page gathering marked source passages, outputs and graph assertions across supported stores; preview exact IDs/revisions/dependencies, then dispatch selected transfer through existing Go/Temporal. Add usable record/graph inspection inspired by Surrealist without exposing DB credentials or allowing arbitrary canonical writes.

## Required proof

Synthetic selections from AI master, human source and Neo4j; explicit dependencies; stale selections blocked individually; exact selected subset read back, partial/retried sink state honest, no whole-thread widening, AI remains context, no as-lived controls. No real-case transfer.

Acceptance: A06, A17, A18, A19, A20, A33, A35, A43, A44. Dependencies: U01, U10, U16.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing Surreal sink
- Existing governed conversation action boundary
- Surrealist viewing patterns
- D107: Surrealist - Retain advanced operator tool; inspect reusable graph/record patterns. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-surreal-curation-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
