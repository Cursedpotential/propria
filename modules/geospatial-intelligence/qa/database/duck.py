import importlib.util
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import duckdb
from surrealdb import Surreal

source = Path('src/geospatial-intelligence')
hardened = source / 'scripts/explode_timeline_duckdb_hardened.sql'
bundled = source / 'propria-vestigia/ops/explode_timeline_duckdb.sql'
patched = Path("dbwork/patchcopy/modules/vestigia-geodata_processor/vestigia/ops")
patch = (source / 'patches/propria_geo_hardening.patch').read_text()
point_select = re.search(
    r'f"(SELECT segment_index, seq, time_utc, lat, lng FROM points WHERE \{key_col\} = \? )"\n'
    r'\+\s*f"(AND time_utc IS NOT NULL AND lat IS NOT NULL AND lng IS NOT NULL )"\n'
    r'\+\s*f"(ORDER BY segment_index, seq)"', patch
)
assert point_select
def standard(path):
    return {"startTime": "2024-01-01T00:00:00Z", "endTime": "2024-01-01T00:01:00Z", "timelinePath": path}
point = {"time": "2024-01-01T00:00:59.900001Z", "point": "33.0°, 44.0°"}
first = [
    standard([point, point, point | {"point": "99.0°, 44.0°"},
              point | {"time": "bad"}, point | {"point": "bad"},
              point | {"time": "2024-01-01T00:00:59.900002Z"}]),
    standard([]),
    standard([point]) | {"startTime": "2024-01-02T00:00:00Z"},
    standard([point]) | {"startTime": "bad"},
    {k: v for k, v in standard([]).items() if k != "timelinePath"} | {"visit":
        {"topCandidate": {"placeId": None, "placeLocation": {"latLng": "33°, 44°"}}}},
    {k: v for k, v in standard([]).items() if k != "timelinePath"} | {"unknown": {}},
]
with TemporaryDirectory() as tmp:
    files = []
    for directory, rows in [("a", first), ("b", [standard([point])]), ("copy", first)]:
        f = Path(tmp) / directory / "same.json"
        f.parent.mkdir()
        f.write_text(json.dumps({"semanticSegments": rows, "rawSignals": [
            {"position": {"timestamp": point["time"], "LatLng": point["point"], "accuracyMeters": 4, "altitudeMeters": None}}
        ], "userLocationProfile": {"synthetic": True}}))
        files.append(str(f))
    for script in (bundled, hardened, patched / bundled.name):
        sql = script.read_text().replace("{INPUT_FILES}", repr(files)).replace("{OUT_DIR}", tmp)
        print(("patched" if script.parent == patched else "historical"), script.name, duckdb.__version__)
        duck_file = Path(tmp) / (("patched" if script.parent == patched else "historical") + script.name + ".duckdb")
        with duckdb.connect(str(duck_file)) as db:
            try:
                db.execute(sql)
            except duckdb.Error as exc:
                print(type(exc).__name__, str(exc).replace(tmp, "<temporary>"))
            else:
                print("sources, unique content digests, raw segments, points, exceptions",
                   [db.execute(q).fetchone()[0] for q in [
                       'SELECT count(*) FROM sources', 'SELECT count(DISTINCT source_sha256) FROM sources',
                       'SELECT count(*) FROM raw_segments', 'SELECT count(*) FROM points', 'SELECT count(*) FROM exceptions']])
                if script != bundled:
                    print("exception reasons", db.execute("SELECT reason,count(*) FROM exceptions GROUP BY 1 ORDER BY 1").fetchall())
                    print("reversed paths", db.execute("SELECT count(*) FROM timeline_paths WHERE start_utc > end_utc").fetchone())
                    print("point route", db.execute("SELECT seq,time_raw,coord_valid,lat,lng FROM points WHERE source_path=? AND segment_index=1 ORDER BY seq", [files[0]]).fetchall())
                    query = "".join(point_select.groups()).format(key_col="source_path")
                    actual = db.execute(query, [files[0]]).fetchall()
                    print("patched point SELECT eligible sequence", [(row[0], row[1]) for row in actual])
                    print("patched point SELECT retained numeric out-of-bounds", [row[1] for row in actual if abs(row[3])>90 or abs(row[4])>180])
                    print("null visit identifier", db.execute("SELECT count(*) FROM visits WHERE place_id IS NULL").fetchone())

        if script.parent != patched:
            continue
        spec = importlib.util.spec_from_file_location("archived_loader", patched / "load_timeline_surreal.py")
        loader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(loader)
        if os.environ.get("GEO_INCLUDE_UPSTREAM_NIGHT_RULES") != "1":
            loader.OPTIONAL_DEP_SCHEMAS = []
        class EmbeddedTransport:
            def __init__(self, conn):
                self.conn = conn
            def sql(self, command):
                # Bind archived USE statements to the isolated fixture namespace.
                command = re.sub(r"(?im)^USE NS [^ ]+ DB [^;]+;", "", command)
                response = self.conn.query_raw(command)
                rows = response['result']
                for row in rows:
                    if row['status'] != 'OK':
                        raise RuntimeError(row['result'])
                return rows
        with Surreal("mem://") as db:
            db.use("synthetic", "fixture")
            transport = EmbeddedTransport(db)
            try:
                print("unmodified patched loader load()", loader.load(transport, duck_file, 16))
            except (RuntimeError, SystemExit) as exc:
                print("patched loader blocked", str(exc).replace(" in analysis/geo", "").replace(" (and prerequisite migrations) before running load/build.", " before running load/build."))
            with duckdb.connect(str(duck_file), read_only=True) as duck:
                sha = duck.execute("SELECT source_sha256 FROM sources WHERE source_path=?", [files[0]]).fetchone()[0]
                eligible = duck.execute(query, [files[0]]).fetchall()
                raw = duck.execute("SELECT count(*) FROM points WHERE source_path=?", [files[0]]).fetchone()[0]
            db.use("synthetic", "isolated_rows")
            expected = loader.insert_batches(transport, 'geo_point', [loader.point_row(sha, row) for row in eligible], 16)
            got = transport.sql("SELECT count() AS n FROM geo_point GROUP ALL;")[0]['result'][0]['n']
            print("actual patched loader row serializer and insert_batches; raw, filtered expected, inserted", raw, expected, got)
            print("actual readback source order and epoch nanos",
                  [(x['segment_index'],x['seq'],x['ns']) for x in transport.sql(
                       "SELECT segment_index,seq,time::nano(time_utc) AS ns FROM geo_point ORDER BY segment_index,seq;"
                   )[0]['result']])
