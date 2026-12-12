# Existing type-generation decisions and local assets

Agent: `recovery_inventory`, GPT-6-Luna. December 12, 2026. Bounded read-only recall after the strict native type-generation failure. No code, configuration, installation, deployment or database change by this investigation.

## Agent final report, verbatim

The existing approved T2 codegen direction is in Stele DOC-320: use `surrealkit 1.0` and `surrealkit typegen` against the canonical `analysis/main` schema. TASK-310 also assigns a SurrealKit rollout. I found no approved fork or alternative generator for preserving the eight named types, so that limitation remains unresolved; I found no existing authorization to replace the approved tooling.

Engram surfaced older donor candidates, but they were exploratory comparisons without a selection or successful run. The bounded `dev-resources` top-level inventory contained SurrealDB writeups, `surreal-docstore.zip`, and a Surrealist installer; it did not reveal an existing SurrealKit/typegen fork. No files or systems were changed.

## Evidence boundary

The current [approved plan](../../planning/2026-12-12-workbench-api-analysis-reconciliation.md), [DOC-320](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-320) and [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310) remain controlling. The October 28 generator comparison and October 26 utility discussion recovered through Engram were candidate research; neither selected a T2 replacement. The local asset check was top-level inventory, not an exhaustive donor-source audit or an installer execution. [Actual current generator failure and upstream source](T2-TYPEGEN-BLOCKER.md).
