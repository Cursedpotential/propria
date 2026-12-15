# Studio review and placement

Session `01a22d7b-ddf9-7e92-aa5f-d2c962b8573b`. December 15, 2026, Eastern. [TASK-20](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20) · [TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72).

| Field | State |
| --- | --- |
| DEAD | The Waiting on you banner in the main workspace and the B2 quality lookup on Drive browsing. The existing left navigation opens the pending list. |
| PIVOTED | Review computes exact paths before creating a new Cell. Apply creates it using the same saved intent, then submits the reviewed Package through the existing placement operation. |
| RULINGS | Keep the original file structure safe and make Studio placement simple. Waiting on you belongs on the left. |
| UNCOMMITTED | The shared workstation contains unrelated edits. The scoped backend and Workbench changes are on main. |
| BLOCKED ON OWNER | None for this placement proof. The 99 earlier recovery-required file placements remain tracked in [the Drive recovery handoff](HANDOFF-2026-12-15-studio-drive-placement-recovery.md). |

Google Drive browsing returned HTTP 502 from the retired B2 Delta quality index. The deployed fix scopes that index to B2 and reports native quality as unchecked when there is no matching index. Exact source revisions and checksum verification still apply to native placement. The first rollout ran out of host memory. Temporary build swap let the rollout finish and was removed after verification. A subsequent browser review exposed a missing owner-identity routing entry for the new preview endpoint. Production deployment `4pazwo7eoyvuiuvqtf1cergr` at `f984f6c96` corrected the routing while retaining the existing owner check.

A real Workbench session selected the existing public Holdings evaluation folder. Review showed the package folder once, the three relative file paths including `package/docs/README.md`, and `.PACK/`. The Cell was absent from the live Cell listing after Review and present after Apply. Placement operation `placement_04bf37b87451799a88ec1af5cabb70f0` returned three placed files and two written `.PACK/` sidecars. Native Drive readback matched the saved original paths and revisions and all three destination checksums. The new Package opened in Sources. On the existing-Cell preview path the same nested layout returned and its Cell revision and membership counts stayed the same. The public verification Package is `pkg_bb219bb84fc1e42bc00b9748f094a599` in `Workbench_verification_20261215`.

## Package file readback

The original verification above covered placement and exact Drive checksums. Opening a file from the Workbench Package tree exposed a separate defect. Text preview already used the active, verified Drive version. Tree and raw reads still depended on the mount reader, so the tree reported zero bytes and Open raw file returned 403.

Commits [f4d4270c2](https://github.com/Cursedpotential/propria/commit/f4d4270c295d6c607735505a20b86ca5bf45bacb) and [2e22b0000](https://github.com/Cursedpotential/propria/commit/2e22b000062aa9630c8b82440db086827aac09f4) share the existing configured storage reader across the placed Package file tree, preview, raw links and archive reads. The viewer shows the short status Ready to process, a Process button, and a provider-neutral version label.

Production deployment bdxthsg1owxoiowxdpl8bkdo finished at 2e22b0000. A separate browser opened the existing public Package in Workbench. Its three file sizes total 19,454,693 bytes. README.md and SHA256SUMS rendered from the tree, Open raw file returned 200, and the raw SHA-256 hashes and HTTP 206 byte ranges matched the saved Drive copies. Expanding the archive displayed its two real entries, and the leading raw bytes matched the gzip format. The file check used the existing Package and made no data writes.
