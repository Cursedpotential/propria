# Container Studio — adoption, manifests and placement contract

Read [source management](../../../docs/specifications/source-management.md) and the shared PRP-002/003 only for relevant scope. This is a current working contract, not new DDL or deployment authorization.

## Identity and membership

A candidate container is a proposed logical grouping of related representations and dependencies. An approved container receives the existing deterministic container identity; package IDs, membership revision, original member occurrences and stored destination home use existing Studio contracts. Do not create parallel container/unit IDs or an independent catalog. A package is a whole file or an intact interdependent file/directory set, not an arbitrary subset of records in an original file. Record/ZIP-entry pointers belong to later source inspection/processing rather than newly proposed physical membership.

Keep inventory, candidate package/relationship, owner selection, approved membership, placement and processing distinct. Preserve original archive, extracted copies and equivalent representations as separately attributable occurrences. Candidate confidence, integrity and completeness are separate; unresolved, malformed, unreadable and not-inspected items remain visible. No identical-account or content assumption from a path/size/name.

## Candidate and approval flow

1. Use Holdings for external discovery and access. Enumerate only within requested scope; preserve incomplete listing/read status. Use bounded detector signatures, native format registry and safe structural hints. Return candidate groups and evidence; never parse/normalize full message bodies, generate chunks or split original bytes at detection.
2. Preview proposed members, dependencies, original paths, destination, counts/limits and conflicts. Owner reshapes candidates and checks the exact selected rows. Unticked rows are excluded from the proposed selection, not deleted or expanded into additional work. Preserve dependent groups; reject an invalid partial preservation boundary rather than silently drop required files.
3. Approve container creation or membership through existing Studio proposal endpoints. Bind exact selected members, expected revision, stable request and plan digest, authenticated actor and scope. One approval must not be converted into redundant approval layers. Preserve disposition/history and idempotency; no automatic approval from detection or agent recommendation.
4. Execute one approved placement through the existing workflow and reserved plan. Use the stored home and approved provider. Validate source/version and destination collisions, verify destination identity and integrity according to the approved transfer policy, retain original location/occurrence and transfer receipt. Fail explicitly and recover/retry safely; do not mark success with absent members or an unverified destination. No unrelated deletion.
5. Process selected adopted packages separately via existing PackageProcessWorkflow, then source-specific review and results. No extraction as a side effect of merely connecting, previewing or adopting a container.

## Nested recognition and preservation

Recognize nested and partial structures through bounded markers and manifests. Preserve the evidence, recognizer version, confidence, completeness and discovery limits independently; a name or first matching marker does not prove a whole export. Continue bounded nested recognition in traversable directory trees after the first matching marker, retaining observed descendants and their ancestors within the inspected scope. The established provisional Takeout boundary suppresses unrelated recursive detectors until explicitly reclassified; any other intentional suppression requires an applicable approved boundary. Report limits rather than claiming inner structures were completely inspected. Whole archive files remain physically intact.

Keep physical containment acyclic and distinguish it from overlapping logical membership and external references. Preserve or derive all observed ancestors within the inspected scope and the selected candidate's dependent members. Recovered repository pointers, submodules, worktrees and symlinks require scoped path validation; do not execute recovered code or hooks to recognize them.

Show why dependent and hidden members are included in an approved selection. Resolve the exact scope against its pinned membership and expected revision. Owners can revise a proposal within the whole-file and dependency rules; they cannot accidentally split original bytes by editing a logical group. Plan placement over the approved dependency closure so nested selections do not schedule a second transfer of the same approved member.

Membership/plan digests bind the approved selection. They do not by themselves prove source-byte or whole-package equality. Reuse existing original-file integrity assertions where applicable; do not hash every record or impose exhaustive detection-stage hashing. A complete package comparison must account for all relative paths, compatible verified content and explicit missing/unreadable members. Equal bytes in a different directory structure remain a distinct packaging relationship.

## Destination and manifests

The current package-folder contract is one approved package directory under the container home, with the original file or original package directory inside it under its original name. Generated .propria metadata is alongside that original file/directory, not a replacement for original contents. Do not recreate scan ancestors, compressed/uncompressed categories or unrelated nesting. Use the single existing container_path / placement_preview path computation; validate relative paths, source boundaries and collisions. Resolve destination conflicts through an explicit scoped rename/decision.

Manifests identify container/package, approved membership revision and whole-file members, source URI/version/original path, roles, source occurrences, dependencies, placement state/receipt, completeness and unresolved linkage. Verification receipts do not prove evidentiary admission. Keep generated sidecars separate from source trees; preserve source structure and exact original bytes. Use existing manifest writers and schema, not another independently maintained manifest definition.

## Actor-private Workbench workspace

The November 28 owner decision selects existing Studio placement receipts as the authority for preparing a Workbench workspace for an already-adopted package. Use the existing scoped Proffer workspace identity and actor isolation. For a complete placement on one finalized plan, resolve the current adopted membership and frozen plan/revision/digest, distinct publication and relocation audit IDs, current pointers, and exact provider version and size before preparing or reopening pointers. Record the saved Studio plan as `studio_receipt_ref` with its underlying receipt identities. Do not substitute an absent legacy PostgreSQL placement table or a newly minted receipt for this authority.

Preserve exact source-occurrence and relocated-original pins, retained source history and member-relative paths. Prepare and reopen must return the same authorized manifest and member pointers for the same receipt; retries cannot move a package or start processing implicitly. PostgreSQL continues to own operational state and receipts and Temporal execution history. The Workbench action retains actor authorization and frozen selection. The Proffer workspace Activity uses its existing scoped identity and preserves idempotent projection; placement approval and its distinct worker callbacks keep their own authorization.

The [recorded workspace acceptance](../../../../../docs/handoffs/HANDOFF-2026-11-28-modularity-unified-api.md#studio-workbench-workspace-acceptance) covers one complete finalized, source-retained revision-2 package, followed by repeat prepare/reopen and exact original range read. It does not establish mixed-plan, partial-placement or arbitrary package acceptance. See the [dated audit disposition](../../../../../docs/receipts/2026-11-28-three-audit-reconciliation.md) for evidence and remaining work.

## Existing implementation and acceptance

- [membership API](../../src/propria_containerkit/membership_api.py): container and package proposals, enumerations, approval/rejection, home, listing, membership revision bundles, processing queue. Preserve authenticated owner/worker authorization.
- [membership implementation](../../src/propria_containerkit/membership.py): member_key, container_path, placement_preview and preservation of relocated member history; reconcile actual membership persistence with Platform index.
- [manifest writer](../../src/propria_containerkit/manifest.py), [placement implementation](../../src/propria_containerkit/placement.py), [detectors](../../src/propria_containerkit/detectors/): current owning source and exact executable schema. Current paths are not evidence of deployment.
- Platform mounts the kit at /api/studio and registers worker listing/input/document, approval and placement adapters. Use current API registration, not a second application. A real worker process boundary remains authenticated; avoid same-process HTTP relays.

Acceptance (TASK-20 with TASK-19/27): adopted representative native dependency package; deterministic identity/revision; exact preview versus persisted approved membership; checked/unchecked selection; no split bytes; dependency closure; collision and failure handling; one verified placement and idempotent retry; preserved original occurrence, attachment and source pointers; actual process starts only when requested and results trace to exact package/source version. Test on VPS. Exact schema fields and live ownership are still to be verified, not silently changed.
