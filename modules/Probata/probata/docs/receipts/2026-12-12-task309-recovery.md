# TASK-309 recovered Workbench implementation

Date: December 12, 2026. Session: Codex `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

Authority: owner-directed Antigravity recovery; existing [TASK-309](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-309), [DOC-320](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-320), and [approved plan](../../../../../docs/planning/2026-12-12-workbench-api-analysis-reconciliation.md).

## Source result

Preserved Antigravity's eight-file interface patch and existing smoke contract. Fixed a dangling removed-component reference, preserved selected/invalid native source pins in the shell, reused the existing clipboard hook, corrected responsive card-height precedence and coarse-pointer targets, and repaired a source-test false match. The original F1–F7 scope, approved visual tokens, section grouping, unwired disclosure, source exits and package-bound chat remain intact. No backend, schema, owner review decision, source data or deployment configuration is part of this source increment.

## Existing VPS verification

Used `propria-devbox-devbox-1` on Linode `100.124.0.81`, existing checkout `/home/kasm-user/work/Propria`. The clean checkout was fast-forwarded through Git bundles; no new checkout or worktree was created. Only the nine owned frontend files were overlaid. The existing frontend and shared-lint lockfiles were installed separately.

| Check | Observed result |
| --- | --- |
| Owned-file formatting | Passed; formatted bytes returned to the workstation for the exact commit. |
| Scoped ESLint | Exit 0, zero errors, five existing fast-refresh warnings. |
| Workbench TypeScript/Vite build | Initial build passed; final current-source build also passed with the production Dockerfile's 1024MiB heap setting. |
| Storybook build | Exit 0. |
| New T1 contract checks | 4 passed, 0 failed. |
| Full serial source smoke | 307 tests: 276 passed, 23 failed, 8 skipped. |
| Unchanged-baseline serial smoke | 303 tests: 272 passed, the same 23 failed, 8 skipped. Failure names match; no new failures from this patch. |
| Full lint | 13 formatting errors in three unchanged files; scoped changed-source lint passes. |
| Full formatting | Four unchanged files fail: SMS page, Geo AGENTS, Sources create-blocks and shared Platform client. |

The first `npm run smoke` repeated the successful build and was killed with exit 137. Kernel logs confirmed host memory exhaustion; the failing attempt is retained. Subsequent source contracts ran serially with a bounded 512MiB Node heap against the successful build. No repeat heavy build fleet was launched.

The later shared-client commit changes `CellPackageReceipt` types. A final build at a deliberately reduced 768MiB heap exited 134 with an explicit V8 heap-limit failure. The current production Dockerfile uses a 1024MiB heap. After checking available host capacity, the final check used that existing build setting and passed (exit 0; Vite 15.24 seconds). Both failed attempts remain in their logs.

The SHA-256 values for all nine formatted frontend files matched between the VPS-checked source and workstation bytes. The source increment was committed and pushed as `59f8e07c4cf603c17232eed8d1ce2c0ba66a9e56`. No production deployment was performed. The full lint/format/smoke gates and actual rendered acceptance remain outstanding; this receipt does not waive them or close the task.

Evidence logs remain in the existing devbox `/home/kasm-user/work/task309-*.log` and `*.exit`. This is a source verification receipt. The full repository gate is not green, and no deployed/browser acceptance is established by these results. TASK-309 must retain its outstanding acceptance explicitly rather than being closed from this receipt alone.

## Recovery references

The [recovery report](../../../../../docs/reviews/antigravity-recovery-20261212/README.md) contains the original frontier and all independent reports. The unfinished T2 SDK/helper/schema work and DOC-319 auth configuration remain outside this commit. Separate SMS writer changes and all other main-checkout edits are preserved.
