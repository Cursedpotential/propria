# U01 curated native metadata starter candidate — 2026-10-26

Byline: Codex / GPT-6 / U01. Parent scope: docs/planning/workbench-rebuild-20261018/dispatch/U01-CURATED-STARTER-SCOPE-20261026.md, followed by the explicit 1 GiB free-space reserve correction. Parent alone owns integration, configuration and deployment.

**Disposition: curated source candidate implemented; small contract tests pass; full starter build and HTTP/SQL compatibility remain unverified because safe build headroom is insufficient. This is not SOURCE/TEST acceptance, a release binary, deployment or live acceptance.**

## Exact source and ownership

Candidate **752308d2ac211cd72a129b6b6d2423dff97573cb** is based directly on running starter **a3b5453f39bcef6a0485378ccbbf9ed64343cc8b**, branch codex/wb-native-metadata-release-a3b5453-20261026, worktree E:/AI_Workspace/Projects/Propria/_worktrees/wb-native-metadata-release-20261026. Old dd18a59 worktree, accepted 1c4256 source, be751 proof, fixtures and history remain preserved.

The independent map SHA256 **31d1d6e0525fce1cf858978054249fa3d88ffefd9046b3da6fbd977c91e5db91** and identities SHA256 **32ead59d2ebe9e977eeefe3a6d48b440eb98555488241dfff57c7d73ea901520** were read and checked. They identify 2519 intervening files in whole1c; this candidate does not transplant that delta. Current parent checkpoint document:pkaezcn96elzra1o8q27 was read completely before publication.

Exactly **24 source/test paths, 3307 inserted lines, no deleted lines**:

- Fifteen production files copied raw-byte exactly from 1c4256c33b3b9fb0ba07cfbabf475ee64b913fe6: collectionreview/{contracts,native_members,native_results,source_units}.go; nativereview/contracts.go; postgres/{context_collection_registry,context_collection_units,context_collection_native,context_collection_native_results,context_native_result_read,native_review_store,native_review_authority}.go; runtimeapi/{context_collections,context_native_reads}.go; temporal/cmd/starter/context_native_read_composition.go.
- Three production prerequisites: the one-method SourcePlacementDB declaration in postgres/context_metadata_db.go, one optional omitempty ContextSummary.SourceWorkflowID field, and only the accepted three-line mount call/error return in baseline starter main.go. The later placement subsystem must reuse the shared declaration, not redeclare it.
- Five named tests copied exactly from1c: runtimeapi/context_native_reads_integration_test.go and context_collections_test.go, starter/context_native_read_composition_test.go, collectionreview/native_members_test.go and native_results_test.go.
- One directly required compatibility test: starter/context_native_read_compatibility_test.go. It exercises actual native composition, actual Case scope handler/store, actual service admission and an explicitly unavailable SQL boundary. It adds absent/false/enabled routing, explicit mode, missing auth, 404/405/503 behavior and no Temporal calls. Legacy fallback marker assertions prove routing only, not successful legacy product operations. This new test has NOT run.

All a3 dependencies, go.mod/go.sum/vendor, caseidentity/servicepeer/auth, other routes/workflows and deployment files remain unchanged. No SQL migration was added/applied, no constructor redesigned, and no new native POST/dispatch/enrollment/status mount was introduced. Compiled private mutation helpers are dormant: only the two native GET prefixes are mounted. No worker/Python or four-root requirement was added.

[Raw Git check](u01-curated-starter-20261026/RAW-GIT-CHECK.json) verifies all **5497** inventory entries against committed candidate bytes. [Source manifest](u01-curated-starter-20261026/SOURCE-MANIFEST-v2.json.gz) identifies baseline versus accepted versus curated inputs. One tracked Windows tool-gateway.exe (66188800 bytes) was excluded from Linux staging because it is unused build output, not source/dependency input; it remains untouched in Git/worktree. All **5496** staged/reused inputs matched before and after the bounded test. Dependencies were reused, not installed or copied into another tree. The exact patch is retained in curated-source.diff.

## Actual execution and capacity

Owned runtime: existing devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857 on ovh-files, image **sha256:0c2aa34d674197af334af48d7eb4bdb6d051b3a986cbef711d8eee8037ddc21b**. New source folder **/home/kasm-user/wb-u01-curated-1793020949372857800**, created about 13:22:29 UTC. Go version **go1.26.9 linux/amd64**, executable **e90c4e12df236ea0c2e7536fd68da8a47fc0b585c19588bf6c1a70cfc296a0f9**.

Existing own cache /home/kasm-user/wb-u01-native-reads-1793008255828500355/go-cache measured 2192578234 bytes and was preserved. The same prior source folder's vendor directory was reused through a symlink and rehashed against the candidate's unchanged vendor manifest: **63537620 bytes**. Fresh source payload is **6527362 bytes**; streamed archive **1575167 bytes**, SHA256 **c69a84ef62bfd7b4baa54cf2dd3e15102b307eff405f99a30c9d10517b05e415**. No new dependency tree or database was allocated.

Capacity observations cover only this known /home staging/cache and /tmp backing filesystem, /dev/sdb. Initial available1281372160B; immediately before staging1276993536B; after staging1266286592B. Parent's 1073741824B reserve leaves **192544768B** after staging. Later test precheck1254146048B and after-test1246748672B leave **173006848B** above reserve. These are dated measurements, not guaranteed current free space or host-wide outage claims.

Production build command was inspected with **-n only**, using existing Go/cache, GOFLAGS=-mod=vendor, GOTOOLCHAIN=local, GOMAXPROCS=2, GOMEMLIMIT=2048MiB, CGO_ENABLED=1:
go build -n -p 1 -tags fts5 -trimpath -ldflags="-s -w" -o <owned-stage>/curated-starter ./temporal/cmd/starter

The actual dry-run returned0 and emitted **940 compile actions plus one link**. It resolves the planned input graph but does not typecheck/link the curated starter. The exact plan is retained compressed. A safe bound for those new object/cache/temp allocations has not been established within192544768B. Even a planning allowance of512MiB for objects/temp plus one prior83,845,072B starter-sized output and16MiB logs would exceed that headroom. That allowance is an estimate, not a measured completed build size; do not describe it as an exact minimum. No production compiler batch or starter binary/image was created. The actual Debian/Golang production build-stage image is not newly attested by the devbox identity.

A separate small contract-test dry-run showed11 actions: scanner/parser/testdeps/fuzz support, unchanged caseidentity/uuid, collectionreview and test main. The first conservative8-action/64MiB gate held execution; after inspecting these exact actions it was bounded to96MiB and executed once while preserving the1GiB reserve. Both plan decisions are retained. Actual command used Go test -p1 -tags fts5 -count=1 -v ./collectionreview with existing vendored dependencies/cache and CGO=1; it did not use production trimpath/link stripping.

**Actual result: EXIT0, three PASS, zero FAIL, zero SKIP**:
- TestCollectionLegacyMemberJSON
- TestCollectionTypedNativeMembers
- TestCollectionNativeResultContracts

This proves only the selected collection contract package on the curated source. It does not compile the native store, starter or HTTP compatibility package. The source/test-package compilation and full production build remain capacity-gated. No failing or skipped database test was converted to PASS. Original accepted full1c SQL proof (aggregate EXIT1, targeted recovery EXIT0) remains separately dated, with no new SQL run here. The copied integration test includes fixture mutation setup and was deliberately not invoked against an existing database under this task's read-only fixture limits.

An initial remote staging attempt failed at the first read-only capacity command because SSH command arguments were not shell-quoted. No staging/build/test had begun. The helper was corrected to shlex.join and the next attempt succeeded; original failure is retained as a named receipt. No source behavior changed for that tooling correction.

## Compatibility and remaining gates

Required starter/native HTTP compatibility is prepared but unexecuted. The existing a3 scope/auth/composition tests remain unchanged. Future bounded verification must cover real enabled native SQL reads and 404/409/503 distinctions, fresh canonical scope, unchanged legacy admission/routes and explicit mode using actual production stores/components. The new unavailable-dependency composition test does not manufacture successful database authority. A synthetic absent catalog path in a test is not production root configuration.

**Narrow qualification of earlier activation preflight:** source_unit/source_unit_revision and context_collection_units.sql belong to dormant compiled document helpers. Native metadata GETs do not query these tables, so they are not automatic native GET migration prerequisites. The prior broad checklist remains preserved as history. Native GET authority still requires collection/revision/result/native-member and native-unit/revision/contributor relations, actual context registration metadata, source_occurrence_api.read_ai_context_package(text,text), appropriate roles/grants/RLS and fresh canonical registry Scope.

The current accepted constructor still requires genuine workflow client/absolute catalog-root binding. No placeholder was configured and no partial mutable store introduced. Parent's separate metadata-only constructor review is outside this candidate.

Still required before activation: full curated starter compilation/linking with exact production flags and proof; executed compatibility/SQL checks within approved fixture authority; actual application-principal schema/grants/RLS/catalog/canonical registry readback; legitimate existing native metadata IDs; reviewed image/configuration and restorable rollback; separately governed deployment and authenticated live GET/UI acceptance. Parent alone owns those next steps. No production DB query, allocation/schema/grant change, provider/browser/live HTTP journey, push/merge/deployment, service lifecycle, cleanup, source retirement or power action occurred.

Proof files and their exact hashes are indexed in [VERIFICATION.json](u01-curated-starter-20261026/VERIFICATION.json). Governed publication/readback and indexing are recorded separately in DELIVERY.json. This source candidate is ready for independent review, with its full-build/compatibility gate explicitly open.