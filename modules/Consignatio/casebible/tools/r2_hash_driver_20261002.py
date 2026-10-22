#!/usr/bin/env python3
"""R2 -> B2 proof step 2: SHA-1 + SHA-256 of the R2 objects that step 1 could not prove. Runs ON ovh-files.

Byline: Claude Code · Opus 5.5 · 2026-10-02.
Owner 2026-10-02 19:09/19:16 EDT: compare SHA-1 to SHA-1 against B2, on Cloudflare's compute, only for the files
without a proper SHA. Input: raw_duck.r2_b2_proof_20261002 rows with status needs_hash (step 1,
r2_b2_proof_20261002.sql). Reads only; nothing is written to R2 or B2.

  worker mode: objects < 1 GiB go to the casebible-r2-hasher Worker (POST /hash), batched by bucket and bytes.
  local  mode: objects >= 1 GiB are streamed from R2 (`rclone cat r2:<bucket>/<key>`, R2 egress is free) and hashed here.
Results append to <work>/results.tsv (bucket, key, size, sha1, sha256, error); a rerun skips finished keys.
`load` writes them into the proof table: status safe_sha1 when that SHA-1 + size is in the newest B2 listing
(any key), else missing_on_b2.

Usage (detached): python3 r2_hash_driver_20261002.py worker|local|load --work /data/consignatio/listings/r2-hash-20261002
"""
import concurrent.futures as cf
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request

URL = "https://casebible-r2-hasher.matt-salem85.workers.dev/hash"
GIB = 1024 ** 3
BATCH_BYTES = 256 * 1024 ** 2   # keeps one request far below the Worker's 5-minute CPU limit
BATCH_KEYS = 100
_lock = threading.Lock()


def psql(sql, stdin=None):
    pg = subprocess.run("docker ps --format '{{.Names}}' | grep ^casebible-pg", shell=True, capture_output=True,
                        text=True, check=True).stdout.split()[0]
    r = subprocess.run(["docker", "exec", "-i", pg, "psql", "-U", "postgres", "-d", "casebible", "-At", "-F", "\t",
                        "-v", "ON_ERROR_STOP=1"], input=sql if stdin is None else stdin, text=True, capture_output=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    return r.stdout


def todo(work, big):
    done = set()
    res = os.path.join(work, "results.tsv")
    if os.path.exists(res):
        for line in open(res, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 6 and not p[5]:
                done.add((p[0], p[1]))
    cond = f"size >= {GIB}" if big else f"size < {GIB}"
    rows = psql(f"copy (select bucket, key, size from raw_duck.r2_b2_proof_20261002 where status = 'needs_hash' "
                f"and bucket <> 'casebible-hash-ledger' and {cond} order by bucket, size) to stdout with (format csv)")
    out = []
    for b, k, s in csv.reader(io.StringIO(rows)):
        if (b, k) not in done:
            out.append((b, k, int(s)))
    return out


def write(work, rows):
    with _lock, open(os.path.join(work, "results.tsv"), "a", encoding="utf-8") as f:
        for r in rows:
            f.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in r) + "\n")


def worker_batch(token, bucket, items):
    body = json.dumps({"bucket": bucket, "keys": [k for k, _ in items]}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(URL, data=body, headers={"Authorization": "Bearer " + token,
                                         "Content-Type": "application/json", "User-Agent": "casebible-r2-hash/1"})
            res = json.load(urllib.request.urlopen(req, timeout=900))["results"]
            sizes = dict(items)
            return [(bucket, r["key"], r.get("size", sizes.get(r["key"])), r.get("sha1", ""), r.get("sha256", ""),
                     r.get("error", "")) for r in res]
        except Exception as e:
            if attempt == 4:
                return [(bucket, k, s, "", "", f"request failed: {e}") for k, s in items]
            time.sleep(5 * (attempt + 1))


def run_worker(work):
    token = re.search(r"^HASHER_TOKEN=(\S+)", open("/data/consignatio/secrets/r2-hasher.env").read(), re.M).group(1)
    items = todo(work, big=False)
    batches, cur, cur_bytes, cur_bucket = [], [], 0, None
    for b, k, s in items:
        if cur and (b != cur_bucket or len(cur) >= BATCH_KEYS or cur_bytes + s > BATCH_BYTES):
            batches.append((cur_bucket, cur)); cur, cur_bytes = [], 0
        cur.append((k, s)); cur_bytes += s; cur_bucket = b
    if cur:
        batches.append((cur_bucket, cur))
    print(f"worker: {len(items)} objects in {len(batches)} batches", flush=True)
    done = 0
    with cf.ThreadPoolExecutor(8) as pool:
        for rows in pool.map(lambda x: worker_batch(token, *x), batches):
            write(work, rows); done += len(rows)
            if done % 2000 < len(rows):
                print(f"{time.strftime('%H:%M:%S')} {done}/{len(items)}", flush=True)
    print("worker done", flush=True)


def local_one(item):
    b, k, s = item
    h1, h256, n = hashlib.sha1(), hashlib.sha256(), 0
    p = subprocess.Popen(["rclone", "cat", f"r2:{b}/{k}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    while True:
        chunk = p.stdout.read(8 * 1024 * 1024)
        if not chunk:
            break
        h1.update(chunk); h256.update(chunk); n += len(chunk)
    err = p.stderr.read().decode(errors="replace").strip()[-300:]
    rc = p.wait()
    if rc or n != s:
        return (b, k, s, "", "", f"rclone rc={rc} read={n} {err}")
    return (b, k, s, h1.hexdigest(), h256.hexdigest(), "")


def run_local(work):
    items = todo(work, big=True)
    print(f"local: {len(items)} objects, {sum(s for *_, s in items) / GIB:.1f} GiB", flush=True)
    with cf.ThreadPoolExecutor(4) as pool:
        for row in pool.map(local_one, items):
            write(work, [row]); print(f"{time.strftime('%H:%M:%S')} {row[1][:80]} {row[5] or 'ok'}", flush=True)
    print("local done", flush=True)


def load(work):
    res = os.path.join(work, "results.tsv")
    latest = {}
    for line in open(res, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 6 and (not p[5] or (p[0], p[1]) not in latest):
            latest[(p[0], p[1])] = p
    tsv = "".join("\t".join(x.replace("\\", "\\\\") for x in p[:6]) + "\n" for p in latest.values())
    sql = ("begin;\ncreate temp table h (bucket text, key text, size bigint, sha1 text, sha256 text, err text);\n"
           "copy h from stdin;\n" + tsv + "\\.\n"
           "update raw_duck.r2_b2_proof_20261002 p set r2_sha1 = nullif(h.sha1, ''), r2_sha256 = nullif(h.sha256, ''),\n"
           "  proof_detail = nullif(h.err, ''),\n"
           "  status = case when h.sha1 = '' then 'needs_hash'\n"
           "    when exists (select 1 from raw_duck.bucket_objects_current o where o.provider = 'b2' and o.bucket = 'salem-data'\n"
           "                 and o.sha1 = h.sha1 and o.size = p.size) then 'safe_sha1' else 'missing_on_b2' end\n"
           "from h where p.bucket = h.bucket and p.key = h.key;\ncommit;\n"
           "select bucket, status, count(*), pg_size_pretty(sum(size)) from raw_duck.r2_b2_proof_20261002 group by 1, 2 order by 1, 2;\n")
    print(psql(None, stdin=sql))


if __name__ == "__main__":
    mode = sys.argv[1]
    work = sys.argv[sys.argv.index("--work") + 1]
    os.makedirs(work, exist_ok=True)
    {"worker": run_worker, "local": run_local, "load": load}[mode](work)
