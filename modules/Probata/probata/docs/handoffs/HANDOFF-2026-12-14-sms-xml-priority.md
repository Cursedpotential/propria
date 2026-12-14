# SMS source coverage and XML names

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

## DEAD / PIVOTED

The old B2 catalog is unavailable to Studio's copy-quality query. Native Drive metadata and the processing workflow remain reachable.

## RULINGS

[Raw conversation names](../contracts/sms-raw-copy.md#raw-conversation-names) and [thread selection](../../../../../docs/decisions/2026-12-02-sms-raw-copy-run-tables.md#matt-sms-thread-decisions-2026-12-12) govern the two holders.

## UNCOMMITTED / BLOCKED ON OWNER

No SMS code outstanding from this change. No pending owner decision. Other lanes have changes in the shared checkout.

## Objective and evidence

Increase raw coverage through the saved Keep lookup and use XML names first. Platform deployment `p7dnolklnk1a7hrmrosn0ms0` served `0a07e0934`. Deployed route SHA-256 matched the devbox-compiled source. Workbench API readback matched a direct XML name and both named participants of a group. The conversation lists totaled 45,199 Matt and 28,152 Katrina rows.

Native Process confirmed the existing June 25 Drive revision and Cell. [Run receipt](https://workbench.tilapia-skilift.ts.net/v1/sms/runs/run_ca9df0b082e8) completed with 211 existing, zero added and SQLite flushed at 19:23:37 UTC. All 211 raw rows read back. The source index counted 217 entries. SBV merges records in `internal/sms_cache.go`. The run counted 19 attachment entries before merging and the reader returned 11 stored paths. One JPEG opened with HTTP 200. The difference has not been reconciled per attachment.

All 11 attachment URLs returned HTTP 206 for the first byte, eight JPEGs and three PNGs. The 84 rows first stored by the June import hold those paths. The other 127 rows were already in the earlier run and expose only text and SMIL parts.

## Blockers and resumption

The restarted Studio Drive census finished in failed state. Its quality lookup attempted the unregistered historical Unity files table. [Holdings search](https://workbench.tilapia-skilift.ts.net/api/intake/discovery/search?scope=external&kind=names&q=sms-20261110101341.xml) gave 403 from the server peer and 503 from the workstation. Holdings logged HTTPException and its configured data path still points at the historical salem-data store. No grants or catalog paths changed. Restore the catalog through its owning lane and verify the native quality lookup before rerunning discovery.

All four placed backups have completed Keep runs. November Package `pkg_4146fc01ebd1d89424fc31caccce8e8f` is pending. Its occurrence returned file location, no versions and no copies. Studio selection returned not_found. Check the live [Drive census](https://workbench.tilapia-skilift.ts.net/api/studio/api/sms/sets?root_id=google-drive) before another deployment. For a new native source use Studio Prepare and Apply, verify its pin and holder, then Process and Copy per the contract. Track [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21).
