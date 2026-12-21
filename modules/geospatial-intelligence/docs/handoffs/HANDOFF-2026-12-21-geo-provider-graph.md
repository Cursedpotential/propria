# Geo provider graph and original export reparse

Session: 01a287a6-c408-7780-a61f-87f3ef77c417
Date: 2026-12-21 ET
Engram: conv_IU0hkGBm2Btm8zSKDw7Be
Stele: TASK-29, TASK-344

## DEAD

The historical databases and the dated rebuild were absent at intake. No historical database, graph, manual attribution or derived ledger was restored.

## PIVOTED

Live discovery initially listed only Dawarich. The hosted registry now also has one database-scoped SurrealDB owner binding. The private plugin package still identifies as 1.0.2. Hosted discovery, the workspace opener, Timeline operation and dynamic database tooling run 1.0.4. No plugin was republished.

## RULINGS

The owner asked for validation before fresh ingestion and a complete source-based graph. The prior source-specific name decision is recorded in the GPS discussion and TASK-29. Use the configured target returned by deployments. Never combine historical records with this source.

## UNCOMMITTED

No private export, ledger, credentials or server settings belong in Git. The shared checkout had concurrent edits. The graph builder and this receipt use the upstream module as the baseline.

## BLOCKED ON OWNER

None for the database build.

## Objective and verification

The deployed parser and release code matched the upstream module at 4cd5c6dcbdcf9bdfc8432b9dca6acd447b3865fa. Hosted adapter and server line endings differed. Code Mode connected to an empty SurrealDB 4.0.1 database and proved create, update, delete and rollback. The hosted Timeline function read the protected original inside the runtime. Its census agreed with the new ledger. The operator ran extract and verify, followed by load_fresh.py and the graph build on the private server. See [operator procedure](../../reparse/README.md).

One 13,344,578-byte original matched SHA-256 `6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374`. All row fingerprints reconciled. The export contained 20,160 segments, 7,236 visits, 6,375 activities, 6,545 timeline paths, four memories, 39,974 points and one profile. No rejected or unaccounted occurrences. The path summaries retain 3,156 repeated objects and 4,342 timestamp ties.

## Graph semantics

Run `python3 reparse/build_graph.py "$LEDGER" "$ORIGINAL" "$TARGET"` after verified load using the same private registry and Python environment. The script reconciles endpoint pairs and sequence numbers. Resume an interrupted build only against the same verified input. The coverage calculation ran separately from the other relations during this build.

| Relation | Count | Meaning |
| --- | ---: | --- |
| contains_segment | 20,160 | Source to segment in original order |
| has_profile | 1 | Export to provider profile |
| source_next | 20,159 | Adjacent export segments, including overlaps |
| has_event | 20,160 | Segment to typed provider record |
| has_quality | 6,545 | Path to derived sampling summary |
| candidate_place | 7,236 | Visit to one of 643 distinct provider place IDs |
| has_point | 39,974 | Path to point in original order |
| point_next | 33,429 | Within-path time order, then original ordinal |
| coverage_gap | 123 | Last segment at the coverage frontier to the first segment after a gap |

The plugin's inferred interval union and the integer sweep agree on 141,406,117 covered seconds across a span of 216,900,000 seconds. Of 123 uncovered intervals, 114 exceed one hour. This describes provider segment coverage. It cannot establish presence, travel, device ownership or identity.

## Resumption

Use Code Mode query on the explicit target to inspect the five quality templates and trace a point back to its export. Keep the results private.

```surql
SELECT name, summary FROM quality_template;
SELECT pointer, <-has_point<-provider_event<-has_event<-segment<-contains_segment<-source_asset AS origins
FROM path_point LIMIT 1;
```

Workbench and Propria API cutover remain separate in TASK-29. No application changes or client UI acceptance are claimed.
