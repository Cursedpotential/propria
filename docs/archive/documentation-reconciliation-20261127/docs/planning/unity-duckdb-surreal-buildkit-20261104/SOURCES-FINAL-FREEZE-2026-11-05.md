# Sources final verification freeze

## Current combined candidate

Final combined application commit: `203eb99231d9c4488dfa3e46dd5f8cbdc1ddfd91`, including native contrast `e0863f95a`, embedded reader spacing `0b0f9f919`, and direct native reader routing into approved Workspace Context `203eb992`. No further application edits planned by the three owners.

Exact source manifest: `1453e9e4d52ffa02a99f4d8cda66bc803264c72cacd4a6899f6fefed3491d5dd`; 649 files, 7,050,134 bytes. Archive SHA256: `8688ccb1b40c98690c547d8f8814d69e748dc82faa36154e6310d3543964b480`.

Verified VPS snapshot root: `/home/kasm-user/workbench-audit/sources-membership-build-20261105-1453e9e4d52ffa02`; built application `/web/dist`. All 649 source hashes verified on transfer. Final build passed; final lint, full smoke in repository layout, and Storybook are running. Compiled manifest is `/dist-manifest.json` once generated. Browser operator uses its independent Chrome/profile/CDP and own proxy, never a shared proxy.

The earlier b205 Sources functional browser receipt now passes all four applicable checks, with one separate backend-mutation scenario untested. V2 proxy-count assertion failure is resolved by V3's actual native EventSource CLOSED observation and successful real reopen/reconnect; no application change was required. See `SOURCES-FINAL-VPS-RECEIPT-2026-11-05.md` for exact counts, hashes and preserved failure disposition.

Everything below is historical and superseded as the final build identity.

Latest correction supersedes the provisional freeze below: b20546862 adds the reviewed partial-folder uncheck fix with a focused domain-behavior test. Final manifest is 7c1c5cb3c6be53d1fb42d25625aaa3313d9036e11310c1c4b081a281f6b41a73, 649 files / 7049093 bytes. Final VPS dist path: /home/kasm-user/workbench-audit/sources-membership-build-20261105-7c1c5cb3c6be53d1/web/dist. Prior candidates remain preserved; their checks do not certify this correction. Archive includes one non-imported historical reference document COMPACT-SUMMARY-2026-10-02.md outside tracked Git source; all runtime source is from the named committed tree.

Final source commit: 2612d71b1 (full SHA will be recorded with final receipts), descendant of 6237d412d, reader f291dce68 and shell fb53928a7. No more feature edits in this lane before verification results.

Final frozen web manifest: e38ba14698606a914f9e268b79297479ea521f90f79e622a234bc61859839fb9; 649 files, 7047519 bytes. Archive SHA256 c7f4b7dc13f1b7eabfcdeebcd5bb9e4760b44abed45f393922f8a0716224cb7d.

Existing VPS path: /home/kasm-user/workbench-audit/sources-membership-build-20261105-e38ba14698606a91/web/dist. Build/lint/complete smoke with monorepo token fixture/Storybook and focused refresh/folder browser checks are running or pending; this note is not a success receipt. Node22.23.4 existing dependency installation. Browser helpers create their own ephemeral Chrome/CDP/profile and owned loopback proxy; they never change a shared proxy or deploy production.

Supersedes 6237d412d/c0ed2e1839505454 for final release verification: that older candidate lacks the per-item busy-state correction. Exact df29 prior smoke failure and successful corrected-layout rerun are in SOURCES-REFRESH-VPS-RECEIPT-2026-11-05.md.

This lane's source scope is closed at independent selection preservation, explicit empty/filter messages, narrow Sources layout and per-item pending state. Physical movement, processing and evidence promotion are outside it. The release owner is the sole publisher/deployer; this lane does not push or deploy.
