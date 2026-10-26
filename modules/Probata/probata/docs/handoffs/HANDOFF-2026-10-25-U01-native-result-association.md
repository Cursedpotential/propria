# U01 native retained-result association — 25 October 2026

Byline: Codex · GPT-6 · U01 `01a157d2-5171-7b52-87b0-ff6f6f19991c`. Coordinator `01a13a49-2627-7e40-809e-7d71d43177b6` selected the minimal repository/private-worker enforcement branch and retains independent acceptance, shared integration and release.

Source commit: `0c5231bc6aa1a56e7c89c5aa4245ae1f4dcaf4b6`, branch `codex/wb-workflow-contracts-continuation-20261023`, worktree `E:/AI_Workspace/Projects/Propria/_worktrees/wb-workflow-contracts-continuation-20261023`. This extends parent-accepted native producer source `5f6f4544055d456513fe5856962155a561b951d9`, proof `2460706d0712171a8dd326f290939508f2307468`, and indexing receipt `bd7556558be82120f91a0520cb603eb42d8ae87b`.

## Implemented behavior and trust boundary

The same `ContextCollectionRegistry.RegisterResult` and `ResolveResult` now accept an explicitly typed optional native branch in the existing `context_review.collection_result` row. There is no migration, new table, new login/grant or native SQL shape guard. Existing PostgreSQL RLS, exact collection-revision FK, size constraints and append-only result privileges remain. Native semantic enforcement is performed by the private worker and repository; this receipt does not claim that a direct SQL writer is constrained to valid native bindings.

`ResultBinding.Native` is appended with `omitempty`; all prior fields retain their JSON names/order. `ValidateRegisteredResult` alone dispatches `retained-native-semantica/v1`. The existing `ValidateResult` and graph Activity remain unchanged and still refuse native members. A native profile without its typed branch is rejected. Native registration requires an all-native subset of the saved collection, although that collection may also contain documents. Each member preserves the actual issued UnitID, quoted revision, observation digest and existing original contributor UUID/receipt/locator/digest metadata. No fake document or singular source UUID is minted or selected.

Native metadata contains only typed references to `/request`, `/support` and `/coverage` in the same external result, plus actual producer configuration/runtime fields. Existing result fields retain the exact profile, external URI, raw SHA-256, byte length, content version equal to raw SHA, extractor/version, producer application revision, request ID and collection revision. Native result-level `Generation` and legacy `SupportRef` are empty. Full observations, native mappings, source bodies, candidate families, support quotations and coverage outcomes remain external; they are not copied into result metadata.

`nativeextraction.Worker.Register` is an unregistered worker method. It reuses the same authority resolver as `Run`, calls the unchanged real producer, independently inspects actual persisted bytes, builds the typed binding, then calls the existing repository. `Run` keeps its existing output and publication-only behavior. `VerifyRegistered` first resolves exact registered metadata, re-resolves source authority, independently opens the pinned bytes and compares the recovered producer/binding metadata; it never publishes or extracts. Missing or corrupt files make verification fail while the SQL association remains.

The new private `native_semantica_result` inspector calls the existing native authority validator, native inspector/portable/component openers and `_open_units`; compares every issued observation and all originals; calls `read_exact` on the expected operation path; parses those same pinned bytes; applies `_binding` and the native semantic validator; and compares canonical serialization, request/scope/collection/selectors/support, receipt, installed producer revision/runtime and real worker extractor/configuration values. Its protocol emits metadata or a fixed error only. A returned producer receipt, caller URI, syntactic UUID or body is not registration authority.

All workflow/catalog preflight reads finish before a write transaction is held. In one existing `beginCollection` transaction, registration reopens the exact collection snapshot and relational native bindings, requires every exact selected member, rechecks the native revisions and every original's actual successful registration/catalog coordinates, and requires a single exact master/manifest pin group. These checks also run on replay. Native `ResolveResult` rechecks the exact snapshot/subset/native/original SQL authority within its read transaction. No pool acquisition or external workflow call is nested inside that result transaction. Current original workflow/file state is checked outside SQL and is not locked atomically by PostgreSQL.

## Persistence, rollback and acknowledgment

External immutable publication happens **before** SQL registration. A SQL failure leaves the unassociated artifact intact. Retry reopens the same artifact and attempts the same metadata insert; it does not delete or rewrite the artifact. PostgreSQL insertion still uses the existing result key `SHA256(result_ref + NUL + result_version)`, `ON CONFLICT DO NOTHING`, exact stored-binding readback and comparison. A changed same-key binding conflicts. The key is scoped to collection revision; no new global RequestID uniqueness guarantee is introduced.

A failure returned after a real commit remains an unknown acknowledgment until exact cold readback or an idempotent retry confirms the row. There is no atomic filesystem-plus-PostgreSQL transaction. Advancing the collection head does not silently move an association away from its historical revision.

## Final verification

The final committed-source run used owned ovh-files devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, runner `/home/kasm-user/wb-u01-collections-20261024`, and separate PostgreSQL 18.1 fixture container `u01-pg-collections-20261024`. Native database: `u01_native_1792924859252612539`. All fixtures, original/corrupt test files, triggers and prior logs are retained. Controlled fixture triggers were disabled after their fault assertions, not deleted. Workflow progress and B2 catalog placement remain synthetic; source exports are synthetic. No production database, canonical case mutation, paid provider or desktop browser was used.

**110 Python tests passed.** The new inspector checks actual source/result opening with extraction disabled, exact repeat inspection, metadata-only output, and refusals for changed digest, size, version, profile, pointer, path, absent/corrupt bytes, producer application/config/extractor identity, request, member subset, original and actor scope. Re-fingerprinted forged producer bundles are still refused. Existing native producer, accepted U13, result writer and lost-ack tests remain in the run.

**Ten Go top-level tests passed under the race detector, plus three named native integration subtests** (13 named passes including subtests). The new `NativeResultRegistration` subtest uses a pool capped at one connection and two actual issued native units sharing the same exact manifest, each retaining two original contributors. It proves:

- Actual producer publication, real SQL insertion, independent stored JSON readback, new registry instance lookup and actual external-byte verification.
- An **AFTER INSERT** trigger raises after the real row insert: SQL rolls back, the external artifact survives unchanged, and retry registers it successfully.
- A transaction wrapper calls the **real successful Commit first**, then returns an injected error: the API reports unavailable, cold readback proves the committed row, and retry retains one identical association.
- Two concurrent actual producer/registration operations for the same request converge on one row; a changed same-key binding conflicts.
- Wrong actor, case, Dev, revision, unknown member and forged returned reference/digest/length/version/pointer refuse without another row.
- The second original's actual registration metadata is changed after preflight but before transaction start: the same-transaction recheck refuses. Replay and cold lookup also refuse while that original is reassociated. Exact fixture metadata is restored afterwards.
- Corrupted relational contributor metadata, missing result bytes and tampered bytes refuse. Original and corrupt file bytes are retained separately; restored originals still match their original hash.
- A later document-only collection revision does not invalidate the historical exact association or permit rebinding it to the new revision. Stored result metadata contains none of the checked body/support/candidate sentinels. The original graph validator still refuses the native result.

The starter package compiles with no matching tests. Ruff E/F checks pass for the new inspector and tests; `git diff --check` passes. Go is **1.27.1**, not the parent's release toolchain **1.26.9**; release compatibility is not certified by this run.

## Actual readbacks and exact source proof

The adjacent `u01-native-association-20261025/` evidence includes three exact persisted external JSON results (rollback/retry, lost acknowledgment and identical race), the compact binding/receipt saved during the test, and a separate PostgreSQL readback of all three rows. `association-readback.json` and `result-byte-manifest.json` pin raw bytes and identify their source. Independent post-test checks match every result SHA/size/version/key, collection revision, issued member, contributor and section reference to the actual stored JSON and external bytes. These are actual synthetic run outputs, not recreated examples.

All **4,420 enumerated repository inputs**, all **76 archive members**, and all **89 repository files opened/imported in the final Python run** match raw Git source with zero mismatches. `verification.json` extends the preserved native-producer receipt with 12 changed/new source rows. `local-worktree-qualification.json` separately records **31 local CRLF-only differences**; the VPS/archive proof compares exact raw Git bytes without normalization.

The actual Python 3.12.3 dependency boundary is preserved in complete compressed manifests: pytest has 51 distributions, 6,798 installed files and 646 loaded module files; the native environment has 21 distributions and 1,279 installed files. Native-environment loaded-module entries describe the capture process, not every module executed by the producer. No host-OS/all-I/O attestation is claimed. The prior writer used by the legacy byte comparison remains pinned separately. `association-readback.json` confirms the producer, writer and Semantica worker/contracts are byte-identical to accepted source `5f6f4544055d456513fe5856962155a561b951d9`; the complete eight-file U13 MIT/provenance port also remains exact.

## Remaining integration and publication

This increment supplies optional native association and exact cold verification through the private worker/repository path. It does not register an Activity, shared route/provider/profile, HTTP/UI/startup integration, graph/element authority, U10 artifact authority or deployment. U12/U14 and the real native producer/U13/writer output remain unchanged. The parent retains all release decisions and independent acceptance. No push, merge, deployment or new agent occurred.

Governed Docstore related retrieval returned HTTP 403. The governed write attempt and distinct MEMSearch/Engram write/readback/indexing outcomes are recorded in `publication.json`. Failed Docstore publication remains outstanding; local commits do not imply hosted storage or indexing.
