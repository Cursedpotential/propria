#!/usr/bin/env python3
"""Record a server-to-bucket archive job in the si catalog: manifest, verification, removal.

Inputs: a job id, host, bucket, key prefix and a manifest TSV written on the host
(path, size, mtime epoch, sha256 per line). Modes:
  manifest  insert one row per file (before upload); idempotent on (job_id, host, path)
  verified  set verified_at for every path listed in a file of verified paths
  removed   set removed_at for every path listed in a file of removed paths (refused for unverified rows)
Outputs: row counts read back from si.si_server_archive_manifest. Effects: catalog rows only; it never
touches the files or the bucket. Connects as cb_agent to the casebible catalog on ovh-files (tailnet
port 5433), reading the password from the libpq pgpass file without printing it.

Byline: Claude Code · Opus 5.5 · 2026-11-04.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path

import psycopg

HOST = "ovh-files.tilapia-skilift.ts.net"
PORT = 5433
DDL = Path(__file__).with_name("server_archive_manifest.sql")


def password() -> str:
    pgpass = Path(os.environ.get("PGPASSFILE") or Path(os.environ["APPDATA"]) / "postgresql" / "pgpass.conf")
    for line in pgpass.read_text(encoding="utf-8").splitlines():
        parts = line.split(":")
        if len(parts) >= 5 and parts[2] == "casebible" and parts[3] == "cb_agent":
            return ":".join(parts[4:])
    raise SystemExit("no casebible/cb_agent entry in pgpass")


def connect() -> psycopg.Connection:
    return psycopg.connect(host=HOST, port=PORT, dbname="casebible", user="cb_agent",
                           password=password(), connect_timeout=15)


def ensure_table(conn: psycopg.Connection) -> None:
    sql = "\n".join(l for l in DDL.read_text(encoding="utf-8").splitlines()
                    if not l.startswith("\\") and l.strip() not in ("BEGIN;", "COMMIT;"))
    conn.execute(sql)


def key_for(path: str, prefix: str) -> str:
    return prefix.rstrip("/") + "/" + path.lstrip("/")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["manifest", "verified", "removed"])
    ap.add_argument("--job", required=True)
    ap.add_argument("--host", required=True)
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--prefix", required=True, help="key prefix, e.g. cleanup-archive/ovh-files-20261104")
    ap.add_argument("--file", type=Path, required=True, help="manifest TSV, or a list of paths")
    a = ap.parse_args()
    lines = [l for l in a.file.read_text(encoding="utf-8").splitlines() if l.strip()]
    with connect() as conn:
        ensure_table(conn)
        if a.mode == "manifest":
            rows = []
            for l in lines:
                path, size, mtime, sha = l.split("\t")
                rows.append((a.job, a.host, path, int(size),
                             dt.datetime.fromtimestamp(int(mtime), dt.timezone.utc), sha,
                             a.bucket, key_for(path, a.prefix)))
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO si.si_server_archive_manifest(job_id,host,path,size,mtime,sha256,archive_bucket,archive_key)"
                    " VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (job_id,host,path) DO NOTHING", rows)
        else:
            column = "verified_at" if a.mode == "verified" else "removed_at"
            with conn.cursor() as cur:
                cur.execute(f"UPDATE si.si_server_archive_manifest SET {column}=now()"
                            " WHERE job_id=%s AND host=%s AND path = ANY(%s) AND " + column + " IS NULL",
                            (a.job, a.host, lines))
                print(f"{column} set on {cur.rowcount} of {len(lines)} paths")
        row = conn.execute(
            "SELECT count(*), coalesce(sum(size),0), count(verified_at), count(removed_at)"
            " FROM si.si_server_archive_manifest WHERE job_id=%s AND host=%s", (a.job, a.host)).fetchone()
        print(f"catalog: rows={row[0]} bytes={row[1]} verified={row[2]} removed={row[3]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
