# From source to display

## Source

Keep the exact bytes, SHA-256, full locator, source version and source order before parsing. A record is one occurrence in an export. A path container needs a source-specific expansion into point occurrences. Pass empty containers separately for rejection accounting. `inspect_json` fingerprints the supplied UTF-8 text only. A file hash must be computed before decoding or sanitizing. Do not treat a filename, provider identifier, timestamp or coordinate as a unique key.

## Normalized observations

Pass one object per occurrence to `reconcile`. Set locator, source_sha256, ordinal and fields. The default mapping uses lon, lat, time and optional end. Override mapping when column names differ. Coordinates are finite numbers in degrees. An explicit offset is required. Null provider IDs and other metadata survive in source.fields. The occurrence ID hashes a compact JSON array containing locator, source digest and ordinal. A submitted reference in duplicate_of must point to an independent original with equal fields in this batch. It is an attestation by the caller. Independently matching rows remain separate. Preserve rejected rows and reasons.

Read counts as raw = accepted + rejected + duplicate + unsupported = total. Source order remains in occurrences. Chronological IDs are stable for tied times. Epoch nanoseconds in normalized rows are decimal strings to preserve integer precision in clients. The in-memory DuckDB demo reads every serialized occurrence back. It makes no persistent changes.

## Coordinates and derived products

Use longitude first for GeoJSON. For WGS84 to a projected CRS use project and inspect both unit names. Web Mercator is useful for slippy maps and distorts long distances and areas. For a small region select a local metric CRS within its area of use. A preliminary UTM zone is floor((longitude + 180)/6) + 1, capped at 60. Check hemisphere, polar limits, Norway and Svalbard exceptions and the actual EPSG area. For surveys retain datum epoch, vertical datum and grid provenance. Round-trip known control points. A range check cannot catch every axis swap.

For long paths prefer ellipsoidal geodesics. Use a suitable equal-area CRS for area. In proj4js register a trusted CRS definition before transforming XY pairs. In PostGIS, ST_SetSRID labels known coordinates, ST_Transform transforms them and geography distances use meters. A label change cannot repair a coordinate transformation. Use validate to check WKT topology separately from CRS and range.

Record algorithm, parameters, units, source references and software versions for each derived result. A provider category is a claim from that provider. Human interpretation belongs in a different record. Display layers may lose precision. Retain the link to every source occurrence.
