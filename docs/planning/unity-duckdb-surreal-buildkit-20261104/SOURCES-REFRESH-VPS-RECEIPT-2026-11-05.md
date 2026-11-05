# Sources refresh VPS verification — 2026-11-05

Frozen clean source at capture: df29eb478c3189a87519368928cfcc4b9a473192. Web snapshot 94716e167451ed411670c1d87e18f2440b9bbc81869bf7a756d476ee6eb8737c; 649 files, 7036339 source bytes. Archive SHA256 6c7a92db57e7e84d578d1a41e92b53d6f66bddf1b8710ac6029153c0e6c96629. All transferred files independently hash-verified; post-gate source comparison found no changes. Existing ovh-files-ts devbox only. No push or deployment.

Authorization: owner approved the original 647-file candidate in this chat and separately approved subsequent Workbench source/test/compiled-asset verification in coordinator chat user message 01a1ad6c-1a66-71b2-aa4b-66b5e23279c5 at 15:35 EST. This lane read the actual human reply. Transfer rejection is resolved for this bounded scope. Earlier 676265407183441d snapshot built successfully but was superseded for combined verification by the clean df29 candidate; it remains preserved.

| Gate | Result | Seconds |
|---|---|---:|
| Build | Passed | 46.22 |
| Lint | Passed; 0 errors, 41 warnings | 56.30 |
| Storybook | Passed | 21.37 |
| Initial web-only smoke | 270 passed, 1 failed, 8 skipped | 42.74 |
| Corrected-layout smoke | 271 passed, 0 failed, 8 skipped | 43.96 |

The initial failure is smoke/intake-selection.contract.test.mjs:338, "workspace controls use the approved semantic tokens with accessible contrast": ENOENT for /docs/design/workspace-system/tokens.css. Its monorepo-relative fixture was absent from the flattened web-only snapshot. Verification ownership correction only: preserve the exact frozen web bytes in a monorepo-shaped test copy, supply unchanged approved tokens.css, and rerun the complete smoke suite. No application/test assertion was edited to hide a failure. Token SHA256 496ac9e95e9d0dd8cf6e54c0c13ce6f53d12a50f8036ae8f0da6fc5b1025208d; rerun log SHA256 31864b495af1dd1c14299d4863967ecb7a9bfd0986eb71a5635035c9868923ad. This resolves the reported 270/1/8 failure for df29 specifically.

Focused browser: sources-live-refresh.mjs SHA256 863edbf7d2f9510b99412834823834c517f79ff799f42823ea378992aefe4491, shared helper SHA256 8e39868529a87b56d5ed89459bd4402a041ac1ed9d19519c7027919fa76d051d. Real same-origin read APIs through an authenticated loopback proxy; actual existing catalog selection, no mock responses or injected membership.

- PASS hide/reopen: Studio successful read count 1 -> 2; catalog 5 -> 6; streams 2 -> 3. Same Sources panel instance, existing unit/occurrence/version pins, local unsaved name draft and command-storage identity retained.
- PASS real reconnect: disconnect only the audit-owned proxy stream; Studio reads 2 -> 3, catalog 6 -> 7, streams 3 -> 4. Local draft retained.
- PASS no application writes and zero runtime errors.
- UNTESTED: missed external record mutation plus populated membership/staged command recovery. No synthetic member or request identity was injected. These require an available authorized backend case and remain separate from the proven refetch behavior.

Private browser receipt/screenshots: modules/Probata/probata/.local/sources-refresh-browser-20261105-94716e167451ed41/. Visual inspection of sources-return-refresh.png confirms a visible New container name input boundary in this candidate. The full original-membership workflow is not certified by this read-only run.

Remote root: /home/kasm-user/workbench-audit/sources-membership-build-20261105-94716e167451ed41. Original gates under logs/, corrected-layout smoke under logs/smoke-layout.log and smoke-layout-result.json; focused browser under refresh-audit-v2/out/. Local gate receipts under to_be_deleted/sources-vps-build-20261105/results-94716e167451ed41/.

Newer shell fb53928a7 and subsequent reader-route edits are outside this frozen snapshot. Final release verification must name its own exact committed source. Hosted folder-visibility investigation is separate and ongoing; no scan or move is authorized by this receipt.
