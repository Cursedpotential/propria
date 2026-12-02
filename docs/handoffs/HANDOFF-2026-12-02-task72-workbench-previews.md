# Handoff 2026-12-02 — TASK-72 Workbench frontend previews

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

## Status

- TASK-72 preview code is on main. See the [browser receipt and screenshots](../receipts/2026-12-02-task72-workbench-previews/README.md) for the verified desktop and narrow journeys.
- **RULINGS.** Workbench displays use the [one Platform API](../specifications/PRP-002_System_Architecture.md#1-architecture-in-one-view). Codex owns the views. Claude owns the API. Owner clicks govern decision submission. This increment is disconnected.
- **DEAD / PIVOTED.** See the [current register](../DEAD-PIVOTED.md). The P3 preview has no dependency on the retired Brain direction.
- **UNCOMMITTED.** No frontend slice remains in the workspace checkout. The unrelated A2A state remained outside the commits.
- **BLOCKED ON OWNER.** Sources layout is settled. Held-candidate storage approval remains with its existing owner.

## Resume

1. Continue with Concept 02, which Matt selected after comparing both widths. Follow the [Create Cell and Apply sequence](../planning/task72-ui-plan-20261130.md#manual-package-creation).
2. Re-read the served Platform OpenAPI and reconcile its schemas with the [frontend mapping](../../modules/Probata/probata/modules/workbench/web/src/lib/platform-workbench-api.ts). [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21) and [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22) carry the specific missing data and operations.
3. Continue through [TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) when live wiring is authorized. [Original lane handoff](HANDOFF-2026-12-02-codex-frontend-lane.md).

Engram conversation `conv_qQkHRpLPqiMUUpyoPV0-8` holds the exact owner request.

## Live Cell and Package acceptance

Matt authorized the live Create Cell → Apply journey. The Workbench OpenAPI serves Studio reads and internal execution routes. The owner-facing `/v1/cells`, `/v1/cells/{cell_id}/packages`, and `/v1/packages/{package_id}` paths were absent on the 16:10 EST check. [TASK-20 coordination](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20) tracks rollout and the saved occurrence/version lookup required for the acceptance run.

The [expanded Platform OpenAPI](../specifications/platform-api.openapi.yaml) at `210091fe9` defines the current Create and Apply shapes. Workbench commit `4d5bb948f` prepared both request bodies and keeps the request key stable when retrying the same action. Apply starts a Platform operation whose completed receipt identifies the Cell, Package, member versions and `.PACK/` path. The [backend handoff](HANDOFF-2026-12-02-cells-buckets-and-api-contract.md) records the deployment hold and storage-design dependency. Connect the frontend once the owning lane publishes the operations. Verify a new Cell appears selected without losing the draft, then check the Package and its `.PACK/` objects from the committed destination.

The [later Cell ruling](../decisions/2026-12-02-cells-are-surreal-buckets-on-b2.md#cell-route-rulings-1541-1543) adds the Cell description and retry keys, with Apply sending the observed version and expected membership revision. The frontend models the richer receipt. Use the Cell's returned storage path and the saved occurrence, and check the complete receipt and Package readback when the live schema arrives.

The SMS read view uses the published `/v1/sms` operations. The VPS browser opened real backups and a completed stored run from the running Platform API at desktop and narrow widths. The thread scan, owner holder update and production rollout need their own verification. The current package review client uses the published `/v1/review` routes. The redesigned P3 queue, candidates and decisions remain dependent on the expanded contract. [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21) · [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22)

Commit `e6212b3c2` opens a live Platform operation from a stored SMS run. The VPS browser showed the operation at both widths. Commit `76b7bc1f5` prepared the P3 decision controls and receipt display, with a keyboard and error-display check in the preview. Production still lacks the typed P3 read and decision routes.
