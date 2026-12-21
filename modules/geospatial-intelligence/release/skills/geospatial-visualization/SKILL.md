---
name: geospatial-visualization
description: Prepare MapLibre display layers, simplify GeoJSON lines, compare heatmaps or choose a vector tile format.
---
# Geospatial Visualization

Use `simplify` only on a derived WGS84 line with a stable source reference. Check the tolerance in degrees at the intended zoom. Keep unsimplified geometry available for measurement.

Use `geojson_tile` when the display needs one XYZ tile. The [GeoJSON tile guide](../../references/xyz-geojson-tiles.md) covers input geometry, stable source IDs, clipping and handling the date line.

Read [display and tile acceptance](../../references/geojson-optimization.md) when this route applies. Call `geo_code_search` with `operation="simplify"` to inspect the schema and dependency status. Pass its example or validated arguments to `geo_code_execute`. If unavailable, report the missing extra and follow [runtime setup](../../README.md).

Inspect rendering at the date line and tile edges. Distinguish density of submitted rows from elapsed-time coverage. Identify the actual format delivered to the renderer.
