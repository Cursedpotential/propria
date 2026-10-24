# U10 typed artifact/assertion selection — interface inspection

Byline: Codex · GPT-6 · 2026-10-24. Inspection and proposed bounded extension only.
No typed selection implementation, schema, tests, runtime writes or deployment
are claimed. Parent 01a13a49-2627-7e40-809e-7d71d43177b6 coordinates the interface
with U01 and remains sole integration/release owner.

## Actual current contracts

U10 checkout HEAD before this note: `c6a7396a959a591516acbfc10b3e9c93328b5963`.
Paths below are relative to `modules/Probata/probata/` unless stated otherwise.

| Existing surface | Verified behavior | Extension implication |
| --- | --- | --- |
| modules/workbench/api/app/types/bulk_review.py | SourcePin requires UUID source_version_ref, source_ref, scope=source, locator=$. SavedSelection has at most 100 members and a UUID correction revision. ReviewCommand and ReviewState use SourcePin. | No typed ReviewSubject exists in this checkout. Keep the source contract intact; introduce an explicit artifact/assertion subject type. |
| modules/workbench/api/app/service/bulk_review.py | save_selection resolves catalog membership server-side, freezes exclusions, and writes through the Go package correction endpoint. _persist has a 60,000-byte payload ceiling. | Reuse exact replay/frozen membership behavior; do not treat the source catalog query as collection/result authorization. |
| modules/workbench/api/app/repo/bulk_review.py | source/snapshot/overlays are case-scoped source reads. Selection manifests live in context.source_metadata_correction under package:u10:selection:<UUID>. | This is not a collection registry. Typed manifests can reuse the ledger only with an authoritative registered UUID anchor. |
| modules/workbench/api/app/runtime/bulk_review.py | Writes derive actor from request.state. Current selection/state reads use case scope and do not pass actor to the service. | New typed save AND reopen routes must pass the authenticated actor into U01 authorization. Do not copy the source-only read signature. |
| modules/workbench/web/src/lib/bulk-review-client.ts | Source-only types; planners key state by source_version_ref. Per-field revision and stable command IDs preserve independent marks and unknown-result retry. | Do not reuse a source-version map for multiple artifacts/assertions from the same source. Preserve current source mark planners unchanged. |
| modules/engine/postgres/source_package_review.go | PackageReviewSpec requires UUID source version, UUID correction revision, bounded item and reference-only fields. PersistPackageReview checks case scope and writes one correction transaction. | Generic metadata persistence is not actor/collection/result authorization. A typed server boundary must resolve authority before dispatch and on reopen. |
| modules/engine/contextreview/types.go | Subject is PreviewHandle + normalized MessageID. | This is a different legacy human-message review contract, not an artifact identity or AI normalization route. |

## U01 draft inspected, not a pinned implementation

Read the complete U01 collection-authority handoff and the newly visible
`modules/engine/collectionreview/contracts.go` in
`E:/AI_Workspace/Projects/Propria/_worktrees/wb-workflow-contracts-continuation-20261023`.
The contracts directory was untracked at inspection. Source hashes are recorded
in the adjacent receipt; U10 has not edited or copied that implementation.

The actual draft declares:

```go
Registry.ResolveResult(context.Context, Scope, ResultSelection) (ResultBinding, error)
Registry.Read(context.Context, Scope, string, int64) (Snapshot, error)
```

Scope contains operating mode, authenticated actor UID and canonical matter/case.
ResultSelection contains CollectionID, CollectionRevision, ResultRef and
ResultVersion. ResultBinding supplies those plus Profile, SHA256, Bytes,
Generation, SupportRef, extractor/version/tool/request and source/unit Members.
Member.SourceVersionRef is currently a bounded opaque string, not a UUID contract.
No artifact/assertion identity, projection lane/mapping revision or lane-authority
field is present in the inspected ResultBinding.

Collection revisions are currently plain int64 JSON fields in the draft, which
would serialize as JSON numbers. Parent's current wire rule is a canonical
positive decimal string with int64 internally. U10 will consume the final pinned
wire DTO; it must not silently accept floating-point revisions or reuse UUID
correction revisions as collection revisions.

## Proposed minimal U10-owned extension

1. Add a separate TypedReviewSubject/TypedSelection contract alongside SourcePin.
   Browser input selects registered result identity and exact artifact/assertion
   identity. Server output includes authoritative result version/profile/digest,
   generation, original support and exact locator. These output pins are resolved
   and checked, not accepted as authority from browser JSON. Do not synthesize an
   artifact ID or revision from a list position, display text or a source UUID.
2. Add typed selection save/reopen methods to the existing bulk-review surface.
   A request carries stable selection ID, registered collection ID, exact positive
   decimal collection revision, and bounded explicit typed selectors/exclusions.
   At most 100 subjects and the existing payload ceiling remain the initial bound.
   Reject overflow rather than truncate or widen to an entire source/collection.
3. Resolve the actor/canonical-case/collection revision and every registered result
   through U01. Validate each selected member against the exact retained result
   profile and original support. Save only the verified compact manifest and its
   attribution/revision through the existing correction writer if a UUID anchor
   is authorized. Do not register collections or result bindings from this path.
4. Reopen the persisted manifest without rerunning selection discovery. Reauthorize
   the same actor/case and exact collection/result versions, preserve exclusions,
   and explicitly report stale or unavailable bindings. An exact retry reconciles
   the saved request; changed membership/pins with the same request ID conflict.
5. Keep UUID selection/correction revisions distinct from decimal collection
   revisions and profile-owned subject revisions. Keep artifact/assertion identity
   in the client key, not just source_version_ref. No automatic generation or
   source-occurrence migration, evidence promotion, Surreal transfer or U15 working
   interpretation is part of the first typed-selection increment.

Proposed owned paths are the existing five bulk-review files under API types,
repo, service and runtime plus web/src/lib/bulk-review-client.ts; focused tests
remain API tests/test_bulk_review.py and a dedicated client selection contract
test. The repo adapter is only for U10 manifest readback, not registry access.

If U01 exposes an in-process Go resolver rather than an already-authorized HTTP
adapter, add only U10 files `modules/engine/reviewselection/contracts.go`,
`modules/engine/postgres/review_selection.go` and
`modules/engine/runtimeapi/review_selection.go` plus focused tests. The Go boundary
must consume U01 Registry.ResolveResult, never raw browser pins. Parent/U01 wires
the handler and resolver dependency into the shared runtime. This alternative
is conditional on the pinned resolver transport; U10 will not build both paths.
No shared workflow registration or collection registry/schema changes belong to U10.

## Exact interface decisions required from U01 through parent

- Pin the resolver commit, runtime binding/transport and wire DTO. CollectionRevision
  must be a canonical positive decimal string, rejecting zero, signs, leading zeros,
  floats and int64 overflow; internal int64 remains distinct from ledger UUIDs.
- Pin the retained-result profile's exact artifact/assertion identity, revision
  and locator semantics, including how the server validates an element's membership
  and opens its verified result bytes. ResolveResult authorizes a result, but the
  draft alone does not authorize an arbitrary element claimed to be inside it.
- Supply or explicitly guarantee the registered UUID source-version anchor for the
  existing correction ledger. Opaque member source references cannot be cast or
  replaced with invented UUIDs. If a collection has no such anchor, parent must
  assign its approved persistence accommodation before U10 writes a manifest.
- Pin source support and, where applicable, lane/mapping authority. The relayed
  ResultBinding requirement mentions lane; the inspected draft currently omits it.
  U10 must not infer lane from a browser label, extractor name or database default.
- Define exact historical revision access and stale-result behavior on save/reopen,
  including authorization revocation. Neither implicit latest nor a saved receipt
  grants access after authorization is lost.

After these interfaces are pinned, the bounded test proof is actor/case refusal,
wrong collection/revision/result/member refusal, two subjects from one source
remaining distinct, exact inclusion/exclusion, frozen retry, changed-body conflict,
stale version/generation, rollback, no body persistence and separate-process
manifest reopen/source return. Run only focused synthetic API/client and isolated
PG18 tests on the authorized VPS. No real-case writes or broad test run is needed.

This note completes the requested inspection/interface proposal. Implementation
waits for U01's pinned resolver as directed. Parent handles Docstore publication;
the previous related-update403 does not block this independent source inspection.
