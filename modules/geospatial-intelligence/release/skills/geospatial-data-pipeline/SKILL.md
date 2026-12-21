---
name: geospatial-data-pipeline
description: Inspect JSON fields, map records, reconcile duplicate occurrences, validate geometry or reproject coordinates for batch ETL.
---
# Geospatial Data Pipeline

Keep the original bytes and a content digest. Use `inspect_json` to identify candidate fields, then `reconcile` with explicit field mapping, full source locator and source order. Use `load_demo` for a DuckDB round trip.

For Google on-device exports, use `timeline_extract` to obtain typed visits, activities, paths, points and source-level records with occurrence IDs and a rejection census. Follow the [Google Timeline conversion guide](../../references/google-timeline-conversion.md) for paging and file-based DuckDB handoff.

Read [input mapping, coordinate order and rejection handling](../../references/contracts.md) when this route applies. Call `geo_code_search` with `operation="reconcile"` to inspect the schema and dependency status. Pass its example or validated arguments to `geo_code_execute`. If unavailable, report the missing extra and follow [runtime setup](../../README.md).

Check all four status counts against raw input. Use `validate` for planar WKT and `project` for a known WGS84 point. Never infer CRS from numeric range.
