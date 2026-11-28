# U01 - Probata — shared contracts and durable tool execution

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Shared source/result/locator contract adapters and fixture contracts; shared Go/Temporal capability registration and n8n boundary integration. Does not own tool internals, UI, source placement or selection storage. Sole writer for entity_events/pages.py and shared entity_event_activities.py registration. Sole writer for engine/extraction/flow/conversation.go, including shared Registry and SendInput contracts; U12/U17 submit scoped patch requests.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/engine/temporal/flowactivity.go`
- `modules/Probata/probata/modules/engine/proffer`
- `modules/Probata/probata/server/tools/extractors/entity_events/pages.py`
- `modules/Probata/probata/server/temporal/entity_event_activities.py`

## Functional deliverable

Reconcile existing contracts; implement the smallest backward-compatible retained-source/result bridge with source/version/locator, per-tool attribution, partial outcomes and receipt-aware retry. Prove one existing bounded tool can be invoked directly and through Temporal; document the equivalent n8n boundary using existing nodes before custom ones. Own shared registration patches requested by U12-U14 without rewriting those tools. Own the early workflow connection from selected tool output to applicable U15/U16 projection adapters; validate the actual existing mapping rather than equate extractors with sink lanes.

## Required proof

Synthetic source-reference roundtrip, no AI text in PG/history payloads, repeat after committed effect, individual tool failure isolation, contract compatibility with a reader and one extractor. No live workflow or paid call.

Acceptance: A02, A06, A16, A20, A21, A22, A30. Dependencies: none.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing Go engine
- Temporal
- n8n
- Portkey
- Existing reference-based tool registry
- D078: faker.js - Controlled fixture generation only. https://freefrontend.com/faker-js/

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-workflow-contracts-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
