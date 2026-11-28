# U01 database-only native metadata reader — local source preparation, 2026-10-26

Byline: Codex / GPT-6 / U01. **Source/test preparation is committed at b46e92ed3a220d411f802811655eb919c155fafd. No compiler, Go test suite, VPS check, SQL verification, indexing or deployment has run for this revision.** The accepted previous build and compatibility evidence remains attributed to752308/e11ab68 and is not proof of this new composition.

Authority: complete parent dispatch/U01-METADATA-ONLY-READER-SCOPE-20261026.md and governed document:m2q4u7suzdjymjacn9af, read before edits. The full reviewed design was checked at SHA2565a12bc4f2b0d3eac76da45fd997307d4342dd84dba88112eba340cdb65ebad4c. Its proposed seams matched current source; no new store architecture or ownership expansion was needed. Same worktree/branch, no new chat/agent/worktree, no shared dispatch edit.

## Source boundary

Exactly10 engine files changed from accepted delivery2b7d56bceb262fa9cf2f4bed1f8f74c68831aba6:7 production files and3 test files;598 insertions/34 deletions. Paths below are relative to modules/Probata/probata/modules/engine.

- New postgres/context_native_metadata_reader.go: NativeMetadataReader contains one private SourcePlacementDB field and exposes only Read and ResolveNativeResultVersion. NewNativeMetadataReader validates a nonnil DB without opening a connection. It never creates, embeds, returns or converts to NativeReviewStore or ContextCollectionRegistry.
- postgres/context_native_result_read.go: the historical result query/decode/identity/snapshot/verification body moves to private resolveNativeResultVersionTx. The original receiver retains selector validation before its db/native dependency guard, original transaction admission and rollback.
- postgres/context_collection_native_results.go and context_collection_native.go: existing guarded receiver methods retain their native checks. Their verification bodies are shared through private transaction-only helpers with no workflow/root access, verifier injection, skip flags or additional pool acquisition.
- postgres/context_collection_registry.go: beginCollection keeps its existing scope validation, canonical write admission and option selection in the original order. Private beginScopedCollectionTx accepts the already admitted DB/scope/options and executes the unchanged dedicated-role SELECT, transaction-local actor/matter/court settings, timeouts and failure rollback. The new reader validates scope itself and requests only READ ONLY REPEATABLE READ.
- temporal/cmd/starter/context_native_read_composition.go: the new reader supplies both existing HTTP read interfaces. Fresh CaseIdentityStore, token validation, explicit flag behavior and exact native route prefixes remain. Only the unused Temporal/extraction-root construction is removed from this mount.
- temporal/cmd/starter/main.go: precisely one call changes by removing obsolete client/task-queue arguments; all other startup/routes remain identical.
- New postgres/context_native_metadata_reader_test.go plus the two existing native-read composition/compatibility companions prepare focused coverage described below.

NativeMetadataReader.Read preserves the old unit path's dependency-before-selector ordering and calls unchanged beginSourceUnits/readNativeSnapshot. Its unit snapshot validates observations and exact ordered contributors; it does not claim fresh original registration, workflow, filesystem or byte verification. ResolveNativeResultVersion preserves selector-before-dependency ordering, then checks scope and opens one RO/RR transaction. Its registered-result path still validates the exact collection revision/subset/pin group, persisted originals and independent SQL catalog readback on that same transaction.

New reader source3281B/SHA25624130e697a1a83577d547b0ffc1a3f709f512300963231389258389da0d61b40. Dedicated test source21447B/SHA2563f3430b41dc9c0a462ae92a1681e32f39042897f4a033d5d6752d8de2688a078. The complete10-file raw Git blob/byte/SHA256 inventory is SOURCE-IDENTITIES.json beside this handoff's proof.

## What local inspection established

Gofmt parsed/formatted the explicit owned files; git diff --check passed. This is syntax/format inspection, not type checking, compilation or test execution.

The preserved source-check script compared the local source against2b7d56:
- Six protected files are also raw-Git-byte-identical after the source commit: native_review_authority.go, native_review_store.go, context_collection_units.go, runtimeapi/context_native_reads.go, go.mod and go.sum.
- Eleven existing constructor/mutator/snapshot function bodies compare exactly after ordinary line-ending normalization, including NewMixedContextCollectionRegistry/NewMixedCollectionMembership, ResolveMembers, original workflow checks, Append and collection Read. There is no dependency/vendor/schema/worker/Python/configuration change anywhere in the committed delta.
- All four extracted transaction/verification bodies match their original bodies exactly after the explicitly recorded receiver-call substitutions and the helper-local zero-value declaration. SQL, JSON bounds, profiles/keys, member loops, pin comparison, registration/catalog checks and error returns are preserved.
- main.go matches the baseline after only the exact native-mount argument removal. The new reader has no root or workflow field and no writer method. Positive compile-time assertions against the two existing runtimeapi reader interfaces are prepared in composition, not claimed executed.

SOURCE-CHECKS.json records the exact comparisons and distinction between working-copy line endings and raw Git byte identity. SOURCE.diff is the complete source delta. New production functions/types carry their doc comments with inputs, outputs, effects and intended use; no handwritten replacement registry/catalog was introduced.

## Prepared tests, not executed

Five new postgres parent tests contain26 table subcases plus direct capability/constructor assertions:

1. TestNativeMetadataCapabilityBoundary: nil DB, nil/zero receiver, original validation/error ordering, lowercase selector syntax and invalid canonical scope before SQL. Explicit negative native-store/collection-registry/membership/result-registration assertions and exactly two exported methods.
2. TestNativeMetadataDoesNotRelaxMutatorConstruction: unchanged rejection of missing workflow, empty/relative root and nil mixed authority. The controlled StatusReader panics if called; no authority success is fabricated.
3. TestNativeMetadataReadAdmission:10 subcases across unit/result reads for denied role, role lookup error, setup error, not-found and cancellation. Records one transaction with RO/RR, exact dedicated-role SQL restrictions, exact transaction-local scope/timeouts, rollback and no commit/DML/DDL. These are controlled boundary checks, not evidence of actual PostgreSQL grants/RLS.
4. TestNativeMetadataResultRejectsCorruptBindings:10 subcases for zero/duplicate rows, malformed/unknown/trailing/oversized JSON, wrong profile/key/collection and missing historical collection. Checks cursor/transaction cleanup without inventing successful original/catalog authority.
5. TestNativeMetadataUnitPreservesContributorOrder:6 subcases for valid historical metadata, malformed observation, omitted/extra/reordered contributors and mismatched registered source. This deliberately does not call original registration/catalog checks, preserving accepted unit-read semantics.

Existing TestNativeReadComposition now explicitly asserts identical handler identity for false/missing flags and retains invalid/enabled-missing-dependency refusals. TestCuratedNativeReadCompatibility retains the real Case/native route, auth, explicit-mode, safe503,404/405, read-only transaction count, legacy fallback and untouched-catalog assertions. Root is unset, no workflow dependency can be passed, and the environment getter fails on any key other than the feature flag. The old dispatch counter is intentionally removed with the impossible workflow parameter; production dependency elimination and method shape replace it, not a permissive fake.

No prepared test has been run. The previous10starter and11runtimeapi passing results remain separate historical inputs, not results for b46e92.

## Next verification plan for parent-owned resource scheduling

First independently review the10-file source inventory, protected equality and helper-body extraction. A later scoped slot must stage exact committed inputs and perform a fresh attributable production build plus focused no-DB test compilation/execution. Suggested focused parents are the five above, the two changed composition companions and the unchanged relevant routing/auth/mode guards. Record actual parent/subtest counts, package compilation failures, skips, exit statuses and resource/process receipts; do not infer results from gofmt or prior binaries.

Before expanding SQL tests, assign the actual same-principal role and an approved existing fixture/schema. Do not silently allocate another database or run fixture DDL. Extend the existing accepted native historical/result integration cases to both the old guarded wrapper and new reader under separately approved test ownership. Required real-SQL matrix still pending:

- Dedicated role membership and rejection of superuser/BYPASSRLS/CREATEDB/CREATEROLE; actual RO/RR, transaction-local scope/timeouts and no scope leakage on reused connections.
- Canonical wrong actor/matter/court visibility; exact historical revision rather than current/latest; no second connection during any selected-original verification.
- Missing/mismatched successful original registration, receipt/workflow/source metadata, changed provider/package/format, unavailable/mismatched independent catalog API, missing/duplicate exact original catalog members.
- Exact collection snapshot subset, unit/revision/digest, pin-group mismatch, every original, omitted/reordered contributor associations and preserved source order.
- Shared-helper regression on existing mutating collections/original-resolution paths with genuine workflow/root dependencies, not partially initialized stores.
- Both metadata GETs preserve compact private-path-free DTOs and safe errors; no POST, enrollment, extraction or status mount is added.

The current synthetic tests intentionally do not establish this SQL authority matrix. Some authority fixtures still require separately scoped test adaptation; they are not falsely listed as prepared or passed.

After source/build/test acceptance, same-principal schema/function/catalog/legitimate-ID preflight, production ABI/image/configuration/rollback and authenticated live acceptance remain parent gates. Removing unused GET dependencies does not establish enrollment readiness or grant access to missing originals.

## Preservation and publication state

All old source commits, stages, manifests, overlays, binaries, caches and failure receipts remain preserved. This task made only local source/test/documentation changes and bounded governed reads. There was no remote mutation, compiler/suite, DB, browser, provider call, configuration/lifecycle/cleanup, merge/push/deployment or indexing.

The parent currently owns the resource slot and explicitly limited this increment to local work. This handoff and exact proof are committed locally and delivered to the parent. Governed publication and memory/index writes for this new revision remain deferred under that local-only/no-index scope; the previous increment's verified publications remain intact.