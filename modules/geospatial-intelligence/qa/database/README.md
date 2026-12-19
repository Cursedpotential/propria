# Historical database baseline

Run on 2026-12-18 against synthetic inputs on the devbox. Python 3.12,
DuckDB 2.0.1, SurrealDB Python 3.0.0 plus embedded wheel 3.0.0. The embedded
engine's version RPC returned `surrealdb-4.0.0`. The tests use a fresh
`mem://` engine and never inspect or change an application instance.

From the devbox scratch root, with the immutable archive extracted under
`src/geospatial-intelligence` and a virtual environment containing the
pinned engine clients:

    mkdir -p dbwork/patchcopy/modules/vestigia-geodata_processor/vestigia
    cp -a src/geospatial-intelligence/propria-vestigia/{db,ops} dbwork/patchcopy/modules/vestigia-geodata_processor/vestigia/
    (cd dbwork/patchcopy && git apply ../../src/geospatial-intelligence/patches/propria_geo_hardening.patch)
    .venv/bin/python qa/database/surreal.py
    .venv/bin/python qa/database/studio.py
    .venv/bin/python qa/database/duck.py

An additional compatibility run placed `0012_geo_night_rules.surql` from
upstream blob `702890a16d911a9ac785532d8531d3a08b3199f8` in the scratch
patched schema directory and used
`GEO_INCLUDE_UPSTREAM_NIGHT_RULES=1 .venv/bin/python qa/database/duck.py`.
This prerequisite is outside the archive. The transport routes the loader's
SQL to the embedded engine and removes schema namespace selections so all
changes stay inside the fixture namespace. The historical implementation
and fixture evidence remain out of the public operation registry.

- **A (Studio duration expression).** Six samples over two episodes
  yield the exact isolated historical span of 1,442 minutes. Observed
  within-episode spans total 4 minutes with the gap excluded. Tab 06 as
  shipped fails to parse at `HAVING` on this engine. This test covers the
  SurrealQL expression. See the Rust receipt for the extension.
- **D (clock grouping versus elapsed time).** Patched T4 uses
  `time::group(...,'minute')`, which puts 59.9 and 60.1 in different
  UTC clock bins. Both integer Unix seconds and a bin label lose
  subsecond elapsed-time information. Forward datetime subtraction
  reports 200,000,000 ns. Reverse datetime subtraction errors.
  Subtracting numeric epoch nanoseconds yields -200,000,000 ns in the
  reverse direction and zero for an exact tie. Repeated local clock
  times with separate DST offsets resolve to different UTC instants.
  A datetime literal with an absent timezone is rejected by this engine.
- **E (multi-export rows versus coverage).** Two identical bounded
  intervals recorded in separate rows yield 60 row-minutes and cover
  30 minutes. The endpoint hull equals union coverage in this particular
  fixture only. Preserve occurrence IDs and use interval union for
  qualifying coverage. Tabs 02 and 10 fail at SQL-style
  `count(DISTINCT ...)`; tab 04 reports nested aggregate functions are
  unsupported. The isolated historical row-sum expression executes.
- **F (parser routing and loader reconciliation).** Unpatched bundled
  SQL aborts on invalid timestamp text. Both the hardened reference and
  the patched bundled SQL handle same-basename sources with full paths,
  preserve provenance (3 source paths, 2 content digests), preserve
  2 null visit identifiers, and retain raw point timestamp text. They
  classify 6 exceptions from 13 segments and produce 15 point rows.
  Both route two reversed intervals as paths. Patched point selection
  from one path source leaves 4 of 7 point rows eligible, skipping one
  invalid time and two invalid geometries. Actual patched serialization,
  insert and readback match the filtered expectation (4), while raw
  point rows (7) remain in DuckDB. Two exact duplicate point occurrences
  retain separate source order indices and the microsecond difference
  survives serialization. Whole patched load aborts without the missing
  upstream night rules function. With the extra migration, it reads
  back the first source's raw insert counts and aborts in derived path
  building on a one-point path with a duration cast of `-Infinitys`.
- **Spatial query plans.** Archived tab 00 index definitions succeed.
  A point-radius fixture returns the expected one of two points and
  `EXPLAIN` uses the single-field spatial index. An equality-prefix
  radius query exercises the composite spatial index. The tested
  `<|k|>` operator is explicitly rejected. These receipts do not
  establish spatial nearest-neighbor support or production server parity.

Official feature references used for comparison:
[SurrealDB DEFINE INDEX](https://surrealdb.com/docs/reference/query-language/statements/define/indexes)
and [DuckDB Timestamp Types](https://duckdb.org/docs/current/sql/data_types/timestamp).
