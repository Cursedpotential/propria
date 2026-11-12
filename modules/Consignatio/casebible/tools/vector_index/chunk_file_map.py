"""Fill SurrealDB `propria.index.chunk_file`: map every vector locator to the catalog by rename-stable keys.

Why: `propria.index.chunk` carries the B2 keys recorded at embed time (2026-10-15). Files have moved since
(consignatio/ -> archive/, vault moves). A rename must never rewrite vectors, so the map lives beside them.

Inputs (all read-only):
  - PostgreSQL casebible `si.si_chunk_text_20261015` (the B4 source of `chunk`; same content_hash ids, 20/20 point
    lookups proven identical on 2026-11-12): chunk_id, content_hash, relative_path, filename, sha1. The live `chunk`
    table is never scanned (open-ended range reads OOM-killed surreal-case twice on 2026-11-12).
  - Unity `casevault.index.files` (Delta at s3://salem-data/propria/unity/files), B2 rows only.
Output: one `chunk_file` row per locator (id = chunk_id), upserted in batches of 1,000 (`INSERT ... ON DUPLICATE KEY
  UPDATE`, so a rerun refreshes rows and never duplicates). Summary JSON in --out-dir.
Match order: path = "b2:salem-data/<relative_path>" equals a catalog original_location (path_original), else a
  current_location (path_current), else the locator sha1 equals a catalog sha1 (sha1; several copies possible: prefer
  the same file name, then the smallest original_location; `candidates` records how many matched), else none.
Gates before every batch: surreal-case container memory (anon, as docker stats shows) pause > 6 GiB, abort > 8 GiB;
  host MemAvailable pause < 6 GiB. Every statement carries TIMEOUT 30s. Resumable: --out-dir/state.json holds the last
  written chunk_id.
Run on ovh-files (sudo for the surreal password file and docker inspect), detached:
  sudo nohup ~ubuntu/.local/bin/uvx -q --with deltalake==0.22.3 --with pyarrow==18.1.0 --with "psycopg[binary]==3.2.3" \
      python chunk_file_map.py --out-dir /home/ubuntu/vector-reshape/run > run.log 2>&1 &
Byline: Claude Code · Opus 5.5 · 2026-11-12
"""

from __future__ import annotations

import argparse
import base64
import collections
import json
import os
import posixpath
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SURREAL_URL = "http://100.91.190.107:8473"
SURREAL_USER = "propria_admin"
SURREAL_PASS_FILE = "/root/.secrets/surreal-case-propria-admin.pass"
SURREAL_CONTAINER = "surreal-case-qkcbapa8ozh4ynda2u69055z-20261028T125409"
PG_CONTAINER = "casebible-pg-oli1nf8wmj5atb9o7oylj4um-131418412167"
CATALOG = "s3://salem-data/propria/unity/files"
BATCH = 1000
GIB = 1024 ** 3
PAUSE_CONTAINER, ABORT_CONTAINER, HOST_FLOOR = 6 * GIB, 8 * GIB, 6 * GIB


def sql(text: str, timeout: int = 120) -> list:
    """POST SurrealQL to propria.index; raise on any statement error."""
    password = Path(SURREAL_PASS_FILE).read_text().strip()
    auth = base64.b64encode(f"{SURREAL_USER}:{password}".encode()).decode()
    req = urllib.request.Request(SURREAL_URL + "/sql", data=text.encode("utf-8"), method="POST", headers={
        "Accept": "application/json", "surreal-ns": "propria", "surreal-db": "index", "Authorization": "Basic " + auth})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(r.read())
    bad = [s for s in out if s.get("status") != "OK"]
    if bad:
        raise RuntimeError(f"surreal statement failed: {str(bad[0].get('result'))[:400]}")
    return out


def container_mem() -> int:
    """surreal-case memory as docker stats reports it (cgroup memory.current minus inactive_file)."""
    cid = subprocess.run(["docker", "inspect", "-f", "{{.Id}}", SURREAL_CONTAINER], capture_output=True, text=True,
                         check=True).stdout.strip()
    base = Path(f"/sys/fs/cgroup/system.slice/docker-{cid}.scope")
    current = int((base / "memory.current").read_text())
    stat = dict(line.split() for line in (base / "memory.stat").read_text().splitlines())
    return current - int(stat.get("inactive_file", 0))


def host_available() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("no MemAvailable in /proc/meminfo")


def gate() -> None:
    """Block while memory is above the pause line; exit if the container passes the abort line."""
    while True:
        mem, avail = container_mem(), host_available()
        if mem > ABORT_CONTAINER:
            print(f"ABORT: surreal-case at {mem / GIB:.2f} GiB > 8 GiB", flush=True)
            sys.exit(3)
        if mem <= PAUSE_CONTAINER and avail >= HOST_FLOOR:
            return
        print(f"pause: surreal-case {mem / GIB:.2f} GiB, host available {avail / GIB:.2f} GiB", flush=True)
        time.sleep(30)


def pg_rows() -> list[tuple]:
    import psycopg
    env = json.loads(subprocess.run(["docker", "inspect", PG_CONTAINER, "--format", "{{json .Config.Env}}"],
                                    capture_output=True, text=True, check=True).stdout)
    e = dict(x.split("=", 1) for x in env)
    with psycopg.connect(host="127.0.0.1", port=5475, user=e["POSTGRES_USER"], password=e["POSTGRES_PASSWORD"],
                         dbname=e["POSTGRES_DB"]) as conn, conn.cursor() as cur:
        cur.execute("SELECT chunk_id, content_hash, relative_path, filename, sha1 FROM si.si_chunk_text_20261015 "
                    "WHERE content_hash IS NOT NULL ORDER BY chunk_id")
        return cur.fetchall()


def load_catalog():
    """Return (version, by_original, by_current, by_sha1) over the B2 rows of casevault.index.files."""
    from deltalake import DeltaTable
    conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True,
                                     env={**os.environ, "RCLONE_CONFIG": "/home/ubuntu/.config/rclone/rclone.conf"}).stdout)["b2"]
    opts = {"AWS_ACCESS_KEY_ID": conf["account"], "AWS_SECRET_ACCESS_KEY": conf["key"],
            "AWS_ENDPOINT_URL": "https://s3.us-west-004.backblazeb2.com", "AWS_REGION": "us-west-004"}
    dt = DeltaTable(CATALOG, storage_options=opts)
    t = dt.to_pyarrow_table(columns=["file_id", "current_location", "original_location", "sha1"],
                            filters=[("provider", "=", "b2")])
    by_orig, by_cur, by_sha = {}, {}, collections.defaultdict(list)
    for fid, cur, orig, sha in zip(*(t.column(c).to_pylist() for c in t.column_names)):
        by_orig[orig] = (orig, fid)
        by_cur[cur] = (orig, fid)
        if sha:
            by_sha[sha].append((orig, fid))
    return dt.version(), by_orig, by_cur, by_sha


def match(path: str, filename: str, sha1: str | None, by_orig, by_cur, by_sha):
    loc = "b2:salem-data/" + path
    if loc in by_orig:
        return "path_original", 1, by_orig[loc]
    if loc in by_cur:
        return "path_current", 1, by_cur[loc]
    hits = by_sha.get(sha1) if sha1 else None
    if hits:
        best = sorted(hits, key=lambda h: (posixpath.basename(h[0]) != filename, h[0]))[0]
        return "sha1", len(hits), best
    return "none", 0, (None, None)


def lit(value) -> str:
    """SurrealQL literal for a str/None/int (JSON string escapes are valid SurrealQL; raw UTF-8, no surrogates)."""
    return "NONE" if value is None else json.dumps(value, ensure_ascii=False)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--limit", type=int, default=0, help="stop after this many locators (proof runs)")
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    state_file = out / "state.json"
    last = json.loads(state_file.read_text())["last_chunk_id"] if state_file.exists() else ""

    if host_available() < HOST_FLOOR:
        sys.exit("host MemAvailable below 6 GiB before start")
    t0 = time.time()
    rows = pg_rows()
    print(f"pg locators {len(rows)} in {time.time() - t0:.0f}s", flush=True)
    version, by_orig, by_cur, by_sha = load_catalog()
    print(f"catalog version {version}: b2 original {len(by_orig)}, current {len(by_cur)}, sha1 {len(by_sha)}; "
          f"{time.time() - t0:.0f}s", flush=True)

    counts = collections.Counter()
    unmapped = collections.Counter()
    unmapped_examples = []
    chunk_mapped: dict[str, bool] = {}
    batch: list[str] = []
    written = 0

    def flush(last_id: str) -> None:
        nonlocal written
        if not batch:
            return
        gate()
        stmt = ("INSERT INTO chunk_file [" + ",".join(batch) + "] ON DUPLICATE KEY UPDATE "
                "chunk = $input.chunk, locator_path = $input.locator_path, sha1 = $input.sha1, "
                "catalog_original_location = $input.catalog_original_location, file_id = $input.file_id, "
                "catalog_version = $input.catalog_version, match = $input.match, candidates = $input.candidates, "
                "mapped_at = $input.mapped_at RETURN NONE TIMEOUT 30s;")
        for attempt in range(3):
            try:
                sql(stmt)
                break
            except Exception as error:  # an unknown outcome is safe to resend: the INSERT is an idempotent upsert
                print(f"batch ending {last_id}: attempt {attempt + 1} failed: {error}", flush=True)
                if attempt == 2:
                    raise
                time.sleep(10)
        written += len(batch)
        batch.clear()
        state_file.write_text(json.dumps({"last_chunk_id": last_id, "written_this_run": written}))
        if written % 50000 < BATCH:
            print(f"written {written} ({time.time() - t0:.0f}s)", flush=True)

    for n, (chunk_id, content_hash, path, filename, sha1) in enumerate(rows, 1):
        how, candidates, (orig, fid) = match(path, filename or posixpath.basename(path), sha1, by_orig, by_cur, by_sha)
        counts[how] += 1
        chunk_mapped[content_hash] = chunk_mapped.get(content_hash, False) or how != "none"
        if how == "none":
            unmapped["/".join(path.split("/")[:4])] += 1
            if len(unmapped_examples) < 20:
                unmapped_examples.append({"path": path, "sha1": sha1})
        if chunk_id > last:
            assert len(content_hash) == 64 and all(c in "0123456789abcdef" for c in content_hash)
            batch.append("{" + f"id: {lit(chunk_id)}, chunk: chunk:`{content_hash}`, locator_path: {lit(path)}, "
                         f"sha1: {lit(sha1)}, catalog_original_location: {lit(orig)}, file_id: {lit(fid)}, "
                         f"catalog_version: {int(version)}, match: {lit(how)}, candidates: {candidates}, "
                         "mapped_at: time::now()" + "}")
            if len(batch) >= BATCH:
                flush(chunk_id)
        if args.limit and n >= args.limit:
            break
    flush(rows[min(n, len(rows)) - 1][0])

    summary = {"catalog_version": version, "locators": sum(counts.values()), "by_match": dict(counts),
               "chunks": len(chunk_mapped), "chunks_with_a_mapped_locator": sum(chunk_mapped.values()),
               "unmapped_by_prefix": dict(unmapped.most_common(40)), "unmapped_examples": unmapped_examples,
               "written_this_run": written, "seconds": round(time.time() - t0)}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in summary.items() if k != "unmapped_examples"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
