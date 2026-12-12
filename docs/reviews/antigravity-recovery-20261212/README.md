# Antigravity work recovery — December 12, 2026

Session: Codex `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

The owner directed recovery of Antigravity's existing assignments and uncommitted work, continuation of its active task, and commits of completed work. No new worktree, branch, replacement plan, service or processing pipeline is authorized by this recovery record.

## Recovered frontier

| Existing record | Observed state | Recovery action |
| --- | --- | --- |
| [DOC-320](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-320), [TASK-309](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-309) | Completed source and full gates; exact `355533790` deployed through Coolify; final 20-step real browser acceptance passed with zero HTTP/JS failures or writes | Close T1 and resume preserved T2. [Full acceptance receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task309-acceptance.md) supersedes the initial failed-gate frontier while preserving earlier attempts. |
| [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310) | Shared scoped connections, SDK, precision and generated HTTP contracts deployed; reviewed schema rollout completed and all 18 canonical definitions fully read back; final 23-step production check and three actual JSON validations pass; strict database generation blocked by current native tool | [Connection receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task310-connection.md), [schema receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task310-schema.md), [final API receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task310-openapi.md), and [type-generation blocker](T2-TYPEGEN-BLOCKER.md). Keep T2 open and downstream dependency edges intact. |
| TASK-311 through TASK-318 | Existing ordered downstream tickets remain open and depend on preceding work | Preserve their sequence; do not start parallel replacement work. |
| [DOC-319](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319) | Controller cutover phases recorded complete; auth/gateway phase 4 in progress. Local YAML and DCR code prepared, with no corresponding Hetzner auth containers at recovery readback | Preserve these files and the existing frontier. No controller recreation, DNS cutover or auth migration by this recovery. |

The original uncommitted [reconciliation plan](../../planning/2026-12-12-workbench-api-analysis-reconciliation.md) matches DOC-320. The older Antigravity-local plan is discovery evidence, not a replacement authority.

## Independent reports

- [T1 source and implementation review](T1-REVIEW.md): `recover_t1`, GPT-6.2-Sol; source audit followed by bounded repair of the existing frontend patch.
- [T2 source review](T2-REVIEW.md): `recover_t2`, GPT-6.2-Sol; read-only schema, SDK and caller audit.
- [Checkout and infrastructure inventory](INVENTORY.md): `recovery_inventory`, GPT-6-Luna; read-only existing-worktree, Antigravity-note and Hetzner inventory.
- [Full-gate Group A](T1-CHECKS-A.md) and [Group B](T1-CHECKS-B.md): individual reconciliation and reciprocal independent review of the 23 failing source checks.
- [Reader and placement boundaries](STORAGE-READER-BOUNDARIES.md): `recover_t1`; existing Context/native reader correction and verified-copy placement seams.
- [Linode recovery analysis](STORAGE-LINODE-RECOVERY.md): `recover_t2`; live provider readiness, backup manifests and complete bounded metadata searches.
- [Exact local source recovery](STORAGE-SOURCE-RECOVERY.md): `recovery_inventory`; byte-matching local original and scoped Drive/local inventory. Parent [execution receipt](../../receipts/2026-12-12-operational-storage-recovery.md) records subsequent copy, version-qualified readback and native deployed Cell read.
- [T2 schema preparation](T2-SCHEMA-PREPARATION.md) and [independent review](T2-SCHEMA-REVIEW.md): source/seed lineage, the rejected source-kind enum and its corrected pass-through contract, exact controlled artifacts and review boundary.
- [Strict type-generation investigation](T2-TYPEGEN-BLOCKER.md): `recover_t1`; actual strict failures, eight shared types, exact current upstream code and absence of a supported native workaround.
- [Type-generation decision recall](T2-TYPEGEN-RECALL.md): `recovery_inventory`; existing approved native generator direction and bounded local donor inventory.
- [Captured OpenAPI input](T2-OPENAPI-INPUT.md) and [generated-source review](T2-OPENAPI-REVIEW.md): `recover_t1`; existing official API generation from actual deployed metadata, independent keyed comparison and retained contract boundaries. [Parent execution receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task310-openapi.md).
- [Bridge availability](BRIDGE-AVAILABILITY.md): `recovery_inventory`; no live endpoint, exposed message tool or registered Claude peer found. No message delivery claimed.

These reports distinguish source presence, command results and actual deployed acceptance. Verification results and publication references belong to the existing Stele tasks and the session handoff. Private case payloads, credentials and local session artifacts are excluded from Git.
