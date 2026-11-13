"""Delete B2 keys listed one per line, 1,000 per S3 DeleteObjects request.
No VersionId is sent, so B2 hides each object and its old versions stay (the owner removes hidden versions).
Usage: batch_delete.py <keys.txt> <log>
Byline: Claude Code · Opus 5.5 · 2026-11-13"""
import json, subprocess, sys, time
import boto3

conf = json.loads(subprocess.run(["rclone", "config", "dump"], capture_output=True, text=True, check=True).stdout)["b2"]
s3 = boto3.client("s3", endpoint_url="https://s3.us-west-004.backblazeb2.com", region_name="us-west-004",
                  aws_access_key_id=conf["account"], aws_secret_access_key=conf["key"])
keys = [line.rstrip("\n") for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
log = open(sys.argv[2], "a", encoding="utf-8")
ok = err = 0
for i in range(0, len(keys), 1000):
    batch = keys[i:i + 1000]
    for attempt in range(5):
        try:
            r = s3.delete_objects(Bucket="salem-data", Delete={"Objects": [{"Key": k} for k in batch], "Quiet": True})
            break
        except Exception as e:  # retry transient API errors
            log.write(f"retry {i} {e}\n"); log.flush(); time.sleep(5 * (attempt + 1))
    else:
        log.write(f"FAILED batch {i}\n"); raise SystemExit(1)
    errs = r.get("Errors", [])
    err += len(errs); ok += len(batch) - len(errs)
    for e in errs:
        log.write("ERR %s %s %s\n" % (e.get("Key"), e.get("Code"), e.get("Message")))
    log.write(f"progress {i + len(batch)}/{len(keys)} ok={ok} err={err}\n"); log.flush()
log.write(f"DONE ok={ok} err={err}\n")
