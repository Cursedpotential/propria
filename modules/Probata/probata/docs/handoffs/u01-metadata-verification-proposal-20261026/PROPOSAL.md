# U01 current-source verification proposal — inert, no execution slot

Codex / GPT-6 / U01, 2026-10-26. This is local preparation under the parent's direct assignment. No compiler, Go suite, VPS/SSH/staging, DB, browser, network/provider, configuration/lifecycle, indexing or deployment was invoked. Production/tests were not edited.

## Exact candidate and preparation

Candidate raw Git commit: `53077c077a71142c43dcca775c14fd632b60c48d`. Production remains `b46e92ed3a220d411f802811655eb919c155fafd`; new authority tests are `94ba4d9671b55e7a22200d37bf835d1579721941`. The independent supplement accepted preparation only, SHA256 `7dfdeb380b8771279bcac047598ec443deb6137f47eace68bb8e86074a5ebad7`.

`CURRENT-SOURCE-MANIFEST.json` inventories 5,499 raw Git input files totaling 70,107,733 bytes, with path, Git blob/mode, size and SHA256. Exactly 4,789 vendor inputs match the previously verified original stage; no dependency is installed, updated or downloaded. The remaining 710 files are in deterministic `current-source.tar.gz`: 1,585,004 bytes, SHA256 `7b4b7e4e2d1f56c55e78a123d4cfb47546e6e2b3c2c3961e3f2d7c1056eb26a1`. The historical tracked `tool-gateway.exe` is explicitly inventoried as an excluded build output, never copied as an input.

Compared with the original `752308` stage, 11 paths differ: the seven production changes and four test paths, including the earlier compatibility correction. Three paths are newly added. The complete changed-path list and all unchanged pins are retained. There are no removed prior input paths. The old `752308` production binary and `e11ab68` overlay tests are preserved historical evidence, not PASS evidence for this candidate.

## Proposed staging and prerequisites — not performed

New owned attempt: `/root/wb-u01-curated-20261026/attempt4-metadata-53077c077`. This path is required to be absent before later authorized staging. Its absence is not currently verified because SSH is outside this assignment. If it exists, stop and report; never replace, merge into, remove or clean it.

Only after explicit parent scheduling, first verify capacity and the pinned original inputs read-only. Then create this absent attempt exclusively with `input/` and `source/`. Stage the exact local control/proof files and the archive; validate archive SHA256, regular-file-only entries, no duplicate/traversal/link entries, exact 710-member allowlist and per-file bytes/modes before extraction. Copy each unchanged vendor file from the existing original `/root/wb-u01-curated-20261026/source/` to the new source tree, verifying hashes before and after. Use regular copies, not hardlinks or symlinks. Preserve original files untouched. Set new source files to mode 0444 or 0555 according to their recorded Git executable bit. Verify the exact 5,499-file membership, with no extras. No old output, cache or binary is repacked as current source.

The wrapper expects controls in `input/`: current manifest/archive, selected parents, exact expected subtest paths, environment, host/toolchain inventories, supervisor and CONTROL-PINS.json. It also requires its own reviewed wrapper to be staged unchanged. The outer delivery manifest pins all prepared files. No executable staging helper was run or scheduled here; the later staging action must be separately authorized and its concrete safe extraction/copy implementation reviewed.

Reuse the existing `/root/wb-u01-curated-20261026/toolchain` Go 1.26.9, cache, module-cache and tmp directories, preserving all previous attempt/log/source/output directories. The original complete toolchain inventory and host compiler/linker/libc hashes are pinned. Any missing/mismatched tool or source is a refusal, not permission to install, repair, rebuild an older revision or select a replacement compiler.

## Proposed commands and selected coverage

The new supervisor runs with nice 10, CPUs 0 and 1, GOMAXPROCS=2, GOMEMLIMIT=1024MiB, CGO enabled, the existing GCC-15 path and the exact allowlisted environment. Cwd is the new attempt's `source/modules/Probata/probata/modules/engine`.

Exactly one production build:

```text
go build -v -p 2 -mod=vendor -tags fts5 -trimpath -ldflags=-s -w -o <new-attempt>/proffer-starter ./temporal/cmd/starter
```

On accepted build completion only, record binary bytes/SHA256, `readelf -l -d --version-info` and `go version -m`. Never execute the application binary. Then one focused test invocation:

```text
go test -json -p 2 -mod=vendor -tags fts5 -trimpath -count=1 -parallel=1 -timeout=180s -run ^(<exact names from SELECTED-TESTS.json joined by |>)$ ./postgres ./runtimeapi ./temporal/cmd/starter
```

The names are source-located, not guessed: six new postgres metadata parents, ten starter composition/compatibility parents and eleven runtimeapi authentication/Case-scope parents. `SELECTED-TESTS.json` records each exact name, current source path/line and package. `EXPECTED-SUBTESTS.json` derives exact names from current literal lists/tables and `t.Run` expressions, including intermediate variant parents: 44 postgres, 10 starter and 68 runtimeapi subtest terminal paths (122 total), alongside 27 top-level parents. These are expected coverage counts, never pass counts. The native SQL integration parent is excluded entirely; absence of a DSN and its skip branch are not the selection mechanism.

`SIDE-EFFECT-REVIEW.md` records the selected call paths, no project TestMain/init finding, conservative import inventory, inspected dependency initializers, optional heic/tailscale_go exclusions, absence of discovered missing import directories, and the remaining limits of static transitive-initializer analysis. No provider, DB, Temporal or application access is needed by the selected bodies. No fake replaces a production component; existing controlled boundary fixtures remain explicitly distinguished from SQL proof.

## Supervisor, capacity and stop conditions

Reviewed base supervisor SHA256: `5d5c80c7e00267a93301048c24843a26ef27534c6ba5b90717e578fb787df4a0`. Inert extension SHA256: `6732cbbad6d0a92acd497bb61eebc5114a8ee3dc5b40e0a6c67c49d18370027f`. The diff and AST comparison are retained. Thirteen definitions remain AST-identical, including strict du ENOENT handling, role-independent resource floors, signal handling, child identity, WNOWAIT and stop/reap. Changed functions are only snapshot's current-attempt label and guarded's new cwd/start-memory/wall limits. The old execution main was removed; direct invocation of the supervisor refuses execution. The separate proposed wrapper is pinned in the delivery manifest and requires explicit `--execute-current-source` invocation after scheduling.

- At authorized staging and immediately before each command: MemAvailable at least 8 GiB. Runtime floor: 4 GiB; swap is not a reserve.
- Root free space: at least 20 GiB. `/data` free space: at least 1 GiB. They must remain distinct filesystems.
- Total allocated space for the entire original root, including old attempts, source/toolchain, current attempt, archives, cache and tmp: strictly below 12 GiB.
- Build wall bound: 1,800 seconds; focused compiler/test command wall bound: 900 seconds. Test binary timeout is additionally 180 seconds per package. Supervisor samples every five seconds plus bounded du calls; wall enforcement occurs at the next sample, not a real-time hard interrupt. Each du call has a 30-second timeout; monitor failure enters owned-child cleanup.
- Resource breach, timeout, monitoring exception or TERM/INT/HUP stops only the spawned verified process group/session, preserving its unreaped leader identity. Existing TERM then KILL/reap behavior is unchanged. No host/service/process sweep, reboot, cleanup or unrelated job stop.

The new extension and wrapper have only been Python-AST parsed and source-reviewed. The prior supervisor's successful Linux guard drills remain attributable to the old exact helper. Parent independent review must decide whether new focused harmless Linux guard checks are required and authorize them separately. No current helper drill has run.

## Required receipts and acceptance

Before and after, verify exact original source membership/hashes, original complete toolchain files/modes/internal links, fixed environment, pinned host compiler/linker/libc, current source membership/modes/hashes and all control pins. Retain source archive identity separately from the earlier source manifest. Any after-check mismatch forces accepted=false.

Each command gets its exact argv/cwd/environment, UTC start, actual child exit, elapsed time, observed completion flag, monitor/cleanup failures, stopped_for reasons, owned identity, fsynced resource samples and log SHA256. Parent records wrapper exit as well as RESULT.json. A command exit of zero alone cannot establish acceptance.

Parse actual Go JSON into parent/subtest/package terminal events. Record pass/fail/skip counts, package build failures, missing/unexpected parent and subtest names, duplicate terminals and non-JSON line locations. Acceptance requires all 27 expected parents and all 122 expected subtest paths to have exactly one PASS terminal, every selected package PASS, no skips/failures/missing/extra terminal cases, an accepted build/test supervisor receipt, and clean final input/resource checks. Build failure prevents tests; compile-only or partial JSON remains failure, not partial success. No retry or fallback suite is authorized by this proposal.

All outputs remain in the new attempt. Preserve failures, earlier stages/binaries/overlays and caches. No deletion, publication, indexing, merge, deployment or lifecycle action is included.

## Remaining prerequisites

Parent must independently review this proposal, helper diff/wrapper and side-effect limitations; retain U05's reserved heavy slot until explicitly reassigned; authorize a concrete safe staging action and exact execution slot; and perform the fresh permitted resource/path/input preflight. Current source remains uncompiled/unexecuted. Actual PostgreSQL/RLS/catalog authority, same-principal live reads, enrollment/mutation/status readiness and production image/ABI/configuration/rollback/live UX acceptance remain separate. A host binary linked on Ubuntu 26.04 is not automatically accepted for a different production image.
