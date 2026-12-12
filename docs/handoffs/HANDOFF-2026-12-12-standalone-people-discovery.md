# Standalone people-discovery workspace

Session: 01a26bdf-26be-7683-a49d-9f688f46533f · 2026-12-12

**Objective.** Audit the standalone tool, native source readback, working identity review and explicit publication before coding. The product audit and proposed operator journeys are in [the planning document](../planning/2026-12-12-standalone-people-discovery.md).

| Handoff item | State |
| --- | --- |
| DEAD | No system retired in this session. |
| PIVOTED | The earlier common Workbench placement is superseded for this tool. [TASK-316](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-316) retains the shared read surfaces. |
| RULINGS | Separate workspace, existing shared MCP host and explicit reviewed publication. See [hosting ruling](https://app.stele-ai.dev/p/propria-bhian/nodes/KNOW-321), [current physical destinations](../../modules/Probata/probata/docs/contracts/analysis-storage-mapping.md) and private Engram conversation `conv_MLNPQ_lVezeW_lsIsW61G` for Matt’s original corrections. |
| UNCOMMITTED | No implementation or deployment made by this lane. The two documents constitute its audit increment. The shared checkout contains unrelated edits. |
| BLOCKED ON OWNER | Working-store placement for the standalone workspace. A dedicated database on the existing SurrealDB instance is proposed. The persistent embedded alternative uses the existing MCP host. No database creation was performed. |

**Evidence.** [TASK-323](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-323) records discovery. The existing Linode MCP runtime has three configured servers and the people-discovery tool was absent. The devbox reached the host and the signed-out Studio API catalogue. This did not exercise an operator workflow.

**Resume.** After the working-store decision, use [TASK-324](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-324) for a selected source, a saved note and an exact native-reader round trip through the real MCP App. Then [TASK-325](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-325) verifies reversible working decisions. [TASK-326](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-326) tracks the dedicated reviewed publication adapter with the existing Reference and Analysis owners. The source and common Workbench lanes keep their existing assignments.
