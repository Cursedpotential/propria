### D-16 — Completion receipt

**Status: RESOLVED contract, deployed shape VERIFY**

A completed-artifact reference may be created only when the restricted synchronizer verifies a canonical external receipt containing or resolving to:

- Owner-attributable authorization.
- Original-source identity.
- Exact promoted scope.
- Formal hash results required by the deployed workflow.
- Preservation/custody receipt required by the deployed workflow.
- Evidence/artifact identity.
- Completed workflow state.
- Completion time.
- Workflow and policy versions.
- Active, superseded, or revoked state.

Pending, failed, cancelled, stale, incomplete, mismatched, or revoked workflows cannot produce an active completed designation.

The existing audit describes a target promotion design requiring owner authorization, reopening retained originals, independent hash recomputation, mismatch failure, atomic identity/custody/outbox finalization, reverification, revocation, and agent proposal-only access; it also reports that live conformance and several implementation components remained unverified or incomplete.[^1]

