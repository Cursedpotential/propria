# SMS review before SQLite cleanup

## DEAD / PIVOTED

Unmatched keys can no longer silently pass through the empty-selection flush in Matt's SMS workflow.

## RULINGS

See [Review before SQLite cleanup](../contracts/sms-raw-copy.md#review-before-sqlite-cleanup) and TASK-21. Engram conv_LKkdwlmnF9CnInh03FqpS.

## UNCOMMITTED / BLOCKED ON OWNER

No pending source edits for this change. No undecided keys in the four available indexes. The separate salemnet access blocker remains in [the server mount handoff](HANDOFF-2026-12-14-sms-server-mounts.md).

## Objective and evidence

Preserve SQLite until new keys receive decisions. Main 86e849711 shipped via Platform r6jiuzhofvufu0z3ifsjploc and worker uqqcmjg2unhmyc0xnxseo91t (1425f82a0). The production build coincided with Linode memory exhaustion and LiteLLM restarts. Both services subsequently passed health checks.

Workbench /sms browser readback showed zero undecided and the copy action. An idempotent owner save retained 23 Keep and 232 Drop. [Live activity](https://workbench.tilapia-skilift.ts.net/v1/activity/run_3c7613e72848) completed after [raw receipt](https://workbench.tilapia-skilift.ts.net/v1/sms/runs/run_3c7613e72848) reported 211 existing, zero added and SQLite flushed.

## Resumption

With the next genuinely undecided backup, verify the 409, retained cache, partial review, final choices and subsequent copy. Do not change saved dispositions to manufacture a test.
