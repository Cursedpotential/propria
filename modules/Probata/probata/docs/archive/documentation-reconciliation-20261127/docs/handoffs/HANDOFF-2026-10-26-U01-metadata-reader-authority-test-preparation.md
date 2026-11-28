# U01 metadata reader authority coverage — source preparation only

Byline: Codex / GPT-6 / U01, 2026-10-26.

**Added test source is committed at `94ba4d9671b55e7a22200d37bf835d1579721941`. It has not been compiled or executed. Production remains exactly `b46e92ed3a220d411f802811655eb919c155fafd`. Actual SQL/RLS verification, deployment and live acceptance remain pending.**

## Scope and source chain

The parent coordinator's direct review requested this focused correction after independently confirming the initial ten-file source boundary and six protected files. Its finding was a test-preparation gap: the existing corrupt-binding cases stop at missing historical collection, and the old integration tests instantiate the guarded mutable store/registry rather than the new metadata reader. This did not establish a production defect. The parent authorized local test/source preparation only, with no compiler, suites, VPS, DB, indexing or production expansion.

Preserved source chain:

- Accepted preceding delivery: `2b7d56bceb262fa9cf2f4bed1f8f74c68831aba6`.
- Metadata reader implementation and first test preparation: `b46e92ed3a220d411f802811655eb919c155fafd`.
- Initial local handoff and four proof blobs: `92c0b5cd8f6a58c2790e25b37268017269c78337`.
- Additive authority test preparation: `94ba4d9671b55e7a22200d37bf835d1579721941`.

The new commit adds exactly one file, `modules/Probata/probata/modules/engine/postgres/context_native_metadata_result_authority_test.go`, with 334 lines. Raw Git source is 15,913 bytes, SHA256 `0d87e69aa53c1ab6c29bcf461cf19b08a5152e0ff3d95204c1498ee76a88298f`, Git blob `93469d66cba4bbfc4eb834fb9131db6be3c9d227`. No prior source or proof file changed. The initial handoff SHA256 remains `27a650089a2275a5fcbf1cacd95d83ca635c16d42a69abefdc1cfc301de8ca4e`; its four proof blobs were independently reread from Git and matched their manifest bytes and SHA256 values.

## Prepared authority-chain coverage

`TestNativeMetadataResultAuthorityChain` has 18 table subcases. The fixture constructs two native members with two distinct originals each, independent catalog payloads and nonempty source/workflow/provider/package coordinates. Each member includes ChatGPT and Gemini Markdown original formats. Member observation digests are projected with the production `nativeCollectionMember(snapshot)`, preventing handwritten digest drift.

The actual new `NativeMetadataReader.ResolveNativeResultVersion` is invoked. Callbacks supply the historical collection row, ordered relational members, repeated native snapshots and ordered contributors, registration EXISTS responses with all nine exact arguments, and independent catalog responses with both exact selector arguments. The expected trace permits either initial map traversal order in collection reopen; every subsequent verification query must occur in the exact expected sequence. A success path requires three snapshot/contributor reads per member and registration/catalog checks for all four originals.

Prepared cases:

| Cases | Intended gate and result |
| --- | --- |
| Valid | Exact full historical binding returned after all four originals and both members pass |
| Nonmember | Second result member absent from the historical collection; conflict after first member completes |
| Pin group | Both members and all originals verified, then second member's different generation rejected |
| Changed observation | Second member's second snapshot has a valid changed manifest size; exact-member equality rejects it |
| Changed contributor | Second member's second snapshot has a changed second contributor digest; relational association rejects it |
| Registration false / query error | Second member's second original reaches exact nine-argument registration check; dependency / unavailable returned |
| Catalog empty / error / oversized | Second member's second original reaches independent readback; unavailable dependency returned |
| Catalog malformed / wrong source / provider / package / format | Independent catalog coordinates rejected |
| Catalog missing / duplicate original / wrong object version | Exact original-member equality/count rejected |

Every case asserts one READ ONLY REPEATABLE READ transaction, exact transaction-local actor/matter/court scope, one rollback, every cursor closed, and no partial binding on failure. Existing `metadataTestTx` rejects commit, DML/DDL and unsupported calls. No mutable store, workflow reader, extraction root, external provider or successful real authority is substituted into production.

Reference implementations were read in full relevant sections: the owned `metadataResultFixture`, observation/contributor fixtures, production snapshot/result/registration/catalog verifiers; and the shared root's `native_semantica_integration_test.go::verifyNativeResultRegistration` plus `native_review_integration_test.go` catalog setup. The integration files are absent from this curated worktree, so they were read from the shared root only. No integration fixture, Python setup or SQL DDL was imported or executed.

## Verification limits and next step

Local gofmt parsed/formatted the new file. `git diff --cached --check` passed. Git inspection confirmed the exact one-file addition and preservation of the prior proof manifest. These checks do not establish type correctness or test behavior.

There are now six new postgres parent tests with 44 table subcases, plus the earlier direct capability/constructor assertions and existing composition companions. These are prepared counts, not pass counts. A parent-owned verification slot must compile and run the new authority parent together with the preceding five metadata parents and composition/compatibility coverage, recording the exact revision and actual outcomes. Earlier binary/test results do not cover this revision.

Real PostgreSQL role admission, RLS, same-principal catalog access, historical source coordinates, transaction isolation and reused-connection scope leakage remain unverified. The existing SQL integration path still needs separately authorized adaptation to exercise the new reader; these in-memory callbacks neither replace nor establish that work.

The initial handoff's statement that successful authority-chain fixtures were not yet prepared is superseded only for the controlled in-memory coverage above. Its real SQL, build, release and live acceptance requirements remain pending.

No remote checks or mutations, compiler/test suite, DB/browser/provider call, configuration/lifecycle/cleanup, merge/push/deploy, governed publication, memory append or indexing occurred. All prior source, proof, caches and binaries remain preserved. This additive handoff is local and delivered to the authorized parent coordinator for independent review and scheduling.
