# Geospatial Intelligence

Six skills share one versioned Python registry. Use the workspace for interactive inspection, or call the same operations through Code Mode. This package handles historical data QA and derived views. It has no application schemas, production addresses, monitoring or attribution workflows.

## Run locally

Install uv and Python 3.12. From this directory run `uv run --frozen --all-extras python geo.py` for MCP over stdio. The bundled .mcp.json requests spatial, analysis, batch and database extras. The first launch resolves locked wheels. A smaller installation can use `uv run --frozen python geo.py` and add selected groups with `--extra spatial` (pyproj and Shapely), `--extra analysis` (scikit-learn), `--extra batch` (DuckDB) or `--extra database` (embedded SurrealDB). Advanced GDAL, ML and tile examples have separate requirements. The optional hosted integration supplies private connection profiles separately.

## Discover and run

1. Open `geo_open_workspace` or call `geo_code_search` with `kind` equal to operations, skills or files. For a single operation pass its exact name as `operation`. Search returns signatures as JSON Schema, versions, availability, maturity and an executable example.
2. Pass the example to `geo_code_execute` unchanged. The response includes `ok`, `result` and the validated settings for each step. Keep inputs and settings private. For an error, inspect the field, missing dependency or method and correct it before retrying.
3. Use Code Mode for a sequence. Pass the following as `code`, with `vars` set to `{"r":0.2,"n":0.6}`.

```python
v = geo.ndvi(red=vars.r, nir=vars.n)
t = geo.clock(a="2020-01-01T00:00:59.9Z", b="2020-01-01T00:01:00.1Z")
{"index": v.ndvi, "elapsed_ns": t.elapsed_ns}
```

The interpreter supports named calls, assignment, simple literals, lists, dictionaries, projection and a final expression. Maximum 20 statements and 32,768 characters. Split large batches when the response exceeds the size limit. No imports or general Python evaluation. Use `geo.skill(name="geomaster")` for instructions, then `geo.read(path="references/science.md")` for guidance. Follow next_offset for long pages.

Use `timeline_extract` to page through Google Timeline occurrences with source pointers. Use `geojson_tile` to prepare one clipped XYZ GeoJSON layer. Bind the input text through `vars` in longer programs. See the [Timeline conversion guide](references/google-timeline-conversion.md), [tile guide](references/xyz-geojson-tiles.md) and [database interoperability guide](references/postgis-surrealdb-interoperability.md).

## Reproduce

Run `uv run --frozen --all-extras python -m pytest -v`. Generate the current catalog with `uv run --frozen --all-extras python geo.py --catalog`. Examples use synthetic data. Preserve original bytes independently. See [contracts](references/contracts.md), [quality](references/behavioral-pattern-analytics.md), [database](references/database.md), [display](references/geojson-optimization.md), [science](references/science.md) and [provenance](NOTICE.md).

## Hosted database work

Open Private deployments and load the deployment list. Choose the database to see its tables and run SurrealQL with bound parameters. The hosted `query` operation can change data and schema. Transactions and result size matter. Include a RETURN projection for large mutations and read back the result. A later error does not undo earlier statements. Use `verify_writes` to exercise create, readback, update and delete in a transaction that rolls back and checks cleanup. The portable server has no hosted credentials.
