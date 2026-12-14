# SMS normalized coverage

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

## DEAD / PIVOTED

The 3,857 baseline is superseded. Raw copy and normalization are separate operations.

## RULINGS

[Named SMS thread only](../../../../../docs/decisions/2026-12-03-normalized-message-one-table.md) and the [raw Keep workflow](../contracts/sms-raw-copy.md) remain in effect.

## UNCOMMITTED / BLOCKED ON OWNER

No application changes. The sending line on the September 7 backup has no linked person. Confirm its holder before attribution.

## Objective and verified state

Reconcile the existing SMS conversation by raw ID. Of 3,942 raw messages, 85 had no normalized source link. The deployed normalization function resolved the June 25 run to the existing owner. Invoking fn::normalize_run for run_5ca75692c2b5 with the intersection of existing SMS threads and Keep decisions added 84. Workbench returned 3,941 normalized. All 3,941 resolve to raw and have a sender. One sent MMS belongs only to run_cf5ff9a4149a.

## Resume

After holder resolution use the same named-thread operation and verify zero missing raw IDs. All four placed backup indexes were checked against 23 saved Keep keys. Every match already appeared in a completed run. For new raw coverage see the [Drive discovery blockers](HANDOFF-2026-12-14-sms-xml-priority.md). Track TASK-21 and TASK-312.
