"""Check Google Takeout zips on B2 without downloading them to disk.
quick: reads each zip's central directory (range reads), lists services, and fully decompresses one small member.
full:  also CRC-tests every member (zipfile.testzip), streaming all bytes.
Usage: takeout_check.py <keys_with_size.tsv> <out.jsonl> quick|full   (read-only; resumes by skipping keys already in out)
Byline: Claude Code · Opus 5.5 · 2026-11-13"""
import json, os, subprocess, sys, time, zipfile
from collections import Counter
import s3fs

conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True).stdout)["b2"]
fs = s3fs.S3FileSystem(key=conf["account"], secret=conf["key"],
                       client_kwargs={"endpoint_url": "https://s3.us-west-004.backblazeb2.com", "region_name": "us-west-004"})
def check_one(key, size, mode):
    rec = {"key": key, "size": int(size), "mode": mode}
    t0 = time.time()
    try:
        if int(size) == 0:
            raise ValueError("empty file (0 bytes)")
        block = 64 * 2**20 if mode == "full" else 2**20
        with fs.open(f"salem-data/{key}", "rb", block_size=block, cache_type="readahead") as f, zipfile.ZipFile(f) as z:
            infos = z.infolist()
            files = [i for i in infos if not i.is_dir()]
            rec["entries"] = len(files)
            rec["uncompressed_bytes"] = sum(i.file_size for i in files)
            svc = Counter(i.filename.split("/")[1] if i.filename.startswith("Takeout/") and i.filename.count("/") > 1
                          else i.filename.split("/")[0] for i in files)
            rec["services"] = dict(svc.most_common(12))
            sample = next((i for i in sorted(files, key=lambda i: i.file_size) if i.file_size > 0), None)
            if sample is not None:
                # Decompress only the first 64 KiB: a part can hold one multi-GB member (2026-11-13 false "no good copy").
                with z.open(sample) as m:
                    data = m.read(65536)
                rec["sample"] = {"name": sample.filename, "bytes_read": len(data), "member_bytes": sample.file_size,
                                 "head": data[:80].decode("utf-8", "replace")}
            if mode == "full":
                bad = z.testzip()
                rec["crc_bad_member"] = bad
            rec["ok"] = True if mode == "quick" else rec.get("crc_bad_member") is None
    except Exception as e:
        rec["ok"] = False
        rec["error"] = f"{type(e).__name__}: {e}"[:300]
    rec["seconds"] = round(time.time() - t0, 1)
    return rec


def _cap():
    """Child-process limits: 2 GiB address space, so one bad zip cannot exhaust the host (OOM 2026-11-13 08:05Z)."""
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2 * 2**30, 2 * 2**30))


if __name__ == "__main__" and sys.argv[1] == "--one":
    print(json.dumps(check_one(sys.argv[2], sys.argv[3], sys.argv[4])))
elif __name__ == "__main__":
    src, out, mode = sys.argv[1], sys.argv[2], sys.argv[3]
    done = set()
    if os.path.exists(out):
        done = {json.loads(l)["key"] for l in open(out, encoding="utf-8") if l.strip()}
    w = open(out, "a", encoding="utf-8")
    for line in open(src, encoding="utf-8"):
        key, size = line.rstrip("\n").split("\t")
        if key in done:
            continue
        try:
            p = subprocess.run([sys.executable, __file__, "--one", key, size, mode], capture_output=True, text=True,
                               timeout=600 if mode == "quick" else 7200, preexec_fn=_cap)
            rec = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else \
                {"key": key, "size": int(size), "mode": mode, "ok": False,
                 "error": f"checker exited {p.returncode}: {p.stderr.strip()[-250:]}"}
        except subprocess.TimeoutExpired:
            rec = {"key": key, "size": int(size), "mode": mode, "ok": False, "error": "timeout"}
        w.write(json.dumps(rec) + "\n"); w.flush()
