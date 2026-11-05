# Sources VPS build verification — 2026-11-05

Byline: Codex verification agent `scan_mapping`, parent Sources repair chat. Scope: exact source snapshot and sequential verification in the existing VPS devbox. This receipt is source/build evidence, not deployment or live membership acceptance.

## Result

| Gate | Exact command | Exit | Result | Seconds |
|---|---|---:|---|---:|
| Build | `npm run build -- --configLoader runner` | 0 | TypeScript and Vite passed | 48.38 |
| Lint | `npm run lint` | 0 | 0 errors, 41 warnings | 57.03 |
| Postbuild smoke | `node --test --test-concurrency=1 smoke/*.test.mjs` (sorted paths expanded by runner) | 1 | 263 tests: 252 passed, 3 failed, 8 skipped | 42.08 |
| Storybook | `npm run build-storybook` | 0 | Static Storybook built; chunk-size warnings remain | 21.70 |

The full smoke gate is not green. Its three failures are explained below. The membership reconciliation checks did not fail. `SMOKE_BROWSER` was explicitly unset: skipped browser journeys are not browser proof. A separate browser-verification agent received the final `dist` path.

## Exact source identity

- Captured after `membership_client` reported final fixes ready and after the parent's final hook correction allowing a previously excluded individual file to be rechecked.
- Snapshot manifest SHA-256: `cd8061e9af15b3753b58f4241c0d7d2853f715da16f25a41e8378db94e704fc9`.
- 636 files; 4,835,367 source bytes.
- Archive SHA-256: `bfc9574986e19a29c6f2f6c233091fd07c74bc92c3c9690d8c4f95beffdc2576`.
- Local archive: `E:/AI_Workspace/Projects/Propria/to_be_deleted/sources-vps-build-20261105/web-cd8061e9af15b375.tar.gz`.
- The archive contains `web/` and `source-manifest.json`. The manifest records relative path, byte count and SHA-256 for every source file; its canonical JSON bytes define the snapshot hash.
- Every file was verified after remote extraction. A final remote verification found zero changed source files after all gates. The first post-gate local comparison also found zero changed captured files. A later local comparison during receipt writing found one concurrent change: `src/components/intake/native-chatgpt-panel.tsx`. The tested snapshot remains intact; these gate results do not cover that newer native-panel edit. The Sources membership files still matched the tested snapshot.
- Source bytes were preserved exactly, including Windows CRLF endings. No line-ending conversion was performed.
- Excluded directories: `node_modules`, `dist`, `storybook-static`, `build`, `.git`, `.claude`, `.remember`, `_stale`, `.cache`, `.vite`, `.vite-temp`, `test-browser-profiles`, `u04-receipts`.
- Excluded file patterns: `*.log`, `*.tsbuildinfo`, `.env`, `.env.*`.

An earlier snapshot `93b010d554f1ba30efda75f0817ef2db415bc05ad044702d6b42b4285b8858e5` passed its build, but was superseded when the parent supplied the last hook correction. It remains preserved and is not the final verification target.

## Existing environment and isolation

- SSH alias: `ovh-files-ts`.
- Existing container: `devbox-pd3xc78ahqkfswq12bpfqgy1-20261104T061320`.
- User: UID 1000, `kasm-user`; Node `v22.23.4`.
- Final remote snapshot: `/home/kasm-user/workbench-audit/sources-membership-build-20261105-cd8061e9af15b375`.
- Existing dependency source: `/home/kasm-user/context-review-web-014128bd8/modules/Probata/probata/modules/workbench/web/node_modules`.
- Snapshot-local `web/node_modules` is a real directory with per-package symlinks and a `.bin` symlink to the existing installation. Scoped-package directories are local too. Dependency cache directories were not linked, so new project caches remain in the owned snapshot.
- No package installation, new container/service, model execution, source mutation, Git action or deployment occurred.
- Commands ran sequentially with `NODE_OPTIONS=--max-old-space-size=4096`, `RAYON_NUM_THREADS=2`, `CI=1`, `STORYBOOK_DISABLE_TELEMETRY=1`, isolated `TMPDIR` and npm cache, and reduced process priority (`nice +10`).
- Initial resource readback: 8 GiB devbox memory limit; approximately 0.36 GiB used; approximately 14.68 GiB host memory available; 104.8 GiB free disk.
- Local PowerShell initialization had failed with `System.OutOfMemoryException`. Subsequent local transfer/inspection used a small Python process from `cmd.exe`; heavy verification ran only on the VPS.

Dependency qualification: 42 of 43 current direct lock versions matched the retained installation. `regl-scatterplot@1.16.0` was absent from both the retained remote installation and the current local installation; no runtime source import was found, only donor metadata. Native Linux Rolldown, Lightning CSS and Tailwind packages were present. The remote and current lockfiles differ, so this is not a clean `npm ci` proof. The actual build and gates above used the stated retained dependencies.

## Smoke failures and attribution

1. `smoke/dremio-donor.contract.test.mjs:33`: pinned LICENSE/NOTICE bytes differ. LICENSE actual SHA-256 is `09e013d2fbe968a46f5fd6c1dce9f0b0ab4b6758d41db8cb324b5c72f88fc6c5`; expected is `1c9b37c4ea7218ccdc70e72b32b094559dc39ce5b284a9834369062f80917bc6`.
2. `smoke/dremio-donor.contract.test.mjs:42`: pinned upstream copy bytes differ; the first reported copy is `upstream/dac/ui/src/components/Tree/TreeNode.jsx.txt`, actual `f796d633710be202c88be9be0b658ba82316a5bbefa0aca0316734b9c774bde2`, expected `56aeb3a6c07e0b9f6353d002c75b4544fd77e17534b171c573aa26602c615d93`.
3. `smoke/intake-selection.contract.test.mjs:333`: the Source Package composition assertion expects `UnitProcessProgress`, `ContainerStudioPanel`, and no `IntakeCompactCard` in `src/app/unit-workspace/page.tsx`. The missing condition is `ContainerStudioPanel`.

For the first two failures, a read-only, in-memory diagnostic compared all 104 donor pinned records (LICENSE, NOTICE, upstream files and icons): 104 differ only by CRLF versus LF; after in-memory CRLF-to-LF conversion, all 104 hashes exactly match their pins. No files were rewritten. These failures are present in the captured Windows working bytes, not corruption introduced by transfer or this verification task.

For the third failure, the parent independently checked committed HEAD `b052ec0b6e8139eadb2a6098f424ad13fdbd1d31` and reported `UnitProcessProgress=true`, `ContainerStudioPanel=false`, `IntakeCompactCard=false`, with an empty working diff for that page. This establishes the assertion failure on committed current main independently of the Sources membership edits. The page is reader-owned; neither source nor assertion was changed by this agent. This is parent-provided baseline evidence, not a Git operation performed by the verification agent.

## Readback and logs

Final artifacts in the remote snapshot:

- `web/dist`: 158 files, 10,710,804 bytes.
- `web/storybook-static`: 98 files, 10,691,568 bytes.

Full gate logs and per-gate JSON receipts are retained remotely in `logs/` and `<gate>-result.json`, and copied locally under:

`E:/AI_Workspace/Projects/Propria/to_be_deleted/sources-vps-build-20261105/results-cd8061e9af15b375/`

| Log | SHA-256 |
|---|---|
| `logs/build.log` | `f2f4e489db784fe6949ecde910f552278bb630f2f902e7eb4ea43e10011d8444` |
| `logs/lint.log` | `bef1d438ab6044df404e103e1a40e7270f0d0d6121055bf3183722ab889e8304` |
| `logs/smoke.log` | `d28e0a5e67d33a77b09c1189117826fc2ea6d1698c2ff409b32c19eca23d3322` |
| `logs/storybook.log` | `67bee353658a911e7cef1654e297ea876bcd871059473287f8f6de10fd0cdfc1` |

Task status: final snapshot captured and read back; all four requested gates executed; failures inspected and attributed as above; receipt written. Deployment and live browser/membership acceptance remain separate parent-owned work. No move, Stage, Accept, discovery scan or live membership mutation was performed by this verification task.

## Follow-up candidate after preview error correction — upload blocked

The parent requested another full gate run after an actual browser finding led to a `package-view.tsx` correction: a response lacking requested head/tail byte metadata must produce an explicit preview error. A new snapshot captures that change and all current concurrent web source at capture time.

- Candidate manifest SHA-256: `cf99e8891e505055325d5f40cdfc6fbe6f8ba1fe3e70ad5e60349aa2e5953c5c`.
- 636 files; 4,840,409 source bytes.
- Archive SHA-256: `122a2219cfb88291b73a16edd1760692842385cd71ded1614f9876aba0148c64`.
- Local archive: `E:/AI_Workspace/Projects/Propria/to_be_deleted/sources-vps-build-20261105/web-cf99e8891e505055.tar.gz`.
- Intended isolated target: `/home/kasm-user/workbench-audit/sources-membership-build-20261105-cf99e8891e505055` in the same existing devbox.
- Status: captured locally only. The staging command was rejected before execution; no new remote directory, build, lint, smoke or Storybook result is claimed for this candidate.

Automatic approval review rejected the source upload because it could not establish destination trust and exact user authorization for changed Workbench source egress to the VPS. It explicitly prohibited bypassing the rejection through a workaround or indirect execution. The agent stopped transfer/build work, notified the parent and browser-verification agent, and preserved the local candidate. Resolution requires user approval or additional trusted evidence establishing authorization before a retry. Prior `cd8061...` build evidence remains valid only for its own exact snapshot; it does not cover this correction.

### Approval and resumption

The owner subsequently answered **"Approve this VPS transfer and verification"** to the question naming the exact 4.84 MB / 636-file snapshot, `ovh-files-ts` devbox destination and four gates plus browser verification. The agent independently read the human reply from chat `01a1ac07-5a99-7310-af8f-577441e35712`, user message `01a1ac8d-6c2b-7fd0-91cb-023de2cfcb46`. The same previously blocked transfer was then approved and completed. All 636 files matched the original `cf99e889...` manifest after extraction. No source recapture occurred. Gate results for this resumed candidate follow below when complete.

### Final cf99 verification — completed

Root independently read all four result JSONs from the exact authorized remote snapshot after the worker completed the commands:

| Gate | Exit | Seconds | Log SHA256 |
|---|---:|---:|---|
| Build | 0 | 44.39 | 65f5f1df3e549cb87aeb13f145b53690e7973253b12e31df33408467bd33afae |
| Lint | 0 | 54.28 | db6f48ed0639790d98f218951fa7c51d20f3f7fce07d04ccae456b8b52ed475c |
| Smoke | 1 | 42.37 | 7d03937db3ded1ad510e7bfa8552f0010a4b57730ef7a92455c42519c7fdfad5 |
| Storybook | 0 | 22.38 | 100789b284fd4a9bf9ce131d887044aeaa51677c1e3be4d4be74bc909b1345e5 |

Lint: 0 errors, 41 warnings. Smoke: 252 passed, 3 failed, 8 skipped; the worker verified the same two donor CRLF hash failures and prior composition assertion, with no new failure. This is still not an entirely green smoke suite. Subsequent concurrent native-chatgpt-panel.tsx edits are outside cf99; the Sources membership and package-view bytes were unchanged.

Browser out5-final against this exact built snapshot and real live API: **4 passed, 0 failed, 4 blocked**, with no non-GET requests and no runtime/authentication/interception/CDP errors. Head and Tail show the explicit service-mismatch error when the old live endpoint omits requested range metadata; Pages renders a 99,898-character excerpt. Root visually inspected the Tail error screenshot. Settled wide and narrow screenshots and the exact receipt are retained at modules/Probata/probata/.local/sources-membership-browser-20261105/out5-final/.

Real membership enumeration remains unavailable on the live backend: the earlier actual POST returned 404, and no file was falsely marked selected. No working target exists in that live selector. Stage/Accept/reload/conflict browser proofs remain blocked; no real corpus membership was changed. Source preview tests and API membership tests remain distinct from deployment.

The source-upload approval blocker is resolved. **Production UI deployment remains held by the owner's separate design decision**, including the rejection of the approximation prototype and instruction to stop referencing the old design system. Isolated verification is not visual acceptance or release approval.
