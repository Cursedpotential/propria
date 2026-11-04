# U01 curated starter: supervised build and compatibility blocker — 2026-10-26

Byline: Codex / GPT-6 / U01. Source candidate **752308d2ac211cd72a129b6b6d2423dff97573cb**, baseline **a3b5453f39bcef6a0485378ccbbf9ed64343cc8b**. Parent controls integration, configuration and release. This receipt preserves the first failed monitor, reviewed repair, actual Linux guard drills and the single authorized replacement. No production source changed in this increment.

**Readback:** replacement build exited **0** with normal completion and successful monitoring/cleanup. Compatibility command exited **1** because the starter test package imports a Temporal mock package absent from the pinned vendor tree. **11 runtimeapi top-level tests and 68 subtests passed; 10 selected starter tests did not run.** No individual executed test failed or skipped; the starter package build failed. This is not a complete compatibility PASS.

## Authority and exact inputs

Original amended scope: document:0gtd9jl3mi9xlswgmlf9 and dispatch/U01-ROOT-BUILD-SCOPE-20261026.md. Replacement scope: document:vl5by4ew8hl7grajl4nw and dispatch/U01-ROOT-BUILD-REPLACEMENT-SCOPE-20261026.md, both read in full and checked against local scope. The approved host is ovh-files100.91.190.107 and sole build root /root/wb-u01-curated-20261026.

All **5496 source/vendor files, 70064982 bytes**, and **11543 Go toolchain entries** were verified before/after the replacement. Independent post-run membership readback found exactly5496 source files and11543 toolchain files/links, zero unexpected or missing entries. The tracked unrelated Windows executable stayed excluded from Linux staging. Source remains exact752308; no go.mod/go.sum/vendor or production source change.

The source manifest and full toolchain before/after inventories are retained in the adjacent proof directory. Large files use deterministic gzip with both stored and original byte counts/SHA256 in MANIFEST.json. Go1.26.9 executable SHA256 is e90c4e12df236ea0c2e7536fd68da8a47fc0b585c19588bf6c1a70cfc296a0f9; all compiler/link/cgo identities match the earlier feasibility receipt.

## Attempt1 is unaccepted and preserved

The original supervisor exited1 at13:52:45UTC when du raced normal CGO/compiler temporary-file removal. CalledProcessError escaped resource sampling; the separate compiler group continued and produced an executable. Compiler exit status and complete continuous resource history were not captured. Four printed build snapshots through93.28seconds and the exception were recovered from the execution record. The exact original runner, logs and post-readback are retained; an executable alone is not a PASS.

Post-attempt1 readback at14:00:51UTC independently verified5496 source identities and11543 toolchain byte identities. Its55989776-byte output SHA256 was a84a19488d54b77f16aa190974a5a409617a0c52032052e9a01d0c0fed3a16c9. The source and failure are not rewritten as successful history.

## Supervisor repair and real Linux preflight

Parent reviewed frozen supervisor2.py SHA256 **5d5c80c7e00267a93301048c24843a26ef27534c6ba5b90717e578fb787df4a0**. It accepts only a numeric du total and exact owned-path ENOENT diagnostics, fsyncs each sample, preserves command/exit/error receipts, verifies an unreaped child's group/session/starttime before group signals, restores the child's signal mask and blocks supervisor termination through receipt writing. Other errors and thresholds reject acceptance even if a child exits0.

Seven local guard checks passed. The earlier two local test-harness failures are retained; they were an uncaught intentionally raised error and a missing Windows adapter for waitid, not product tests. Those checks used an actual disposable Windows child but mocked Linux identity/group APIs.

The authorized Linux preflight then ran four harmless Python drills with **actual Linux identity/waitid/killpg/reap APIs**, no Go invocation: normal exit, monitor error, memory threshold and SIGTERM. All four passed. Normal cleanup preserved exit0. The three failure drills stopped/reaped the owned child and descendant and preserved the expected failure plus partial durable samples. No unrelated process or service was signaled. Each requested template, actual harmless command, PID/group/session, descendant reap and receipt is retained under guard-preflight/.

## Replacement build and compatibility

The one replacement started14:14:27UTC and completed in12.269seconds, using the explicitly approved existing task-owned cache. Its empty verbose log is consistent with cache reuse; no claim of a second cold compilation is made. Command:

```text
nice -n 10 taskset -c 0,1 /root/wb-u01-curated-20261026/toolchain/bin/go build -v -p 2 -mod=vendor -tags fts5 -trimpath -ldflags=-s -w -o /root/wb-u01-curated-20261026/attempt2/proffer-starter ./temporal/cmd/starter
```

Build receipt: exit0, completed_before_cleanup=true, failure=null, no threshold/cleanup failure. Output **55989776 bytes**, SHA256 **a84a19488d54b77f16aa190974a5a409617a0c52032052e9a01d0c0fed3a16c9**; it is byte-identical to the unaccepted attempt1 output, but has its own successful supervised completion.

The selected compatibility command began14:14:39UTC and exited1 after43.985seconds. It used -json -p2 -mod=vendor -tagsfts5 -trimpath -count=1 -timeout=180s and the exact anchored21-name selection in attempt1/logs/selected-tests.json, across runtimeapi and temporal/cmd/starter. No PostgreSQL fixture test was selected.

Exact blocker: context_native_read_compatibility_test.go:14:2 cannot find module providing package **go.temporal.io/sdk/mocks**, import lookup disabled by -mod=vendor. Runtimeapi completed11 top-level tests plus68 subtests successfully. All10 starter selections are recorded missing in attempt2/RESULT.json; the package build failure is separately present in compatibility.log. The test-event count79pass/0fail/0skip must not obscure that package failure.

Smallest proposed correction, not applied by this receipt: use existing starter test sibling toolkit_library_sync_composition_test.go's syncDispatchClient, which embeds already-vendored client.Client, with an explicit failing ExecuteWorkflow callback. This removes the new mock import without changing production code or dependency files. Parent must scope the test-only correction and bounded rerun; no retry loop was started.

## Resources and ABI limits

Fourteen durable replacement samples were retained. Peak task allocation1548492800B; minimum MemAvailable10744483840B; minimum root available111534870528B; minimum /data available1375965184B. Cache peak1036283904B; tmp53997568B; attempt2 directory56115200B during samples. No tolerated duENOENT diagnostics occurred during the replacement, and no threshold fired. These are measured sample extrema, not unobserved instantaneous maxima. Final observations are separately retained.

GOENV=off, GOWORK=off, GOTOOLCHAIN=local, GOPROXY=off, GOSUMDB=off, CGO_ENABLED=1, GOMAXPROCS2 and GOMEMLIMIT1024MiB were explicit. GOROOT/cache/module-cache/tmp/output/logs stayed under the authorized root filesystem. No download/install, prior unrelated cache, /data output, DB, service lifecycle or production change was made.

Host Ubuntu26.04 used GCC15.2.0-16ubuntu1, binutils2.46-3ubuntu2, glibc2.43-2ubuntu2.4; prior devbox used GCC13/glibc2.39. ELF interpreter is /lib64/ld-linux-x86-64.so.2, NEEDED libc.so.6 and libm.so.6, maximum referenced GLIBC version2.34. Full ELF/build-info and compiler hashes are retained. This host build does **not** establish the production Debian bookworm image/runtime/configuration/rollback gates.

## Remaining release gates

Starter compatibility remains blocked by the test-only import. Real native SQL authority/RLS/grants, approved identifiers, authenticated live HTTP, production image/configuration/rollback, parent integration/deployment and user-facing acceptance remain separate and unverified here. Prior historical SQL receipts are not relabeled as current candidate proof. Parent receives this exact packet for independent review; U01 does not deploy.

Evidence: adjacent u01-root-build-20261026/MANIFEST.json enumerates72 preserved proof files with exact byte identities. Governed publication and memory/readback receipts will be recorded separately after this source receipt is committed.