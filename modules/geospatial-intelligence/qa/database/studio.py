from pathlib import Path
from surrealdb import Surreal
tabs = Path("src/geospatial-intelligence/studio-queries")
with Surreal("mem://") as db:
    db.use("synthetic", "studio")
    print("embedded engine", db.version())
    setup = ["CREATE geo_source:a SET subject='fixture'", "CREATE geo_source:b SET subject='fixture'"]
    for name in "ab":
        setup.extend([
            f"CREATE geo_visit:{name} SET location=(44.0,33.0)",
            f"CREATE geo_visit_d:{name} SET source=geo_source:{name}, of=geo_visit:{name}, duration_s=1800, date_local='2024-01-01', overnight=true, level0=true, home_unknown=true",
            f"CREATE geo_activity:{name} SET raw_type='activity', activity_type='walking'",
            f"CREATE geo_activity_d:{name} SET source=geo_source:{name}, of=geo_activity:{name}, duration_s=1800, distance_m=1000, route_points=3, date_local='2024-01-01'",
        ])
    for i, clock in enumerate(["01T00:00", "01T00:01", "01T00:02", "02T00:00", "02T00:01", "02T00:02"]):
        setup.extend([
            f"CREATE geo_point:p{i} SET time_utc=d'2024-01-{clock}:00Z'",
            f"CREATE geo_point_d:p{i} SET source=geo_source:a, of=geo_point:p{i}, noise_reason='stay_jitter_cluster', stay_center=(44.0,33.0)",
        ])
    db.query(";".join(setup)).execute()
    values = dict(subject_a="fixture", source_ids_a=[], date_from_local="2024-01-01", date_to_local="2024-01-02",
                  target_lon=44.0, target_lat=33.0, min_stay_min=5)
    for code in ["00", "02", "04", "06", "10"]:
        path, = tabs.glob(f"{code}_*.surql")
        query = "\n".join(line for line in path.read_text().splitlines()
                          if not line.lstrip().startswith(("--", "USE ")))
        try:
            print(f"Studio {code}", db.query(query, values).execute())
        except Exception as exc:
            print(f"Studio {code}", type(exc).__name__, str(exc))
    print("Tab 06 span calculation, isolated with full fixture", db.query("""
        SELECT (time::unix(array::last(array::sort(array::group(of.time_utc))))
        - time::unix(array::first(array::sort(array::group(of.time_utc))))) / 60.0 AS span_min,
        count() AS samples
        FROM geo_point_d GROUP ALL
    """).execute())
