# Messaging device and coverage handoff | 2026-12-05

Session: `01a23798-43c5-78d2-9253-319c9a9dbb6c`

## Objective and ownership

Matt directed eight and a half years of messaging from every platform and device, for his history and as much of Katrina’s history as he has. The verbatim directive and interpretation are in Engram `conv__jTcYXsAIS6Ns_nJMv1QN`. The working inventory window starts June 5, 2018, Eastern. Codex chat `01a22d7b-ddf9-7e92-aa5f-d2c962b8573b` owns inventory and import writes. This chat owns the released SMS device-line correction. [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)

## Verified state

Main `a0b89d6ad` compiled on the VPS devbox. Production worker deployment `gi3jnwutrvqit845vq0kjrw9` and API deployment `kxmfl4fklboqi8l3cy1mwcap` both finished at that commit. The running API publishes the optional `own_lines` Process request. The October backup’s real Process workflow `sms-raw-8f4a8d2abcf9491c8c58a989c1d47e0d` returned its existing exact B2 version and 113 threads. The saved lines, B2 source and all 113 thread keys matched on readback. All three retained sources and raw runs reopened. This lane did not start another raw run.

## DEAD

The deployment-wide phone line no longer drives SMS grouping. Coolify still injects a legacy variable into the worker environment and the changed code does not read it.

## PIVOTED

Use each backup's own lines and exact B2 version from its `.PACK/threads.json`. Process accepts the actual source device’s lines when known. Run keeps the same external request shape and resolves the saved index for the backup and Cell. The SQLite cache is identified by the exact source and normalized line set. [SMS contract](../../modules/Probata/probata/docs/contracts/sms-raw-copy.md)

## RULINGS

Keep originals, version provenance and the existing holder Cells. The broader coverage includes the January 2026 source. [SMS scope](../decisions/2026-12-02-sms-raw-copy-run-tables.md#coverage-and-device-scope-2026-12-05)

## UNCOMMITTED

No application changes remain uncommitted from this lane. The other chats’ edits were left alone.

## BLOCKED ON OWNER

No owner input was requested in this lane. The live readback used a previously placed backup. The remaining coverage depends on source inventory and actual placement by the designated writer. Older-device and Katrina-device imports have separate acceptance on real B2 versions, followed by date and raw-row verification.

## Resume

Coordinate with the import writer on the first older-device and Katrina placements. Verify their Process line binding, exact source versions and finished raw runs. Continue tracking platform, device, holder and native date coverage on TASK-21.
