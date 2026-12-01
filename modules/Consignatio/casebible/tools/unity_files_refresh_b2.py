"""Refresh the B2 rows of Unity's catalog table `casevault.index.files` from a live listing of b2:salem-data.

Owner 2026-11-12 11:24 EST: "get b2 index and catalog asap. its supposed to power search."

Inputs: none (lists b2:salem-data with the host's rclone remote `b2:`; reads the current table from its Delta location).
  ``--prefix <prefix/>`` (2026-11-23, task upload) limits the refresh to the keys under one prefix: only that prefix is
  listed, only the B2 rows whose key starts with it are replaced, and every other row of the table is kept unchanged.
  The upload workflow refreshes one upload batch's landing prefix (``uploads/<date>/<batch_id>/``) this way, through
  ``refresh()`` with its own listing and credentials (server/studio/upload_steps.py), never the whole bucket.
Output: a new version of the Delta table at s3://salem-data/propria/unity/files (registered in Unity as
  casevault.index.files), with every B2 row in scope replaced by the live listing and every other row (B2 rows outside
  the prefix; other providers' rows: r2, local, gdrive, onedrive) kept unchanged. Columns sha256 and quickxor
  (2026-11-12) are empty for listed B2 rows and kept as they are for the others.
Side effects: one Delta overwrite commit. The table has exactly one writer (B2 refuses Delta's conditional PUT; two writers
  lose commits), so this must not run concurrently with any other writer of that table; the write is refused when the
  table's version changed while the listing ran, and the version must move by exactly one. The upload workflow runs
  its prefix refreshes one at a time through one fixed Temporal workflow ID (UnityFilesIndexRefreshWorkflow,
  ``unity-files-index-writer``); a hand run of this script is not under that ID, so do not start one while an upload
  is being indexed.
Memory: streams. The listing and the old table go into a DuckDB working file (~/unity-port/work/unity_files_refresh_b2.duckdb, on the root disk because /tmp is a RAM-backed tmpfs;
  1.5 GB memory cap, spills to disk, deleted at exit) and the new table is written from DuckDB in batches, so the
  process stays under ~3 GB (ovh-files' RAM is shared; the in-memory version peaked at 7.4 GB on 2026-11-12).
Columns follow the 2026-11-10 load: file_id = sha256("b2:salem-data/<key>"), current_location = "b2:salem-data/<key>",
  original_location kept from the previous table for unchanged keys; for keys moved by the vault move (2026-11-11,
  propria-vault/ -> vault/propria-vault/, propria-containers/ -> vault/propria-containers/) and the archive move
  (2026-11-12, consignatio/ -> archive/) it is carried over from the old key, so lineage survives the renames.
  A key new to the table whose sha1+size uniquely matches a B2 key that vanished since the last refresh takes
  that key's original_location (moves that are not prefix renames, e.g. Google Takeout zips, 2026-11-13); with a
  prefix, "vanished" means vanished from under that prefix (keys outside it were not listed).
Run: on ovh-files as ubuntu:
  ARROW_DEFAULT_MEMORY_POOL=system uvx --with deltalake==0.22.3 --with pyarrow==18.1.0 --with duckdb==1.1.3 \
      python unity_files_refresh_b2.py [--dry-run] [--prefix <prefix/>]
Copy quality (2026-11-23, Matt "Yes, as proposed", docs/planning/copy-quality-20261123/PROPOSAL.md): every run
  re-stamps copy_quality / quality_basis / good_copy_sha1 on ALL rows (every provider) by content, from copy_quality.py
  (scrambled survey, the archive/_quarantine/scrambled-* folder, all-zero hash per size, verified_good). After the
  write the Unity registration is replaced when the column list changed.
Byline: Claude Code · Opus 5.5 · 2026-11-12 (streaming rewrite and sha256/quickxor columns: unity-port, same day;
  copy quality: 2026-11-23)
Byline: Claude Code · Opus 5.5 · 2026-11-23 (prefix scope and ``refresh()`` for the upload workflow; results read with
  fetchall, since DuckDB 2.x, the worker image's version, refuses new work while a fetchone result is open; task upload)
"""

import argparse
import atexit
import json
import os
import re
import shutil
import subprocess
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
_UNSAFE = re.compile(r"[\x00-\x1f\x7f\\']")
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


def check_prefix(prefix):
    """Return *prefix* unchanged when it is "" (the whole bucket) or a key prefix ending in "/"; ValueError otherwise.

    Refused: a leading "/", an empty, "." or ".." segment, a quote, a backslash or a control character. Pure.
    """
    if prefix == "":
        return prefix
    if (
        not isinstance(prefix, str)
        or not prefix.endswith("/")
        or prefix.startswith("/")
        or _UNSAFE.search(prefix)
        or any(part in ("", ".", "..") for part in prefix[:-1].split("/"))
    ):
        raise ValueError(f"prefix must be '' or a key prefix ending in '/': {prefix!r}")
    return prefix


def cleanup(work_db=WORK_DB):
    """Delete the DuckDB working file and its spill folder."""
    for path in (work_db, work_db + ".wal"):
        if os.path.exists(path):
            os.remove(path)
    shutil.rmtree(work_db + ".tmp", ignore_errors=True)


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


def list_b2(prefix=""):
    """Stream `rclone lsjson -R --hash` of the bucket (or of one prefix) and yield one LIVE row per object."""
    cmd = [
        "rclone",
        "lsjson",
        "-R",
        "--files-only",
        "--hash",
        "--hash-type",
        "sha1",
        "--fast-list",
        "b2:" + BUCKET + ("/" + prefix.rstrip("/") if prefix else ""),
    ]
    # rclone prints one object per line between "[" and "]"; parse line by line so 1.5M objects never sit in one string.
    # Under a prefix rclone's Path is relative to it, so the key is the prefix plus the Path.
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as p:
        for line in p.stdout:
            line = line.strip().rstrip(",")
            if line.startswith("{"):
                o = json.loads(line)
                yield {
                    "key": prefix + o["Path"],
                    "object_version_id": o.get("ID"),
                    "size": o.get("Size"),
                    "sha1": (o.get("Hashes") or {}).get("sha1"),
                    "media_type": o.get("MimeType"),
                    "modtime": o.get("ModTime"),
                }
    if p.returncode != 0:
        raise RuntimeError(f"rclone lsjson exited {p.returncode}")


def insert(con, name, rows, schema):
    """Append *rows* (a list of dicts, or a pyarrow Table) to DuckDB table *name* (created on first use)."""
    con.register("part", rows if isinstance(rows, pa.Table) else pa.Table.from_pylist(rows, schema=schema))
    exists = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [name]
    ).fetchall()[0][0]
    con.execute(
        f"INSERT INTO {name} SELECT * FROM part"
        if exists
        else f"CREATE TABLE {name} AS SELECT * FROM part"
    )
    con.unregister("part")


def refresh(objects, opts, *, prefix="", dry=False, table=TABLE, work_db=WORK_DB, log=print, quality_s3=None):
    """Replace the table's B2 rows under *prefix* ("" = the whole bucket) with *objects*, keeping every other row.

    Inputs: *objects*, an iterable of LIVE rows (key, object_version_id, size, sha1, media_type, modtime), every key
    under *prefix* (the live listing of exactly that scope: ``list_b2(prefix)`` here, an S3 listing in the upload
    step); Delta storage options; the table URI; the DuckDB working file. Output: ``{prefix, version_read,
    version_written, listed, replaced, kept, written}``. Effects: one overwrite commit unless *dry*; refused
    (SystemExit) when another writer committed while this ran or a commit was lost, and when the read-back row count
    differs.
    """
    prefix = check_prefix(prefix)
    os.makedirs(os.path.dirname(work_db), exist_ok=True)
    cleanup(work_db)
    con = duckdb.connect(
        work_db,
        config={
            "memory_limit": "1500MB",
            "threads": 1,
            "preserve_insertion_order": False,
            "temp_directory": work_db + ".tmp",
        },
    )
    try:
        return _refresh(con, objects, opts, prefix, dry, table, log, work_db, quality_s3)
    finally:
        con.close()
        cleanup(work_db)


def _refresh(con, objects, opts, prefix, dry, table, log, work_db, quality_s3):
    old = DeltaTable(table, storage_options=opts)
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
    # In scope: the B2 rows under the prefix (every B2 row for the whole bucket). Everything else is kept as it is.
    in_scope = "provider = 'b2' AND starts_with(\"key\", $prefix)"
    replaced, kept = con.execute(
        f"SELECT count(*) FILTER (WHERE {in_scope}), count(*) FILTER (WHERE NOT ({in_scope})) FROM old",
        {"prefix": prefix},
    ).fetchall()[0]
    log(
        f"previous table: version {version_read}, b2 rows in scope {replaced}, rows kept {kept}"
        + (f" (prefix {prefix})" if prefix else ""),
        flush=True,
    )

    insert(con, "live", [], LIVE)  # an empty listing still makes the table (a prefix may hold nothing)
    rows = []
    for row in objects:
        if not str(row["key"]).startswith(prefix):
            raise ValueError(f"listed key {row['key']!r} is outside the prefix {prefix!r}")
        rows.append(row)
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
    # Only keys in scope can have vanished: keys outside the prefix were not listed.
    con.execute("""CREATE TABLE gone AS
      SELECT sha1, size, any_value(original_location) original_location FROM old
      WHERE provider = 'b2' AND starts_with("key", $prefix) AND sha1 IS NOT NULL
        AND "key" NOT IN (SELECT "key" FROM live2)
      GROUP BY sha1, size HAVING count(*) = 1""", {"prefix": prefix})
    con.execute("""CREATE TABLE fresh AS
      SELECT sha1, size FROM b2 WHERE is_new AND sha1 IS NOT NULL GROUP BY sha1, size HAVING count(*) = 1""")
    con.execute("ALTER TABLE b2 ADD COLUMN carried_by_content BOOLEAN DEFAULT false")
    con.execute("""UPDATE b2 SET original_location = g.original_location, carried_by_content = true
      FROM gone g, fresh f
      WHERE b2.is_new AND b2.sha1 = g.sha1 AND b2.size = g.size AND f.sha1 = b2.sha1 AND f.size = b2.size""")
    by_content = con.execute("SELECT count(*) FROM b2 WHERE carried_by_content").fetchall()[0][0]
    log(f"original_location carried by sha1+size for moved keys: {by_content}", flush=True)
    n, sha1s, carried = con.execute(
        "SELECT count(*), count(sha1), count(*) FILTER (WHERE carried) FROM b2"
    ).fetchall()[0]
    tops = dict(
        con.execute(
            "SELECT split_part(\"key\", '/', 1), count(*) FROM b2 GROUP BY 1 ORDER BY 2 DESC"
        ).fetchall()
    )
    log(
        f"live b2 objects {n}, sha1 present {sha1s}, original_location carried across renames {carried}",
        flush=True,
    )
    log("by top folder:", json.dumps(tops), flush=True)
    summary = {"prefix": prefix, "version_read": version_read, "version_written": None, "listed": n,
               "replaced": replaced, "kept": kept, "written": False}

    # Copy quality over every row of the new table (b2 rows from the listing, other providers as they were).
    cols = ", ".join(SCHEMA.names)
    con.execute(f"CREATE TABLE unstamped AS SELECT {cols} FROM b2 UNION ALL SELECT {cols} FROM old WHERE NOT ({in_scope})",
                {"prefix": prefix})
    copy_quality.load_inputs(con, os.path.dirname(work_db), "unstamped", "old", opts,
                             log=lambda m: log(m, flush=True), dry=dry, s3=quality_s3)
    copy_quality.stamp(con, "unstamped", "stamped", log=lambda m: log(m, flush=True))
    con.execute("DROP TABLE unstamped")
    if dry:
        log("dry run: nothing written")
        return summary

    if DeltaTable(table, storage_options=opts).version() != version_read:
        raise SystemExit(
            "the table changed while the listing ran (another writer); nothing written"
        )
    # Written in key order: each file and row group then holds one narrow key range, so the per-file and per-row-group
    # min/max statistics let a reader that looks up a key skip everything else (Container Studio's source lookup read
    # all 3.2 million rows of the unordered table and ran out of memory, 2026-11-25).
    # Stream the sorted relation directly. The DB-API result reader copies the rows.
    relation = con.sql(f"SELECT {cols} FROM stamped ORDER BY \"key\"")
    stream = getattr(relation, "to_arrow_reader", None) or relation.fetch_record_batch
    # Worker steps run under an address-space cap. Smaller Arrow batches bound buffer allocations.
    reader = stream(10_000 if quality_s3 is not None else 100_000)

    # One Parquet file at a time (delta_stream_write.py): both deltalake engines held far more than the data.
    delta_stream_write.overwrite(table, reader, SCHEMA, opts)
    new = DeltaTable(table, storage_options=opts)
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
    log(f"written: version {new.version()}, rows by provider {counts}", flush=True)
    log(f"read back copy_quality: {quality}", flush=True)
    if sum(counts.values()) != n + kept:
        raise SystemExit(
            f"read back {sum(counts.values())} rows, expected {n + kept}"
        )
    from unity_index_port import register  # the one Unity registration helper

    log(register("files", SCHEMA, (
        "Every object or file at every place: b2 (live listing, unity_files_refresh_b2.py), r2 (2026-11-10 load), "
        "local/gdrive/onedrive (unity_index_port.py providers). file_id = sha256(current_location). copy_quality: "
        "empty | scrambled | zero_filled | scrambled_suspect | verified_good | NULL (unchecked, not proven good); "
        "quality_basis says which record; good_copy_sha1 = the intact twin of a scrambled copy (copy_quality.py).")),
        flush=True)
    return summary | {"version_written": new.version(), "written": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Refresh the B2 rows of casevault.index.files from a live listing.")
    parser.add_argument("--dry-run", action="store_true", help="list and compare; write nothing")
    parser.add_argument("--prefix", default="", help="refresh only the keys under this prefix (ending in '/')")
    args = parser.parse_args(argv)
    prefix = check_prefix(args.prefix)
    atexit.register(cleanup)
    summary = refresh(list_b2(prefix), storage_options(), prefix=prefix, dry=args.dry_run)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
