# Assignment 05 · Graph time normalization

2026-12-21 EST · TASK-316 · Engram conv_5cmK_VC2jD5_ZGd1a7xTL

- **DEAD** · The source-offset cutoff from [Compare dates](HANDOFF-2026-12-21-chat-graph-date-comparison.md) is superseded. Browser-local SMS dates and lexical event ordering have been removed from the Workbench Graph.
- **PIVOTED** · One Graph reader converts offset-bearing timestamps to Unix epoch milliseconds and projects them into the Workbench Eastern calendar. Numeric adapters supply seconds or milliseconds explicitly. The original timestamp stays in the source.
- **RULINGS** · Matt chose Eastern display, epoch time for legitimate instants and calendar components for relative dates. Date precision, source wording and unknown knowledge remain intact. Milliseconds are the implementation choice for this browser reader.
- **UNCOMMITTED** · All six Graph and shared formatting changes are on main. Older working copies and unrelated shared changes remain untouched.
- **BLOCKED ON OWNER** · None for this increment.

## Deployment and proof

Main 54fe52d3d · Workbench e9ad5f73c · deployment 67blkkrweoily9fzthrfyzue, built and delivered on Intel. Preserved the prior message reader and worker. Verified the served asset against the running image. Timeline returned America/New_York as its calendar zone.

The VPS browser used Tokyo and Los Angeles settings. Both displayed identical Eastern timestamps for the published claim, two reviewed SMS originals and the saved chat draft. The late-evening statement counted on the Eastern day preceding its UTC date. Checked five cutoffs in each zone. Year-only precision stayed unresolved inside the year. The original source highlight matched. The second browser initially exceeded the 20 second detail wait and passed on retry. The API returned 502 during startup and recovered. The existing Geo sources request still returned 500.

On the VPS the committed reader also processed five real summer SMS dates from the live window endpoint. Equivalent seconds and milliseconds yielded the same Eastern daylight time, and numeric inputs without a unit remained unresolved. Exact instants sort numerically. Unzoned wall clocks remain unresolved while genuine calendar dates retain their stated precision.

## Limits and resumption

This is the Graph read boundary. No schema migrations, ingestion changes, source rewrites, model calls or evidence decisions. Future source adapters must map their date format, zone and numeric units explicitly. No published dated event or working GPS selection was used for live event-order or track-panel verification. Per-person discovery and the remaining Graphiti work stay open.
