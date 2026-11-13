"""Step 1 of the B2 dedup plan: check every proposed keeper is present, not zero-filled and looks like its file type.
Read-only. Per keeper: (a) its catalog SHA-1 is compared with the SHA-1 of an all-zero file of the same size (no read);
(b) two range reads, the first and last 64 KiB: the object must exist with the catalogued size, the head must not be all
zeros, and the head's magic bytes must match the extension where the type is known; (c) for .zip, the central directory
must open. Usage: keeper_check.py <dedup_plan_all.parquet> <out.jsonl>   (resumes)
Byline: Claude Code · Opus 5.5 · 2026-11-13"""
import concurrent.futures as cf, hashlib, io, json, os, subprocess, sys, threading, zipfile
import boto3, duckdb
from botocore.config import Config

conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True).stdout)["b2"]
s3 = boto3.client("s3", endpoint_url="https://s3.us-west-004.backblazeb2.com", region_name="us-west-004",
                  aws_access_key_id=conf["account"], aws_secret_access_key=conf["key"],
                  config=Config(max_pool_connections=48, retries={"max_attempts": 5, "mode": "standard"}))
B = "salem-data"
CHUNK = 64 * 1024
MAGIC = {  # extension -> accepted leading bytes
    "jpg": [b"\xff\xd8\xff"], "jpeg": [b"\xff\xd8\xff"], "png": [b"\x89PNG"], "gif": [b"GIF8"], "pdf": [b"%PDF"],
    "zip": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"], "docx": [b"PK\x03\x04"], "xlsx": [b"PK\x03\x04"], "pptx": [b"PK\x03\x04"],
    "gz": [b"\x1f\x8b"], "tgz": [b"\x1f\x8b"], "7z": [b"7z\xbc\xaf"], "zst": [b"\x28\xb5\x2f\xfd"], "parquet": [b"PAR1"],
    "sqlite": [b"SQLite format 3"], "db": [b"SQLite format 3"], "webp": [b"RIFF"], "wav": [b"RIFF"], "avi": [b"RIFF"],
}
FTYP = {"mp4", "mov", "m4a", "m4v", "heic", "heif", "3gp"}  # ISO media: 'ftyp' at byte 4
_zero = {}
_zl = threading.Lock()


def zero_sha1(n):
    with _zl:
        if n not in _zero:
            h = hashlib.sha1(); block = b"\0" * (1 << 20); left = n
            while left:
                k = min(left, len(block)); h.update(block[:k]); left -= k
            _zero[n] = h.hexdigest()
        return _zero[n]


class RangeFile(io.RawIOBase):
    """Seekable read-only view of one B2 object through range GETs (for zipfile)."""
    def __init__(self, key, size): self.key, self.size, self.pos = key, size, 0
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos
    def read(self, n=-1):
        if n is None or n < 0: n = self.size - self.pos
        n = min(n, self.size - self.pos, 64 << 20)
        if n <= 0: return b""
        b = s3.get_object(Bucket=B, Key=self.key, Range=f"bytes={self.pos}-{self.pos + n - 1}")["Body"].read()
        self.pos += len(b); return b
    def readinto(self, buf):
        b = self.read(len(buf)); buf[:len(b)] = b; return len(b)


def check(row):
    key, size, sha1, ext = row["key"], int(row["size"]), row["sha1"], (row["ext"] or "")
    rec = {"key": key, "sha1": sha1, "size": size, "problems": []}
    try:
        if sha1 == zero_sha1(size):
            rec["problems"].append("all zeros (SHA-1 of an empty-filled file)")
        r = s3.get_object(Bucket=B, Key=key, Range=f"bytes=0-{min(size, CHUNK) - 1}")
        total = int(r["ContentRange"].split("/")[-1]); head = r["Body"].read()
        if total != size:
            rec["problems"].append(f"size in B2 {total} != catalog {size}")
        if head.count(0) == len(head):
            rec["problems"].append("first 64 KiB are all zeros")
        if size > 2 * CHUNK:
            tail = s3.get_object(Bucket=B, Key=key, Range=f"bytes={size - CHUNK}-{size - 1}")["Body"].read()
            if tail.count(0) == len(tail) and ext not in ("dd", "img", "iso", "vhdx", "vmdk", "bin", "raw"):
                rec["problems"].append("last 64 KiB are all zeros")
        if ext in MAGIC and not any(head.startswith(m) for m in MAGIC[ext]):
            rec["problems"].append(f"does not start like a .{ext} file")
        if ext in FTYP and head[4:8] != b"ftyp":
            rec["problems"].append(f"does not start like a .{ext} file")
        if ext == "zip" and not rec["problems"]:
            with zipfile.ZipFile(io.BufferedReader(RangeFile(key, size), buffer_size=1 << 20)) as z:
                rec["zip_entries"] = len(z.infolist())
    except s3.exceptions.NoSuchKey:
        rec["problems"].append("missing from B2")
    except Exception as e:  # unreadable is a problem, not a crash
        rec["problems"].append(f"{type(e).__name__}: {str(e)[:160]}")
    rec["ok"] = not rec["problems"]
    return rec


def main():
    src, out = sys.argv[1], sys.argv[2]
    done = set()
    if os.path.exists(out):
        done = {json.loads(l)["key"] for l in open(out, encoding="utf-8") if l.strip()}
    con = duckdb.connect(); con.execute("SET memory_limit='1GB'")
    rows = con.execute(f"""SELECT key, size, sha1, lower(regexp_extract(key, '[.]([^./]+)$', 1)) ext
        FROM read_parquet('{src}') WHERE rnk = 1""").fetchall()
    todo = [dict(zip(("key", "size", "sha1", "ext"), r)) for r in rows if r[0] not in done]
    print(f"{len(rows)} keepers; {len(todo)} to check", flush=True)
    with open(out, "a", encoding="utf-8") as w, cf.ThreadPoolExecutor(32) as ex:
        for i, rec in enumerate(ex.map(check, todo, chunksize=64), 1):
            w.write(json.dumps(rec) + "\n")
            if i % 2000 == 0:
                w.flush(); print(f"{i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
