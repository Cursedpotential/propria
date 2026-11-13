"""Re-classify the keepers that keeper_check.py flagged, after Matt showed a false positive (2026-11-13 08:20 EST:
a JPEG saved as .png opens fine). A file is judged by what its bytes are, not by its extension.
  corrupt        : all zeros, or the first 64 KiB are zeros and the bytes match no known file type
  wrong_extension: the bytes are a valid known type that differs from the extension (opens fine; not corrupt)
  suspect        : only the last 64 KiB are zeros, or the bytes match no known type (needs a person to look)
  ok             : nothing wrong after all
Usage: keeper_recheck.py <keeper_check_failed.json> <out.json>
Byline: Claude Code · Opus 5.5 · 2026-11-13"""
import concurrent.futures as cf, json, subprocess, sys
import boto3

conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True).stdout)["b2"]
s3 = boto3.client("s3", endpoint_url="https://s3.us-west-004.backblazeb2.com", region_name="us-west-004",
                  aws_access_key_id=conf["account"], aws_secret_access_key=conf["key"])
SIGS = [("jpeg", b"\xff\xd8\xff"), ("png", b"\x89PNG"), ("gif", b"GIF8"), ("pdf", b"%PDF"), ("zip/office", b"PK\x03\x04"),
        ("zip/office", b"PK\x05\x06"), ("gzip", b"\x1f\x8b"), ("7z", b"7z\xbc\xaf"), ("zstd", b"\x28\xb5\x2f\xfd"),
        ("bmp", b"BM"), ("tiff", b"II*\x00"), ("tiff", b"MM\x00*"), ("ico", b"\x00\x00\x01\x00"), ("sqlite", b"SQLite format 3"),
        ("parquet", b"PAR1"), ("ogg", b"OggS"), ("mp3", b"ID3"), ("flac", b"fLaC"), ("ebml/webm/mkv", b"\x1a\x45\xdf\xa3")]


def sniff(head):
    if head[4:8] == b"ftyp":
        return "iso-media(" + head[8:12].decode("latin-1").strip() + ")"
    if head[4:8] in (b"styp", b"moov", b"mdat", b"free", b"wide", b"skip", b"moof", b"pnot"):
        return "iso-media(" + head[4:8].decode("latin-1") + ")"
    if head[:4] == b"RIFF":
        return "riff(" + head[8:12].decode("latin-1") + ")"
    for name, sig in SIGS:
        if head.startswith(sig):
            return name
    t = head.lstrip(b"\xef\xbb\xbf \t\r\n")[:1]
    if t in (b"<", b"{", b"["):
        return "text/markup"
    sample = head[:4096]
    if sample and sum(32 <= c < 127 or c in (9, 10, 13) for c in sample) >= 0.95 * len(sample):
        return "plain text"
    return None


def one(b):
    key, size, probs = b["key"], b["size"], b["problems"]
    rec = {"key": key, "sha1": b["sha1"], "size": size, "problems": probs}
    if any(p.startswith("all zeros") for p in probs):
        rec["verdict"] = "corrupt"; rec["actual_type"] = "zeros"; return rec
    if any(p.startswith(("missing", "size in B2")) for p in probs):
        rec["verdict"] = "suspect"; return rec
    try:
        head = s3.get_object(Bucket="salem-data", Key=key, Range=f"bytes=0-{min(size, 65536) - 1}")["Body"].read()
    except Exception as e:
        rec["verdict"] = "suspect"; rec["actual_type"] = f"unreadable: {type(e).__name__}"; return rec
    nz = len(head) - len(head.lstrip(b"\x00"))
    kind = sniff(head)
    rec["actual_type"] = kind or ("zeros at start" if nz == len(head) else "unknown")
    head_zero = any(p.startswith("first 64 KiB") for p in probs)
    tail_zero = any(p.startswith("last 64 KiB") for p in probs)
    ext = key.rsplit(".", 1)[-1].lower() if "." in key.rsplit("/", 1)[-1] else ""
    if head_zero:
        rec["verdict"] = "corrupt"
    elif kind is None:
        rec["verdict"] = "suspect"
    elif tail_zero:
        rec["verdict"] = "suspect"
    elif any(p.startswith("does not start like") for p in probs):
        rec["verdict"] = "wrong_extension"; rec["note"] = f".{ext} file is really {kind}"
    else:
        rec["verdict"] = "suspect"  # e.g. BadZipFile with a valid zip signature
    return rec


src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src))
with cf.ThreadPoolExecutor(24) as ex:
    res = list(ex.map(one, d["bad"]))
from collections import Counter
print(Counter(r["verdict"] for r in res))
print(Counter(r.get("actual_type") for r in res if r["verdict"] == "wrong_extension").most_common(8))
print(Counter(r.get("actual_type") for r in res if r["verdict"] == "suspect").most_common(8))
json.dump({"checked": d["checked"], "ok": d["ok"], "bad": res}, open(out, "w"))
