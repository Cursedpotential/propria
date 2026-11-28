# U01 curated starter compatibility completed — 2026-10-26

Byline: Codex / GPT-6 / U01. **The authorized source-build and selected no-DB compatibility work is complete.** Production source is752308d2ac211cd72a129b6b6d2423dff97573cb. Final test source is **e11ab68bd5a0b37ca1e7e7bcaf9d29266908151f**, which changes only one test file. Parent controls independent acceptance, integration and release. This is not a production deployment or live application acceptance.

## Exact outcomes and retained failures

- Attempt1 remains UNACCEPTED: resource-monitor du ENOENT race interrupted supervision; leftover binary did not establish compiler exit or complete resources.
- Four actual Linux guard drills passed before the replacement, using real identity/waitid/killpg/reap operations: normal exit, monitor error, threshold and SIGTERM. Three failure drills remained failed command acceptances despite their harmless child handler exiting0.
- Attempt2 production build: supervised exit0,12.269seconds, approved task-owned warm cache; no monitor/cleanup failure. Binary55989776B, SHA256 **a84a19488d54b77f16aa190974a5a409617a0c52032052e9a01d0c0fed3a16c9**.
- Attempt2 compatibility aggregate remains exit1: **11 runtimeapi top-level tests and68 subtests passed**, but starter package compilation failed on absent vendored go.temporal.io/sdk/mocks. No executed test failed/skipped;10starter selections never ran. The original aggregate is not relabeled.
- Attempt3, after the reviewed test-only repair: **10 starter top-level tests and10 subtests PASS,0FAIL,0SKIP,0missing; command exit0 in29.072seconds**. Normal completion, no monitor/cleanup/postcheck/threshold failure; wrapper accepted=true. Only the starter package ran. Runtimeapi and the production build were not repeated.

The selected21 parent tests now have passing results across their two explicitly attributed test runs; there was no single successful21-test command. Attempt2's runtimeapi input bytes are unchanged by the starter-only repair.

Prior72-file build/failure/preflight packet is committed at **aa988f895a9e3074e47021a89dbd32af4d70c21e**, with handoff HANDOFF-2026-10-26-U01-supervised-root-build.md. Its Docstore record document:bif1e7ecsf5b9u7h40mp was independently read back exactly; MEMSearch af6e9a924de59f0c was expanded; Engram sequence19 metadata was verified, with service body redaction explicitly recorded. Current17-file overlay proof is adjacent under u01-starter-overlay-20261026/MANIFEST.json.

## One-file repair and review authority

Parent reviewed and authorized e11ab68's9insertions/3deletions in temporal/cmd/starter/context_native_read_compatibility_test.go. It replaces unavailable sdk/mocks with already-vendored sdk/client and existing syncDispatchClient from toolkit_library_sync_composition_test.go. ExecuteWorkflow increments a counter and panics if invoked; the final zero-call assertion remains. Every existing native route, authentication, explicit mode, legacy fallback, read-only transaction, unavailable dependency and untouched-catalog assertion is retained. Other nil embedded client operations cannot return successful workflow results.

New raw Git test: blob **a185604d815464a689668150c9a00a23782b8919**,4899B,SHA256 **85542f1e9c499f29cf63afd15bc61c53d9d32f8e402b45f2bcc0dfa2f0277d27**. Old raw Git test: a2646ebd6d10b2fb29e7e8d9ad4545c5037b42a9,4623B,SHA2569999ca8f4645a4bbc43d5a4a8b049f9ce16f8d7cb40d82ed70f7e29c1ee03703. Existing helper remained byte-identical at blob29c6fa627eb7d7b6376f1f0a3f78b6086efc4654,3748B,SHA256a59fb0dab677053ba1a8489b641486c00384876f3b1eef7cc71b6a4e5f4fc6fe.

No production source, go.mod, go.sum or vendor changes were made by the repair. Parent's final execution authority was read in full: dispatch/U01-STARTER-TEST-OVERLAY-SCOPE-20261026.md and governed document:vjb0vpyibwnvy99afl57.

## Overlay, complete inputs and execution

The original host stage was never overwritten. A new read-only raw Git test at /root/wb-u01-curated-20261026/attempt3/input/context_native_read_compatibility_test.go was used through a single Go overlay. Its257B JSON SHA256 is **cdfbf660330bb12ee1edb97727f6ab508243408020a55fd951c7d2ced8ceb7e3**. The pinned Go1.26.9 help output establishing the supported Replace mapping is preserved. The runtime filesystem limitation is irrelevant here because the replaced source is compiled test code, not a runtime-opened fixture.

Full logical final source/vendor manifest: **5496 files,70065258 input bytes**, exactly276bytes more than the original test input set. Manifest1181993B,SHA256 **f68c5fb89b55a96f9fe8cbcfd08e4854195fab0ef92423e3c399adf898c848b4**; independently computed locally and read back from host. It differs from the original verified set only at the test file above, matching the entire engine delta between752308 ande11ab68.

Frozen reviewed wrapper **c7e9c4f1e121da37ad42bacfd0984e19a40bce86e0020205460b0b7e1ec80227** imported the unchanged supervisor **5d5c80c7e00267a93301048c24843a26ef27534c6ba5b90717e578fb787df4a0** without calling its main. Parent found and required a wrapper postcondition correction before execution: changed overlay/input bytes or final resource violations must force accepted=false. The earlier wrapper is preserved as wrapper-before-predicate-fix.py and was not executed.

The exact starter command, environment, selection and exits are retained in attempt3/starter-compatibility-command.json and -receipt.json. It used the pinned Go, nice10, CPUs0/1, -p2, vendor-only resolution, fts5, trimpath, count1,180-second test timeout, the one-file overlay and an anchored regex of only the10 missing names. GOPROXY/GOSUMDB were off, GOTOOLCHAIN local, CGO1, GOMAXPROCS2 and GOMEMLIMIT1024MiB. Source/cache/tmp stayed under the approved root filesystem.

## Postchecks and measured resources

All **5496 original source/vendor inputs,70064982B**, and **11543 toolchain entries** still matched after tests; original source membership remained exactly5496. Overlay and input hashes remained unchanged. The read-only permissions were independently read back as0444 for wrapper, overlay and input. The owned process leader was absent after successful cleanup. Both attempt1 and attempt2 binary files remained present at55989776B with the same SHA256; successful production-build provenance remains752308.

Seven durable attempt3 samples: peak total task allocation1595613184B; minimum MemAvailable10596777984B; minimum root free111488716800B; minimum /data free1309073408B. No duENOENT diagnostics or resource violations. Final values and no-violation result are separately retained. These are sample extrema, not claims about unobserved instantaneous values.

Schema note: the frozen supervisor's components key named attempt2 measures its active ATTEMPT path. For this pass it measures attempt3; the literal key does not mean the old attempt2 directory or binary shrank. Independent file readback verifies preservation.

## Scope and remaining parent gates

This exercises the actual native composition and Case scope handler against a deliberately unavailable DB boundary, in-process authentication/mode/error paths, and existing mount/routing tests. It does not claim successful SQL authority or a production user journey. No PostgreSQL fixture setup, DB connection, application/provider HTTP, browser, download, service/container lifecycle, cleanup, image build, merge/push or deployment occurred.

The host executable needs /lib64/ld-linux-x86-64.so.2, libc.so.6 and libm.so.6, with maximum referenced GLIBC2.34; it was built using Ubuntu26.04/GCC15/glibc2.43. Production Debian image/runtime compatibility, actual native SQL/RLS/grants and approved identifiers, production configuration/rollback, deployment and authenticated live acceptance remain parent-owned gates. The coordinator was notified as soon as the scoped job exited so its U05 resource hold could be released.

Current proof files and raw Git blobs are independently checked against the adjacent manifest. Governed publication, memory indexing and parent independent acceptance are recorded separately from these build and test outcomes.