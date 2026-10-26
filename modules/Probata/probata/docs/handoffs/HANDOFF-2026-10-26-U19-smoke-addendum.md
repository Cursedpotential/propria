# U19 release candidate: one full smoke run

Byline: Codex / GPT-6 / U19 chat `01a17725-2c17-7492-aca2-fec677e24f2d`, 2026-10-26.

The requested missing gate was run exactly once on the existing OVH candidate. **`npm run smoke` exited 1: 221 tests, 216 passed, 1 failed, 4 expected browser skips, 0 cancelled.** The build phase passed. This is not an all-suite PASS. No test or product code was changed, no rerun occurred, and release/deployment remains with parent coordinator `01a13a49-2627-7e40-809e-7d71d43177b6`.

## Exact inputs and execution

- Candidate: `c85bb43507f103eb257eed95a67b0c4afe0ea7cf`; tree `21556d51dc5c3ac3f95b12f54f3df9e4da4acd4b`; direct base `7f6bb498905c26709134bcefeaffb0031e73c152`.
- Existing container: `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857` on ovh-files. Existing web directory: `/home/kasm-user/wb-u19-release-7f6-20261026/modules/Probata/probata/modules/workbench/web`.
- All 346 manifest files were compared with raw candidate Git blobs locally, then matched on the VPS before and after the run. All 30,869 installed dependency files matched the parent's previous after-manifest and remained unchanged. Generated dependency caches are excluded by the same `.vite-temp`, `.cache`, `.vite` rules as the parent's original inventory.
- Package and lock hashes: `f89107037bd1d3aec14fc95d0aae0bb3e411f33b3761824a9c9d718d7ad47220`, `7e165c56b8ffcf4a68d9e95719fd80d0b0b2870661feae9b3b668645d119940c`; installed lock `4ef8e6b3022294717ca6b73b94d4e12855bb0d869ecabffcfed16e424b9ee223`.
- Node `v22.23.3`, npm `10.9.9`; exact command `npm run smoke`, with `SMOKE_BROWSER` explicitly removed from the child environment and npm offline enabled. Existing installed dependencies were used; no installation, auth, application HTTP, model call or browser execution was requested.
- Script: `npm run build && node --test --test-concurrency=1 smoke/*.test.mjs`; build: `tsc --noEmit && vite build`. Command duration: 69.257 seconds. Node test duration: 30,805.676495 ms.
- All 49 test files were inspected for I/O. The four fixture-server/browser cases are behind the explicit skip guard. Active test paths use static source checks, pure helpers or explicit in-memory transport. The repair-builder loader supplies throwing transport methods. No unmocked external I/O was identified. This review does not claim a security audit of every dependency.

## One failure, source-backed baseline classification

Test 34, `Sources can open the existing donor reader by exact original source without processing`, fails at `smoke/decoded-reader.contract.test.mjs:29` with `MODULE_NOT_FOUND: Cannot find module '@/components/packages/context-package-workspace'`.

The test loads `src/app/read/page.tsx` at line 32. That page imports `ContextPackageWorkspace` at line 3. The test's dependency map at lines 33-40 does not supply the alias, so its loader at line 23 falls through to native `createRequire`, which cannot resolve that application alias. The actual component file exists in the transferred manifest. The failure happens during module loading before the test's reader assertions.

The test, page, component, package files and Vite configuration have identical raw Git bytes and blob IDs in base `7f6bb498` and candidate `c85bb435`. Only the three authorized Activity increment files differ between those commits. This supports classification as an unchanged baseline test-loader defect, not a regression introduced by U19. No fresh baseline run, repair, weakened assertion or runtime failure inference is claimed. Exact comparisons and locators are retained in `U19-20261026-smoke-addendum/failure-classification.json`.

## Preservation and proof

Before building, the old `dist` directory was moved intact to `/home/kasm-user/wb-u19-smoke-addendum-20261026/prior-dist`, preventing normal Vite replacement from removing the prior files. Both resolved source and destination paths were checked. The new 129-file `dist` and unchanged 54-file Storybook output match their before-inventories byte for byte. The parent's entire prior proof directory remains unchanged. No cleanup was performed.

Own proof directory: `modules/Probata/probata/docs/handoffs/U19-20261026-smoke-addendum/`. It contains the exact command log, numeric result, once-only marker, source/dependency/output inventories, original proof inventory, I/O audit, source classification and runner. Remote evidence remains at `/home/kasm-user/wb-u19-smoke-addendum-20261026`.

Transferred proof archive SHA256, independently matched on host and desktop: `79cf3bcf10c9a6218189cc89ea7ca5425fd305335dfb68f4a03b07a25b559ac6`. Large binary archives remain preserved locally/on VPS; committed text and compressed dependency inventories provide the readback evidence. Earlier source, build, fixture and release proofs remain intact.

The original 13 focused tests and actual Activity-component fixture remain separately proven by the prior handoff. This addendum supplies the previously missing full smoke result with its failure explicit. Full U19 result resolution, completed-result opening, per-stage/per-sink truth, deployment and live acceptance remain outside this bounded run. No push, deployment, parent harness edit or shared dispatch edit occurred.

Publication/readback status is recorded separately in the adjacent `publication.json`; document storage, memory readback and semantic indexing are distinct states.
