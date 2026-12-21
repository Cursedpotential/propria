# Spatial data exchange and query parity

## Export and import checks

1. Inventory geometry types, SRIDs, empty values, invalid rings and source IDs in the source table. Record the units and axis order used for each selected column.
2. Transform to WGS84 before producing RFC 7946 GeoJSON. Keep the original geometry, source CRS, occurrence identity and fingerprint. Export bounded batches and compare their counts and rejections before publishing a complete destination.
3. Validate representative points, polygon holes and date-line segments independently. Carry display geometry in a separate field when clipping or simplifying.
4. Compare source and target radius queries with the same reference point and units. Compare complete result IDs, including boundary cases, and inspect each actual execution plan.

PostGIS `ST_DWithin` takes SRID units for geometry and meters for geography. Align the source SRIDs before comparing geometries. Validate the coordinates and identify the indexed expression when testing a geography cast. [PostGIS distance predicate](https://postgis.net/docs/ST_DWithin.html)

`ST_AsGeoJSON` can emit a Feature with a stable ID. Transform a projected geometry before RFC 7946 interchange and check validity after reducing precision. [PostGIS GeoJSON export](https://postgis.net/docs/ST_AsGeoJSON.html)

In SurrealDB, inspect the installed server version and run `EXPLAIN` on the actual geometry field and predicate. Compare radius selections using independent known source IDs. Keep relational constraints, graph edges, and spatial filter behavior as separately verified parts of the migration. [SurrealDB spatial queries](https://surrealdb.com/docs/learn/data-models/geospatial/spatial-queries)

## Historical observations

Retain source and derived time ranges. A device observation, a provider inference, and a reviewed conclusion each need an explicit basis. Preserve conflicts and unknown offsets. Before shipping a Studio template, verify it runs on the configured engine and test nulls, duplicates, reverse timestamps, long observation gaps and exact boundaries against the source.
