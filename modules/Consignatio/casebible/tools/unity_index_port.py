"""Port the retired Superindex (PG casebible schema `si`) into Unity Catalog tables under `casevault.index`.

Owner 2026-11-12: "get b2 index and catalog asap. its supposed to power search" (11:24 EST); "Repoint and unity" (12:50).
Plan: docs/planning/unity-conversion-20261109/SUPERINDEX-TO-UNITY-PORT.md. Receipt: docs/receipts/2026-11-12-superindex-to-unity-port.md.

One subcommand per Unity table; each subcommand is that table's ONLY writer and rewrites the whole table (re-runnable):
  providers       local/gdrive/onedrive rows of casevault.index.files (b2 rows belong to unity_files_refresh_b2.py,
                  r2 rows are kept as they are). Never run while the refresh runs: Delta on B2 allows one writer.
  content         casevault.index.content        one row per distinct content, every hash known for it
  copies          casevault.index.copies         one files row -> its content_id (+ si_copy lineage)
  classification  casevault.index.classification earlier keep/junk/sort decisions + Codex work items (recorded, never applied)
  integrity       casevault.index.integrity      zero-byte / all-zero / verified findings per file
  media_faces     casevault.index.media_faces    detected faces per photo, without the face embedding

Inputs: PG casebible-pg on ovh-files (127.0.0.1:5475, read-only; credentials from `sudo docker inspect` env, in memory),
  the Delta table casevault.index.files on B2, and for `providers` live `rclone lsjson -R --hash` of the host remotes
  `od:` (OneDrive personal) and `gd_salemnet:` (Google Drive salemnet). Listing only: nothing is downloaded.
Output: external Delta tables at s3://salem-data/propria/unity/<name>, registered in Unity (re-registered when the
  column list changed). Every write asserts the Delta version moved by exactly one (detects a lost commit).
Run: on ovh-files as ubuntu:
  uvx --with deltalake==0.22.3 --with pyarrow==18.1.0 --with duckdb==1.1.3 python unity_index_port.py <table> [--dry-run]
Byline: Claude Code · Opus 5.5 · 2026-11-12
"""

import argparse
import atexit
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

import duckdb
import pyarrow as pa
from deltalake import DeltaTable

import copy_quality
import delta_stream_write

ROOT = "s3://salem-data/propria/unity/"
UNITY = "http://100.91.190.107:8078/api/2.1/unity-catalog"
WORK_DB = os.path.expanduser("~/unity-port/work/unity_index_port.duckdb")  # working file per subcommand (connect() adds its name), deleted at exit
LIVE_DB = os.path.expanduser("~/unity-port/work/unity_index_port_live.duckdb")  # live listings, deleted after a successful files write
PG_CONTAINER = "casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167"
ONEDRIVE_ID = "931D4045BC640ED2"  # OneDrive personal drive id: `od:` remote drive_id and the id prefix in si metadata
NON_BUCKET = ("local", "gdrive", "onedrive")
UC_TYPES = {
    pa.string(): ("STRING", "string", "string"),
    pa.int64(): ("LONG", "bigint", "long"),
    pa.int32(): ("INT", "int", "integer"),
    pa.float64(): ("DOUBLE", "double", "double"),
    pa.bool_(): ("BOOLEAN", "boolean", "boolean"),
}

FILES_SCHEMA = pa.schema(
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
    + copy_quality.FIELDS  # 2026-11-23: stamped by copy_quality.py on every write of this table
)

# si location id + path -> catalog location "<provider>:<bucket>/<key>". Local roots come from each si row's recorded
# original_path (D:\Backup\..., F:\case\..., F:\Disk Drill\..., F:/Users/matts/Downloads); drive:D: is the D: listing.
SI_LOC = f"""CREATE OR REPLACE MACRO si_loc(loc, path, linked) AS CASE
  WHEN loc LIKE 'b2:%' OR loc LIKE 'r2:%' THEN loc || '/' || path
  WHEN loc IN ('drive:D:', 'local:D-root') THEN 'local:D:/' || path
  WHEN loc = 'local:D-Backup' THEN 'local:D:/Backup/' || path
  WHEN loc = 'local:F-case' THEN 'local:F:/case/' || path
  WHEN loc = 'local:F-Disk-Drill' THEN 'local:F:/Disk Drill/' || path
  WHEN loc = 'local:F-Downloads' THEN 'local:F:/Users/matts/Downloads/' || path
  WHEN loc LIKE 'gdrive:%' THEN loc || '/' || path
  WHEN loc LIKE 'onedrive:%' THEN 'onedrive:{ONEDRIVE_ID}/' || substr(loc, 10) || '/' || path
  WHEN loc LIKE 'other:%' AND linked IS NOT NULL THEN 'b2:salem-data/' || linked
END"""
# content identity: si's rule (sha1, or sha1 linked from md5, else md5), extended with sha256 and quickxor so that files
# carrying only a native hash still get a content row.
CID = """CREATE OR REPLACE MACRO cid(sha1, md5, sha256, quickxor) AS CASE
  WHEN sha1 IS NOT NULL THEN 'sha1:' || sha1 WHEN md5 IS NOT NULL THEN 'md5:' || md5
  WHEN sha256 IS NOT NULL THEN 'sha256:' || sha256 WHEN quickxor IS NOT NULL THEN 'quickxor:' || quickxor END"""


def log(msg):
    print(f"{datetime.now(timezone.utc):%H:%M:%S} {msg}", flush=True)


def _cleanup():
    """Delete the DuckDB working file and its spill folder."""
    for path in (WORK_DB, WORK_DB + ".wal"):
        if os.path.exists(path):
            os.remove(path)
    shutil.rmtree(WORK_DB + ".tmp", ignore_errors=True)


def storage_options():
    """S3 options for B2 from the host rclone remote `b2:`; values are never printed."""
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


def connect(opts, table):
    global WORK_DB
    WORK_DB = os.path.expanduser(f"~/unity-port/work/unity_index_port_{table}.duckdb")  # one per subcommand, so runs never share a file
    # On the root disk: /tmp on ovh-files is a RAM-backed tmpfs (it filled on 2026-11-13: "Disk quota exceeded").
    os.makedirs(os.path.dirname(WORK_DB), exist_ok=True)
    """DuckDB with PG `si` attached read-only as `pg`, the files table as `f`, and the helper macros."""
    out = subprocess.run(
        [
            "sudo",
            "-n",
            "docker",
            "inspect",
            PG_CONTAINER,
            "--format",
            "{{json .Config.Env}}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    env = dict(x.split("=", 1) for x in json.loads(out))
    # ovh-files' RAM is shared (surreal-case was OOM-killed twice on 2026-11-12): DuckDB works from a disk-backed
    # working file with a 1.5 GB memory cap and spills the rest; PG is read through the postgres scanner (COPY,
    # streamed); the files table is copied in 100k-row batches. The working file is deleted at exit.
    for leftover in (WORK_DB, WORK_DB + ".wal"):
        if os.path.exists(leftover):
            os.remove(leftover)
    con = duckdb.connect(
        WORK_DB,
        config={
            "memory_limit": "1500MB",
            "threads": 2,
            "preserve_insertion_order": False,
            "temp_directory": WORK_DB + ".tmp",
        },
    )
    atexit.register(_cleanup)
    con.execute("INSTALL postgres; LOAD postgres;")
    con.execute(
        f"ATTACH 'host=127.0.0.1 port=5475 dbname=casebible user={env['POSTGRES_USER']} "
        f"password={env['POSTGRES_PASSWORD']}' AS pg (TYPE postgres, READ_ONLY)"
    )
    dt = DeltaTable(ROOT + "files", storage_options=opts)
    created = False
    for batch in (
        dt.to_pyarrow_dataset()
        .scanner(
            batch_size=100_000,
            batch_readahead=1,
            fragment_readahead=1,
            use_threads=False,
        )
        .to_batches()
    ):
        part = pa.Table.from_batches([batch])
        for name in ("sha256", "quickxor", "copy_quality", "quality_basis", "good_copy_sha1"):
            if name not in part.column_names:
                part = part.append_column(name, pa.nulls(part.num_rows, pa.string()))
        con.register("f_part", part.select(FILES_SCHEMA.names).cast(FILES_SCHEMA))
        con.execute(
            "INSERT INTO f SELECT * FROM f_part"
            if created
            else "CREATE TABLE f AS SELECT * FROM f_part"
        )
        con.unregister("f_part")
        created = True
    files_rows = con.execute("SELECT count(*) FROM f").fetchone()[0]
    con.execute(SI_LOC)
    con.execute(CID)
    con.execute(
        "CREATE TABLE link AS SELECT lower(md5) md5, lower(sha1) sha1 FROM pg.si.si_hash_link"
    )
    log(f"files table version {dt.version()}: {files_rows} rows; si_hash_link loaded")
    return con, dt.version()


def resolver(con):
    """Temp table loc_map(loc, file_id): current_location first, then original_location (lineage across renames)."""
    con.execute("""CREATE OR REPLACE TABLE loc_map AS
      SELECT current_location loc, file_id, 1 pri FROM f
      UNION ALL SELECT original_location, any_value(file_id), 2 FROM f
        WHERE original_location <> current_location GROUP BY original_location""")
    con.execute("""CREATE OR REPLACE TABLE loc1 AS
      SELECT loc, arg_min(file_id, pri) file_id FROM loc_map GROUP BY loc""")


def unity(method, path, body=None):
    req = urllib.request.Request(
        UNITY + path,
        method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            try:
                return r.status, json.loads(raw) if raw else {}
            except ValueError:  # Unity answers a DELETE with a non-JSON body
                return r.status, {"raw": raw.decode(errors="replace")[:200]}
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode(errors="replace")[:300]}


def uc_columns(schema):
    cols = []
    for i, fld in enumerate(schema):
        name, text, js = UC_TYPES[fld.type]
        cols.append(
            {
                "name": fld.name,
                "type_text": text,
                "type_name": name,
                "position": i,
                "nullable": True,
                "type_json": json.dumps(
                    {"name": fld.name, "type": js, "nullable": True, "metadata": {}}
                ),
            }
        )
    return cols


def register(name, schema, comment, allow_replace=True):
    """Register ROOT+name as external Delta table casevault.index.<name>; replace the registration if columns differ."""
    full = "casevault.index." + name
    status, body = unity("GET", "/tables/" + full)
    want = [(c["name"], c["type_name"]) for c in uc_columns(schema)]
    if status == 200:
        have = [(c["name"], c["type_name"]) for c in body.get("columns", [])]
        if have == want:
            return f"{full}: already registered with these columns"
        if not allow_replace:
            raise SystemExit(
                f"{full}: registered columns differ and replacing was not allowed"
            )
        status, body = unity("DELETE", "/tables/" + full)
        if status != 200:
            raise SystemExit(
                f"{full}: DELETE registration failed: HTTP {status} {body}"
            )
    status, body = unity(
        "POST",
        "/tables",
        {
            "name": name,
            "catalog_name": "casevault",
            "schema_name": "index",
            "table_type": "EXTERNAL",
            "data_source_format": "DELTA",
            "storage_location": ROOT + name,
            "columns": uc_columns(schema),
            "comment": comment,
        },
    )
    if status != 200:
        raise SystemExit(f"{full}: Unity registration failed: HTTP {status} {body}")
    return f"{full}: registered {body.get('table_id', '')}"


def write(name, reader, schema, opts, expect_version=None):
    """Overwrite ROOT+name with the record batches of *reader*; assert the version moved by one; return (version, rows)."""
    loc = ROOT + name
    try:
        prev = DeltaTable(loc, storage_options=opts).version()
    except Exception as e:  # first write: no table at the location yet
        if (
            "no files in log segment" not in str(e).lower()
            and "not a delta table" not in str(e).lower()
            and "not found" not in str(e).lower()
            and "no log files" not in str(e).lower()
        ):
            raise
        prev = None
    if expect_version is not None and prev != expect_version:
        raise SystemExit(
            f"{loc}: version is {prev}, expected {expect_version}: another writer committed; nothing written"
        )

    # One Parquet file at a time (delta_stream_write.py): both deltalake engines held far more than the data.
    delta_stream_write.overwrite(loc, reader, schema, opts)
    dt = DeltaTable(loc, storage_options=opts)
    want = 0 if prev is None else prev + 1
    if dt.version() != want:
        raise SystemExit(
            f"{loc}: version after write is {dt.version()}, expected {want}: a commit was lost"
        )
    return dt.version(), dt.to_pyarrow_dataset().count_rows()


def emit(con, name, sql, schema, opts, comment, dry, summaries):
    """Materialize *sql* as temp table out_<name>, print *summaries*, and (unless dry) write + register it."""
    con.execute(f"CREATE OR REPLACE TABLE out_{name} AS {sql}")
    n = con.execute(f"SELECT count(*) FROM out_{name}").fetchone()[0]
    log(f"{name}: {n} rows built")
    for q in summaries:
        log(q)
        for r in con.execute(q.replace("{t}", f"out_{name}")).fetchall():
            print("   ", r, flush=True)
    if dry:
        log(f"{name}: dry run, nothing written")
        return
    cols = ", ".join(
        f'CAST("{fld.name}" AS {"BIGINT" if fld.type == pa.int64() else "INTEGER" if fld.type == pa.int32() else "DOUBLE" if fld.type == pa.float64() else "BOOLEAN" if fld.type == pa.bool_() else "VARCHAR"}) AS "{fld.name}"'
        for fld in schema
    )
    reader = con.execute(f"SELECT {cols} FROM out_{name}").fetch_record_batch(200_000)
    version, rows = write(name, reader, schema, opts)
    log(f"{name}: written version {version}, read back {rows} rows")
    if rows != n:
        raise SystemExit(f"{name}: read back {rows} rows, built {n}")
    log(register(name, schema, comment))


# ---------------------------------------------------------------------------------------------------------------- content
CONTENT_SCHEMA = pa.schema(
    [
        ("content_id", pa.string()),
        ("sha1", pa.string()),
        ("md5", pa.string()),
        ("sha256", pa.string()),
        ("quickxor", pa.string()),
        ("size", pa.int64()),
        ("sizes_seen", pa.int64()),
        ("md5s_seen", pa.int64()),
        ("copies", pa.int64()),
        ("locations", pa.int64()),
        ("si_copies", pa.int64()),
        ("si_locations", pa.int64()),
        ("in_si", pa.bool_()),
        ("built_at", pa.string()),
    ]
)


def content(con, opts, dry):
    present = {r[0] for r in con.execute("SELECT DISTINCT provider FROM f").fetchall()}
    # Non-bucket places still only in si (until `providers` loads them) are counted from si_copy, mapped the same way.
    pending = [p for p in NON_BUCKET if p not in present]
    likes = {
        "local": ["drive:%", "local:%"],
        "gdrive": ["gdrive:%"],
        "onedrive": ["onedrive:%"],
    }
    conds = (
        " OR ".join(f"location_id LIKE '{x}'" for p in pending for x in likes[p])
        or "false"
    )
    log(
        f"providers in files: {sorted(present)}; counted from si_copy instead: {pending}"
    )
    con.execute(f"""CREATE OR REPLACE TABLE obs AS
      SELECT current_location loc, size, lower(nullif(sha1,'')) sha1, lower(nullif(md5,'')) md5,
             lower(nullif(sha256,'')) sha256, nullif(quickxor,'') quickxor FROM f
      UNION ALL
      SELECT si_loc(location_id, path, linked_key), size, lower(nullif(sha1,'')), lower(nullif(md5,'')),
             CASE WHEN other_hash_kind='sha256' THEN lower(other_hash) END,
             CASE WHEN other_hash_kind='quickxor' THEN other_hash END
      FROM pg.si.si_copy WHERE {conds}""")
    con.execute("""CREATE OR REPLACE TABLE obs2 AS
      SELECT o.*, coalesce(o.sha1, l.sha1) sha1x, cid(coalesce(o.sha1, l.sha1), o.md5, o.sha256, o.quickxor) content_id
      FROM obs o LEFT JOIN link l ON l.md5 = o.md5""")
    now = datetime.now(timezone.utc).isoformat(sep=" ")
    sql = f"""
      WITH cur AS (
        SELECT content_id, min(sha1x) sha1, min(md5) md5, count(DISTINCT md5) md5s, min(sha256) sha256,
               min(quickxor) quickxor, max(size) size, count(DISTINCT size) sizes, count(*) copies,
               count(DISTINCT loc) locations
        FROM obs2 WHERE content_id IS NOT NULL GROUP BY content_id),
      si AS (SELECT id, lower(sha1) sha1, lower(md5) md5, size, sizes_seen, copies, locations FROM pg.si.si_content),
      rl AS (SELECT sha1, min(md5) md5 FROM link GROUP BY sha1),
      j AS (SELECT coalesce(cur.content_id, si.id) content_id, coalesce(cur.sha1, si.sha1) sha1,
                   coalesce(cur.md5, si.md5) md5, cur.sha256, cur.quickxor, coalesce(cur.size, si.size) size,
                   coalesce(cur.sizes, si.sizes_seen) sizes_seen, coalesce(cur.md5s, 0) md5s_seen,
                   coalesce(cur.copies, 0) copies, coalesce(cur.locations, 0) locations,
                   si.copies si_copies, si.locations si_locations, si.id IS NOT NULL in_si
            FROM cur FULL OUTER JOIN si ON si.id = cur.content_id)
      SELECT j.content_id, j.sha1, coalesce(j.md5, rl.md5) md5, j.sha256, j.quickxor, j.size, j.sizes_seen,
             j.md5s_seen, j.copies, j.locations, j.si_copies, j.si_locations, j.in_si, '{now}' built_at
      FROM j LEFT JOIN rl ON rl.sha1 = j.sha1"""
    emit(
        con,
        "content",
        sql,
        CONTENT_SCHEMA,
        opts,
        (
            "One row per distinct content with every hash known for it (sha1, md5, sha256, quickxor). content_id: "
            "sha1:<sha1> (also when linked from md5 via si_hash_link), else md5:, sha256:, quickxor:. copies/locations "
            "count the current catalog; si_copies/si_locations are the retired Superindex's counts. "
            "Writer: casebible/tools/unity_index_port.py content."
        ),
        dry,
        [
            (
                "SELECT split_part(content_id, ':', 1) kind, count(*), count(*) FILTER (WHERE in_si) in_si, "
                "count(*) FILTER (WHERE copies = 0) only_in_si FROM {t} GROUP BY 1 ORDER BY 2 DESC"
            ),
            (
                "SELECT count(*) FILTER (WHERE md5s_seen > 1) multi_md5, count(*) FILTER (WHERE sizes_seen > 1) multi_size, "
                "count(sha1) sha1, count(md5) md5, count(sha256) sha256, count(quickxor) quickxor FROM {t}"
            ),
            "SELECT count(*) FROM (SELECT content_id FROM {t} GROUP BY 1 HAVING count(*) > 1)",
        ],
    )


# -------------------------------------------------------------------------------------------------------------- providers
LIST_ERRORS = []  # (remote, rclone error line) for folders the provider refused to list; reported, not fatal


def rclone_list(remote):
    """Stream `rclone lsjson -R --hash` of *remote* (metadata only) and yield one dict per file.

    A folder the provider refuses to list (OneDrive's locked "Personal Vault" answers invalidResourceId) makes rclone
    exit non-zero after listing everything else. Its error lines are kept in LIST_ERRORS and printed; the paths in it
    are then covered only by si history rows, which the load keeps (no known path is dropped).
    """
    cmd = ["rclone", "lsjson", "-R", "--files-only", "--hash", "--fast-list", remote]
    with subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    ) as p:
        for line in p.stdout:
            line = line.strip().rstrip(",")
            if line.startswith("{"):
                yield json.loads(line)
        errors = [e.strip() for e in p.stderr.read().splitlines() if e.strip()]
    for e in errors:
        LIST_ERRORS.append((remote, e))
        log(f"rclone {remote}: {e[:300]}")
    if p.returncode != 0 and not errors:
        raise RuntimeError(
            f"rclone lsjson {remote} exited {p.returncode} without an error line"
        )


LIVE_SCHEMA = pa.schema(
    [
        ("loc", pa.string()),
        ("size", pa.int64()),
        ("sha1", pa.string()),
        ("md5", pa.string()),
        ("sha256", pa.string()),
        ("quickxor", pa.string()),
        ("media_type", pa.string()),
        ("object_version_id", pa.string()),
        ("modtime", pa.string()),
        ("last_seen", pa.string()),
    ]
)


def load_live(con, remote, loc_prefix, now):
    """Insert the live listing of *remote* into table `live` in 50k-row chunks; return the row count."""
    rows, total = [], 0

    def flush():
        con.register("live_part", pa.Table.from_pylist(rows, schema=LIVE_SCHEMA))
        con.execute("INSERT INTO ld.live SELECT * FROM live_part")
        con.unregister("live_part")
        rows.clear()

    for o in rclone_list(remote):
        h = {k.lower(): v for k, v in (o.get("Hashes") or {}).items()}
        size = o.get("Size")
        rows.append(
            {
                "loc": loc_prefix + o["Path"],
                "size": size if size is not None and size >= 0 else None,
                "sha1": h.get("sha1"),
                "md5": h.get("md5"),
                "sha256": h.get("sha256"),
                "quickxor": h.get("quickxorhash") or h.get("quickxor"),
                "media_type": o.get("MimeType"),
                "object_version_id": o.get("ID"),
                "modtime": o.get("ModTime"),
                "last_seen": now,
            }
        )
        total += 1
        if len(rows) >= 50_000:
            flush()
    if rows:
        flush()
    return total


def providers(con, opts, dry, version_read):
    conf = json.loads(
        subprocess.run(
            ["rclone", "config", "dump"], capture_output=True, text=True, check=True
        ).stdout
    )
    if conf["od"].get("drive_id") != ONEDRIVE_ID:
        raise SystemExit("od: drive_id is not the OneDrive id recorded in si; stop")
    now = datetime.now(timezone.utc).isoformat(sep=" ")
    # The live listings are kept in their own small DuckDB file until the files write succeeds, so a failed run can
    # be re-run with --reuse-live instead of listing OneDrive again (495,582 files took 67 minutes on 2026-11-12).
    con.execute(f"ATTACH '{LIVE_DB}' AS ld")
    have = con.execute(
        "SELECT count(*) FROM duckdb_tables() WHERE database_name = 'ld' AND table_name = 'live'"
    ).fetchone()[0]
    if "--reuse-live" in sys.argv and have:
        log(f"reusing the live listings in {LIVE_DB}")
    else:
        con.execute(
            "CREATE OR REPLACE TABLE ld.live (loc VARCHAR, size BIGINT, sha1 VARCHAR, md5 VARCHAR, sha256 VARCHAR, "
            "quickxor VARCHAR, media_type VARCHAR, object_version_id VARCHAR, modtime VARCHAR, last_seen VARCHAR)"
        )
        # Google Drive: salem85, salemnma and caminstaller85 are listed live (remotes copied from the desktop, owner
        # 2026-11-12 18:17); salemnet is not (its token is dead everywhere, and the owner will redo that OAuth), so it
        # comes from si history (si_copy, si_gdrive_gd_net_rw) with its own last_seen. Bucket = the account.
        for remote, prefix in (("od:", f"onedrive:{ONEDRIVE_ID}/"), ("gd_salem85:", "gdrive:salem85/"),
                               ("gd_salemnma:", "gdrive:salemnma/"), ("gd_caminstaller85:", "gdrive:caminstaller85/")):
            t0 = time.time()
            n = load_live(con, remote, prefix, now)
            log(f"live {remote} {n} files ({time.time() - t0:.0f}s)")
    con.execute("CREATE OR REPLACE TABLE live AS SELECT * FROM ld.live")
    log(
        "live rows by provider: "
        + str(
            con.execute(
                "SELECT split_part(loc, ':', 1), count(*) FROM live GROUP BY 1"
            ).fetchall()
        )
    )
    # Every si observation of a non-bucket place, mapped to the catalog location (choice 2: one row per physical file).
    con.execute("""CREATE OR REPLACE TABLE si_obs AS
      SELECT si_loc(location_id, path, NULL) loc, 2 pri, location_id src, size, lower(nullif(sha1,'')) sha1,
             lower(nullif(md5,'')) md5, CASE WHEN other_hash_kind='sha256' THEN lower(other_hash) END sha256,
             CASE WHEN other_hash_kind='quickxor' THEN other_hash END quickxor, NULL media_type,
             NULL object_version_id, strftime(file_date, '%Y-%m-%dT%H:%M:%SZ') modtime,
             CAST(last_seen AS VARCHAR) last_seen
      FROM pg.si.si_copy
      WHERE location_id LIKE 'drive:%' OR location_id LIKE 'local:%' OR location_id LIKE 'gdrive:%'
         OR location_id LIKE 'onedrive:%'""")
    con.execute(f"""CREATE OR REPLACE TABLE hist_obs AS
      SELECT 'onedrive:{ONEDRIVE_ID}/' || path loc, 3 pri, 'si_catalog_od_manifest:' || tree src, max(size) size,
             NULL sha1, NULL md5, NULL sha256, max(nullif(quickxor,'')) quickxor, NULL media_type,
             NULL object_version_id, max(modtime) modtime, CAST(max(scanned_at) AS VARCHAR) last_seen
      FROM pg.si.si_catalog_od_manifest WHERE tree IN ('od_fullscan', 'od_fullscan_hashed') AND path NOT LIKE '%/'
      GROUP BY path, tree
      UNION ALL
      SELECT 'gdrive:salemnet/' || path, 4, 'si_gdrive_gd_net_rw', max(size), lower(max(nullif(sha1,''))),
             lower(max(nullif(md5,''))), lower(max(nullif(sha256,''))), NULL, max(mime_type), NULL,
             CAST(max(mod_time) AS VARCHAR), CAST(max(_loaded_at) AS VARCHAR)
      FROM pg.si.si_gdrive_gd_net_rw GROUP BY path""")
    con.execute("""CREATE OR REPLACE TABLE allobs AS
      SELECT loc, 1 pri, 'live' src, size, lower(sha1) sha1, lower(md5) md5, lower(sha256) sha256, quickxor,
             media_type, object_version_id, modtime, last_seen FROM live
      UNION ALL SELECT * FROM si_obs UNION ALL SELECT * FROM hist_obs""")
    # The chosen observation is the newest source (live, then si_copy newest last_seen, then Aug listings); hashes from
    # other observations are merged only when their size equals the chosen size. Plain grouped aggregates (arg_min
    # over an order number) rather than a window and string_agg(DISTINCT): DuckDB spills these to disk, which keeps
    # the build inside its 1.5 GB cap (the window version ran out of memory on 2026-11-12).
    con.execute("""CREATE OR REPLACE TABLE prim AS
      SELECT loc, arg_min_null({'src': src, 'size': size, 'media_type': media_type,
                                'object_version_id': object_version_id, 'modtime': modtime, 'last_seen': last_seen},
                               pri * 10000000000 - coalesce(epoch(TRY_CAST(last_seen AS TIMESTAMPTZ)), 0)) c,
             bool_or(pri = 1) seen_live, count(*) observations
      FROM allobs GROUP BY loc""")
    con.execute("""CREATE OR REPLACE TABLE hsh AS
      SELECT a.loc, max(a.sha1) sha1, max(a.md5) md5, max(a.sha256) sha256, max(a.quickxor) quickxor
      FROM allobs a JOIN prim p ON p.loc = a.loc AND a.size IS NOT DISTINCT FROM p.c.size GROUP BY a.loc""")
    con.execute("""CREATE OR REPLACE TABLE prov AS
      WITH q AS (SELECT p.loc, split_part(p.loc, ':', 1) provider, substr(p.loc, strlen(split_part(p.loc, ':', 1)) + 2) rest,
                        p.c, p.observations FROM prim p)
      SELECT sha256(q.loc) file_id, q.provider, split_part(q.rest, '/', 1) bucket,
             substr(q.rest, strlen(split_part(q.rest, '/', 1)) + 2) "key",
             q.c.object_version_id, q.c.size, h.sha1, h.md5, q.c.media_type, q.loc current_location,
             q.loc original_location, false read_only, q.c.modtime, q.c.last_seen, h.sha256, h.quickxor,
             CAST(NULL AS VARCHAR) copy_quality, CAST(NULL AS VARCHAR) quality_basis, CAST(NULL AS VARCHAR) good_copy_sha1,
             q.c.src chosen_from, q.observations
      FROM q LEFT JOIN hsh h USING (loc)""")
    for q in [
        (
            "SELECT provider, bucket, chosen_from, count(*), count(sha1), count(md5), count(sha256), count(quickxor) "
            "FROM prov GROUP BY ALL ORDER BY 1, 2, 4 DESC"
        ),
        (
            "SELECT provider, count(*) total, count(*) FILTER (WHERE chosen_from = 'live') live, "
            "count(*) FILTER (WHERE chosen_from <> 'live') history_only FROM prov GROUP BY 1"
        ),
        "SELECT count(*), count(DISTINCT file_id) FROM prov",
        "SELECT provider, bucket, \"key\", current_location FROM prov USING SAMPLE 5",
    ]:
        log(q)
        for r in con.execute(q).fetchall():
            print("   ", r, flush=True)
    if dry:
        log("providers: dry run, nothing written")
        return
    # `f` is the files table at version_read; the write is refused unless the table is still at that version, so
    # every other provider's rows are kept exactly as they are. The rows are streamed out of DuckDB.
    dt = DeltaTable(ROOT + "files", storage_options=opts)
    if dt.version() != version_read:
        raise SystemExit(
            f"files moved from version {version_read} to {dt.version()} during the build; re-run"
        )
    cols = ", ".join(FILES_SCHEMA.names)
    non_bucket = ", ".join(f"'{p}'" for p in NON_BUCKET)
    # Copy quality is re-stamped over every row (copy_quality.py), so this writer never drops the columns.
    con.execute(f"CREATE OR REPLACE TABLE unstamped AS SELECT {cols} FROM f WHERE provider NOT IN ({non_bucket}) "
                f"UNION ALL SELECT {cols} FROM prov")
    copy_quality.load_inputs(con, os.path.dirname(WORK_DB), "unstamped", "f", opts, log=log)
    copy_quality.stamp(con, "unstamped", "stamped", log=log)
    con.execute("DROP TABLE unstamped")
    # Reopen the working file with a small cache before streaming: the build's 1.5 GB of DuckDB buffers plus the Delta
    # writer's went past the 3.2 GB watchdog (2026-11-13). The tables are on disk, so nothing is lost.
    con.execute("CHECKPOINT")
    con.close()
    con = duckdb.connect(WORK_DB, config={"memory_limit": "512MB", "threads": 1, "preserve_insertion_order": False,
                                          "temp_directory": WORK_DB + ".tmp"})
    n_keep, n_new = con.execute(
        f"SELECT (SELECT count(*) FROM f WHERE provider NOT IN ({non_bucket})), "
        "(SELECT count(*) FROM prov)"
    ).fetchone()
    # Not sorted by original_location: DuckDB's sort of these 5.3M wide rows jumped past 4 GB RSS despite its 1 GB cap
    # (2026-11-13), and lookups by original_location are served by the Workbench's local cache (search_cache.py).
    reader = con.execute(f"SELECT {cols} FROM stamped").fetch_record_batch(100_000)
    version, rows = write(
        "files", reader, FILES_SCHEMA, opts, expect_version=version_read
    )
    log(
        f"files: written version {version}, read back {rows} rows (kept {n_keep}, loaded {n_new})"
    )
    if rows != n_keep + n_new:
        raise SystemExit("files: read-back row count differs")
    os.remove(LIVE_DB)
    log(
        register(
            "files",
            FILES_SCHEMA,
            (
                "Every object or file at every place: b2 (live listing, unity_files_refresh_b2.py), r2 (2026-11-10 "
                "load), local/gdrive/onedrive (unity_index_port.py providers). file_id = sha256(current_location)."
            ),
            allow_replace="--replace-registration" in sys.argv,
        )
    )


# ----------------------------------------------------------------------------------------------------------------- copies
COPIES_SCHEMA = pa.schema(
    [
        ("file_id", pa.string()),
        ("content_id", pa.string()),
        ("content_basis", pa.string()),
        ("provider", pa.string()),
        ("location", pa.string()),
        ("si_copy_id", pa.string()),
        ("si_copy_count", pa.int64()),
        ("si_content_id", pa.string()),
        ("built_at", pa.string()),
    ]
)


def copies(con, opts, dry):
    resolver(con)
    con.execute("""CREATE OR REPLACE TABLE si_map AS
      SELECT c.id si_copy_id, c.location_id, c.content_id si_content_id, coalesce(l.file_id, NULL) file_id
      FROM pg.si.si_copy c LEFT JOIN loc1 l ON l.loc = si_loc(c.location_id, c.path, c.linked_key)""")
    log("si_copy rows that do not resolve to a current file, by location:")
    for r in con.execute(
        "SELECT location_id, count(*) total, count(*) FILTER (WHERE file_id IS NULL) unmapped "
        "FROM si_map GROUP BY 1 ORDER BY 3 DESC"
    ).fetchall():
        print("   ", r, flush=True)
    now = datetime.now(timezone.utc).isoformat(sep=" ")
    sql = f"""
      WITH x AS (
        SELECT f.file_id, f.provider, f.current_location, lower(nullif(f.sha1,'')) sha1, lower(nullif(f.md5,'')) md5,
               lower(nullif(f.sha256,'')) sha256, nullif(f.quickxor,'') quickxor, l.sha1 linked
        FROM f LEFT JOIN link l ON l.md5 = lower(nullif(f.md5,''))),
      s AS (SELECT file_id, min(si_copy_id) si_copy_id, count(*) n, min(si_content_id) si_content_id
            FROM si_map WHERE file_id IS NOT NULL GROUP BY file_id)
      SELECT x.file_id, cid(coalesce(x.sha1, x.linked), x.md5, x.sha256, x.quickxor) content_id,
             CASE WHEN x.sha1 IS NOT NULL THEN 'sha1' WHEN x.linked IS NOT NULL THEN 'md5_linked_sha1'
                  WHEN x.md5 IS NOT NULL THEN 'md5' WHEN x.sha256 IS NOT NULL THEN 'sha256'
                  WHEN x.quickxor IS NOT NULL THEN 'quickxor' END content_basis,
             x.provider, x.current_location "location", s.si_copy_id, coalesce(s.n, 0) si_copy_count, s.si_content_id,
             '{now}' built_at
      FROM x LEFT JOIN s USING (file_id)
      WHERE cid(coalesce(x.sha1, x.linked), x.md5, x.sha256, x.quickxor) IS NOT NULL OR s.si_copy_id IS NOT NULL"""
    emit(
        con,
        "copies",
        sql,
        COPIES_SCHEMA,
        opts,
        (
            "One catalog file (casevault.index.files.file_id) -> its content (casevault.index.content.content_id), with "
            "the retired Superindex's si_copy lineage where it resolves. Writer: unity_index_port.py copies."
        ),
        dry,
        [
            "SELECT provider, content_basis, count(*), count(si_copy_id) with_si FROM {t} GROUP BY ALL ORDER BY 1, 3 DESC",
            (
                "SELECT count(*) FILTER (WHERE si_content_id IS NOT NULL AND si_content_id <> content_id) si_content_differs "
                "FROM {t}"
            ),
            (
                "SELECT (SELECT count(*) FROM f) files, (SELECT count(*) FROM f WHERE file_id NOT IN "
                "(SELECT file_id FROM {t})) files_without_content"
            ),
        ],
    )


# --------------------------------------------------------------------------------------------------------- classification
CLASS_SCHEMA = pa.schema(
    [
        ("file_id", pa.string()),
        ("subject_location", pa.string()),
        ("target_file_id", pa.string()),
        ("target_location", pa.string()),
        ("decision", pa.string()),
        ("detail", pa.string()),
        ("md5", pa.string()),
        ("size", pa.int64()),
        ("decided_by", pa.string()),
        ("decided_at", pa.string()),
        ("source", pa.string()),
    ]
)


def classification(con, opts, dry):
    resolver(con)
    con.execute("""CREATE OR REPLACE TABLE cls0 AS
      SELECT CASE WHEN canonical_key IS NOT NULL AND path IS NULL THEN 'b2:salem-data/' || canonical_key
                  WHEN nullif(bucket, '') IS NOT NULL THEN 'r2:' || bucket || '/' || path
                  ELSE 'b2:salem-data/' || path END subject_location,
             CASE WHEN dest_key IS NOT NULL THEN 'b2:salem-data/' || dest_key END target_location,
             decision,
             nullif(concat_ws('; ', 'tier=' || nullif(tier, ''), 'score=' || score, 'junk_class=' || nullif(junk_class, ''),
                    'integrity=' || nullif(integrity_status, ''), 'integrity_reason=' || nullif(integrity_reason, '')), '') detail,
             lower(nullif(md5, '')) md5, size,
             source_table || coalesce(' (' || nullif(rule_version, '') || ')', '') ||
               coalesce(' from ' || nullif(src_file, ''), '') decided_by,
             CAST(loaded_at AS VARCHAR) decided_at, 'si.si_sort_decisions:' || source_table source
      FROM pg.si.si_sort_decisions""")
    con.execute(
        """CREATE OR REPLACE TABLE wi AS SELECT CAST(payload AS VARCHAR) p FROM pg.si.si_reconcile_work_items_20260920"""
    )
    con.execute("""CREATE OR REPLACE TABLE cls1 AS
      SELECT CASE
               WHEN json_extract_string(p, '$.evidence.src_key') IS NOT NULL
                 THEN 'b2:salem-data/' || json_extract_string(p, '$.evidence.src_key')
               WHEN json_extract_string(p, '$.evidence.source_path') IS NOT NULL
                    AND (json_extract_string(p, '$.source') LIKE 'local/%' OR json_extract_string(p, '$.source') LIKE 'gdrive/%')
                 THEN si_loc(replace(json_extract_string(p, '$.source'), '/', ':'), json_extract_string(p, '$.evidence.source_path'), NULL)
             END subject_location,
             CASE WHEN json_extract_string(p, '$.evidence.dest_key') IS NOT NULL
                  THEN 'b2:salem-data/' || json_extract_string(p, '$.evidence.dest_key') END target_location,
             json_extract_string(p, '$.kind') decision,
             concat_ws(' | ', json_extract_string(p, '$.status'), json_extract_string(p, '$.priority'),
                       json_extract_string(p, '$.reason'), json_extract_string(p, '$.next_step'),
                       'item ' || json_extract_string(p, '$.item_id')) detail,
             NULL md5, TRY_CAST(json_extract_string(p, '$.evidence.size') AS BIGINT) size,
             'codex reconciliation (' || coalesce(json_extract_string(p, '$.source'), '?') || ')' decided_by,
             '2026-09-20' decided_at, 'si.si_reconcile_work_items_20260920' source
      FROM wi""")
    sql = """
      SELECT s.file_id, c.subject_location, t.file_id target_file_id, c.target_location, c.decision, c.detail, c.md5,
             c.size, c.decided_by, c.decided_at, c.source
      FROM (SELECT * FROM cls0 UNION ALL SELECT * FROM cls1) c
      LEFT JOIN loc1 s ON s.loc = c.subject_location LEFT JOIN loc1 t ON t.loc = c.target_location"""
    emit(
        con,
        "classification",
        sql,
        CLASS_SCHEMA,
        opts,
        (
            "Earlier agents' keep/junk/survivor/delete decisions and Codex work items from the retired Superindex. "
            "RECORDED, NEVER APPLIED: earlier labels are not trusted (owner 2026-11-02). decided_at is the si load date "
            "(2026-08-30 for the casebible.duckdb pipeline of 08-27; 2026-09-13 for graded_selection). "
            "Writer: unity_index_port.py classification."
        ),
        dry,
        [
            (
                "SELECT source, count(*), count(file_id) subject_mapped, count(target_location) with_target, "
                "count(target_file_id) target_mapped FROM {t} GROUP BY 1 ORDER BY 2 DESC"
            )
        ],
    )


# -------------------------------------------------------------------------------------------------------------- integrity
INTEGRITY_SCHEMA = pa.schema(
    [
        ("file_id", pa.string()),
        ("location_at_check", pa.string()),
        ("status", pa.string()),
        ("check_name", pa.string()),
        ("checked_at", pa.string()),
        ("origin_status", pa.string()),
        ("detail", pa.string()),
        ("origin", pa.string()),
        ("si_copy_id", pa.string()),
    ]
)


def integrity(con, opts, dry):
    resolver(con)
    sql = """
      WITH i AS (
        SELECT i.*, CASE WHEN c.id IS NOT NULL THEN si_loc(c.location_id, c.path, c.linked_key)
                         ELSE si_loc(i.location_hint, i.path, NULL) END loc
        FROM pg.si.si_integrity i LEFT JOIN pg.si.si_copy c ON c.id = i.copy_id)
      SELECT l.file_id, coalesce(i.loc, i.location_hint || '/' || i.path) location_at_check, i.status, i.check_name,
             CAST(i.checked_at AS VARCHAR) checked_at, i.origin_status, i.detail, i.origin, i.copy_id si_copy_id
      FROM i LEFT JOIN loc1 l ON l.loc = i.loc"""
    emit(
        con,
        "integrity",
        sql,
        INTEGRITY_SCHEMA,
        opts,
        (
            "Integrity findings (zero_byte, all_zero, verified_good) from the retired Superindex's si_integrity, keyed to "
            "the current catalog file. Writer: unity_index_port.py integrity."
        ),
        dry,
        [
            "SELECT origin, status, count(*), count(file_id) mapped FROM {t} GROUP BY ALL ORDER BY 3 DESC",
            (
                "SELECT split_part(location_at_check, '/', 1) loc, count(*) FILTER (WHERE file_id IS NULL) unmapped "
                "FROM {t} GROUP BY 1 HAVING unmapped > 0 ORDER BY 2 DESC"
            ),
        ],
    )


# ------------------------------------------------------------------------------------------------------------ media_faces
FACES_SCHEMA = pa.schema(
    [
        ("face_uid", pa.string()),
        ("file_id", pa.string()),
        ("match_count", pa.int64()),
        ("source_path", pa.string()),
        ("si_file_id", pa.string()),
        ("face_idx", pa.int64()),
        ("bbox", pa.string()),
        ("det_score", pa.float64()),
        ("cluster_id", pa.int64()),
        ("person", pa.string()),
        ("ts", pa.float64()),
    ]
)


def media_faces(con, opts, dry):
    # source_path is relative to an old desktop root; a catalog key ending with it is the photo (B2 first when several copies match).
    con.execute("""CREATE OR REPLACE TABLE fbase AS
      SELECT file_id, "key", provider, current_location, regexp_extract("key", '[^/]+$') base FROM f""")
    con.execute("""CREATE OR REPLACE TABLE fm AS
      WITH p AS (SELECT DISTINCT source_path, regexp_extract(source_path, '[^/]+$') base FROM pg.si.si_media_faces)
      SELECT p.source_path, count(b.file_id) n, arg_min(b.file_id, (b.provider <> 'b2', b.current_location)) file_id
      FROM p LEFT JOIN fbase b ON b.base = p.base AND (b."key" = p.source_path OR ends_with(b."key", '/' || p.source_path))
      GROUP BY p.source_path""")
    sql = """
      SELECT m.face_uid, fm.file_id, fm.n match_count, m.source_path,
             m.file_id si_file_id, m.face_idx, CAST(m.bbox AS VARCHAR) bbox, m.det_score, m.cluster_id, m.person, m.ts
      FROM pg.si.si_media_faces m JOIN fm USING (source_path)"""
    emit(
        con,
        "media_faces",
        sql,
        FACES_SCHEMA,
        opts,
        (
            "Detected faces per photo from the retired Superindex (si_media_faces, 2026-06-19), WITHOUT the face "
            "embedding (vectors are not moved). file_id is the catalog file whose key ends with source_path (B2 first, then the smallest location, when several copies match); "
            "match_count says how many did. Writer: unity_index_port.py media_faces."
        ),
        dry,
        [
            (
                "SELECT CASE WHEN match_count = 0 THEN 'unmatched' WHEN match_count = 1 THEN 'one' ELSE 'ambiguous' END m, "
                "count(*) faces, count(DISTINCT source_path) photos FROM {t} GROUP BY 1"
            )
        ],
    )


# ---------------------------------------------------------------------------------------------------------------- split_r2
def split_r2(opts, dry):
    """Move every provider='r2' row of casevault.index.files into casevault.index.files_r2 (owner 2026-11-13 02:27 EST).

    Same 16 columns, external Delta at ROOT + "files_r2", registered in Unity. Steps: read files at version v; write
    files_r2 from its r2 rows (one file at a time) and check the count; register it; then rewrite files without the
    r2 rows, refusing if files moved past v, and check the count and that the version moved by one. Both writes stream
    from the Delta table, so nothing is staged on the server.
    """
    import pyarrow.dataset as ds

    dt = DeltaTable(ROOT + "files", storage_options=opts)
    v = dt.version()
    dataset = dt.to_pyarrow_dataset()
    total = dataset.count_rows()
    n_r2 = dataset.count_rows(filter=ds.field("provider") == "r2")
    log(f"files version {v}: {total} rows, r2 rows {n_r2}, other rows {total - n_r2}")
    if dry or n_r2 == 0:
        log("split_r2: dry run or nothing to move; nothing written")
        return

    def scan(expression):
        return dataset.scanner(columns=FILES_SCHEMA.names, filter=expression, batch_size=100_000, batch_readahead=1,
                               fragment_readahead=1, use_threads=False).to_batches()

    version_r2, rows_r2 = write("files_r2", scan(ds.field("provider") == "r2"), FILES_SCHEMA, opts)
    log(f"files_r2: written version {version_r2}, read back {rows_r2} rows")
    if rows_r2 != n_r2:
        raise SystemExit(f"files_r2 read back {rows_r2} rows, expected {n_r2}; files left unchanged")
    log(register("files_r2", FILES_SCHEMA,
                 "The R2 rows split out of casevault.index.files (owner 2026-11-13 02:27 EST): every object of the R2 "
                 "buckets as loaded 2026-11-10, same columns, file_id = sha256(current_location). "
                 "Writer: unity_index_port.py split_r2."))
    version, rows = write("files", scan(ds.field("provider") != "r2"), FILES_SCHEMA, opts, expect_version=v)
    log(f"files: written version {version}, read back {rows} rows")
    if rows != total - n_r2:
        raise SystemExit(f"files read back {rows} rows, expected {total - n_r2}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "table",
        choices=[
            "providers",
            "content",
            "copies",
            "classification",
            "integrity",
            "media_faces",
            "split_r2",
        ],
    )
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--replace-registration",
        action="store_true",
        help="providers only: allow replacing Unity's registration of files (new columns)",
    )
    ap.add_argument(
        "--reuse-live",
        action="store_true",
        help="providers only: use the live listings kept from a failed run instead of listing again",
    )
    a = ap.parse_args()
    opts = storage_options()
    if a.table == "split_r2":
        split_r2(opts, a.dry_run)
        return
    con, version = connect(opts, a.table)
    if a.table == "providers":
        providers(con, opts, a.dry_run, version)
    else:
        globals()[a.table](con, opts, a.dry_run)


if __name__ == "__main__":
    main()
