# Antigravity recovery handoff

Date: December 12, 2026, America/New_York. Session: Codex `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

Owner request: recover Antigravity's existing work and task frontier, commit completed work, and continue without creating worktrees or duplicating existing work. Exact owner text and replies are indexed in Engram `conv_LohVE7W44Y0_fIoRJ4UBY`; original plan conversation is `conv_SpQjendwAS9iaBrT7ooCE`.

## DEAD

No new system retirement. Existing [DEAD-PIVOTED](../DEAD-PIVOTED.md) remains authoritative.

## PIVOTED

No new architecture or replacement plan. Existing [DOC-320](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-320) and [DOC-319](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319) retain their scope and sequence.

## RULINGS

The owner explicitly directed takeover while Antigravity is out of usage, preservation/reconciliation of existing work, commits of completed pieces, and no new worktrees. Existing task/repository records hold the direction; this handoff introduces no new approval gate or product requirement.

## Evidenced state

- `cda5d29bf`: recovered approved reconciliation plan and all three independent reports committed/pushed. [Recovery record](../reviews/antigravity-recovery-20261212/README.md).
- `59f8e07c4`: repaired eight T1 source files plus its existing smoke contract and scoped receipt committed/pushed. All nine checked-source SHA-256 values matched workstation bytes. Current-source Workbench build, Storybook, owned formatting, scoped lint and four new contract checks pass. [T1 receipt](../../modules/Probata/probata/docs/receipts/2026-12-12-task309-recovery.md).
- Full source smoke has exactly the same 23 failing test names before and after T1, with four additional passing T1 checks. Full lint has 13 formatting errors in three unchanged files; full format names four unchanged files. Findings are linked to existing TASK-305. Failed OOM/heap-limited command attempts are preserved alongside successful checks.
- TASK-309 was transferred from Antigravity's generic hosted-mcp claim to Codex under the explicit takeover instruction. It stays in progress. No production deployment or rendered acceptance was performed by this recovery.
- No new branch, worktree, runtime stack, database, DDL apply, source processing or owner review decision. All seven other registered worktrees were clean at inventory.

## UNCOMMITTED

The current main checkout still holds the partial TASK-310 SDK/helper/schema/seed/test work, its existing SMS/Cell callers and projection changes, and DOC-319's DCR/Hetzner configs. Separately owned ELT, root agent/session artifacts, Think graph and December 8 SMS snapshots were preserved. Exact source groups and blockers are in the [T2 review](../reviews/antigravity-recovery-20261212/T2-REVIEW.md) and [inventory](../reviews/antigravity-recovery-20261212/INVENTORY.md). Do not broadly stage these or describe them as completed.

## BLOCKED ON OWNER

No unanswered owner question blocks the completed recovery/publication. TASK-309's remaining global checks and actual deployed acceptance are not waived. TASK-310 requires reconciling its exact contract, runtime and retained-data issues before a controlled rollout; do not infer permission for a test-only instance or destructive data repair from its stale throwaway-instance criterion.

## Exact resumption point

1. Continue existing TASK-309 acceptance: resolve/coordinate the recorded shared lint/format and preexisting smoke failures, then use the normal release and actual VPS browser journey. Keep source-tested, deployed and live-accepted separate.
2. Continue TASK-310's preserved implementation through its existing task directory and tooling, after the preceding task's acceptance is accounted for. Correct caller credential scope, actual runtime SDK pins/result semantics, candidate source attribution, exact disposition event and seed/ref mapping. Reconcile a forward rollout, type generation and live readback; exclude TASK-21's separately owned SMS migration.
3. Preserve TASK-311..318 blocking edges and sequence. Do not begin a new pipeline or redesign.
4. DOC-319 independently resumes at prepared phase 4 (auth/gateway). Fresh Hetzner inventory had no auth-pg, Dragonfly or Logto containers. Do not restart the completed controller-cutover phases or treat local compose files as deployed services.

Existing execution resources: Linode `100.124.0.81`, container `propria-devbox-devbox-1`, checkout `/home/kasm-user/work/Propria`, T2 directory `/home/kasm-user/work/task310-t2`, and retained `/home/kasm-user/work/task309-*.log`/`*.exit` evidence. The T2 binary there identifies as SurrealKit `1.0.0-rc.3` and exposes rollout/typegen/compile. The dedicated Coolify connector returned an internal error; the already-configured `coolify --context hetzner` CLI verified the actual existing Platform app. No credential values are recorded here.
