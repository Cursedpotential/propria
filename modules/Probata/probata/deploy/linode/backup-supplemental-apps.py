#!/usr/bin/env python3
"""Back up explicit frozen app paths and private recovery evidence without bulk staging."""
import argparse
import configparser
import datetime
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import boto3

parser = argparse.ArgumentParser()
parser.add_argument("--prefix", required=True)
parser.add_argument("--source-key", required=True)
parser.add_argument("--plan", required=True)
parser.add_argument("--output-dir", required=True)
parser.add_argument("--resume", action="store_true")
args = parser.parse_args()
os.umask(0o077)
assert args.prefix.startswith("backups/propria/linode-20261209/") and ".." not in args.prefix
assert not args.prefix.endswith("/")
plan = json.loads(Path(args.plan).read_text())
output = Path(args.output_dir)
output.mkdir(parents=True, exist_ok=True)
os.chmod(output, 0o700)
config = configparser.RawConfigParser()
config.read("/etc/rclone/object.conf")
remote = dict(config.items("object"))
client = boto3.client(
    "s3", endpoint_url=remote["endpoint"],
    region_name=remote.get("region", "us-ord"),
    aws_access_key_id=remote["access_key_id"],
    aws_secret_access_key=remote["secret_access_key"],
)
bucket = "main"
def ssh_for(host):
    return ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
            "-o", "IdentityAgent=none", "-o", "IdentitiesOnly=yes",
            "-i", args.source_key, host]
manifest = {
    "started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "bucket": bucket, "prefix": args.prefix, "objects": [],
}
def progress(stage, **extra):
    row = {"at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "stage": stage, **extra}
    temporary = output / "progress.new"
    temporary.write_text(json.dumps(row, indent=2) + "\n")
    temporary.replace(output / "progress.json")
    print(json.dumps(row), flush=True)

def report_failure(kind, value, traceback):
    progress("failed", exception_type=kind.__name__)
    sys.__excepthook__(kind, value, traceback)
sys.excepthook = report_failure

def digest_file(path):
    h = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(chunk)
            count += len(chunk)
    return count, h.hexdigest()

def check_private(grants):
    public = {"http://acs.amazonaws.com/groups/global/AllUsers",
              "http://acs.amazonaws.com/groups/global/AuthenticatedUsers"}
    assert not any(g.get("Grantee", {}).get("URI") in public for g in grants)

def verify_object(key, size, checksum):
    head = client.head_object(Bucket=bucket, Key=key)
    assert head["ContentLength"] == size, "Object length mismatch"
    object_acl_read_supported = True
    try:
        check_private(client.get_object_acl(Bucket=bucket, Key=key)["Grants"])
    except client.exceptions.ClientError as error:
        if error.response["Error"]["Code"] != "NotImplemented":
            raise
        object_acl_read_supported = False
    h = hashlib.sha256()
    read = 0
    attempts = 0
    last_report = time.monotonic()
    while read < size:
        attempts += 1
        assert attempts <= 3, "Readback failed three times"
        params = {"Bucket": bucket, "Key": key}
        if read:
            params["Range"] = f"bytes={read}-"
        stream = client.get_object(**params)["Body"]
        try:
            for chunk in stream.iter_chunks(chunk_size=8 * 1024 * 1024):
                h.update(chunk)
                read += len(chunk)
                if time.monotonic() - last_report > 15:
                    progress("verifying-object", key=key, read_bytes=read, total_bytes=size)
                    last_report = time.monotonic()
        except Exception:
            if attempts == 3:
                raise
        finally:
            stream.close()
    assert read == size and h.hexdigest() == checksum, "Object readback SHA-256 mismatch"
    url = remote["endpoint"].rstrip("/") + "/" + bucket + "/" + urllib.parse.quote(key, safe="/")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=15) as response:
            anonymous_status = response.status
    except urllib.error.HTTPError as error:
        anonymous_status = error.code
    assert anonymous_status in (401, 403), "Anonymous object access was not denied"
    record = {"key": key, "bytes": size, "sha256": checksum,
              "readback_verified": True, "private_acl_requested": True,
              "object_acl_read_supported": object_acl_read_supported,
              "bucket_acl_owner_only": True, "bucket_policy_absent": True,
              "anonymous_head_status": anonymous_status}
    manifest["objects"].append(record)
    (output / "manifest.in-progress.json").write_text(json.dumps(manifest, indent=2) + "\n")
    progress("object-verified", key=key, bytes=size)
    return record

def upload_file(path, key, expected_size=None, expected_sha=None):
    size, checksum = digest_file(path)
    if expected_size is not None:
        assert size == expected_size and checksum == expected_sha, "Receipt does not match dump"
    if args.resume:
        try:
            existing = client.head_object(Bucket=bucket, Key=key)
        except client.exceptions.ClientError as error:
            if error.response["Error"]["Code"] not in ("404", "NoSuchKey", "NotFound"):
                raise
        else:
            assert existing["ContentLength"] == size, "Existing object length differs"
            return verify_object(key, size, checksum)
    progress("uploading-file", key=key, bytes=size)
    subprocess.run(
        ["rclone", "copyto", str(path), "object:" + bucket + "/" + key,
         "--config", "/etc/rclone/object.conf", "--s3-acl", "private",
         "--s3-upload-concurrency", "2", "--s3-chunk-size", "16M",
         "--transfers", "1", "--no-traverse"],
        stdout=subprocess.DEVNULL, check=True,
    )
    return verify_object(key, size, checksum)

def stream_archive(pipeline, filename, source_host=None):
    key = args.prefix + "/" + filename
    capture_path = output / (filename + ".capture.json")
    if args.resume and capture_path.is_file():
        recorded = json.loads(capture_path.read_text())
        return verify_object(key, recorded["bytes"], recorded["sha256"])
    command = (ssh_for(source_host) + ["sudo bash -o pipefail -c " + shlex.quote(pipeline)]
               if source_host is not None else ["bash", "-o", "pipefail", "-c", pipeline])
    progress("streaming-archive", key=key, streamed_bytes=0)
    h = hashlib.sha256()
    size = 0
    last_report = time.monotonic()
    with (output / (filename + ".source.log")).open("wb") as src_log, (output / (filename + ".upload.log")).open("wb") as upload_log:
        producer = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=src_log)
        consumer = subprocess.Popen(
            ["rclone", "rcat", "object:" + bucket + "/" + key,
             "--config", "/etc/rclone/object.conf", "--s3-acl", "private",
             "--s3-upload-concurrency", "2", "--s3-chunk-size", "16M",
             "--buffer-size", "8M"],
            stdin=subprocess.PIPE, stdout=upload_log, stderr=upload_log)
        try:
            while True:
                chunk = producer.stdout.read(8 * 1024 * 1024)
                if not chunk:
                    break
                consumer.stdin.write(chunk)
                h.update(chunk)
                size += len(chunk)
                if time.monotonic() - last_report > 15:
                    progress("streaming-archive", key=key, streamed_bytes=size)
                    last_report = time.monotonic()
            consumer.stdin.close()
            producer.stdout.close()
            source_exit = producer.wait()
            upload_exit = consumer.wait()
            assert source_exit == 0 and upload_exit == 0, f"Archive/upload failed: {source_exit}/{upload_exit}"
        finally:
            if producer.poll() is None:
                producer.terminate()
            if consumer.poll() is None:
                consumer.terminate()
    record = {"key": key, "bytes": size, "sha256": h.hexdigest()}
    capture_path.write_text(json.dumps(record, indent=2) + "\n")
    return verify_object(key, size, h.hexdigest())


def capture_snapshot(paths, host=None, expected_containers=()):
    # This helper prints metadata and hashes only. The completed inventory stays
    # private alongside the backup; application environment values never print.
    script = r"""
import hashlib,json,os,stat,subprocess
from pathlib import Path
roots=ROOTS_VALUE
expected=CONTAINERS_VALUE
entries=[]
total=0
def add(path, root_device):
    global total
    st=path.lstat()
    assert st.st_dev==root_device, "Unexpected filesystem boundary in selected scope"
    row={"path":str(path),"mode":stat.S_IMODE(st.st_mode),"uid":st.st_uid,
         "gid":st.st_gid,"mtime_ns":st.st_mtime_ns,"device":st.st_dev,"inode":st.st_ino}
    if stat.S_ISREG(st.st_mode):
        h=hashlib.sha256()
        size=0
        with path.open("rb") as stream:
            for chunk in iter(lambda:stream.read(4*1024*1024),b""):
                size+=len(chunk);h.update(chunk)
        after=path.lstat()
        assert (st.st_ino,st.st_size,st.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
        row.update(type="file",bytes=size,sha256=h.hexdigest());total+=size
    elif stat.S_ISDIR(st.st_mode):
        row["type"]="directory"
    elif stat.S_ISLNK(st.st_mode):
        row.update(type="symlink",target=os.readlink(path))
    else:
        raise RuntimeError("Unexpected special entry in selected frozen scope: "+str(path))
    entries.append(row)
for name in roots:
    p=Path(name)
    assert p.is_absolute() and os.path.lexists(p), "Selected path absent"
    dev=p.lstat().st_dev
    add(p,dev)
    if p.is_dir() and not p.is_symlink():
        for current, dirs, files in os.walk(p,followlinks=False):
            dirs.sort();files.sort()
            for child in dirs+files: add(Path(current)/child,dev)
states=[]
writers=[]
if EXPECT_DOCKER:
    existing=set(subprocess.check_output(["docker","ps","-aq","--no-trunc"],text=True).split())
    for cid in expected:
        if cid not in existing:
            states.append({"container":cid,"present":False})
        else:
            row=json.loads(subprocess.check_output(["docker","inspect",cid]))[0]
            state=row["State"]
            states.append({"container":cid,"present":True,"running":state["Running"],
                           "name":row["Name"],"started_at":state["StartedAt"],"finished_at":state["FinishedAt"]})
            assert not state["Running"], "An expected frozen source container is running"
    running=subprocess.check_output(["docker","ps","-q"],text=True).split()
    inspections=json.loads(subprocess.check_output(["docker","inspect"]+running)) if running else []
    def overlaps(a,b):
        a=os.path.normpath(a);b=os.path.normpath(b)
        return a==b or a.startswith(b.rstrip("/")+"/") or b.startswith(a.rstrip("/")+"/")
    for row in inspections:
        for mount in row.get("Mounts",[]):
            if mount.get("RW") and mount.get("Source") and any(overlaps(mount["Source"],p) for p in roots):
                writers.append({"container":row["Id"],"name":row["Name"],
                                "source":mount["Source"],"destination":mount["Destination"]})
    assert not writers, "A running container has a writable mount overlapping frozen source data"
print(json.dumps({"paths":roots,"containers":states,"overlapping_writers":writers,
                  "regular_bytes":total,"entries":entries},sort_keys=True))
"""
    script = script.replace("ROOTS_VALUE", repr(paths)).replace("CONTAINERS_VALUE", repr(list(expected_containers)))
    script = script.replace("EXPECT_DOCKER", repr(host is not None))
    command = ssh_for(host) + ["sudo python3 -"] if host else ["python3", "-"]
    result = subprocess.run(command, input=script, text=True, capture_output=True)
    if result.returncode:
        log = output / ("snapshot-" + ("remote" if host else "local") + ".stderr")
        log.write_text(result.stderr)
        raise RuntimeError("Snapshot validation failed; inspect the private stderr file")
    return json.loads(result.stdout)

def archive_pipeline(paths):
    relative = [str(Path(path).relative_to("/")) for path in paths]
    return ("tar --acls --xattrs --numeric-owner --one-file-system -C / -cf - -- " +
            " ".join(shlex.quote(path) for path in relative) + " | zstd -T2 -3 -q -c")

acl = client.get_bucket_acl(Bucket=bucket)
owner = acl["Owner"]["ID"]
assert len(acl["Grants"]) == 1 and acl["Grants"][0]["Grantee"].get("ID") == owner
check_private(acl["Grants"])
try:
    client.get_bucket_policy(Bucket=bucket)
except client.exceptions.ClientError as error:
    assert error.response["Error"]["Code"] in ("NoSuchBucketPolicy", "NoSuchKey")
else:
    raise RuntimeError("Review existing bucket policy before upload")
if not args.resume:
    assert not client.list_objects_v2(Bucket=bucket, Prefix=args.prefix + "/", MaxKeys=1).get("Contents")

snapshots = {}
manifest["capture_scope"] = []
for group in plan["remote_groups"]:
    progress("inventory-source", name=group["name"], host=group["host"])
    snapshot = capture_snapshot(group["paths"], group["host"], group.get("containers", []))
    assert snapshot["regular_bytes"] <= group["max_regular_bytes"], "Selected source exceeds the reviewed size bound"
    snapshots[group["name"]] = snapshot
    manifest["capture_scope"].append({
        "name": group["name"], "host": group["host"], "paths": group["paths"],
        "source_containers": snapshot["containers"], "overlapping_writers": [],
        "regular_bytes": snapshot["regular_bytes"], "entries": len(snapshot["entries"]),
        "archive": group["archive"],
    })
local_before = capture_snapshot(plan["local_paths"])
assert local_before["regular_bytes"] <= plan["local_max_regular_bytes"]
snapshots["local_recovery_evidence"] = local_before
inventory_path = output / "capture-inventory.json"
inventory_path.write_text(json.dumps(snapshots, sort_keys=True, indent=2) + "\n")
upload_file(inventory_path, args.prefix + "/capture-inventory.json")

for group in plan["remote_groups"]:
    stream_archive(archive_pipeline(group["paths"]), group["archive"], source_host=group["host"])
    after = capture_snapshot(group["paths"], group["host"], group.get("containers", []))
    assert after == snapshots[group["name"]], "Frozen source changed during capture"
    progress("source-unchanged", name=group["name"], regular_bytes=after["regular_bytes"])

stream_archive(archive_pipeline(plan["local_paths"]), "private-migration-evidence.tar.zst")
assert capture_snapshot(plan["local_paths"]) == local_before, "Local recovery evidence changed during capture"
manifest["local_recovery_evidence"] = {
    "paths": plan["local_paths"], "regular_bytes": local_before["regular_bytes"],
    "entries": len(local_before["entries"]), "before_after_hashes_match": True,
}
manifest["privacy"] = {
    "bucket_acl_owner_only": True, "bucket_policy_absent": True, "private_acl_requested": True,
    "application_encrypted_fields_preserved_unchanged": True,
    "client_side_archive_encryption": False,
    "contains_private_recovery_configuration": True,
}
manifest["source_before_after_hashes_match"] = True
manifest["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
manifest["complete"] = True
manifest["total_payload_bytes"] = sum(x["bytes"] for x in manifest["objects"])
body = (json.dumps(manifest, indent=2) + "\n").encode()
manifest_path = output / "manifest.json"
manifest_path.write_bytes(body)
manifest_sha = hashlib.sha256(body).hexdigest()
client.put_object(Bucket=bucket, Key=args.prefix + "/manifest.json",
                  Body=body, ACL="private", ContentType="application/json")
readback = client.get_object(Bucket=bucket, Key=args.prefix + "/manifest.json")["Body"].read()
assert readback == body
check_private(client.get_bucket_acl(Bucket=bucket)["Grants"])
progress("complete", prefix=args.prefix, objects=len(manifest["objects"]),
         total_payload_bytes=manifest["total_payload_bytes"], manifest_sha256=manifest_sha)
