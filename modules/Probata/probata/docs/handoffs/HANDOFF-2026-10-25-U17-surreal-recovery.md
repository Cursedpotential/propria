# U17 bounded sink recovery â€” 25 October 2026

Later authorized actual-server increment: [U17 real-server handoff](HANDOFF-2026-10-25-U17-surreal-real-server.md) and its machine-readable proof record successful isolated SurrealQL projection, exact retry, conflict refusal and separate-process reopen at source e0006b0b2e2d61921cc8260bc0e6ebb66c3b4313. The original no-isolated-target gate below is retained as this earlier receipt's history; it was subsequently resolved by the parent's bounded isolated-server authorization. Application integration and deployment remain open.

Byline: Codex. Assigned by parent 01a13a49-2627-7e40-809e-7d71d43177b6; parent remains sole integration/release writer. This is the first bounded U17 increment, not completion of the Surreal selection queue and curated graph module.

## Implemented and verified

Source commit: ce4ebab24cb4c56cd00d8adb29cd25c950a1c700.
Base: verified remote origin/main 57965da2bd6da460b42f011add7a1bd315f9e530.
Branch: codex/wb-surreal-curation-20261025.
Worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-surreal-curation-20261025.
Tested Git tree: 4082cea9f66b7e50a748f08a1ca2b24df412ab96 (matches source commit tree).

Owned source: modules/Probata/probata/modules/engine/surrealsink/context_graph.go and context_graph_recovery_test.go. No shared workflow, registry, selection API, schema or UI edits.

The parent's finding was confirmed: ProjectContextGraph previously returned immediately on a write-query error without independently checking whether the transaction committed. It now runs the existing VerifyContextGraph before attempting a write. Exact active generations return their verified receipt without another write. Only a valid empty generation array permits creation; null, malformed, duplicate, inaccessible, inactive or conflicting results do not.

After any write attempt, including a lost HTTP response, the existing complete readback compares the expected immutable bundle, payloads, actual relation endpoints, source pins, counts and checkpoint. Only equality produces success. Failed post-write readback returns an empty receipt and errors.Is-compatible ErrContextGraphOutcomeUnknown; cancellation/deadline remains discoverable through the wrapped error. No internal rewrite/retry loop or detached recovery context was added. Schema admission, exact fct/analysis database-auth target, scope and RPC size gates remain intact. The create-once transaction and changed/inactive generation guard are unchanged.

## Exact test evidence — corrected raw Git proof

Host: authorized ovh-files 100.91.190.107.
Container: devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857.
Runtime observed: go1.27.1 linux/amd64.
Command from modules/Probata/probata/modules/engine:
`go test -mod=vendor -race -count=1 -timeout=90s -v ./surrealsink`

Final v3 result: PASS, exit 0; 23 top-level tests and 17 recovery subtests, package time 2.081s. Includes committed write/lost response/exact retry with one total write; genuinely absent commit then explicit retry; unavailable readback with no blind rewrite; changed generation; payload/endpoint/count/checkpoint/scope tamper; inactive generation; invalid null/object/duplicate generation results; cancellation/deadline/transport timeout; prior generation and unrelated-record sentinel byte preservation. Existing auth/target/schema/size tests also passed.

The real NewAnalysis/Client.Query/ProjectContextGraph/VerifyContextGraph path talks to a stateful synthetic local /rpc HTTP fixture in the devbox. The fixture stores bound rows and simulates commit/response loss. It is not a SurrealQL interpreter or an actual database acceptance test. No production, canonical case, database or DDL writes occurred.

**Correction to the earlier receipt:** the v2 archive was incorrectly labeled raw Git LF. Parent review found, and this lane independently reproduced, 5,485 exact raw-blob matches and 327 CRLF-only mismatches. The earlier 5,812-file comparison proved archive-to-extraction equality only. Its passing log remains valid for those archived bytes, not exact committed bytes. No newline-normalized comparison is accepted as source proof. All earlier archives and logs remain preserved.

The final v3 archive was explicitly created with:
`git -c core.autocrlf=false -c core.eol=lf archive --format=tar -o .u17-verification/source-rawgit-v3.tar ce4ebab24cb4c56cd00d8adb29cd25c950a1c700 modules/Probata/probata/modules/engine modules/Probata/probata/modules/forks/sbv`

Every archive member was compared directly with `git cat-file --batch` raw blobs from the selected committed tree: byte equality, length and SHA256, without normalization. All 5,812 regular files match; zero missing, changed, excluded or symlink entries. There are no nonmatching unused assets to exempt. No source code changed for this proof repair.

Final archive SHA256: b56570328bf6fc77dbf302dc02ffd70ee13e32c3d58ea9c83edbbd10f8490f1a.
VPS extracted source: /tmp/u17-surreal-recovery-20261025-v3 in the named devbox. All 5,812 extracted files matched raw Git hashes and lengths both before and after the focused package test.

Build inputs were inventoried with `go list -mod=vendor -race -deps -test -compiled -json ./surrealsink`: 453 packages, 938 repository inputs/metadata files, all matching raw Git. This includes engine go.mod/go.sum/vendor/modules.txt, SBV go.mod/go.sum, and the selected repository assembly input vendor/golang.org/x/sys/unix/asm_linux_amd64.s. C/assembly/headers selected from the Go toolchain and 14 generated inputs are separately recorded: 1,409 toolchain files plus 14 generated files, none missing. These external bytes have observed hashes, not repository-blob equality claims. Dependency test-file metadata not selected into a test variant is excluded from the final input inventory; the earlier broader inventory is preserved separately.

Final log: .u17-verification/proof-v3/tests-v3.log; SHA256 9bcd8225feb2e6bafc3b90170fb48f5ab941600a9c109b7bdc4aac68a3b96f3a.
Raw blob manifest: .u17-verification/rawgit-manifest-v3.json.
Final readback: .u17-verification/proof-v3/readback-after-final-v3.json.
Build inventory: .u17-verification/proof-v3/build-selected-rawgit-final-v3.json and build-external-files-final-v3.json.
Committed machine-readable receipt: HANDOFF-2026-10-25-U17-surreal-recovery-rawgit-proof.json. It contains exact commands, hashes, counts, runtime and artifact paths. Scratch archives/logs/manifests/scripts are untracked and intentionally retained; application source remains at ce4ebab24cb4c56cd00d8adb29cd25c950a1c700.

## Remaining module and release gates

1. Parent independently reviews this exact commit and source receipt before integrating/releasing. Nothing pushed, merged, deployed or owner-accepted here; no useful UI increment is claimed.
2. Actual SurrealQL/database acceptance requires an explicitly authorized isolated endpoint/database instance that satisfies the unchanged NewAnalysis guard (namespace fct, database analysis, DATABASE credentials) and its verified admitted schema. No such isolated actual target was supplied. Never test against canonical fct/analysis, weaken its guard, or provision a substitute as part of this repair.
3. U01 must supply committed actor-bound durable registry/result opener and authoritative registered source_version_id UUID distinct from opaque source_version_ref. Shared Activity/workflow/starter composition remains U01-owned.
4. U10 must supply committed typed graph artifact/assertion selection membership and exact resolver/revision contract; its dispatched 5ecb644b inspection was docs only. Do not treat caller pins as authority.
5. U16 retained-graph/v3 dispatched pin 8ab4e9eaa56f741d73a1292de2497448d03754cd requires collection_revision as canonical positive decimal int64 STRING and exact lane/generation/mapping/source pins. This repair neither incorporates dirty peer bytes nor integrates that adapter.
6. Later U17 work must preview/freeze exact selected assertions plus disclosed endpoint/source-support dependencies; preserve per-item queued/sending/saved/partial/stale/failed/unknown outcomes; reconcile exact destination identities; avoid whole-thread/neighborhood widening. The existing hash-requiring structural bundle is not silently promoted to a universal context-admission contract.
7. Existing legacy conversation writes/actions transfer whole human conversations, not AI; they do not implement selected assertion closure. The mounted /surreal page still needs the actual persistent queue, browse/add and source-linked curated record/graph view, with U04/U09 source return, actual desktop/phone/keyboard/reopen proof.
8. AI context remains permanently context; no evidence promotion or intake/review as-lived controls. Context_Files stays stopped. No paid/model calls, real case exports, held document retries or host lifecycle actions.
9. Existing sink/governed boundaries are reused. D107 Surrealist remains an advanced operator donor; no copy/install/adoption occurred. Exact upstream/license/framework/dependency fit is still required before later source adoption.

## History and publication

The current shared HANDOFF-CURRENT, COMMON-BRIEF, U17 brief, OWNER-CORRECTIONS-20261024, EARLY-GRAPH-RELEASE and GRAPH-ROUTING-AND-HINDSIGHT packet guided scope. Shared packet remains parent-owned. Root/module/engine instructions and current origin/main source were checked. Memsearch returned historical context, not a newer U17 implementation. The hosted docstore_related_updates(U17) preflight returned HTTP 403 Forbidden on 25 October; no raw database fallback was used.

Docstore governed publication/readback and indexing status are recorded in the adjacent publication receipt after the attempt. MEMSearch/Engram outcome publication is not verified by this handoff. Historical memory/search does not prove current deployment.

## Proof repair publication status

The 25 October proof-repair preflight again returned HTTP 403 for docstore_related_updates(U17). The previous write returned no document ID and its persistence outcome cannot be reconciled through the unavailable read path, so no blind duplicate publication was attempted. Updated hosted persistence/readback and indexing remain unverified; local corrected handoff and proof receipt are committed for parent review.
