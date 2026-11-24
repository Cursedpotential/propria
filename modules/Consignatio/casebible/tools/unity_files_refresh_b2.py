"""Refresh the B2 rows of Unity's catalog table `casevault.index.files` from a live listing of b2:salem-data.

Owner 2026-11-12 11:24 EST: "get b2 index and catalog asap. its supposed to power search."

Inputs: none (lists b2:salem-data with the host's rclone remote `b2:`; reads the current table from its Delta location).
Output: a new version of the Delta table at s3://salem-data/propria/unity/files (registered in Unity as
  casevault.index.files), with every B2 row replaced by the live listing and every other provider's rows (r2, local,
  gdrive, onedrive) kept unchanged. Columns sha256 and quickxor (2026-11-12) are empty for B2 rows and kept as they are
  for the other providers'.
Side effects: one Delta overwrite commit. The table has exactly one writer (B2 refuses Delta's conditional PUT; two writers
  lose commits), so this must not run concurrently with any other writer of that table; the write is refused when the
  table's version changed while the listing ran, and the version must move by exactly one.
Memory: streams. The listing and the old table go into a DuckDB working file (~/unity-port/work/unity_files_refresh_b2.duckdb, on the root disk because /tmp is a RAM-backed tmpfs;
  1.5 GB memory cap, spills to disk, deleted at exit) and the new table is written from DuckDB in batches, so the
  process stays under ~3 GB (ovh-files' RAM is shared; the in-memory version peaked at 7.4 GB on 2026-11-12).
Columns follow the 2026-11-10 load: file_id = sha256("b2:salem-data/<key>"), current_location = "b2:salem-data/<key>",
  original_location kept from the previous table for unchanged keys; for keys moved by the vault move (2026-11-11,
  propria-vault/ -> vault/propria-vault/, propria-containers/ -> vault/propria-containers/) and the archive move
  (2026-11-12, consignatio/ -> archive/) it is carried over from the old key, so lineage survives the renames.
  A key new to the table whose sha1+size uniquely matches a B2 key that vanished since the last refresh takes
  that key's original_location (moves that are not prefix renames, e.g. Google Takeout zips, 2026-11-13).
Run: on ovh-files as ubuntu:
  ARROW_DEFAULT_MEMORY_POOL=system uvx --with deltalake==0.22.3 --with pyarrow==18.1.0 --with duckdb==1.1.3 \
      python unity_files_refresh_b2.py [--dry-run]
Copy quality (2026-11-23, Matt "Yes, as proposed", docs/planning/copy-quality-20261123/PROPOSAL.md): every run
  re-stamps copy_quality / quality_basis / good_copy_sha1 on ALL rows (every provider) by content, from copy_quality.py
  (scrambled survey, the archive/_quarantine/scrambled-* folder, all-zero hash per size, verified_good). After the
  write the Unity registration is replaced when the column list changed.
Byline: Claude Code · Opus 5.5 · 2026-11-12 (streaming rewrite and sha256/quickxor columns: unity-port, same day;
  copy quality: 2026-11-23)
"""

import atexit
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone

import duckdb
import pyarrow as pa
from deltalake import DeltaTable

import copy_quality
import delta_stream_write

TABLE = "s3://salem-data/propria/unity/files"
BUCKET = "salem-data"
WORK_DB = os.path.expanduser("~/unity-port/work/unity_files_refresh_b2.duckdb")
# (new prefix, old prefix): a key under the new prefix takes the original_location of the same key under the old one.
RENAMES = (
    ("archive/", "consignatio/"),
    ("vault/propria-vault/", "propria-vault/"),
    ("vault/propria-containers/", "propria-containers/"),
)
SCHEMA = pa.schema(
    [
        ("file_id", pa.string()),
        ("provider", pa.string()),
        ("bucket", pa.string()),
        ("key", pa.string()),
        ("object_version_id", pa.string()),
        ("size", pa.int64()),
        ("sha1", pa.string()),
        ("md5", pa.string()),
        ("media_type", pa.string()),
        ("current_location", pa.string()),
        ("original_location", pa.string()),
        ("read_only", pa.bool_()),
        ("modtime", pa.string()),
        ("last_seen", pa.string()),
        ("sha256", pa.string()),
        ("quickxor", pa.string()),
    ]
    + copy_quality.FIELDS
)
LIVE = pa.schema(
    [
        ("key", pa.string()),
        ("object_version_id", pa.string()),
        ("size", pa.int64()),
        ("sha1", pa.string()),
        ("media_type", pa.string()),
        ("modtime", pa.string()),
    ]
)


def cleanup():
    """Delete the DuckDB working file and its spill folder."""
    for path in (WORK_DB, WORK_DB + ".wal"):
        if os.path.exists(path):
            os.remove(path)
    shutil.rmtree(WORK_DB + ".tmp", ignore_errors=True)


def storage_options():
    """Return S3 options for B2 from the host rclone remote `b2:`; values are never printed."""
    conf = json.loads(
        subprocess.run(
            ["rclone", "config", "dump"], capture_output=True, text=True, check=True
        ).stdout
    )["b2"]
    return {
        "AWS_ACCESS_KEY_ID": conf["account"],
        "AWS_SECRET_ACCESS_KEY": conf["key"],
        "AWS_ENDPOINT_URL": "https://s3.us-west-004.backblazeb2.com",
        "AWS_REGION": "us-west-004",
        "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
    }


def list_b2():
    """Stream `rclone lsjson -R --hash` of the whole bucket and yield one dict per object."""
    cmd = [
        "rclone",
        "lsjson",
        "-R",
        "--files-only",
        "--hash",
        "--hash-type",
        "sha1",
        "--fast-list",
        "b2:" + BUCKET,
    ]
    # rclone prints one object per line between "[" and "]"; parse line by line so 1.5M objects never sit in one string.
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as p:
        for line in p.stdout:
            line = line.strip().rstrip(",")
            if line.startswith("{"):
                yield json.loads(line)
    if p.returncode != 0:
        raise RuntimeError(f"rclone lsjson exited {p.returncode}")


def insert(con, name, rows, schema):
    """Append *rows* (a list of dicts, or a pyarrow Table) to DuckDB table *name* (created on first use)."""
    con.register("part", rows if isinstance(rows, pa.Table) else pa.Table.from_pylist(rows, schema=schema))
    exists = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [name]
    ).fetchone()[0]
    con.execute(
        f"INSERT INTO {name} SELECT * FROM part"
        if exists
        else f"CREATE TABLE {name} AS SELECT * FROM part"
    )
    con.unregister("part")


def main():
    dry = "--dry-run" in sys.argv
    opts = storage_options()
    os.makedirs(os.path.dirname(WORK_DB), exist_ok=True)
    cleanup()
    atexit.register(cleanup)
    con = duckdb.connect(
        WORK_DB,
        config={
            "memory_limit": "1500MB",
            "threads": 1,
            "preserve_insertion_order": False,
            "temp_directory": WORK_DB + ".tmp",
        },
    )
    old = DeltaTable(TABLE, storage_options=opts)
    version_read = old.version()
    for batch in (
        old.to_pyarrow_dataset()
        .scanner(
            batch_size=100_000,
            batch_readahead=1,
            fragment_readahead=1,
            use_threads=False,
        )
        .to_batches()
    ):
        part = pa.Table.from_batches([batch])
        for name in (
            "sha256",
            "quickxor",
            "copy_quality",
            "quality_basis",
            "good_copy_sha1",
        ):  # a table written before 2026-11-12 (hashes) or 2026-11-23 (quality) has no such columns
            if name not in part.column_names:
                part = part.append_column(name, pa.nulls(part.num_rows, pa.string()))
        insert(con, "old", part.select(SCHEMA.names).cast(SCHEMA), SCHEMA)
    b2_old, others = con.execute(
        "SELECT count(*) FILTER (WHERE provider = 'b2'), "
        "count(*) FILTER (WHERE provider <> 'b2') FROM old"
    ).fetchone()
    print(
        f"previous table: version {version_read}, b2 rows {b2_old}, other-provider rows {others}",
        flush=True,
    )

    rows = []
    for o in list_b2():
        rows.append(
            {
                "key": o["Path"],
                "object_version_id": o.get("ID"),
                "size": o.get("Size"),
                "sha1": (o.get("Hashes") or {}).get("sha1"),
                "media_type": o.get("MimeType"),
                "modtime": o.get("ModTime"),
            }
        )
        if len(rows) >= 50_000:
            insert(con, "live", rows, LIVE)
            rows = []
    if rows:
        insert(con, "live", rows, LIVE)

    now = datetime.now(timezone.utc).isoformat(sep=" ")
    old_key = (
        "CASE "
        + " ".join(
            f"WHEN starts_with(l.key, '{new}') THEN '{prev}' || substr(l.key, {len(new) + 1})"
            for new, prev in RENAMES
        )
        + " END"
    )
    # Three separate steps (lineage map, renamed-from key, join) keep each DuckDB operator small; one combined
    # statement ran out of DuckDB's 1.5 GB on 2026-11-13.
    con.execute('CREATE TABLE o AS SELECT "key", any_value(original_location) original_location '
                "FROM old WHERE provider = 'b2' GROUP BY \"key\"")
    con.execute(f"CREATE TABLE live2 AS SELECT l.*, {old_key} old_key FROM live l")
    con.execute("DROP TABLE live")
    con.execute(f"""CREATE TABLE b2 AS
      SELECT sha256('b2:{BUCKET}/' || l."key") file_id, 'b2' provider, '{BUCKET}' bucket, l."key", l.object_version_id,
             l.size, l.sha1, CAST(NULL AS VARCHAR) md5, l.media_type, 'b2:{BUCKET}/' || l."key" current_location,
             coalesce(nullif(o1.original_location, ''), nullif(o2.original_location, ''), 'b2:{BUCKET}/' || l."key")
               original_location,
             false read_only, l.modtime, '{now}' last_seen, CAST(NULL AS VARCHAR) sha256, CAST(NULL AS VARCHAR) quickxor,
             CAST(NULL AS VARCHAR) copy_quality, CAST(NULL AS VARCHAR) quality_basis, CAST(NULL AS VARCHAR) good_copy_sha1,
             o1."key" IS NULL AND nullif(o2.original_location, '') IS NOT NULL carried,
             o1."key" IS NULL AND nullif(o2.original_location, '') IS NULL is_new
      FROM live2 l LEFT JOIN o o1 ON o1."key" = l."key" LEFT JOIN o o2 ON o2."key" = l.old_key""")
    # Moves that are not a prefix rename (Google Takeout zips going to vault/google-takeout/<export id>/, 2026-11-13):
    # a key new to the table takes the original_location of a B2 key that vanished since the last refresh when both
    # have the same sha1 and size and that pair is unique on both sides. Ambiguous pairs keep their own location.
    con.execute("""CREATE TABLE gone AS
      SELECT sha1, size, any_value(original_location) original_location FROM old
      WHERE provider = 'b2' AND sha1 IS NOT NULL AND "key" NOT IN (SELECT "key" FROM live2)
      GROUP BY sha1, size HAVING count(*) = 1""")
    con.execute("""CREATE TABLE fresh AS
      SELECT sha1, size FROM b2 WHERE is_new AND sha1 IS NOT NULL GROUP BY sha1, size HAVING count(*) = 1""")
    con.execute("ALTER TABLE b2 ADD COLUMN carried_by_content BOOLEAN DEFAULT false")
    con.execute("""UPDATE b2 SET original_location = g.original_location, carried_by_content = true
      FROM gone g, fresh f
      WHERE b2.is_new AND b2.sha1 = g.sha1 AND b2.size = g.size AND f.sha1 = b2.sha1 AND f.size = b2.size""")
    by_content = con.execute("SELECT count(*) FROM b2 WHERE carried_by_content").fetchone()[0]
    print(f"original_location carried by sha1+size for moved keys: {by_content}", flush=True)
    n, sha1s, carried = con.execute(
        "SELECT count(*), count(sha1), count(*) FILTER (WHERE carried) FROM b2"
    ).fetchone()
    tops = dict(
        con.execute(
            "SELECT split_part(\"key\", '/', 1), count(*) FROM b2 GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
    )
    print(
        f"live b2 objects {n}, sha1 present {sha1s}, original_location carried across renames {carried}",
        flush=True,
    )
    print("by top folder:", json.dumps(tops), flush=True)

    # Copy quality over every row of the new table (b2 rows from the listing, other providers as they were).
    cols = ", ".join(SCHEMA.names)
    con.execute(f"CREATE TABLE unstamped AS SELECT {cols} FROM b2 UNION ALL SELECT {cols} FROM old WHERE provider <> 'b2'")
    copy_quality.load_inputs(con, os.path.dirname(WORK_DB), "unstamped", "old", opts,
                             log=lambda m: print(m, flush=True), dry=dry)
    copy_quality.stamp(con, "unstamped", "stamped", log=lambda m: print(m, flush=True))
    con.execute("DROP TABLE unstamped")
    if dry:
        print("dry run: nothing written")
        return

    if DeltaTable(TABLE, storage_options=opts).version() != version_read:
        raise SystemExit(
            "the table changed while the listing ran (another writer); nothing written"
        )
    reader = con.execute(f"SELECT {cols} FROM stamped").fetch_record_batch(100_000)

    # One Parquet file at a time (delta_stream_write.py): both deltalake engines held far more than the data.
    delta_stream_write.overwrite(TABLE, reader, SCHEMA, opts)
    new = DeltaTable(TABLE, storage_options=opts)
    if new.version() != version_read + 1:
        raise SystemExit(
            f"version after write is {new.version()}, expected {version_read + 1}: a commit was lost"
        )
    counts, quality = {}, {}
    for batch in (
        new.to_pyarrow_dataset()
        .scanner(columns=["provider", "copy_quality"], batch_size=500_000)
        .to_batches()
    ):
        for provider, q in zip(batch.column("provider").to_pylist(), batch.column("copy_quality").to_pylist()):
            counts[provider] = counts.get(provider, 0) + 1
            quality[q or "(unchecked)"] = quality.get(q or "(unchecked)", 0) + 1
    print(f"written: version {new.version()}, rows by provider {counts}", flush=True)
    print(f"read back copy_quality: {quality}", flush=True)
    if sum(counts.values()) != n + others:
        raise SystemExit(
            f"read back {sum(counts.values())} rows, expected {n + others}"
        )
    from unity_index_port import register  # the one Unity registration helper

    print(register("files", SCHEMA, (
        "Every object or file at every place: b2 (live listing, unity_files_refresh_b2.py), r2 (2026-11-10 load), "
        "local/gdrive/onedrive (unity_index_port.py providers). file_id = sha256(current_location). copy_quality: "
        "empty | scrambled | zero_filled | scrambled_suspect | verified_good | NULL (unchecked, not proven good); "
        "quality_basis says which record; good_copy_sha1 = the intact twin of a scrambled copy (copy_quality.py).")),
        flush=True)


if __name__ == "__main__":
    main()
