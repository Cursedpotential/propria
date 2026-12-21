"""Build provenance and provider graphs from the verified load_fresh ledger.

Run with the same three arguments as load_fresh.py after its successful readback.
No identity, stop, device, or movement inference. Input order is distinct from time.
"""
import collections
import hashlib
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "hosted"), str(root / "release")]
from adapter import checked, rpc, selection

ledger = Path(sys.argv[1])
source, = json.loads((ledger / "manifest.json").read_bytes())["sources"]
config, target = selection(sys.argv[3])
if (config.auth_namespace, config.auth_database) != (target.namespace, target.database):
    raise ValueError("Use the dedicated import binding")


def query(sql, **params):
    return checked(rpc(config, target.namespace, target.database, "query", [sql, params]))[-1]["result"]


if (query("SELECT VALUE source_sha256 FROM source_asset") != [source["source_sha256"]]
        or hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest() != source["source_sha256"]):
    raise ValueError("Source mismatch")


def rows(family):
    with (ledger / (family + ".ndjson")).open(encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["status"] != "accepted" or row["source_id"] != source["source_id"]:
                raise ValueError(f"Unexpected {family} occurrence")
            yield row


def batches(items):
    for start in range(0, len(items), 400):
        yield items[start:start + 400]


def edge(table, left, right, pairs):
    query(f"DEFINE TABLE IF NOT EXISTS {table} TYPE RELATION FROM {left} TO {right} ENFORCED SCHEMALESS;")
    expected = {(left + ":r" + a, right + ":r" + b): n for a, b, n in pairs}
    if len(expected) != len(pairs):
        raise ValueError("Nonunique relation endpoints")
    def read():
        found = {}
        for start in range(0, len(expected) + 801, 800):
            page = query(f"SELECT id,in,out,seq FROM {table} ORDER BY id LIMIT 800 START {start};")
            for item in page:
                key = (item["in"], item["out"])
                if key in found or key not in expected or found.setdefault(key, item["seq"]) != expected[key]:
                    raise ValueError(f"{table} endpoint or ordering mismatch")
            if len(page) < 800:
                break
        return found
    before = read()
    pending = [[a, b, n] for (a, b), n in expected.items() if (a, b) not in before]
    for batch in batches(pending):
        query(f"""INSERT RELATION INTO {table} ($batch.map(|$r| {{
           in:type::record($r[0]), out:type::record($r[1]), seq:$r[2]
        }})) RETURN NONE;""", batch=batch)
    if read() != expected:
        raise ValueError(f"{table} missing edges")
    print(table, len(expected), flush=True)


def parent(row):
    return row["parent_occurrence_id"], row["occurrence_id"], row["ordinal"]


def sequence(ids):
    return [(a, b, i) for i, (a, b) in enumerate(zip(ids, ids[1:]))]


sid = source["source_id"]
segments = [(sid, x["occurrence_id"], x["ordinal"]) for x in rows("segments")]
edge("contains_segment", "source_asset", "segment", segments)
edge("source_next", "segment", "segment", sequence([x[1] for x in segments]))
edge("has_profile", "source_asset", "provider_profile",
     [(sid, x["occurrence_id"], x["ordinal"]) for x in rows("profiles")])
events, quality, candidates, places = [], [], [], {}
for row in rows("children"):
    events.append(parent(row))
    key = row["occurrence_id"]
    if row["kind"] == "timelinePath":
        quality.append((key, key, 0))
    place = row["normalized"].get("candidate", {}).get("placeId")
    if place:
        pid = hashlib.sha256(place.encode()).hexdigest()
        places[pid] = place
        candidates.append((key, pid, 0))
edge("has_event", "segment", "provider_event", events)
edge("has_quality", "provider_event", "path_quality", quality)
query("DEFINE TABLE IF NOT EXISTS provider_place SCHEMALESS;")
for pid_batch in batches(list(places)):
    query("INSERT IGNORE INTO provider_place $batch RETURN NONE;",
          batch=[dict(id="r"+p, provider_id=places[p]) for p in pid_batch])
if {r["id"]: r["provider_id"] for r in query("SELECT * FROM provider_place")} != {
        "provider_place:r"+p: v for p, v in places.items()}:
    raise ValueError("Candidate place ID mismatch")
print("provider_place", len(places), flush=True)
edge("candidate_place", "provider_event", "provider_place", candidates)
paths = collections.defaultdict(list)
points = []
for row in rows("points"):
    points.append(parent(row))
    paths[row["parent_occurrence_id"]].append(
        (int(row["normalized"]["time"]["epoch_ns"]), row["ordinal"], row["occurrence_id"]))
edge("has_point", "provider_event", "path_point", points)
edge("point_next", "path_point", "path_point",
     [pair for path in paths.values() for pair in sequence([p[2] for p in sorted(path)])])
query("DEFINE TABLE IF NOT EXISTS quality_template SCHEMALESS;")
templates = json.loads(Path(__file__).with_name("quality-templates.json").read_bytes())
for t in templates:
    query("UPSERT type::record('quality_template',$key) CONTENT $template;", key=t["name"], template=t)
stored = query("SELECT name,summary,sql FROM quality_template")
if {t["name"]:t for t in stored} != {t["name"]:t for t in templates}:
    raise ValueError("Template mismatch")
for t in stored:
    print(t["name"], query(t["sql"]), flush=True)

# Half-open provider intervals describe export coverage only.
from quality import Intervals, coverage

intervals = sorted((int(x["normalized"]["start"]["epoch_ns"]),
                    int(x["normalized"]["end"]["epoch_ns"]), x["occurrence_id"])
                   for x in rows("segments"))
origin = intervals[0][0]
totals = coverage(Intervals(intervals=[
    dict(id=key, kind="inferred", start_s=(start-origin)/1e9, end_s=(end-origin)/1e9)
    for start, end, key in intervals
])).inferred
front = origin
last = None
gaps = []
for start, end, key in intervals:
    if start > front:
        gaps.append((last, key, start-front))
    if end > front or last is None:
        front, last = end, key
covered = front-origin-sum(g[2] for g in gaps)
if abs(totals.union_s-covered/1e9) > 0.000001:
    raise ValueError("Plugin and integer interval union disagree")
print("provider interval union seconds", totals.union_s, flush=True)
edge("coverage_gap", "segment", "segment", [(a, b, i) for i, (a, b, _) in enumerate(gaps)])
gap_rows = query("""SELECT seq, <int>out.normalized.start.epoch_ns -
    <int>in.normalized.end.epoch_ns AS duration_ns FROM coverage_gap ORDER BY seq;""")
if [r["duration_ns"] for r in gap_rows] != [g[2] for g in gaps]:
    raise ValueError("Gap duration mismatch")
print("gaps over one hour", sum(g[2] > 3600*10**9 for g in gaps), flush=True)
