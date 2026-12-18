# Geospatial Intelligence • consumer contract

2026-12-18 • portable runtime 1.0.0 • private ChatGPT binding 1.0.1

## Call path

The portable package starts one stdio server through .mcp.json. The existing private OAuth route is https://geo.mcp.mitechconsult.com/mcp. Use one authenticated connection per client. The hosted deployment adds two operations through a separate adapter. No infrastructure binding is needed for local calculations.

* Call `geo_code_search` with `{"operation":"reconcile"}` or use `{"kind":"skills"}`. Check availability and input and output JSON schemas at execution time. Use `example` as the arguments object for `geo_code_execute`. Keep versioned settings and step results with the derived artifact. Inspect `ok` even if the transport returned 200.
* Call `geo_open_workspace` for the interactive tool. In a client without the UI, use `geo_code_search` and `geo_code_execute`. The workspace uses the same registry and presents support intervals as estimated from the samples.
* For Code Mode, send a program as the `code` string and provide inputs in `vars`. Use a small, bounded program. It cannot execute shell commands or arbitrary SQL. The last expression is the result. Example for the hosted route follows.

```python
profiles = geo.deployments()
sources = geo.connect(name="geo")
reports = geo.connect(name="geo2")
{"available": profiles.deployments, "source_fields": sources.fields, "report_fields": reports.fields}
```

The three profiles are an explicit allowlist. `geo` reads the source catalog in analysis/geo and `geo2` reads report definitions in analysis/geo2 through the existing Workbench endpoints. `dawarich` requests one page of places through the owning API and currently returns an authentication error. Test it separately with `{"operation":"connect","arguments":{"name":"dawarich"}}`. Connect returns the profile, engine, catalog, status, field names and size of the returned list. A page size is not a total. A catalog read does not provide a SQL session, person records, physical connection credentials or permission to mutate a database. No arbitrary host, database or API URL can be supplied. Authorization to read the source APIs and their response shape remain deployment dependencies.

## Data path

| Stage | Operations | Retain |
| --- | --- | --- |
| Source | inspect_json, reconcile | Original bytes in the source store, digest, full locator, ordinal, raw fields, occurrence ID, classification and reason |
| Normalize | clock, project, validate | Explicit offset and precision, CRS, XY order, transformation settings, validation diagnostics |
| Analyze | kinematics, return_pattern, episodes, coverage, ndvi | Model assumptions, error bounds, support gaps, occurrence IDs, input units and separate observed and inferred totals |
| Display | simplify | Source references plus derived coordinates and tolerance. Keep full-resolution observations available independently |
| Verify | load_demo, explain_demo | Ephemeral DuckDB ledger and embedded SurrealDB plan. Neither writes an application schema |
| Reference | read, skill | Use exact library paths from discovery and follow next_offset |

Treat provider classifications and human conclusions as separate assertions. Reject unknown provenance and resolve ambiguous fields before interpreting results. A deployment requiring general ingestion must supply its own authorized transport, access checks and persistent source store. PostgreSQL stays canonical, DuckDB Spatial is available for batches, SurrealDB serves graph and spatial work and MapLibre consumes display artifacts. PostGIS is optional. No application migration, tool selection for the application, or Workbench and Dawarich reconciliation decision is included.

## Private adapter issues for the application owner

The reviewed loader verifies filtered inserts, omits rejects from that check and can pass reversed paths onward. Reconcile raw rows to a reasoned ledger before any publication. Check the missing night rules dependency and guard a one-point path against an invalid duration. Re-test the exact database version and Studio queries before adoption. The historical patch stays in the owner's source archives.
