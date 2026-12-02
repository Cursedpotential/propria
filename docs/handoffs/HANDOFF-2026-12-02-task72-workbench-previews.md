# Handoff 2026-12-02 — TASK-72 Workbench frontend previews

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

## Status

- TASK-72 preview code is on main. See the [browser receipt and screenshots](../receipts/2026-12-02-task72-workbench-previews/README.md) for the verified desktop and narrow journeys.
- **RULINGS.** Workbench displays use the [one Platform API](../specifications/PRP-002_System_Architecture.md#1-architecture-in-one-view). Codex owns the views. Claude owns the API. Owner clicks govern decision submission. This increment is disconnected.
- **DEAD / PIVOTED.** See the [current register](../DEAD-PIVOTED.md). The P3 preview has no dependency on the retired Brain direction.
- **UNCOMMITTED.** No frontend slice remains in the workspace checkout. The unrelated A2A state remained outside the commits.
- **BLOCKED ON OWNER.** Sources layout choice remains open. The prototype leaves held-candidate storage approval and later device-holder review with their existing owners.

## Resume

1. Show the two Sources layouts in the receipt to Matt on the same data and follow his selection.
2. Re-read the served Platform OpenAPI and reconcile its schemas with the [frontend mapping](../../modules/Probata/probata/modules/workbench/web/src/lib/platform-workbench-api.ts). [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21) and [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22) carry the specific missing data and operations.
3. Continue through [TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) when live wiring is authorized. [Original lane handoff](HANDOFF-2026-12-02-codex-frontend-lane.md).

Engram conversation `conv_qQkHRpLPqiMUUpyoPV0-8` holds the exact owner request.
