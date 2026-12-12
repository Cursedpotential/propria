# Antigravity work recovery — December 12, 2026

Session: Codex `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

The owner directed recovery of Antigravity's existing assignments and uncommitted work, continuation of its active task, and commits of completed work. No new worktree, branch, replacement plan, service or processing pipeline is authorized by this recovery record.

## Recovered frontier

| Existing record | Observed state | Recovery action |
| --- | --- | --- |
| [DOC-320](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-320), [TASK-309](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-309) | Recovered patch repaired, source-checked and committed/pushed as `59f8e07c4`; global baseline failures and live acceptance remain | Claim transferred to Codex. Keep the task in progress; source publication does not close its remaining acceptance. See the [receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task309-recovery.md). |
| [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310) | T2 schema/SDK/connection patch present locally and in an existing devbox directory; no completed rollout, type generation or live parity receipt | Preserve the unfinished work. Concrete blockers are in [T2 review](T2-REVIEW.md). Do not describe it as completed or apply another task's SMS rollout. |
| TASK-311 through TASK-318 | Existing ordered downstream tickets remain open and depend on preceding work | Preserve their sequence; do not start parallel replacement work. |
| [DOC-319](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319) | Controller cutover phases recorded complete; auth/gateway phase 4 in progress. Local YAML and DCR code prepared, with no corresponding Hetzner auth containers at recovery readback | Preserve these files and the existing frontier. No controller recreation, DNS cutover or auth migration by this recovery. |

The original uncommitted [reconciliation plan](../../planning/2026-12-12-workbench-api-analysis-reconciliation.md) matches DOC-320. The older Antigravity-local plan is discovery evidence, not a replacement authority.

## Independent reports

- [T1 source and implementation review](T1-REVIEW.md): `recover_t1`, GPT-6.2-Sol; source audit followed by bounded repair of the existing frontend patch.
- [T2 source review](T2-REVIEW.md): `recover_t2`, GPT-6.2-Sol; read-only schema, SDK and caller audit.
- [Checkout and infrastructure inventory](INVENTORY.md): `recovery_inventory`, GPT-6-Luna; read-only existing-worktree, Antigravity-note and Hetzner inventory.

These reports distinguish source presence, command results and actual deployed acceptance. Verification results and publication references belong to the existing Stele tasks and the session handoff. Private case payloads, credentials and local session artifacts are excluded from Git.
