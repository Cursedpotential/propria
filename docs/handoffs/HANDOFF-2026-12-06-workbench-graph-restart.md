# Workbench Graph restart checkpoint

2026-12-06

## DEAD

The standalone Proffer starter and Brain applications were retired under TASK-299. See [the single Platform API handoff](HANDOFF-2026-12-02-single-api-and-sms-raw.md). Neo4j was retired in favor of SurrealDB. See [DEAD-PIVOTED](../DEAD-PIVOTED.md).

## PIVOTED

Resume within the existing Platform API and Analysis graph. A working graph requires a source-backed item to reach the live Graph view and reopen its original.

## RULINGS

The owner asked for the Graph to work urgently and requested a checkpoint before restarting for an update. Preserve approved Analysis and Geo authority. See the [Analysis graph specification](../../modules/Probata/probata/docs/specifications/analysis-graph.md) and [TASK-299 handoff](HANDOFF-2026-12-02-single-api-and-sms-raw.md).

## UNCOMMITTED

No Graph or memory service code was changed during diagnosis. Other sessions have unrelated checkout edits.

## BLOCKED ON OWNER

No architecture decision was made in this session. Recover TASK-299's current routing decision before replacing the retired backend route.

## Verified state

- The live Workbench Platform API returned HTTP 200 with zero results for events, claims, undated items and Analysis messages. The Graph view derives its data from the event and claim reads.
- The live projection catalog returned HTTP 502 because the request could not reach the Proffer starter. The starter's retirement is documented.
- The installed MemSearch connector returned error -32603 for status and recall. Engram project search worked. The earlier [MemSearch handoff](HANDOFF-2026-11-28-memsearch-contextforge-write-recall.md) documents a working authenticated ContextForge path and the separate connector problem.
- Engram restart checkpoint: conv_zmfdjn4XOAYSK7yFJ8I9G.

## Resume

Trace one existing permitted source through the Analysis publication/read boundary into the live Graph and back to its original. Recheck the current authenticated MemSearch path separately. Verify real browser behavior before describing either workflow as fixed.
