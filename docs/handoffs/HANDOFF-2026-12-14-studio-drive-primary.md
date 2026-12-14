# Studio Drive primary and B2 retirement

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`. [TASK-25](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-25) and [TASK-20](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20).

| Field | State |
|---|---|
| DEAD | Backblaze B2 is slated for retirement as an active storage dependency. Historical source identities retain their provider. |
| PIVOTED | Studio discovery and Cell/Package files prefer the existing private Drive. Linode is available for workflows that require it. |
| RULINGS | [Google Drive source recovery](../decisions/2026-12-11-google-drive-source-recovery.md). |
| UNCOMMITTED | This session's storage changes are documentation. The shared checkout contains unrelated concurrent changes. |
| BLOCKED ON OWNER | No action requested during this check. The native Drive grant and approved root still need live exact-file readback. |

## Findings

On December 14 the deployed Platform API and Proffer worker both resolved their primary store to `b2/salem-data` and their upload destination to `linode/main`. Both configured stores listed `b2` and `linode`. Intake's configured source roots were B2. The API's Studio discovery configuration includes a Google Drive mount and multiple other roots. The native Drive grant was absent at the approved container path. The loopback Studio root endpoint returned 403 without an authenticated Workbench session. The live SMS source endpoint returned 500.

The existing Linode Cell storage recovery was verified independently in the [operational storage receipt](../receipts/2026-12-12-operational-storage-recovery.md). Commit `166fb9247` adds verified Linode placements to the SMS path. The pinned **Build SMS and P3 review screens** chat was asked to confirm its current lane and any other overlapping Studio or storage edits. Keep its selected SMS import, decisions, raw rows and SQLite verification with that chat. Track the shared Studio provider and exact placement work against TASK-25 and TASK-20.

## Acceptance

Verify the existing intended Drive root through the same native credential that the API and worker will use. Search that root in Studio, create or select a Cell, Apply one real selected Package, and read back the manifest, original, sidecar where present and exact provider versions. Run native processing against those saved pins. Verify the operational paths that use Linode and remove the live B2 roots, routing defaults and credential dependencies after their replacement reads are established. Preserve source identifiers and historical recovery receipts.
