# Matt’s SMS thread decisions

Session: 01a22d7b-ddf9-7e92-aa5f-d2c962b8573b
Date: 2026-12-12 (Eastern)
Task: [Stele TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)

## DEAD / PIVOTED

The reviewed list file remains a private seed and recovery receipt. The runtime lookup belongs in SurrealDB.

## RULINGS

[SMS raw copy decision, December 12 amendment](../../../../../docs/decisions/2026-12-02-sms-raw-copy-run-tables.md#matt-sms-thread-decisions-2026-12-12). The verbatim owner approval is indexed in Engram under `Propria | 2026-12-12 | Matt SMS thread decisions`.

## UNCOMMITTED / BLOCKED ON OWNER

At compaction, no lookup schema or enforcement code had been written or applied. There is no open owner decision. Implementation is paused at Matt’s request to compact.

## Verified checkpoint

- The live cleanup was verified in [Matt’s Workbench SMS](https://workbench.tilapia-skilift.ts.net/sbv/?table=sms_raw) before compaction. It left 23 threads and 45,115 raw messages.
- The verified private decisions file holds 23 Keep entries and 232 Always Remove entries. The latter combines 141 earlier removals and the 91 entries Matt blanked in his review. Both removals already have recovery archives. The private seed and archive references are in the Engram handoff. No thread IDs or message contents belong in Git.

## Resume

1. Coordinate against TASK-21 and check the current database, live writer ownership and schema rollout tooling. The [analysis SurrealKit configuration](../../sql/surreal/analysis-main/surrealkit.toml) specifies 1.0.x. The workstation reported 0.7.0 at the checkpoint. The root guide points to a session scratchpad binary as a lead to verify.
2. Apply the approved lookup through the existing rollout path. Verify the seed checksum and reconcile the exact decisions before enabling the approved rejection rule. The concrete table schema and enforcement mechanism are implementation choices.
3. Verify a real Always Remove ID is rejected through the normal raw writer with no row added. Check that Keep and unlisted IDs remain subject to owner selection. Read back the exact decision sets and confirm the kept threads still open in Workbench. The lookup is scoped to Matt’s raw table.
