# U01 safe staging and launch preparation — inert, separately reviewed

Codex / GPT-6 / U01, 26 October 2026. **No supplied helper has been executed or imported. No staging, allocation, compiler, suite, guard drill, SSH, network, service or deployment action has occurred.** This extends the accepted inert proposal and grants no execution slot. U05 retains its exclusive heavy attempt.

## Authority, dependencies and observed runtime pin

The complete owner scope `U01-SAFE-STAGING-PREPARATION-SCOPE-20261026.md` was read and its 6,558-byte SHA256 verified as `2a44cf2febd6d3c9b05ec6f8a2175ec1345943b1fcdd72987e6c36f7af9f962f`. Parent identifies its exact governed copy as `document:f3vrmpcn7j2xn41l4gqb`; no connector/network read was made under this local-only assignment. The full 9,302-byte independent report was read and SHA256 verified as `189232e8ef43e8d7deda66afbac04d0d0516982a2048e3b6267fa112fd17379d`.

The brief matches actual accepted source. No production/test/helper correction or replacement was needed. Accepted proposal commit is `f8606feb836bbc4ffcd1081773d88c24bed317ef`; source candidate is `53077c077a71142c43dcca775c14fd632b60c48d`. Immutable dependencies:

| Artifact | SHA256 |
| --- | --- |
| Accepted outer MANIFEST.json | `8cb5999904cce39e3942743ad78633183f8b226725be5ec09b23571480d03712` |
| Current-source archive, 1,585,004 bytes | `7b4b7e4e2d1f56c55e78a123d4cfb47546e6e2b3c2c3961e3f2d7c1056eb26a1` |
| Existing supervisor | `6732cbbad6d0a92acd497bb61eebc5114a8ee3dc5b40e0a6c67c49d18370027f` |
| Existing wrapper | `c6c53d106aa6369d5f1dffbbf2550fe439c4974d0651df33a716930a25f9f0bb` |

These and all other accepted artifacts remain unchanged. This separate bundle's `STAGING-MANIFEST.json` pins `stage.py`, this proposal, the safety review and exact parent runtime receipt. Its exact digest must come from the parent's independently reviewed delivery, never from a self-reported runtime file.

The parent subsequently supplied a bounded read-only observation at `2026-10-26T16:21:28.600754Z`. Its exact receipt, `PARENT-PYTHON-RUNTIME-PIN-20261026.json`, SHA256 `396348ca832a7f47362f6c53737a78b884b21ac8422eb36f4d2d438a0266a445`, is copied unchanged into this bundle. `/usr/bin/python3` links to `python3.14`; resolved `/usr/bin/python3.14` is 7,477,160 bytes, mode 0755, SHA256 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`. This is the explicit runtime binding; no executable identity is guessed. Future preflight rechecks the symlink, content, size, mode, observed device/inode/mtime and current non-optimized isolated state. Exact current `sys.version` and the du executable fingerprint are recorded and compared before/after; no prior du content pin or full Python shared-library/stdlib closure is claimed. The receipt's host machine-id hash is retained as parent-observed metadata, not independently reverified here. No U01 network/runtime observation was performed. The earlier null runtime template remains preserved in local scratch only and is superseded by this exact parent receipt.

## Fixed future paths and separate authorities

All paths below are under `/root/wb-u01-curated-20261026`; none has been inspected or created remotely:

- `metadata-proposal-f8606feb8/`: exact 20 accepted outer artifacts plus their accepted MANIFEST.json; no extras.
- `metadata-safe-stage-20261026/`: this separate bundle's manifest and exactly its listed artifacts; no extras.
- `metadata-runtime-pin-20261026.json`: independently approved runtime identity binding.
- `attempt4-metadata-53077c077/`: must be absent before stage. Existing directory, file or symlink is a refusal. No automatic replacement, retry, resume or cleanup.
- `metadata-stage-invocation-20261026.log` and `metadata-launch-invocation-20261026.log`: future caller-retained exclusive stdout/stderr transcripts, outside the exact bundle trees. Their allocation counts toward the owned-root budget.
- `metadata-stage-exit-20261026.json` and `metadata-launch-exit-20261026.json`: future caller-created exclusive/fsynced actual process exit receipts. Record command, cwd, UTC start/end, trusted plan/runtime/outer hashes and actual exit; never overwrite an earlier receipt.

Transferring these bundles, creating transcript files and revalidating runtime pins are separate future staging-preflight actions that require parent scheduling. This preparation performs none of them. Parent must validate local-to-remote transfer hashes and safe parent resolution before invoking any supplied code. A self-check cannot establish which bytes were loaded before interpreter startup.

## Exact proposed invocations and environment

After independent review of this bundle, the proposed argv is exactly (the plan digest is provided in the final delivery manifest):

```text
/usr/bin/env -i PATH=/usr/bin:/bin LANG=C.UTF-8 LC_ALL=C /usr/bin/python3.14 -I -S -B /root/wb-u01-curated-20261026/metadata-safe-stage-20261026/stage.py stage --plan-sha256 <STAGING_MANIFEST_SHA256> --runtime-sha256 396348ca832a7f47362f6c53737a78b884b21ac8422eb36f4d2d438a0266a445
```

Cwd: `/root/wb-u01-curated-20261026`. The remaining plan-digest placeholder must be filled from the reviewed delivery; this command is not an execution authorization. Before invocation, the caller must independently hash the exact interpreter and helper against their trusted receipts. The helper also checks its manifest membership, path and bytes.

The helper explicitly refuses `sys.flags.optimize != 0`, `-O`, `-OO`, any `PYTHONOPTIMIZE` variable, non-isolated execution, enabled site initialization, bytecode writes, or any environment key/value outside the exact three-entry allowlist above. Its own checks use explicit exceptions rather than Python assert, so optimization cannot disable its refusal. Existing wrapper/supervisor asserts remain unchanged and are protected by the same non-optimized launch contract.

Stage success is only source staging success. Later, under a **separate explicit launch authorization**, use the identical argv with `launch` in place of `stage`. It verifies accepted staging and unchanged file identities, then durably writes `LAUNCH-PREFLIGHT.json` and replaces its process via `execve`, without starting a detached process:

```text
/usr/bin/python3.14 -I -S -B /root/wb-u01-curated-20261026/attempt4-metadata-53077c077/input/wrapper.py --execute-current-source
```

Wrapper cwd is the anchored attempt directory and environment remains the exact three entries. The unchanged wrapper supplies its separately pinned Go child environment. The caller waits for this foreground process and retains the actual exit code plus the wrapper's RESULT.json; LAUNCH-PREFLIGHT.json is not a build/test receipt. The caller's exclusive transcript/exit recording must survive ordinary failure and be fsynced. SIGKILL/host loss may prevent an end receipt; absence is an incomplete attempt, never success. No new launcher process-group stop mechanism is introduced; the existing reviewed wrapper/supervisor owns compiler-child cleanup.

## Staging implementation and capacity

`stage.py` opens each existing directory component using O_DIRECTORY/O_NOFOLLOW and anchors the owned root by descriptor. The root and intermediate input directories must be owned by the executing account and not group/other writable. File reads capture an O_PATH/O_NOFOLLOW descriptor first, reject nonregular/multiple-link/oversized objects, reopen that captured regular object through `/proc/self/fd`, then verify inode/device/mode/link count/size/mtime/ctime before and after reading and against its named entry. Hash/length checks are mandatory. Files cannot silently change between validation and copying.

Before attempt allocation, it verifies the entire separate staging manifest, all 20 accepted outer artifacts plus MANIFEST.json, exact wrapper/supervisor identities, all original source and toolchain membership/pins, fixed environment and named host-tool hashes. The existing toolchain inventory contains 11,543 entries and no symlinks; a new link is rejected. The original source manifest, vendor files and inventories remain untouched. Host compiler/linker/libc paths may resolve through distribution directory links, but the explicit real target and content hash are recorded and compared again.

The 710-member archive is fully checked in memory before allocation. No general-purpose extract/extractall call is used. Only canonical relative POSIX regular-file entries with exact expected names, modes, lengths and hashes are accepted. Absolute paths, traversal, backslashes, duplicate entries, links, devices, wrong modes, extras and omissions fail. New output paths are constructed through anchored descriptors and exclusive O_CREAT/O_EXCL/O_NOFOLLOW writes. Vendor bytes are read again from their pinned original file identities and copied independently; output device/inode must differ. No hardlink, symlink, rename, truncate or overwrite operation is used. Files finish as 0444/0555 and directories as 0700.

Admission requires at least 8 GiB MemAvailable, 20 GiB root reserve, 1 GiB `/data` reserve, distinct root/data filesystems and total allocated bytes strictly below 12 GiB. Before stage, reserve the complete current source bytes, duplicated outer controls, 8 KiB per source input for filesystem overhead, and another 256 MiB margin inside both the root reserve and task cap. The incoming bundles and previous artifacts already count in `du`. Before launch, require an additional 1 GiB of headroom; this does not replace runtime monitoring. No cache or old output is removed to create space.

During verification/copy, memory floor is 4 GiB and the same disk/task floors apply. Sample every 64 checked files or after two seconds; `/usr/bin/du` has a 30-second timeout and accepts no errors or disappearance diagnostics during staging. A 1,800-second overall stage/preflight deadline is checked between bounded reads/writes. These are sampled soft bounds, not filesystem quotas or a hard real-time interruption of blocked kernel I/O. Input reads are capped at 128 MiB per file and receipts at 16 MiB.

After staging, verify exact source/control file and directory membership, all bytes/hashes/modes, single-link regular files and original inventories again. Unexpected empty directories also fail. Record the original-input identity digest/count and complete staged-input fingerprints. Later launch requires these fingerprints to equal the accepted staging record, so same-byte replacement is still rejected.

## Retained failures and acceptance boundaries

The helper's exit is 0 only for successful stage, or it execs the unchanged wrapper whose eventual exit the caller records. An exception returns 1; parser/bootstrap failures are also nonzero. Before allocation, errors appear in the caller-retained transcript and create no attempt. After exclusive mkdir, write STAGE-CLAIM.json, then either STAGE-RESULT.json or STAGE-FAILURE.json. Failure receipts bypass the expired work deadline but retain a bounded size, allowing timeout evidence to be written. If opening the newly created directory or writing a receipt fails, the transcript records failure and the partial attempt remains. No pre-existing path is reused.

Launch refuses unaccepted staging, mismatched plan/runtime binding, changed inputs or a prior launch/execution receipt. It writes LAUNCH-PREFLIGHT.json or LAUNCH-FAILURE.json exclusively. It does not retry a failed build, install dependencies or alter the accepted source or wrapper.

The source build and exact 27-parent/122-subtest selection remain the accepted wrapper's responsibility. Actual SQL/RLS/catalog permissions, same-principal native reads, production image/CGO ABI/configuration/rollback, deployed functionality and owner acceptance remain open and separate.

## Unexecuted guard-drill proposal

Parent must review a concrete harness and separately authorize any drills; none is supplied as an executed result here. Allocate only a new absent fixture directory, for example `/root/wb-u01-curated-20261026/guard-metadata-staging-20261026`, under the same capacity cap, with a proposed 128 MiB fixture allowance and at most five minutes per drill. Retain every fixture and log; no tempfile context manager or automatic cleanup. Use the same pinned non-optimized interpreter.

1. Entry/optimization refusal: exact frozen stager under `-O`, `-OO`, PYTHONOPTIMIZE, missing -I/-S/-B or extra environment. Expect nonzero and no attempt allocation. These are controlled negative invocations, not permission to launch the wrapper under optimization.
2. Descriptor and copy primitives: existing destination, symlinked parent/file, special-file metadata, same-byte file replacement, concurrent write, wrong modes and unexpected empty directory. Use only owned drill fixtures and retained renames. Verify no overwrite and no outside-guard write. Exercise exact frozen functions through a reviewed harness; record that primitive tests are not end-to-end accepted staging.
3. Archive rejection: controlled malformed archives with absolute/traversal/duplicate/link/device/extra/wrong-mode/wrong-hash members, checking refusal before output creation. Successful accepted-archive validation may read the real pinned archive, but do not allocate the real attempt during a drill.
4. Resource/failure receipts: controlled monitor exceptions, low admission memory, runtime floor, expired deadline and output failure. Expect failure and retained partial evidence. Mocked metrics prove branches only, not real host availability.
5. Exact supervisor extension: adapt the already reviewed harmless-child harness in a separate reviewed harness artifact, preserving the supervisor file. Exercise normal completion, monitor exception, resource violation, TERM handling, the new 8 GiB start gate and sampled wall timeout. Substitute only the compiler child with a named harmless Python sleeper and controlled metric inputs, explicitly recording substitutions. Observe child identity, WNOWAIT, descendant cleanup and durable receipts. Do not run Go, services or providers in a guard drill.

Remaining gates: parent independent helper/proposal review, fresh revalidation of the supplied runtime pin, safe transfer and transcript/exit-capture implementation, any separately approved harmless harness/drills, fresh path/capacity/input readback, explicit staging authority, then separately explicit launch slot after U05 ownership permits. This document does not infer any of those permissions.
