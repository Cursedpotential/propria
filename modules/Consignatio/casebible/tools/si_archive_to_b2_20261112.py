"""Archive retired Superindex tables (PG casebible, schema `si`) to Parquet on B2, verify each copy, then drop it.

Owner 2026-11-12 17:15 EST: "Explicit approval to drop Superindex tables once each is verified copied. Ok".
Plan and per-table classification: docs/planning/unity-conversion-20261109/SUPERINDEX-TO-UNITY-PORT.md.
Receipt: docs/receipts/2026-11-12-superindex-to-unity-port.md.

Classes:
  live      read by code on main (or by a live view) -> archived to Parquet, never dropped here (repointing its readers
            to Unity is separate work). Computed as LIVE_NAMES plus every relation a live view depends on (pg_depend).
  keep      archived to Parquet but never dropped here (KEEP_NAMES: the chunk text and its vectors, until the chunk
            text is loaded into SurrealDB; owner via parent 2026-11-12).
  archive   everything else in `si` (tables, views, materialized views): archived, verified, dropped.
Per relation: count(*) in PG; DuckDB streams `SELECT *` from PG (postgres scanner, COPY protocol) straight to
  s3://salem-data/server-archives/casebible-pg-si/<name>/<name>.parquet (zstd, no local staging; columns of types DuckDB
  cannot read are cast to text in PG); read-back count from the Parquet; the stored object's sha256 computed by
  `rclone hashsum sha256 --download` (streamed). A view also keeps its definition in the manifest. `--drop-verified` (a separate, later step: the
  Unity port reads several of these tables) drops a class-'archive' relation only when PG count == Parquet count and the checksum exists
  (DROP ... without CASCADE; a relation something else still depends on is reported and kept). Views go first so the tables under them can be dropped.
Output: one manifest line per relation in ~/si-archive-20261112/manifest.tsv, uploaded next to the Parquet files as
  b2:salem-data/server-archives/casebible-pg-si/_manifest/si-archive-20261112.tsv.
Memory: DuckDB capped at 1.5 GB, 2 threads; run under ~/unity-port/run_capped.sh (3.2 GB watchdog).
Run: on ovh-files as ubuntu:
  ARROW_DEFAULT_MEMORY_POOL=system uvx --with duckdb==1.1.3 --with "psycopg[binary]" python si_archive_to_b2_20261112.py \
      [--plan | --archive | --drop-verified] [--only NAME ...]
Byline: Claude Code · Opus 5.5 · 2026-11-12
"""

import argparse
import json
import os
import subprocess
import time
from datetime import datetime, timezone

import duckdb
import psycopg

PG_CONTAINER = "casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167"
PREFIX = "server-archives/casebible-pg-si"
WORK = os.path.expanduser("~/si-archive-20261112")
# Read by runtime code on origin/main 2026-11-12 (Workbench API repos, ContainerStudio, Intake backend, engine Go,
# Legal-desktop, Probata server, chat-rag-surreal); tests and one-off casebible tools are not counted.
LIVE_NAMES = {
    "si_atomic_units",
    "si_atomic_unit_members",
    "si_intake_catalog_fs_20260917",
    "si_intake_catalog_dirs_20260917",
    "si_comm_events_20260918",
    "si_identity_event_counts_20261001",
    "si_catalog_current",
    "si_bucket_objects",
    "si_bucket_objects_current",
    "si_superindex_source_current",
    "si_intake_mark",
    "si_catalog_children",
    "si_b2_objects",
    "si_vault_index_source_20260918",
    "si_vault_moves_20260924",
    "si_source_occurrences",
    "si_copy",
    "si_casevault_placement",
}
LIVE_PREFIXES = ("si_msg_", "si_cf_", "si_catalog_reconcile_")
KEEP_NAMES = {"si_chunk_text_20261015", "si_text_vector_nim_20261015"}
OK_TYPES = {
    "text",
    "character varying",
    "character",
    "bigint",
    "integer",
    "smallint",
    "boolean",
    "numeric",
    "real",
    "double precision",
    "date",
    "timestamp with time zone",
    "timestamp without time zone",
    "uuid",
    "jsonb",
    "json",
    "bytea",
    "ARRAY",
    "time without time zone",
    "interval",
    "name",
}


def log(msg):
    print(f"{datetime.now(timezone.utc):%H:%M:%S} {msg}", flush=True)


def pg_env():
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
    return dict(x.split("=", 1) for x in json.loads(out))


def b2_conf():
    return json.loads(
        subprocess.run(
            ["rclone", "config", "dump"], capture_output=True, text=True, check=True
        ).stdout
    )["b2"]


def relations(pg):
    """[(name, relkind, est_rows, bytes)] of every table, view and materialized view in schema si."""
    return pg.execute("""SELECT c.relname, c.relkind, c.reltuples::bigint, pg_total_relation_size(c.oid)
                         FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                         WHERE n.nspname = 'si' AND c.relkind IN ('r','v','m','p') ORDER BY 1""").fetchall()


def live_closure(pg, names):
    """LIVE_NAMES/LIVE_PREFIXES plus every si relation a live view or materialized view depends on (recursive)."""
    live = {n for n in names if n in LIVE_NAMES or n.startswith(LIVE_PREFIXES)}
    deps = pg.execute("""SELECT DISTINCT v.relname, t.relname
                         FROM pg_depend d JOIN pg_rewrite r ON r.oid = d.objid
                         JOIN pg_class v ON v.oid = r.ev_class JOIN pg_class t ON t.oid = d.refobjid
                         JOIN pg_namespace tn ON tn.oid = t.relnamespace
                         WHERE tn.nspname = 'si' AND v.oid <> t.oid""").fetchall()
    uses = {}
    for view, table in deps:
        uses.setdefault(view, set()).add(table)
    todo = list(live)
    while todo:
        for table in uses.get(todo.pop(), ()):
            if table not in live:
                live.add(table)
                todo.append(table)
    return live, uses


def classify(pg):
    rels = relations(pg)
    live, uses = live_closure(pg, [r[0] for r in rels])
    plan = []
    for name, kind, est, size in rels:
        cls = "live" if name in live else "keep" if name in KEEP_NAMES else "archive"
        plan.append(
            {"name": name, "kind": kind, "est_rows": est, "bytes": size, "class": cls}
        )
    return plan, uses


def select_list(pg, name):
    """Column list for SELECT, casting types DuckDB cannot read to text (pg_attribute, so materialized views work)."""
    cols = pg.execute(
        """SELECT a.attname, CASE WHEN t.typcategory = 'A' THEN 'ARRAY' ELSE format_type(a.atttypid, NULL) END
           FROM pg_attribute a JOIN pg_type t ON t.oid = a.atttypid
           WHERE a.attrelid = ('si."' || %s || '"')::regclass AND a.attnum > 0 AND NOT a.attisdropped
           ORDER BY a.attnum""",
        (name,),
    ).fetchall()
    return ", ".join(f'"{c}"' if t in OK_TYPES else f'"{c}"::text AS "{c}"' for c, t in cols)


def archive_one(pg, con, rel, dry):
    name = rel["name"]
    url = f"s3://salem-data/{PREFIX}/{name}/{name}.parquet"
    rows = pg.execute(f'SELECT count(*) FROM si."{name}"').fetchone()[0]
    definition = None
    if rel["kind"] in ("v", "m"):
        definition = pg.execute(
            "SELECT pg_get_viewdef(%s::regclass, true)", (f'si."{name}"',)
        ).fetchone()[0]
    out = {**rel, "rows": rows, "url": url, "definition": definition}
    if dry:
        return out
    t0 = time.time()
    sql = f'SELECT {select_list(pg, name)} FROM si."{name}"'.replace("'", "''")
    con.execute(
        f"COPY (SELECT * FROM postgres_query('pg', '{sql}')) TO '{url}' "
        "(FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 100000)"
    )
    out["parquet_rows"] = con.execute(
        f"SELECT count(*) FROM read_parquet('{url}')"
    ).fetchone()[0]
    remote = f"b2:salem-data/{PREFIX}/{name}/{name}.parquet"
    listing = json.loads(
        subprocess.run(
            ["rclone", "lsjson", remote], capture_output=True, text=True, check=True
        ).stdout
    )
    out["parquet_bytes"] = listing[0]["Size"] if listing else None
    digest = subprocess.run(
        ["rclone", "hashsum", "sha256", "--download", remote],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    out["sha256"] = digest[0] if digest else None
    out["seconds"] = round(time.time() - t0, 1)
    out["verified"] = out["parquet_rows"] == rows and bool(out["sha256"])
    return out


def drop_one(pg, rel):
    kind = {"r": "TABLE", "p": "TABLE", "v": "VIEW", "m": "MATERIALIZED VIEW"}[
        rel["kind"]
    ]
    try:
        with pg.transaction():
            pg.execute(f'DROP {kind} si."{rel["name"]}"')
        return "dropped"
    except psycopg.errors.DependentObjectsStillExist as error:
        return f"kept: {str(error).splitlines()[0][:200]}"


def read_manifest(path):
    """{name: last manifest row} from the archive manifest (later lines win)."""
    rows = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            names = fh.readline().rstrip("\n").split("\t")
            for line in fh:
                row = dict(zip(names, line.rstrip("\n").split("\t")))
                rows[row["name"]] = row
    return rows


def tsv(*values):
    """One manifest line: tab-separated, tabs and newlines inside values replaced by spaces."""
    return "\t".join(str("" if v is None else v).replace("\t", " ").replace("\n", " ") for v in values) + "\n"


def archive_all(pg, env, plan, manifest):
    """Archive every relation of *plan* not yet verified in *manifest*; views first, then small tables first."""
    done = read_manifest(manifest)
    conf = b2_conf()
    con = duckdb.connect(config={"memory_limit": "1500MB", "threads": 2, "preserve_insertion_order": True})
    con.execute("INSTALL postgres; LOAD postgres; INSTALL httpfs; LOAD httpfs;")
    con.execute(f"""CREATE SECRET b2 (TYPE s3, KEY_ID '{conf["account"]}', SECRET '{conf["key"]}',
                    ENDPOINT 's3.us-west-004.backblazeb2.com', REGION 'us-west-004', URL_STYLE 'path')""")
    con.execute(f"ATTACH 'host=127.0.0.1 port=5475 dbname=casebible user={env['POSTGRES_USER']} "
                f"password={env['POSTGRES_PASSWORD']}' AS pg (TYPE postgres, READ_ONLY)")
    work = [p for p in plan if done.get(p["name"], {}).get("verified") != "True"]
    work.sort(key=lambda p: (p["kind"] not in ("v", "m"), p["bytes"]))
    header = not os.path.exists(manifest)
    with open(manifest, "a", encoding="utf-8") as fh:
        if header:
            fh.write(tsv("name", "kind", "class", "pg_rows", "parquet_rows", "pg_bytes", "parquet_bytes", "sha256",
                         "url", "verified", "seconds", "definition", "at"))
        for rel in work:
            now = datetime.now(timezone.utc).isoformat()
            try:
                out = archive_one(pg, con, rel, False)
            except Exception as error:  # noqa: BLE001 - one relation's failure is recorded and the run goes on
                log(f"{rel['name']}: FAILED {type(error).__name__}: {str(error)[:300]}")
                fh.write(tsv(rel["name"], rel["kind"], rel["class"], "", "", rel["bytes"], "", "", "", False, "",
                             f"FAILED {type(error).__name__}: {str(error)[:200]}", now))
                fh.flush()
                continue
            fh.write(tsv(rel["name"], rel["kind"], rel["class"], out["rows"], out["parquet_rows"], rel["bytes"],
                         out["parquet_bytes"], out["sha256"], out["url"], out["verified"], out["seconds"],
                         out["definition"], now))
            fh.flush()
            log(f"{rel['name']}: rows {out['rows']} -> parquet {out['parquet_rows']}, {out['parquet_bytes']} B, "
                f"verified {out['verified']} ({out['seconds']}s)")
    subprocess.run(["rclone", "copyto", manifest, f"b2:salem-data/{PREFIX}/_manifest/si-archive-20261112.tsv"],
                   check=True)
    log("manifest uploaded")


def drop_verified(pg, plan, manifest):
    """Drop each class-'archive' relation whose archive is verified and whose PG count still equals the archived one.

    Views go first; relations other objects still depend on are retried after the rest, then reported and kept.
    """
    done = read_manifest(manifest)
    drops = os.path.join(WORK, "drops.tsv")
    todo = [p for p in plan if p["class"] == "archive"]
    todo.sort(key=lambda p: p["kind"] not in ("v", "m"))
    with open(drops, "a", encoding="utf-8") as fh:
        for _ in range(3):
            left = []
            for rel in todo:
                row = done.get(rel["name"])
                if not row or row.get("verified") != "True":
                    fh.write(tsv(rel["name"], "not dropped: no verified archive"))
                    continue
                now_rows = pg.execute(f'SELECT count(*) FROM si."{rel["name"]}"').fetchone()[0]
                if str(now_rows) != row["pg_rows"]:
                    fh.write(tsv(rel["name"], f"not dropped: rows now {now_rows}, archived {row['pg_rows']}"))
                    continue
                result = drop_one(pg, rel)
                if result.startswith("kept"):
                    left.append(rel)
                    continue
                fh.write(tsv(rel["name"], result, row["pg_rows"], rel["bytes"], row["sha256"],
                             datetime.now(timezone.utc).isoformat()))
                fh.flush()
                log(f"{rel['name']}: {result} ({row['pg_rows']} rows, {rel['bytes']} B)")
            progressed = len(left) < len(todo)
            todo = left
            if not todo or not progressed:
                break
        for rel in todo:
            fh.write(tsv(rel["name"], "kept: other objects still depend on it"))
            log(f"{rel['name']}: kept, other objects depend on it")
    subprocess.run(["rclone", "copyto", drops, f"b2:salem-data/{PREFIX}/_manifest/si-drops-20261112.tsv"], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true", help="print the classification and exit (the default)")
    ap.add_argument("--archive", action="store_true", help="archive every relation not yet verified (no drops)")
    ap.add_argument("--drop-verified", action="store_true", help="drop verified class-'archive' relations")
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args()
    env = pg_env()
    pg = psycopg.connect(host="127.0.0.1", port=5475, dbname="casebible", user=env["POSTGRES_USER"],
                         password=env["POSTGRES_PASSWORD"], autocommit=True)
    plan, _ = classify(pg)
    if a.only:
        plan = [p for p in plan if p["name"] in set(a.only)]
    os.makedirs(WORK, exist_ok=True)
    manifest = os.path.join(WORK, "manifest.tsv")
    if a.archive:
        archive_all(pg, env, plan, manifest)
    elif a.drop_verified:
        drop_verified(pg, plan, manifest)
    else:
        counts = {}
        for p in plan:
            print(f"{p['class']}\t{p['kind']}\t{p['name']}\t{p['est_rows']}\t{p['bytes']}")
            counts[p["class"]] = counts.get(p["class"], 0) + 1
        print(json.dumps(counts))


if __name__ == "__main__":
    main()
