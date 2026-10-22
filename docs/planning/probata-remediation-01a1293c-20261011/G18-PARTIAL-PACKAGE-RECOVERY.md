# G18 — Recover interrupted native package placement safely

October 14, 2026. **Core recovery approach accepted by the owner.** G16 is accepted: original intact, independently supported search available, and speaker issues fixable from Sources. G17 working material/strategy/adoption was already covered. G18 is the next uncovered gap. This plan dispatches no repair, migration, provider mutation or deployment.

## Gap and verified status

**An interrupted package needs recovery of the same operation, not a fresh copy.** A process can stop after some members were uploaded, after a provider write but before its response, or after catalog commit before final readback. Those are different recovery states.

Legacy native retention at baseline 059c8aa5f943f6c186658a12aad1bde5aeb6169f verifies complete receipts but refuses an existing incomplete attempt (E17,E105). It records per-object checkpoint files, yet this path does not reconcile them into resumed partial placement. The refusal protects against duplicate uncertain writes.

Newer shared placement already has CopyMember, VerifyMember, Finalize and Recover at 84adb84257d108ae6029f1093e26ddc9863452d8 (E106,E108). It re-verifies saved versions, preserves member ownership and independently reads catalog completion. Therefore a claim that all recovery is missing would be stale.

Its provider reuses matching operation-token/digest/version metadata and persists write intent before PUT (E107). If intent exists but no matching owned version is visible, it returns uncertain_write. The inspected resolver uses current-key HEAD; it does not establish every historical write outcome.

Native branch 9fe9f8b31af94242dd04aff8d745e04a5b169039 and newer main 5bcca7c1656a2e921421bf8689ceee22d35e460e lack the inspected native retention path. Main also lacks the inspected shared service paths. This is branch-specific source evidence, not proof a replacement is deployed or that no other implementation exists.

**Severity P1.** Owner: shared placement recovery, native source/output retention adapter and Sources. CS03/CS05 own the proposed integration. Current live B2/catalog fault recovery is unverified; no provider test was run here.

## Proposed result in Sources

Sources shows which members are verified, missing, failed or awaiting outcome reconciliation. Keep original placement, output retention, catalog registration and final receipt readback separate. Put detailed version pins and receipts in the existing details drawer.

The owner can inspect a blocked member, compare exact versions, recheck a provider/catalog dependency and resume the recorded operation from Sources. All actions retain the selected package and operation context. Refreshing or switching clients must not allocate a new package or destination.

Example: a ten-member package has seven verified members, two proven unattempted members and one uncertain write. Preserve the seven versions. Resume the two only through their existing plan; investigate the uncertain member before any repeated write.

## Reuse existing recovery rather than another placement engine

1. Bind the operation to the exact stable source unit, native member manifest/revision, source versions and reserved destination. Reject a changed payload under the same operation.
2. Read durable operation and per-member results. Re-verify recorded exact provider versions, content digests/lengths and operation/member ownership before reuse.
3. For an uncertain provider write, reconcile recorded provider results and admissible historical/version metadata against that exact operation. Equal bytes or matching names alone cannot establish ownership.
4. Reuse a verified owned result, resume genuinely unattempted/missing work, or keep an explicit unresolved blocker. An outage or negative current-key lookup is not proof no previous write committed.
5. When required membership and physical verification agree, finalize through the existing catalog transaction and independently read back the receipt. A lost final response resumes readback rather than copying the package again.

Normal execution runs through the Go engine's bounded Temporal Activities. The synchronous Recover sibling is useful for authorized adapters and tests; it does not become a second durable orchestrator. Worker-local scratch cannot be the sole operation authority.

A previously claimed uncertain write can be retried only after an attributable, authorized outcome resolution proves another transfer safe. The exact resolution contract must be reconciled with the existing catalog/provider interfaces. Never clear attempt files, reset write intent or add a force-complete bypass to make retry appear successful.

## Native and historical compatibility

Adapt native retention to the existing shared operation/member contract. Preserve exact v1 manifests, SQL admission/readback, old references, per-object checkpoints and provider version pins. A legacy-to-shared mapping must prove source/member/operation correspondence; do not fabricate a new identity from equal bytes or paths.

Accepted G12 separates original native placement from later analytical/output generations. Recover an already final original by verification/readback; processing failures do not move or re-place it. Recover incomplete derivatives against their own generation and operation, preserving the native source boundary.

An incomplete package cannot claim complete native placement. Independently retained/readable members may remain discoverable/searchable with explicit coverage; do not label that as complete-package analysis. This preserves G15's flexible search boundary and G16's speaker uncertainty handling.

Case Vault v1.2.2 taxonomy and package rules remain the planning authority. The existing G01–G07 implementation batch retains its own frozen package pin and scope; this proposal does not rewrite or expand it. No evidence promotion or new global governance follows.

## Dependencies, migration and rollback

CS02 supplies stable units/member revisions; CS03 supplies shared operations and recovery; CS05 reconciles native retention and exact historical contracts. Sources resolution reuses G06; durable artifact reopening follows G14/G19 contracts. Native integration must be validated on an agreed base before release.

Urgent work: bridge native partial attempts into verified shared recovery and expose truthful same-operation resolution. Later cleanup may improve historical attempt import and bounded version-history tooling. Neither cleanup nor a historical data repair is automatically authorized.

Before any migration, inventory exact legacy operations/member pins and unresolved conflicts without changing sources. Install compatible readers before new writers and preserve in-flight Temporal histories. Reconcile catalog/provider uncertainty before any backfill.

Rollback disables new native recovery admission while preserving compatible readers, all original/provider versions, operation journals and old receipts. Do not delete partial objects or restore files over a newer source. Any provider repair/movement needs separate explicit authorization.

## Planned acceptance

AT24–AT28 verify identical replay, changed intent, concurrency and collisions. AT30 covers partial members, lost checkpoints, foreign equal bytes, hidden versions, outages and missing scratch. AT31 covers catalog commit and final-response failure without recopy.

AT83 connects legacy native attempts to shared recovery. It checks exact old-to-new lineage, operation-owned versions, changed manifests, concurrent clients and an unprovable write outcome. Sources must expose the blocker and preserve original references; success requires one independently read-back final receipt.

All tests are planned, not executed. The actual shared-service source and complete R5 handoff were reviewed; earlier owning-lane tests are historical reports, not rerun here. G18-VERIFICATION.json records branch pins and limits.

## Code evidence

- [Legacy native attempt and object checkpoint handling](https://github.com/Cursedpotential/propria/blob/059c8aa5f943f6c186658a12aad1bde5aeb6169f/modules/Probata/probata/modules/engine/activities/ai_context_package.go#L260-L340) — E105.
- [Shared member copy and verification](https://github.com/Cursedpotential/propria/blob/84adb84257d108ae6029f1093e26ddc9863452d8/modules/Probata/probata/modules/engine/placement/operations.go#L89-L156) — E106.
- [Operation-owned provider copy and uncertain-write refusal](https://github.com/Cursedpotential/propria/blob/84adb84257d108ae6029f1093e26ddc9863452d8/modules/Probata/probata/modules/engine/placementio/provider.go#L121-L212) — E107.
- [Shared finalization and recovery](https://github.com/Cursedpotential/propria/blob/84adb84257d108ae6029f1093e26ddc9863452d8/modules/Probata/probata/modules/engine/placement/operations.go#L159-L213) — E108.

Git objects and line intervals were verified locally. Remote reachability of the isolated placement commit was not independently proved here.

_Byline: Codex · GPT-6 · 2026-10-14. Proposed remediation; no implementation authorization._

## Owner acceptance — 2026-10-15

The owner responded “ok” to the proposed same-operation recovery approach. Preserve verified members, resolve uncertain outcomes before repeat writes, keep physical/catalog/readback status separate and make recovery accessible from Sources. Detailed native adapters and live acceptance remain open. This records design acceptance only; no implementation dispatch or frozen-batch expansion.
