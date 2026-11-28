# U19: released-candidate decoded-reader test-loader repair

Byline: Codex / GPT-6 / U19 chat `01a17725-2c17-7492-aca2-fec677e24f2d`, 2026-10-26.

**The bounded test-loader repair passed its requested checks: focused file 6 PASS / 0 FAIL / 0 SKIP; one full `npm run smoke` 217 PASS / 0 FAIL / 4 expected browser SKIPs, exit 0, 221 tests.** This is test-harness verification, not new UI, donor, module, deployment or owner acceptance. The earlier C85 run remains historically 216 PASS / 1 loader FAIL / 4 SKIP, exit 1; its original logs and receipts are unchanged.

## Ownership and exact source

The parent corrected the initial checkout mismatch and temporarily transferred only the assigned smoke file and own proof/handoff paths in `E:/AI_Workspace/Projects/Propria/_worktrees/wb-contact-mapping-20261025`. Before editing, HEAD was exactly `c85bb43507f103eb257eed95a67b0c4afe0ea7cf`, tracked/index state clean, test blob `75e1fe3161d0f17aaf68778014d678e0f65b995a`, Read page blob `f13a6cbb6491535e56f6417cae4e66c125c69e2a`. Existing untracked `.local/` was preserved. Original U19 worktree `wb-activity-results-20261026` and its `a8294d5c3` history were not edited.

Test-only commit: **`fcfb477f202ff184284c9dc22017b8cfd22f507a`**, direct descendant of C85. The only changed path is `modules/Probata/probata/modules/workbench/web/smoke/decoded-reader.contract.test.mjs`: nine lines added, one replaced. The 346-file raw Git manifest equals C85 except that one test. Product source, dependencies, build configuration, browser tests and application runtime are unchanged.

## Repair and negative assertion

The actual released Read page imports package/human-preview siblings and calls `useFixedCase` before selecting a route. The existing test's explicit `load(path, dependencies)` map omitted those entries. The nearest pattern is the same loader and the later processed-message test, which already loads the real `human-context.ts` helper.

The repaired map resolves `ContextPackageWorkspace` and `HumanContextPreview` to throwing guards, loads the real human-handle helper with the existing loader, and supplies the explicit LIVE mode hook for this fixture. The selected decoded-reader fixture, exact source `b2://salem-data/path with spaces/sms+original.xml`, root `b2-salem-data`, mode LIVE, and all four existing assertions remain intact. No generic alias resolver, catch, skip or suppressed assertion was added.

After the original assertions, the same fixture deliberately selects a syntactically valid synthetic human package handle and asserts the exact package-reader guard error. Thus accidental package selection cannot silently pass or render a null substitute. This assertion proves the guard fails closed; it makes no package UI claim.

## Requested checks and preservation

Authorized host: ovh-files; existing devbox container `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`. New isolated source/output/proof root: `/home/kasm-user/wb-u19-reader-loader-20261026`. The runner verified the existing C85 346-file tree, copied its exact bytes to the new directory, and substituted only the raw committed test. It reused the existing U19 dependency directory after matching all 30,869 installed files and package pins against the prior dependency inventory. No dependency installation occurred.

Node `v22.23.3`, npm `10.9.9`. `SMOKE_BROWSER` was explicitly removed from the subprocess environment; `npm_config_offline=true`. The focused command was `node --test smoke/decoded-reader.contract.test.mjs`, once, 1.840 seconds. Then `npm run smoke` ran once, 68.034 seconds, including `tsc --noEmit && vite build` and serial `node --test --test-concurrency=1 smoke/*.test.mjs`. Node's full test duration was 30,183.814751 ms. Both commands returned 0. The four browser cases remained skipped by their existing opt-in guard. There was no application HTTP/auth/browser/provider/canonical-data operation.

Final exact-source, dependency, old-source, old-output and old-proof comparisons are in `U19-20261026-reader-loader-proof/verification.json`, with before/after inventories. The new build's 129-file dist matches the prior C85 tested dist byte for byte. This comparison is to the retained tested build, not the deployed bundle whose source-map qualification remains in the parent's release receipt.

The source review, raw Git manifest, exact patched test, runner, numeric gate receipt, focused/full logs, compressed dependency inventories, prior-proof inventories and transfer receipt are retained under `modules/Probata/probata/docs/handoffs/U19-20261026-reader-loader-proof/`. Prior source/dist/Storybook/log/proof directories were neither overwritten nor cleaned up.

## Handoff boundary

Source commit and proof/handoff commits are separate. Parent retains sole integration/release ownership. No push, merge, branch switch, old-commit amendment, application configuration change or deployment occurred. Product code did not change. Full U19 artifact resolution, donor workflow, visual/physical-phone acceptance and owner acceptance remain open as recorded by the parent.

Related Docstore updates were queried and the current C85 parent checkpoint read before this handoff. Own governed publication, exact readback, MEMSearch/Engram status and indexing distinction are recorded separately in `publication.json`. Document storage does not establish semantic indexing or live acceptance.
