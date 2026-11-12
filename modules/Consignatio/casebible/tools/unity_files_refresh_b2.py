"""Refresh the B2 rows of Unity's catalog table `casevault.index.files` from a live listing of b2:salem-data.

Owner 2026-11-12 11:24 EST: "get b2 index and catalog asap. its supposed to power search."

Inputs: none (lists b2:salem-data with the host's rclone remote `b2:`; reads the current table from its Delta location).
Output: a new version of the Delta table at s3://salem-data/propria/unity/files (registered in Unity as
  casevault.index.files), with every B2 row replaced by the live listing and every other provider's rows (r2, local, gdrive, onedrive) kept unchanged.
  Columns sha256 and quickxor (2026-11-12) are empty for B2 rows and kept as they are for the other providers'.
Side effects: one Delta overwrite commit. The table has exactly one writer (B2 refuses Delta's conditional PUT; two writers
  lose commits), so this must not run concurrently with any other writer of that table.
Columns follow the 2026-11-10 load: file_id = sha256("b2:salem-data/<key>"), current_location = "b2:salem-data/<key>",
  original_location kept from the previous table for unchanged keys; for keys moved by the vault move (2026-11-11,
  propria-vault/ -> vault/propria-vault/, propria-containers/ -> vault/propria-containers/) and the archive move
  (2026-11-12, consignatio/ -> archive/) it is carried over from the old key, so lineage survives the renames.
Run: on ovh-files as ubuntu:
  uvx --with deltalake==0.22.3 --with pyarrow==18.1.0 python unity_files_refresh_b2.py [--dry-run]
Byline: Claude Code · Opus 5.5 · 2026-11-12 (sha256/quickxor columns: unity-port, same day)
"""

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone

import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

TABLE = "s3://salem-data/propria/unity/files"
BUCKET = "salem-data"
RENAMES = (("archive/", "consignatio/"), ("vault/propria-vault/", "propria-vault/"),
           ("vault/propria-containers/", "propria-containers/"))
SCHEMA = pa.schema([("file_id", pa.string()), ("provider", pa.string()), ("bucket", pa.string()), ("key", pa.string()),
                    ("object_version_id", pa.string()), ("size", pa.int64()), ("sha1", pa.string()), ("md5", pa.string()),
                    ("media_type", pa.string()), ("current_location", pa.string()), ("original_location", pa.string()),
                    ("read_only", pa.bool_()), ("modtime", pa.string()), ("last_seen", pa.string()),
                    ("sha256", pa.string()), ("quickxor", pa.string())])


def storage_options():
    """Return S3 options for B2 from the host rclone remote `b2:`; values are never printed."""
    conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True).stdout)["b2"]
    return {"AWS_ACCESS_KEY_ID": conf["account"], "AWS_SECRET_ACCESS_KEY": conf["key"],
            "AWS_ENDPOINT_URL": "https://s3.us-west-004.backblazeb2.com", "AWS_REGION": "us-west-004",
            "AWS_S3_ALLOW_UNSAFE_RENAME": "true"}


def list_b2():
    """Stream `rclone lsjson -R --hash` of the whole bucket and yield one dict per object."""
    cmd = ["rclone", "lsjson", "-R", "--files-only", "--hash", "--hash-type", "sha1", "--fast-list", "b2:" + BUCKET]
    # rclone prints one object per line between "[" and "]"; parse line by line so 1.5M objects never sit in one string.
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as p:
        for line in p.stdout:
            line = line.strip().rstrip(",")
            if line.startswith("{"):
                yield json.loads(line)
    if p.returncode != 0:
        raise RuntimeError(f"rclone lsjson exited {p.returncode}")


def main():
    dry = "--dry-run" in sys.argv
    opts = storage_options()
    old = DeltaTable(TABLE, storage_options=opts)
    prev = old.to_pyarrow_table(columns=["provider", "key", "original_location"]).to_pylist()
    # Every non-B2 provider (r2, and local/gdrive/onedrive once loaded) is kept exactly as it is.
    others = old.to_pyarrow_table(filters=[("provider", "!=", "b2")])
    orig = {r["key"]: r["original_location"] for r in prev if r["provider"] == "b2"}
    print(f"previous table: version {old.version()}, b2 rows {len(orig)}, other-provider rows {others.num_rows}", flush=True)

    now = datetime.now(timezone.utc).isoformat(sep=" ")
    rows, carried = [], 0
    for o in list_b2():
        key = o["Path"]
        loc = f"b2:{BUCKET}/{key}"
        original = orig.get(key)
        if original is None:
            for new, old_prefix in RENAMES:
                if key.startswith(new):
                    original = orig.get(old_prefix + key[len(new):])
                    if original:
                        carried += 1
                    break
        rows.append({"file_id": hashlib.sha256(loc.encode()).hexdigest(), "provider": "b2", "bucket": BUCKET, "key": key,
                     "object_version_id": o.get("ID"), "size": o.get("Size"), "sha1": (o.get("Hashes") or {}).get("sha1"),
                     "md5": None, "media_type": o.get("MimeType"), "current_location": loc,
                     "original_location": original or loc, "read_only": False, "modtime": o.get("ModTime"),
                     "last_seen": now, "sha256": None, "quickxor": None})
    b2 = pa.Table.from_pylist(rows, schema=SCHEMA)
    tops = {}
    for r in rows:
        t = r["key"].split("/", 1)[0]
        tops[t] = tops.get(t, 0) + 1
    print(f"live b2 objects {b2.num_rows}, sha1 present {sum(1 for r in rows if r['sha1'])}, "
          f"original_location carried across renames {carried}", flush=True)
    print("by top folder:", json.dumps(dict(sorted(tops.items(), key=lambda kv: -kv[1]))), flush=True)
    if dry:
        print("dry run: nothing written")
        return
    # sha256/quickxor (native hashes of local, Drive and OneDrive rows) were added 2026-11-12; a table written before
    # that has no such columns, so they are added empty instead of failing.
    for name in ("sha256", "quickxor"):
        if name not in others.column_names:
            others = others.append_column(name, pa.nulls(others.num_rows, pa.string()))
    merged = pa.concat_tables([b2, others.select(SCHEMA.names).cast(SCHEMA)])
    write_deltalake(TABLE, merged, mode="overwrite", schema_mode="overwrite", storage_options=opts)
    new = DeltaTable(TABLE, storage_options=opts)
    n = new.to_pyarrow_table(columns=["provider"]).group_by("provider").aggregate([("provider", "count")]).to_pylist()
    print(f"written: version {new.version()}, rows by provider {n}", flush=True)


if __name__ == "__main__":
    main()
