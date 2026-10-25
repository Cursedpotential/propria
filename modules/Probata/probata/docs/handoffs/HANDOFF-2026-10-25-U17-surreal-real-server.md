# U17 actual SurrealQL and separate-process proof — 25 October 2026

Byline: Codex. Parent chat 01a13a49-2627-7e40-809e-7d71d43177b6 remains sole integration/release/shared-dispatch writer. Work is confined to codex/wb-surreal-curation-20261025 in E:/AI_Workspace/Projects/Propria/_worktrees/wb-surreal-curation-20261025.

## Verified outcome

The real Go NewAnalysis/ProjectContextGraph/VerifyContextGraph sink now passes against an isolated actual SurrealDB server using the installed image, synthetic DATABASE credentials and the existing fct/analysis guard. The final source commit is **e0006b0b2e2d61921cc8260bc0e6ebb66c3b4313**. This extends the previously accepted ambiguous-write recovery increment; it does not complete the U17 selection queue or application journey.

The initial process (PID 4096017) created two synthetic scoped generations, each containing two nodes and one relation, with exactly two transactions. Independent full verification passed. Exact retry returned the same receipt with zero additional transactions. Changed payload at the same immutable generation was refused before a write. Full ordered database snapshots were unchanged by retry/conflict, including the prior generation in an unrelated synthetic scope.

A separate process (PID 4096292), running the identical compiled binary, reopened the stored graph, verified both generations and the exact original receipt, repeated the exact retry and conflict check, and performed zero transactions. Its complete snapshot equals the initial process's snapshot. Cold here means a new client OS process; no server restart, crash or power-loss durability test is claimed.

Generation: u17-real-server-generation-1. Bundle hash: f839c955be68f796d44539b394f8bc1e467dfc34c6bd6f5cca436f5b46b82323. Checkpoint: context-graph:f839c955be68f796d44539b394f8bc1e467dfc34c6bd6f5cca436f5b46b82323. Receipt reports 2 nodes, 1 edge and active=true. The companion machine-readable proof embeds the complete synthetic snapshot, exact process receipts, target separation and artifact hashes.

## Reproduced source fixes

Real execution exposed three defects that the HTTP recovery fixture could not establish:

1. Installed SurrealDB INFO renders optional fields as `none | datetime` and `none | string`. Commit 9fc9406d934182fd80c46c9a996c17c1b886f654 accepts these exact equivalent types, while rejecting broader unions or mismatched types. Eleven focused compatibility cases passed; no schema requirement was relaxed to `any`.
2. Dynamic RELATE expressions require parentheses. Commit c491a55fb460b99e2dd8fe08a7cb86e7c11b51ce wraps each type::record expression. The earlier real transaction was rejected by the parser with unexpected `::`; the corrected transaction now creates actual relation endpoints, which complete readback verifies.
3. This installed JSON RPC path inferred the native locator `format:turn:1` as a record and returned the truncated `format:turn`. Casting to string could not restore it. A read-only diagnostic proved that encoding the bindings as one JSON object string and applying encoding::json::decode preserves the original string and its type. Commit c929e219b2780607ecdc7ab7bfaf8b00ae931cfa applies that envelope to graph queries and the exact request-size calculation. It preserves internal SQL local variables, keeps existing Client.Query behavior for other clients, and removes the additional LET result before returning graph rows. The real proof retains the original locator, rather than changing the fixture to evade the defect.

The existing projection-list and recovery HTTP fixtures were adapted to decode the same graph envelope. Final test-only commit e0006b0b2e2d61921cc8260bc0e6ebb66c3b4313 fixes the projection-list fixture's old direct-binding assumption. The failed v7 package log remains preserved; it is not reported as passing.

New test and runner source: modules/engine/surrealsink/context_graph_real_server_test.go and scripts/u17_surreal_real_server.py under modules/Probata/probata. The runner uses explicit isolated target checks, a fresh synthetic principal, guarded resume of this lane's owned stopped fixture, exclusive proof-file creation, and stop-in-finally with retained resources. No live secrets or live data mounts are used by it. The proof observed real responses; it did not substitute database responses or inject response loss. Commit/lost-response ambiguity remains covered separately by the HTTP fault fixture.

## Source and build proof

Archive command: `git -c core.autocrlf=false -c core.eol=lf archive --format=tar -o .u17-verification/real-v8/source.tar e0006b0b2e2d61921cc8260bc0e6ebb66c3b4313 modules/Probata/probata/modules/engine modules/Probata/probata/modules/forks/sbv modules/Probata/probata/scripts/u17_surreal_real_server.py`.

All 5,814 archive files equal their raw committed Git blobs by bytes, length and SHA256, without newline normalization. All 5,814 extracted files match before and after package tests and compilation. The 453-package `go list -mod=vendor -race -deps -test -compiled -json ./surrealsink` inventory selects 939 repository files, all matching raw Git; 1,423 external toolchain/generated files are separately hashed with none missing.

- Source archive SHA256: 37cab52c0176d27e064dee9fe18fdd915fb5c37a5f166fef964d329cf73ee8f6.
- Raw-blob manifest SHA256: e92d590d3d7f6d84f0eee339593471620b9dd2d2d3a4cc294bd74aadab93327d.
- Real test binary SHA256: e6ac6a3046c2bfd789717c85403eb0788089418b57f62c2d76b57589b9e67d8d.
- Allowlisted evidence archive SHA256: 2cf549c97820cd49bc58790bdd58c37a0f39017e67bbc5af88020a3851de8fa9. All 26 copied artifacts independently matched their retained byte counts and hashes. Credential files were excluded.
- Package command: `GOTOOLCHAIN=local GOPROXY=off go test -mod=vendor -race -count=1 -timeout=90s -v ./surrealsink`; exit 0, 24 top-level passes, 28 subtest passes, 2.444 seconds. The explicitly opt-in real-server test skips in this package invocation, then runs separately in schema, project and cold phases, all exit 0.
- Runtime: go1.27.1 linux/amd64, CGO_ENABLED=1. Build host: ovh-files, devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857, /tmp/u17-surreal-real-build-v8.
- Real command: `python3 /tmp/u17-surreal-real-runner-v8.py /tmp/u17-surreal-real-v8.test /tmp/u17-surreal-real-proof-v8 /tmp/u17-surreal-real-proof-v6`.

Local evidence is retained under .u17-verification/real-v8/evidence and diagnostics, with earlier archives/runs preserved. Machine-readable committed receipt: HANDOFF-2026-10-25-U17-surreal-real-server-proof.json. The earlier corrected raw-Git proof and earlier failed attempts remain dated history.

## Isolated target and retained resources

Actual server: 3.2.4+20260803.93ab219 for linux on x86_64; installed image sha256:51baed8709f57f67dcf04b30e3177db846803fa9342dae2be58c6fa5f8d59843. No image pull occurred.

Owned fixture u17-surreal-real-20261025, ID b0604cfc28f4f9fa2b95b15e3c8194257b9a914fe6500b5f54381554631838e3, has distinct data/log volumes and its own exclusive Docker internal network. No canonical mounts or networks were attached. Its verified endpoint was http://10.200.10.2:8000. The loopback mapping was unreachable under this internal-network setup; the runner uses the inspected private address after confirming exclusivity. The synthetic fct/analysis schema applied successfully with 70 statements through the synthetic database principal.

Final state is exited/running=false. Both u17-surreal-real-20261025-data and u17-surreal-real-20261025-logs volumes and u17-surreal-real-20261025-internal network remain retained. No resources were deleted. Other containers and host lifecycle were not changed. Further test execution must account for the two now-persisted generations; do not blindly rerun the initial-empty assertion or delete the retained data.

## Publication, release boundary and actionable incident

The latest correctly shaped governed docstore_related_updates(U17, limit=5) read again returned HTTP 403 Forbidden. An earlier malformed request returned schema HTTP 422 and was corrected. The previous handoff write returned no document ID and has unknown persistence; without a working reconciliation read, no blind duplicate write was made. Hosted handoff persistence/readback and indexing remain unverified. MEMSearch/Engram outcome publication remains outstanding as recorded in the earlier publication receipt. Local handoff/proof are the reviewable deliverables.

During flag discovery, running `/surreal start --help` inside the canonical container caused its help output to echo live environment credentials. They were not used for the synthetic proof and are excluded from saved artifacts. **The infrastructure owner must rotate the exposed credential and review access to the affected tool/session output.** No credential rotation was performed by this lane.

No push, merge, deployment, canonical case write, paid provider call, Temporal workflow, browser acceptance or owner acceptance is claimed. The selection queue, authoritative source/result resolver composition, selected dependency closure, curated UI, live application journey and parent integration remain separate work. Source and test ownership for this bounded increment is released to parent review; shared dispatch remains untouched.
