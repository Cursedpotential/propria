# U01 native metadata GETs — source and isolated verification handoff

Byline: Codex · GPT-6 · 2026-10-26. Source increment complete; production deployment and UI acceptance remain with the coordinator.

## Delivered source

Source commit: **1c4256c33b3b9fb0ba07cfbabf475ee64b913fe6** on codex/wb-workflow-contracts-continuation-20261023. Worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-workflow-contracts-continuation-20261023. Seven explicit source/test files changed; no donor, graph guard, native extraction Request/Progress, original-authority implementation, SQL migration or deployment file changed.

The coordinator's complete independent review was read and hash-verified: .local/wb-supervision-20261026/u01-assembly-map/review/INDEPENDENT-PROPOSAL-EVALUATION-20261026.md, SHA256 db47f987ba8bc89ffcc54b03353b2c916861e41f0973e6e670a439511f063f44. This implements its narrower registered-metadata read increment, not the earlier proposal's mutating endpoints. The prior proposal remains historical at commit 98890c5b93ebe572c7d4c8f9e0bfbfc52d1ac114.

## Actual GET contract

Two routes are implemented under the existing Go starter's service-token/direct-peer admission:

- GET /reference-import/context/native-units/{unit_id}/revisions/{revision}?mode=LIVE
- GET /reference-import/context/native-results/{collection_id}/revisions/{revision}/versions/{result_version}?mode=LIVE

Both require authenticated actor headers behind the existing admitted service boundary and a fresh canonical ScopeReader result. An omitted, blank, invalid or repeated mode is rejected before the shared legacy parser can default to LIVE. Unknown query authority, request bodies, invalid UUIDs, noncanonical revisions and invalid result digests are rejected. DEV is a read scope only; this increment adds no mutating DEV behavior or alternate case.

Unit reads return kind, issued UUID, exact quoted revision and stored creation time. Result reads return exact collection/revision, native profile, result version, SHA256, byte length and typed unit selections. They omit private file references, complete observations, contributor metadata, source bodies and extraction prose. They describe registered historical metadata; they do not assert current result-byte availability or fresh verification.

The new ResolveNativeResultVersion query requires exactly one native-profile match in the actor/case-scoped immutable collection revision: zero returns404, ambiguity409. It validates the complete stored binding, row identity/result key, historical collection membership, native-unit metadata and existing SQL original-registration/catalog authority. It never selects latest, takes an arbitrary match, accepts a caller result URI or infers a storage root. Invalid or unavailable stored authority produces a safe error without raw SQL or path text.

Exact production locators under modules/Probata/probata/modules/engine/:

| Path / symbol | Change |
|---|---|
| postgres/context_native_result_read.go, ResolveNativeResultVersion | New bounded scoped native-version lookup; read-only repeatable-read transaction and full saved-binding validation |
| postgres/native_review_store.go, NativeReviewStore.Read | Missing-store guard; existing exact-revision/RLS/contributor checks preserved |
| runtimeapi/context_native_reads.go, ContextNativeReadsHTTPHandler | Strict native GET boundary and compact public DTOs; no Temporal, producer or writer dependency |
| temporal/cmd/starter/context_native_read_composition.go, mountContextNativeReads | Explicit optional mount using existing pool/client/scope/token dependencies |
| temporal/cmd/starter/main.go | Mount call beside the existing collection composition |
| runtimeapi/context_native_reads_integration_test.go | Real PostgreSQL/production-handler tests with public synthetic records |
| temporal/cmd/starter/context_native_read_composition_test.go | Disabled document-route preservation and invalid enabled-dependency refusal |

Optional composition is disabled when NATIVE_CONTEXT_READS_ENABLED is absent/false. Explicit enablement requires the existing client/queue, database, token and absolute NATIVE_EXTRACTION_CATALOG_ROOT dependency; malformed or incomplete enabled configuration fails closed. No deployment value or retained-root assignment was supplied. Document collection/unit composition stays unchanged. SQL migrations/grants are never applied at startup.

No native operation-status endpoint was added: current source has no trustworthy adapter-issued native-operation ownership/type/start-input/run contract. No placeholder enrollment, extraction or verification POST endpoint was added.

## Verification and exact qualification

Evidence is in [u01-native-metadata-reads-20261026/VERIFICATION.json](u01-native-metadata-reads-20261026/VERIFICATION.json), with original logs, targeted recovery logs, fixture fingerprints, source manifests and the two-line test fixture correction.

Execution used ovh-files, existing isolated container devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857 and owned PostgreSQL container u01-pg-collections-20261024. No canonical database credentials/data were used. Real production handlers and PostgreSQL SQL/RLS executed; fresh case scope was supplied by a controlled canonical ScopeReader fixture, not a claim of a deployed Case API. The workflow reader refused and counted any call; zero calls occurred.

The original focused command used Go1.26.9 linux/amd64, vendor mode, race detection, two build workers, and only native-read, existing collection/document-handler and composition tests. The starter package build succeeded. Its binary SHA256 is 5e082558be3615b18608a8feacb5dfb4240b3299fd87525d8a620aefe24f7d5e (83,845,072 bytes). Go executable SHA256 is e90c4e12df236ea0c2e7536fd68da8a47fc0b585c19588bf6c1a70cfc296a0f9. This is a source build, not an immutable production image or runtime import attestation.

The original focused aggregate exited1 because the historical-test synthetic INSERT used an ambiguously inferred $2 SQL parameter. All other selected checks passed. Exactly two test-only INSERT expressions were corrected to explicit bigint casts; the preserved bigint-fixture-fix.diff records them. Production source did not change after the successful build.

After interruption, the original process/logs were recovered instead of launching duplicate work. The attempted fresh fixture allocation failed before testing with “No space left on device.” The owned PostgreSQL filesystem readback was /dev/sdb, 492G total, 487G used, 0 available, 100% at /var/lib/postgresql. No fixture/cache deletion, service restart, resize, production action or broad disk scan was performed. This was an observed infrastructure condition, not proof of present free space.

The coordinator authorized reusing the untouched first-attempt owned clone. Twelve table fingerprints matched the retained synthetic template exactly before use; database, synthetic actor/case IDs and the non-super/non-bypass context_collection_writer role were recorded. Only the remaining historical subtest was rerun. It appended real synthetic immutable unit/collection revisions and their contributor/member rows, advanced heads, then successfully read the older registered revisions.

Final coverage therefore consists of **13 distinct passing test/subtest names across the original focused run and targeted recovery, with zero SKIP markers in those logs**. It is not a claim that the original aggregate exited0 or that a new complete suite was rerun. The targeted historical command exited0. The existing successful starter build was reused because only test SQL changed.

Verified behaviors include exact historical reads; zero/one/multiple native version outcomes; foreign actor and wrong canonical case refusal; explicit mode validation; direct-peer/token/actor admission; unknown body/query authority refusal; private path/observation omission; corrupt stored binding and missing original-registration refusal; absent POST/status routes; and preservation of existing collection/document handler checks. The original native run observed12 read-only repeatable-read store transactions and zero workflow calls; recovery observed2 and zero respectively. Fixture setup writes are distinguished from GETs: PostgreSQL enforced read-only transactions for the GET stores.

The original completed runner's6155 source inputs matched their manifest before and after tests/build. After the two-line test fix and targeted recovery, all6155 final files matched the final manifest and the raw Git bytes at source commit1c4256c33b3b9fb0ba07cfbabf475ee64b913fe6, with zero differences. Both original and final manifests are retained; no line-ending equivalence claim substitutes for this byte comparison. Native donor files remain unchanged.

Retained fixtures:
- Original completed run: u01_native_read_1793008255828500355.
- Narrow historical recovery: u01_native_read_1793008051208351007, verified untouched before recovery.
- Shared source template: u01_native_1793002203198428487, read for fingerprint comparison and never modified here.
- Runner: /home/kasm-user/wb-u01-native-reads-1793008255828500355.
- Original log SHA256: e4dff93dff80c7124b324b47864f9e03f005a1dec37923d343c0663cee1ac034.
- Targeted recovery log SHA256: 7e74be92819f27fae460b8b009a7a2ff7c154226ee98abc7e539d5e5d8597572.

## Remaining boundaries and coordinator handoff

This increment is ready for source review/integration. Production route enablement, actual database principal/grants, final starter image, runtime mounts, proxy journey and Workbench UI integration are not accepted by these tests. The coordinator's separate C85 Workbench activity release does not attest this Go starter or native worker.

Public enrollment remains held for the missing retained-selection issuer and complete pin/contributor authority. Extraction/verification POST starts remain held for a concrete replay contract. Temporal retention cannot distinguish a never-used key from a previously used key after history expiry, and an unowned unknown ID cannot justify ownership-proven410. No durable marker/ledger was invented.

Registered-version metadata lookup can outlive extraction-operation history. A future actual VerifyRegistered call still requires original workflow history plus catalog/retained authority; these GETs do not replace it. MASTER/ORIGINAL/RESULT/CATALOG ownership mappings, the six Go-child manifest bindings and complete immutable Python/image runtime closure remain independent runtime gates.

No new chat/worktree/agent, provider/model call, production schema/grant/container change, push, merge, deployment, real namespace dispatch or canonical corpus write occurred. Context_Files and the held documents remain untouched. Parent owns release and shared dispatch; this handoff changes only this lane's source/proof documents. Publication/readback and semantic indexing are reported separately in the delivery message.