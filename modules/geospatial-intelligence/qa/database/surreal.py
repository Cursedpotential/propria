from surrealdb import Surreal

with Surreal("mem://") as db:
    db.use("synthetic", "demo")
    print("embedded engine", db.version())
    for query in [
        "RETURN [time::unix(d'1970-01-01T00:00:59.9Z'), time::unix(d'1970-01-01T00:01:00.1Z')]",
        "RETURN duration::nanos(d'1970-01-01T00:01:00.1Z'-d'1970-01-01T00:00:59.9Z')",
        "RETURN d'1970-01-01T00:00:59.9Z'-d'1970-01-01T00:01:00.1Z'",
        "RETURN time::nano(d'1970-01-01T00:00:59.9Z')",
        "RETURN [time::floor(d'1970-01-01T00:00:59.9Z',1m), time::floor(d'1970-01-01T00:01:00.1Z',1m)]",
        "RETURN d'2024-11-03T01:30:00-04:00' = d'2024-11-03T01:30:00-05:00'",
        "RETURN d'2024-11-03T01:30:00'",
        'DEFINE INDEX synthetic_location ON demo FIELDS location SPATIAL',
        "CREATE demo:near SET location = (44.0,33.0)",
        "CREATE demo:far SET location = (43.0,33.0)",
        "SELECT VALUE id FROM demo WHERE geo::distance(location, (44.0,33.0)) <= 500",
        "SELECT * FROM demo WHERE geo::distance(location, (44.0,33.0)) <= 500 EXPLAIN",
        "SELECT * FROM demo WHERE location <|2|> (44.0,33.0) EXPLAIN",
        "DEFINE INDEX composite_loc ON composite_demo FIELDS source, location SPATIAL",
        "SELECT VALUE id FROM composite_demo WHERE source = 'a' AND geo::distance(location, (44.0,33.0)) <= 500 EXPLAIN",
        "RETURN [time::group(d'1970-01-01T00:00:59.9Z', 'minute'), time::group(d'1970-01-01T00:01:00.1Z', 'minute')]",
        "RETURN time::nano(d'1970-01-01T00:00:59.9Z') - time::nano(d'1970-01-01T00:01:00.1Z')",
        "RETURN time::nano(d'1970-01-01T00:01:00.1Z') - time::nano(d'1970-01-01T00:01:00.1Z')",
        "SELECT count(DISTINCT foo) AS distinct_foo FROM demo GROUP ALL",
        'DEFINE INDEX demo_at ON demo FIELDS at',
        "SELECT * FROM demo WHERE at = d'1970-01-01T00:00:59.9Z' EXPLAIN",
        "CREATE synthetic_interval:a SET duration_s = 1800, start = d'2024-01-01T00:00:00Z', end = d'2024-01-01T00:30:00Z'",
        "CREATE synthetic_interval:b SET duration_s = 1800, start = d'2024-01-01T00:00:00Z', end = d'2024-01-01T00:30:00Z'",
        "SELECT math::fixed(math::sum(duration_s) / 60.0, 1) AS row_minutes FROM synthetic_interval GROUP ALL",
        "SELECT array::len(array::group(start)) AS distinct_starts, duration::secs(array::last(array::sort(array::group(end))) - array::first(array::sort(array::group(start)))) / 60.0 AS hull_minutes FROM synthetic_interval GROUP ALL",
    ]:
        try:
            print(query, db.query(query).execute())
        except Exception as exc:
            print(query, type(exc).__name__, str(exc))
