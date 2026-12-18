---
name: spatial-database-engineering
description: Inspect a SurrealQL spatial index plan, compare DuckDB Spatial and PostGIS, or evaluate Surrealism compatibility and spatial database migration.
---
# Spatial Database Engineering

Use `explain_demo` to inspect a fixed in-memory query. Read engine version and plan nodes together. Use `load_demo` for isolated DuckDB accounting.

Read [engine selection, query syntax and compatibility](../../references/database.md) when this route applies. Call `geo_code_search` with `operation="explain_demo"` to inspect the schema and dependency status. Pass its example or validated arguments to `geo_code_execute`. If unavailable, report the missing extra and follow [runtime setup](../../README.md).

Distinguish index definition, actual plan selection and measured performance. Report the tested version and query. Keep extension and migration work separate from read-only analysis.
