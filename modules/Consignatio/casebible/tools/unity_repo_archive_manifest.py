"""Load a repo-to-B2 archive manifest into Unity's Delta table `casevault.placement.repo_archive_manifest`.

Owner 2026-11-12 12:13 EST: the B2 manifest of the run output moved out of Git is registered in Unity (the si catalog is
retired; Unity is the catalog).

Inputs: --job JOB_ID and --manifest B2_KEY, the TSV written by the archive job (comment lines start with `#`; columns
  path, size, sha256, b2_key), read from b2:salem-data with the host's rclone remote `b2:`.
Output: the rows of that job in the Delta table at s3://salem-data/propria/unity/repo_archive_manifest (columns job_id,
  repo_path, size, sha256, b2_key, archived_on), and the table registered in Unity as an external Delta table if it is
  not registered yet. Re-running a job replaces that job's rows only (idempotent); other jobs' rows are kept.
Side effects: one Delta commit (append, or overwrite when the job is already present) and at most one Unity POST /tables.
  The table has exactly one writer (B2 refuses Delta's conditional PUT; two writers lose commits): never run two copies.
Run: on ovh-files as ubuntu (the sibling of unity_files_refresh_b2.py):
  uvx --with deltalake==0.22.3 --with pyarrow==18.1.0 python unity_repo_archive_manifest.py \
      --job run-output-20261112 --archived-on 2026-11-12 \
      --manifest propria/repo-archive/run-output-20261112/_manifest/2026-11-12-run-output-to-b2.tsv [--dry-run]
Byline: Claude Code · Opus 5.5 · 2026-11-12
"""

import argparse
import json
import subprocess
import urllib.error
import urllib.request

import pyarrow as pa
import pyarrow.compute as pc
from deltalake import DeltaTable, write_deltalake

TABLE = "s3://salem-data/propria/unity/repo_archive_manifest"
UNITY = "http://100.91.190.107:8078/api/2.1/unity-catalog"
FULL_NAME = "casevault.placement.repo_archive_manifest"
SCHEMA = pa.schema([("job_id", pa.string()), ("repo_path", pa.string()), ("size", pa.int64()), ("sha256", pa.string()),
                    ("b2_key", pa.string()), ("archived_on", pa.string())])
UC_TYPES = {pa.string(): ("STRING", "string"), pa.int64(): ("LONG", "bigint")}


def storage_options():
    """Return S3 options for B2 from the host rclone remote `b2:`; values are never printed."""
    conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True).stdout)["b2"]
    return {"AWS_ACCESS_KEY_ID": conf["account"], "AWS_SECRET_ACCESS_KEY": conf["key"],
            "AWS_ENDPOINT_URL": "https://s3.us-west-004.backblazeb2.com", "AWS_REGION": "us-west-004",
            "AWS_S3_ALLOW_UNSAFE_RENAME": "true"}


def read_manifest(key, job, archived_on):
    """Read the TSV from b2:salem-data/<key> and return a pyarrow table in SCHEMA."""
    text = subprocess.run(["rclone", "cat", "b2:salem-data/" + key], capture_output=True, text=True, check=True).stdout
    rows = [l.split("\t") for l in text.splitlines() if l.strip() and not l.startswith("#")]
    if rows and rows[0][:2] == ["path", "size"]:
        rows = rows[1:]
    bad = [r for r in rows if len(r) != 4]
    if bad:
        raise SystemExit(f"{len(bad)} manifest lines do not have 4 columns; first: {bad[0]!r}")
    return pa.table({"job_id": [job] * len(rows), "repo_path": [r[0] for r in rows], "size": [int(r[1]) for r in rows],
                     "sha256": [r[2] for r in rows], "b2_key": [r[3] for r in rows],
                     "archived_on": [archived_on] * len(rows)}, schema=SCHEMA)


def unity(method, path, body=None):
    """Call the Unity REST API; return (status, parsed body)."""
    req = urllib.request.Request(UNITY + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode(errors="replace")[:300]}


def register():
    """Register the Delta location as an external table in Unity unless it already is."""
    status, _ = unity("GET", "/tables/" + FULL_NAME)
    if status == 200:
        return "already registered"
    cols = []
    for i, f in enumerate(SCHEMA):
        name, text = UC_TYPES[f.type]
        cols.append({"name": f.name, "type_text": text, "type_name": name, "position": i, "nullable": True,
                     "type_json": json.dumps({"name": f.name, "type": "long" if text == "bigint" else text,
                                              "nullable": True, "metadata": {}})})
    status, body = unity("POST", "/tables", {
        "name": "repo_archive_manifest", "catalog_name": "casevault", "schema_name": "placement",
        "table_type": "EXTERNAL", "data_source_format": "DELTA", "storage_location": TABLE, "columns": cols,
        "comment": "Files moved out of the Propria Git repo into B2: repo path, size, sha256, B2 key, per archive job "
                   "(unity_repo_archive_manifest.py)"})
    if status != 200:
        raise SystemExit(f"Unity registration failed: HTTP {status} {body}")
    return "registered " + body.get("table_id", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--archived-on", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    new = read_manifest(a.manifest, a.job, a.archived_on)
    print(f"manifest rows: {new.num_rows}, bytes: {pc.sum(new['size']).as_py()}")
    if a.dry_run:
        return
    opts = storage_options()
    try:
        old = DeltaTable(TABLE, storage_options=opts).to_pyarrow_table()
        kept = old.filter(pc.not_equal(old["job_id"], a.job))
        write_deltalake(TABLE, pa.concat_tables([kept, new]), mode="overwrite", storage_options=opts)
    except Exception as e:  # first run: no table at the location yet
        if "no log files" not in str(e).lower() and "not a delta table" not in str(e).lower() and "not found" not in str(e).lower():
            raise
        write_deltalake(TABLE, new, mode="error", storage_options=opts)
    back = DeltaTable(TABLE, storage_options=opts).to_pyarrow_table()
    job_rows = back.filter(pc.equal(back["job_id"], a.job)).num_rows
    print(f"read back: table rows {back.num_rows}, job rows {job_rows}, version {DeltaTable(TABLE, storage_options=opts).version()}")
    if job_rows != new.num_rows:
        raise SystemExit("read-back row count does not match the manifest")
    print(register())


if __name__ == "__main__":
    main()
