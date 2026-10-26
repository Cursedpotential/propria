# U01 native extraction: proposed assembly and HTTP contract

Byline: Codex · GPT-6 · 2026-10-26. Status: **PROPOSED — parent review required before implementation or runtime work.**

## Scope and verified baseline

This is a concrete design handoff, not a build, deployment, import-runtime attestation or live acceptance receipt. This increment performed local source reads, a 40-file identity comparison and documentation preparation only. No tests, builds, container commands, provider calls, remote private-environment reads, database writes, real Temporal namespace calls or source/corpus mutations were performed. Context_Files and the held seven documents remain outside this work.

Parent source map: E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261026/u01-assembly-map/ASSEMBLY-MAP.md, SHA256 2aadcc0ee6dd148f8fe32a8afd1660716112ce5798d556392342c63a527333d7. Its SOURCE-IDENTITIES.json SHA256 is 9dce0574457612fb060032e12ff00578b5fc2b43407024dc7ee7cfeb19b375cd. All 40 listed U01 working files were present and their SHA256 values matched the captured u01_working_file values on this readback. The complete map and HEAD-READBACK-ADDENDUM.md were read.

Source baseline: 63b27bf528a9a9207ccfba63b0ec132bb66f1be6; documentation HEAD before this proposal: 1678da7844bdc0d7e45ac76528238dd47bb1b4cb. Shared-root assembly reference: 4f032cfcce31f40d59d614cfba54b88c2d75fd8a. Workbench release 7f6bb498905c26709134bcefeaffb0031e73c152 lacks the consolidated-worker assembly and cannot attest this Go worker. The map proves selected source identities, not production image contents.

The corrected implementation receipt is document:6xsgnzlynn2nwde7dq0h, read back active through governed Docstore. Its source handoff raw SHA256 is 4bee39272269e5ad0d90c24c7829a5f7fe8d403c912ecd70ae2cde0e7f9d4cb4. Earlier validation included 110 Python passes and 52 named Go PASS markers, with 16 named Go SKIP markers (three top-level and thirteen children); those skipped retained-fixture/repair checks remain unproven. No validation is being repeated or broadened here.

All source paths below are relative to modules/Probata/probata/ in the owned worktree E:/AI_Workspace/Projects/Propria/_worktrees/wb-workflow-contracts-continuation-20261023. Symbols are precise source locators at the baseline above.

## Existing boundaries and exact siblings

| Existing source / symbol | Actual role | Proposed reuse or restriction |
|---|---|---|
| modules/engine/runtimeapi/context_collections.go, ContextCollectionsHTTPHandler.scope | Authentik actor plus fresh CaseIdentity scope and explicit mode | Reuse this scope derivation, never body actor/case values |
| modules/engine/runtimeapi/context_review_api.go, overlayAuth; internal_service_auth.go, profferServiceAuth | Mounted bearer token, direct socket peer allowlist, canonical-write fence, no-store | Same existing starter admission contract; no authentication redesign |
| modules/engine/runtimeapi/proffer_preview.go, authenticatedActor | Reads validated X-authentik-uid and X-authentik-username | These headers are trusted only behind existing admitted service/proxy boundary, never accepted from a JSON actor |
| modules/engine/temporal/context_starter.go, ContextStarter.Start/Status | Starts Proffer context ingestion; checks context prefix, memo, actor, original start metadata | Pattern only for new native adapter. It is not a native starter |
| modules/engine/temporal/cmd/starter/context_collection_composition.go, mountContextCollectionRegistry | Currently NewContextCollectionRegistry + NewContextCollectionUnits; document-only HTTP composition | Explicit mixed composition required; preserve document unit handler |
| modules/engine/nativereview/activity.go, Enrollment.Enroll/Register | Worker-only original workflow/catalog/file verification followed by metadata enrollment; Activity context_native_review_enroll_v1 returns Snapshot including Observation | Reuse Enroll inside a NEW compact wrapper, not its full Snapshot as public or Temporal response |
| modules/engine/nativeextraction/workflow.go, Workflow/ValidateRequest/OperationID | Existing native_extraction_workflow_v1 and native_extraction_status_v1 | Extraction start must use this existing workflow and current typed Request/Progress |
| modules/engine/nativeextraction/activities.go, Activities | Associate and Verify wrappers with bounded safe errors | Reuse native_extraction_associate_v1 and native_extraction_verify_v1 |
| modules/engine/nativeextraction/registration.go, Worker.Register/VerifyRegistered | Produce → independently inspect → SQL association; separate exact registered-result reopen | Association and cold verification remain distinct operations |
| modules/engine/profferworker/native_extraction.go, buildNativeExtraction/RegisterNativeExtraction | Optional configured worker group, existing pool/client/Go queue, mixed membership, fixed Python producer | Extend this composition explicitly for proposed wrappers, not another process or queue |
| modules/engine/collectionreview/result_activity.go | Generic registered-result verification with native guard | Do not route native cold verification through generic graph mapping |
| deploy/worker-consolidation/supervise.py, subprocess.Popen | Uses env=spec['environment'] | Go CHILD manifest must contain all six native bindings; outer container environment is insufficient |

No authoritative native HTTP start/status/cold-read adapter exists at this baseline. No native enrollment Activity group is wired by the extraction group merely because its package exposes Register. Existing entity extraction, AI candidate, document-unit and context-source routes retain their distinct contracts.

## Proposed public operations

All routes below are **PROPOSED**, mounted inside the existing Go starter service, through the same authenticated routing composition. They are not present today. Explicit mode uses the existing case-mode parser; canonical case IDs always come from ScopeReader. DEV enrollment, extraction and verification POST dispatch fail before persistence/dispatch while isolation is unavailable. No alternate case, fallback LIVE mode or inferred mode.

| Proposed route | Bounded input | Result / execution |
|---|---|---|
| POST /reference-import/context/native-units?mode=LIVE | Issued retained_selection_id, expected_revision (quoted decimal), Idempotency-Key | 202 compact enrollment operation; NEW minimal enrollment workflow and compact Activity wrapper |
| GET /reference-import/context/native-units/{unit_id}/revisions/{revision}?mode=LIVE | Exact issued UUID and canonical positive revision | 200 compact typed unit selector plus stored revision time, scoped SQL read; no original bodies or full Observation |
| POST /reference-import/context/native-extractions?mode=LIVE | collection_id, collection_revision, ordered selections of kind=native_ai / unit_id / unit_revision; Idempotency-Key | 202; existing native_extraction_workflow_v1 |
| GET /reference-import/context/native-operations/{workflow_id}?mode=LIVE | Adapter-issued operation workflow ID | 200 safe envelope plus exact typed progress; ownership validated before query/result disclosure |
| POST /reference-import/context/native-verifications?mode=LIVE | collection_id, collection_revision, result_version; Idempotency-Key | 202; NEW minimal verification-only workflow calling existing native_extraction_verify_v1 |

Enrollment and verification workflow names proposed: context_native_review_enrollment_workflow_v1 and native_extraction_verification_workflow_v1. Each needs its own typed input, compact progress/query, safe terminal result, registration and cancellation behavior. Names are a design proposal, not claims of registered workflows.

### Admission and body limits

Use overlayAuth, authenticatedActor and the existing CaseIdentity store. Bind ActorSubjectUID, MatterID, CourtCaseID and OperatingMode in every operation and SQL lookup. Validate identity before any dependency/file access. Use the existing 5-second-style bounded HTTP control-plane calls; HTTP must not wait for an extraction subprocess.

Strict JSON decoder, reject unknown fields and trailing values. Extraction body limit proposed 128 KiB, 1–200 unique typed native selections; enrollment and verification body limits 16 KiB. Revisions remain quoted int64 decimal strings under collectionreview.Revision, preserving values above JavaScript's integer precision. Existing source_handle is not a native selector and must be absent. No body, prompt, executable, module, path, raw Pin, contributor list, catalog digest, actor or case assertion in public JSON. Idempotency-Key uses the established trimmed nonempty <=200-byte bound without NUL/CR/LF. Request keys and operation identity are metadata; do not log arbitrary request text.

### Extraction translation and current progress

The server builds the CURRENT nativeextraction.Request: trusted Scope; exact CollectionID and CollectionRevision; a server-derived RequestID; the caller's validated, ordered Selections. Call ValidateRequest before dispatch. The worker remains the authority for exact collection membership, native-unit revisions, original workflows/catalogs and a common master pin. Do not silently reorder selections: OperationID currently hashes the complete JSON Request, including order.

Keep CURRENT Progress exactly: operation_id, association, verification, optional receipt. Association states are not_started/pending/unconfirmed/acknowledged; verification states are not_started/pending/unavailable/conflict/verified. A completed Temporal workflow can legitimately return association=unconfirmed. Do not translate Temporal COMPLETED into extraction success. Current Progress contains no detailed failure code; the adapter must not invent one.

The existing Receipt remains profile, result_version, result_ref, sha256, bytes, and request/support/coverage reference-pointer pairs. It contains no bodies or counts. For the public envelope, omit worker filesystem URIs and expose profile, result_version, sha256 and bytes under a typed result summary. Keep the complete CURRENT Progress/Receipt internally and explicitly identify the public projection as a new DTO; do not change the workflow wire type. Verification resolves the full registered selector on the server.

### Idempotency and operation ownership

Proposed workflow ID: fixed operation-kind prefix plus SHA256 of canonical operation kind + trusted scope + Idempotency-Key. Use explicit length-delimited serialization, never ambiguous concatenation. RequestID is this stable operation request identity. Separately compute nativeextraction.OperationID from the complete immutable extraction Request; that payload hash is NOT the idempotency-key identity. Using only the payload hash as workflow ID would let the same key with different selections create a second run.

Proposed start options follow ContextStarter's REJECT_DUPLICATE and USE_EXISTING pattern, with stricter immutable-input comparison. Memo contains contract version, trusted scope, operation kind and request fingerprint. On a conflict, completed duplicate or uncertain start, describe the exact execution and read its first start event. Validate expected workflow type, exact input scope, fingerprint and memo agreement before joining or revealing it. Compare the immutable typed input, not just the actor memo. Same key + same request returns the same workflow/run; same key + changed request returns 409 idempotency_conflict with no second dispatch. No client-supplied run ID or retry-attempt control.

Status first validates its issued prefix/bounds, describe/type, start-input scope and memo, then pins run ID for running query or completed result. Unknown and another actor/case's operation both return 404. Missing/corrupt required authority returns a safe refusal; never return progress based solely on a user-provided ID. Running query failure is 503 status_unavailable, not a fabricated completed result.

After Temporal history retention expires, this minimal adapter cannot prove every old unconfirmed operation key. Do not silently start a new execution when history ownership cannot be established. The API needs an explicit bounded idempotency-retention contract; an expired known handle returns 410 operation_expired. Detecting arbitrary old keys beyond Temporal retention requires a durable operation ledger, which is a separate new storage seam, not an existing capability. Parent must choose a durable ledger if indefinite key reuse is required. Durable registered-result cold verification below does not depend on the old workflow history.

### Enrollment: new authority seam, no fabricated master registry

The current Enrollment.Request requires Pin and Sources, but no existing public authority resolver was established that maps an issued retained selection to those exact values. Proposed new interface resolves a scoped retained_selection_id to an exact Pin plus all SourceSelection entries from the owning retained-package authority. Its issuer, persistence and lookup implementation must be named by the owner; a fabricated UUID, decoded path, client manifest hash or free-form contributor list is not a substitute.

A proposed worker Activity resolves that issued handle, invokes existing Enrollment.Enroll, then returns only kind=native_ai, unit_id, unit_revision, created_at. This keeps the full Observation private to the worker and SQL store. The minimal workflow passes trusted scope, opaque issued handle, expected revision and key only. Existing Enrollment.Enroll independently verifies every original workflow/catalog, exact retained bytes and contributor cardinality before metadata write. It does not run extraction or promote evidence. Its existing raw Register method must not be exposed directly as the compact operation.

When no retained-selection authority is configured, the route reports 503 native_enrollment_authority_unavailable with no dispatch/write. A future implementation must not manufacture this bridge to make the UI appear complete.

### Mixed collections and cold verification

In the starter composition, explicitly construct the existing NativeReviewStore, NewMixedContextCollectionRegistry and NewMixedCollectionMembership against the existing pool, trusted workflow reader and catalog binding. Preserve NewContextCollectionUnits for document-unit routes. Use mixed membership for collection writes and reads; do not relabel document-unit handlers as native enrollment. Catalog reads needed by the mixed authority require an explicit starter mount/binding, not an accidental worker-only environment value.

Mixed collections may contain document and native members, but native extraction accepts only native selections. Do not send document selections to native extraction, coerce native units to singular document/source versions, or imply that every collection member was extracted. Existing collection revisions remain immutable; stale append revision is 409.

Proposed NEW scoped metadata lookup ResolveNativeResultVersion(scope, collection_id, collection_revision, result_version) finds the exact registered native binding in the existing result registry. It is a new adapter/query seam, not an existing Registry method. Require exactly one matching native binding; zero ->404; ambiguity ->409; never select newest or infer a file path. Full ResultSelection is recovered from that binding and passed to the existing Verify Activity. This avoids accepting arbitrary result URIs and permits cold use after HTTP/worker restart or old extraction history expiry. No new result table is proposed; actual schema/index suitability must be checked during authorized implementation.

The verification-only workflow schedules Verify, never Associate or Produce. It returns a compact verification result and separately identified verification operation. Worker.VerifyRegistered resolves saved metadata, reconstructs exact request/membership, reauthorizes originals and invokes the separate read-only native_semantica_result inspector. Changed/missing bytes leave association intact and report conflict/unavailable; no regeneration, fallback producer or replacement result. GET status describes a historical verification. A new POST with a fresh key is an explicit fresh cold check; repeating its key rejoins that check.

## Synthetic examples (illustrative, not executed)

Identifiers below are synthetic. Actor headers and bearer token are supplied only by the existing authenticated service path; no credentials are embedded here.

Extraction:
POST /reference-import/context/native-extractions?mode=LIVE
Idempotency-Key: synthetic-extract-001

{"collection_id":"11111111-1111-4111-8111-111111111111","collection_revision":"3","selections":[{"kind":"native_ai","unit_id":"22222222-2222-4222-8222-222222222222","unit_revision":"2"}]}

202 response shape:
{"workflow_id":"native-extract-request-<64hex>","run_id":"<server-run-uuid>","status_url":"/reference-import/context/native-operations/native-extract-request-<64hex>?mode=LIVE","request_state":"accepted"}

The angle-bracket values describe server-generated wire values; they are not valid request selectors. An accepted start asserts dispatch only.

200 status shape after success:
{"workflow_id":"native-extract-request-<64hex>","run_id":"<server-run-uuid>","execution_status":"completed","progress":{"operation_id":"native-extraction-<64hex>","association":"acknowledged","verification":"verified"},"result":{"profile":"retained-native-semantica/v1","result_version":"<64hex>","sha256":"<same64hex>","bytes":4096}}

Enrollment:
POST /reference-import/context/native-units?mode=LIVE
Idempotency-Key: synthetic-enroll-001
{"retained_selection_id":"<authority-issued-opaque-handle>","expected_revision":"0"}

Its completed compact result is {"kind":"native_ai","unit_id":"22222222-2222-4222-8222-222222222222","unit_revision":"1","created_at":"<stored-time>"}. The opaque-handle issuer is unresolved; this is not a working upload endpoint.

Cold verification after reopening:
POST /reference-import/context/native-verifications?mode=LIVE
Idempotency-Key: synthetic-verify-002
{"collection_id":"11111111-1111-4111-8111-111111111111","collection_revision":"3","result_version":"<registered64hex>"}

| Situation | Proposed response / action |
|---|---|
| Start timed out after dispatch | Retry identical body/key; compare immutable start; return existing operation, never mint another key |
| Same key, changed unit revision | 409 {"code":"idempotency_conflict"}; no second workflow |
| Invalid/unknown fields, native source_handle, duplicate selectors | 422 {"code":"native_request_invalid"} before dispatch |
| Oversize body | 413 bounded_request_too_large |
| Missing peer/token/actor admission | 401 using established safe auth behavior |
| Other actor's collection/operation/result | 404, no existence or source disclosure |
| DEV write/dispatch while isolation absent | Existing canonical-write refusal; native adapter preserves native_dev_isolation_unavailable where its own validation applies; no claim of a newly standardized middleware status |
| Registry, Temporal or configured authority unavailable | 503 fixed safe code; no raw SQL/Python stderr, no silent alternate path |
| Completed extraction association=unconfirmed | 200 status with unconfirmed; no asserted durable result |
| Result bytes changed on a fresh verification | Verification progress conflict/unavailable as actual safe Activity outcome supports; retain old association, no extraction rerun |
| Browser/HTTP restart | Authenticated status resumes exact run; registered-version lookup can start a new cold verification |
| Old workflow history unavailable | Safe unavailable/expired response; do not infer ownership or restart from a guessed ID |

## Proposed immutable assembly

The current consolidation recipe intentionally copies the October 20 preserved Go binary. Merely building that recipe again does not incorporate source63b or this proposed adapter. Its aliases remain preserved historical rollback inputs; do not overwrite them.

Proposed new release recipe uses an explicitly pinned, compatible evidence-runtime base and a source build stage for the complete parent-approved Go source closure. Build proffer-worker and starter from the same approved integration source, recording separate image/binary digests. Replace only the intended Go worker binary in the new consolidated image; preserve companion commands and their separately approved source/runtime unless their owner authorizes changes. The existing standalone proffer-worker Dockerfile is the Go/CGO/fts5 build sibling, not evidence that the combined image's ABI is compatible. Record compiler, build flags, vendor inputs, ELF/shared-library closure and runtime UID proof before release.

Add an isolated native environment, proposed image paths /opt/native-extraction/venv/bin/python and /opt/native-extraction/project. Copy the full required pinned server module closure there, including native_semantica, native_semantica_result, native_review, portable_master, retained_extraction, retained_result_io, Semantica contracts/worker and vendored Semantica. Keep /app companion runtime unchanged. Pin the exact interpreter distribution, dependency lock/wheel hashes and native libraries; do not copy an arbitrary developer venv or assume the HTML/PDF parser venv is sufficient. Use the accepted proof inventory as a comparison input, not proof of the final image's imports.

The current native path check stats six locations and two entrypoint files. It does not prove full imports, Semantica model/runtime availability or root ownership. Existing Python Temporal image source is a useful sibling, but no assertion is made that preserved production images lack particular packages. Future authorized proof must observe imports from both actual fixed subprocess entrypoints in the final image, their loaded module paths/hashes and required dependency/library closure; no substitute Python Activity or SDK mock proves it.

### Six explicit bindings and mount authority

There are six environment bindings, not six interchangeable writable data directories. Interpreter and module tree should be immutable image contents; retained storage roots require separately justified mount mappings.

| Go child binding | Proposed image target / permission | Authority required |
|---|---|---|
| NATIVE_EXTRACTION_PYTHON | /opt/native-extraction/venv/bin/python; executable, image immutable | Final-image interpreter/package/ABI proof |
| NATIVE_EXTRACTION_MODULE_ROOT | /opt/native-extraction/project; image immutable | Exact complete module closure at approved source |
| NATIVE_EXTRACTION_MASTER_ROOT | Absolute target TBD; read-only | Owner-assigned existing retained portable package store, exact issued pins and package membership |
| NATIVE_EXTRACTION_ORIGINAL_ROOT | Absolute target TBD; read-only | Existing registered originals matching catalog/provider/package/version pins |
| NATIVE_EXTRACTION_RESULT_ROOT | Absolute persistent target TBD; write/read UID10001 | Native immutable result publication and exact URI reopen across worker replacement |
| NATIVE_EXTRACTION_CATALOG_ROOT | Absolute target TBD; read-only | Exact ai-context-catalog/v1 receipts matching workflow digest and SQL |

Existing /data/probata/volumes/proffer/source-objects and derive-scratch host mounts, including ai-content/human-context submounts, are candidate infrastructure only. They do not establish the native MASTER/ORIGINAL/RESULT/CATALOG assignment. Do not create a new spool or fall back to AI_CONTEXT_ROOT. Existing issued file references constrain container target paths: relocate none silently. If shared roots cannot be mounted read-only globally because sibling processes write there, give the native subprocess separate read-only bind targets while preserving issued-reference semantics, or obtain a reviewed compatible mapping.

Manifest source is the existing private /data/probata/config/worker-consolidation-20261020/proffer-evidence/manifest.json. Its values have not been read during this task. Future assembly must preserve its Go command/cwd and existing secret values, adding the six explicit keys to the GO process environment object. supervise.py passes spec['environment'] directly, so compose env alone cannot work. Preserve the evidence child environment independently. Produce a redacted manifest diff and canonical digest, verify six nonsecret child values from the actual Go child context, and never publish tokens or complete environments. A new versioned manifest mount and new immutable image reference should be selected together; do not mutate the October 20 retained rollback aliases.

The starter image/service is separate. Its new HTTP composition needs existing service-token, pool/client/queue and catalog access appropriate to mixed membership. It does not need a native Python subprocess or writable result filesystem. Record starter image digest, route inventory and its explicitly bound catalog authority independently of the worker.

## Required evidence after parent authorizes implementation

These are future acceptance steps, not actions performed here:

1. Parent-approved source integration manifest includes all prerequisites, not only source63b: native enrollment, digest correction, mixed membership, native producer/association and Activity group. Existing receipts identify 8261d8de, 90ccec47, 98230c24, 5f6f4544 and 0c5231bc as preceding increments; resolve full commit/source closure before integration. Keep raw Git input hashes distinct from local CRLF working files.
2. Focused source checks prove body bounds, trusted actor/case/mode, replay conflict/races/completed duplicates, unauthorized status, current Request/Progress compatibility, compact enrollment payloads and verification-only dispatch. Exercise real production handlers and workers in disposable fixtures; list every skip explicitly.
3. Exact SQL migration/grants and least-privilege principal readback for native review, mixed collections and result bindings; no startup DDL. Confirm the new result-version query's uniqueness behavior without treating ambiguity as authority.
4. Final immutable worker and starter image digests, Go binary hashes/build provenance, Python entrypoint import/dependency/native-library proof, source closure and redacted child-manifest/mount readback.
5. Parent-authorized disposable mounted-package journey: enroll → mixed collection revision → native extraction → SQL association → independent cold verification; then separate process restart/reopen using the same persistent results and original authority. Changed/missing retained bytes must refuse without replacing results. No real corpus or held documents as fixtures.
6. Actual native route authentication and actor-isolation acceptance through the existing proxy/starter path. Confirm Temporal history contains only bounded reference inputs and compact receipts, and statuses do not claim current byte validity from a historical verification.
7. Parent-controlled release/rollback plan preserves the old image/manifest and all immutable result files. Any fixture cleanup follows quarantine policy; no permanent deletion by agents.

The previous SDK synthetic history/replayer proof is not a live native workflow execution or final-image proof. The source map's 40 files are not the complete imported Python/dependency closure. Worker release, starter release, Workbench UI integration, semantic indexing and live acceptance require separate receipts.

## Concrete owner choices and recommended disposition

1. **Retained-selection authority:** identify the existing owning store/issuer that can resolve scoped opaque handles to exact Pin and contributor workflows. Recommendation: use that authority behind the compact enrollment Activity; keep enrollment unavailable until it is named. No invented master registry.
2. **Storage bindings:** approve exact host→container mappings for MASTER, ORIGINAL, RESULT and CATALOG, including preservation of issued file-reference paths and UID10001 access. Existing mounted capacity is insufficient evidence of ownership.
3. **HTTP and workflow contract:** approve the proposed routes, compact public projection, verification-only workflow, enrollment wrapper and scoped result-version lookup. Recommendation: retain current extraction Request/Progress and existing Go queue.
4. **Idempotency retention:** choose bounded Temporal-retention replay guarantees or an explicitly designed durable request ledger. Recommendation: make the bound explicit for the first adapter; indefinite replay requires additional durable metadata.
5. **Assembly target:** approve a new immutable combined image and separately built starter using the complete source closure, isolated pinned native Python environment and versioned Go child manifest. Parent retains release/deployment ownership.

This proposal does not request that context ingestion wait on native enrollment, extraction or review. All three are optional downstream context capabilities; AI conversations remain context and never evidence. Parent review of this concrete document is the next integration decision. No implementation is authorized by its examples.