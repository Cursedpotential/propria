# Probata documentation — progressive discovery

**Working routing, 2026-11-27.** Start with [module AGENTS.md](../AGENTS.md) and the [shared specification index](../../../../docs/specifications/00_START_HERE.md). Do not load the entire documentation tree. Read the selected scope and exact applicable contract.

| Need | Next layer |
|---|---|
| Architecture, storage and processing boundaries | [PRP-002](../../../../docs/specifications/PRP-002_System_Architecture.md), [PRP-003](../../../../docs/specifications/PRP-003_Data_Knowledge_and_Storage.md) |
| Intermediate work products and typed graph | [Analysis graph design](specifications/analysis-graph.md), [work products](specifications/intermediate-work-products.md) |
| Type destinations and publication | [Analysis storage mapping](contracts/analysis-storage-mapping.md) |
| Work-product implementation sequence | [Delivery plan](specifications/analysis-delivery-plan.md) |
| Source observations, sentiment, aliases, event matching and iterative disclosure | [Working specification](specifications/observation-resolution/README.md) · [Research assignment](specifications/observation-resolution/RESEARCH.md) · [Phases](specifications/observation-resolution/PHASES.md) |
| Exact executable schemas and migration boundaries | [Schema contract index](contracts/analysis-schema.md) |
| Native human messaging | [Selected messaging contract](contracts/selected-messaging.md) |
| Brain review and typed AI publication | [Brain-reviewed publication contract](contracts/brain-reviewed-publication.md) |
| Time and hindsight | [AS-LIVED-HINDSIGHT-USE-CASE.md](AS-LIVED-HINDSIGHT-USE-CASE.md) — retain tri-temporal query semantics, no walks; reconcile later decisions |
| Engine, workflow, parser | [Engine guide](../modules/engine/AGENTS.md), exact registry and schema under `../registry/` |
| Backend contracts and analytical publication | [Server guide](../server/AGENTS.md), [contracts](../server/contracts/AGENTS.md), relevant child scope |
| Workbench UI | [Workbench guide](../modules/workbench/AGENTS.md), narrower web/component guides |
| SQL/migrations | [SQL guide](../sql/AGENTS.md); preserve applied history |
| Conventions and structure | [CONVENTIONS.md](CONVENTIONS.md), [REPO_STRUCTURE.md](REPO_STRUCTURE.md) — later shared rules prevail |
| Decisions and current tasks | [Current architecture decisions](../../../../docs/decisions/README.md), [Stele TASK-11](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-11) |

PostgreSQL owns operational processing state and receipts; Temporal owns workflow history. SurrealDB owns the adopted-source index and scoped Reference/Brain/Analysis data. Detailed Evidence design is deferred. Do not adopt old Neo4j, Unity or other superseded platform topology from dated documents. Actual deployment and exact schema bindings require source/live verification.

For audit only: [module archive](archive/) and [root archive index](../../../../docs/archive/index.md). Historical PROJECT_CANON, handoffs, plans and dated receipts remain traceable; none silently overrides newer owner decisions.
