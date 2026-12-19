---
name: geospatial-intelligence
description: Choose a GIS stack, plan a geospatial workflow or coordinate several spatial tasks. Use this for cross-skill routing and method selection.
---
# Geospatial Intelligence

Start with the question, source version, units, time basis and intended output. Use `inspect_json` for a supplied sample. Send ingestion and CRS work to geospatial-data-pipeline, storage plans to spatial-database-engineering, elapsed time to spatiotemporal-analysis, display layers to geospatial-visualization and rasters to geomaster.

Read [from source to display](../../references/contracts.md) when this route applies. Call `geo_code_search` with `operation="inspect_json"` to inspect the schema and dependency status. Pass its example or validated arguments to `geo_code_execute`. If unavailable, report the missing extra and follow [runtime setup](../../README.md).

For a combined request, keep source IDs through every step. State what each measure counts and distinguish observation, provider classification, derived result and interpretation.
