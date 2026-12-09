#!/usr/bin/env python3
"""Preserve frozen devbox work and CLI state in the existing private object bucket."""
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
parser.add_argument("--source-host", required=True)
parser.add_argument("--source-key", required=True)
parser.add_argument("--source-container", required=True)
parser.add_argument("--source-root", required=True)
parser.add_argument("--source-recovery", required=True)
parser.add_argument("--selected-state", required=True)
parser.add_argument("--output-dir", required=True)
parser.add_argument("--resume", action="store_true")
args = parser.parse_args()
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
ssh = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "IdentityAgent=none",
       "-o", "IdentitiesOnly=yes", "-i", args.source_key, args.source_host]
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

def source_state():
    code = (
        "import json,subprocess; "
        "d=json.loads(subprocess.check_output(['docker','inspect'," +
        repr(args.source_container) + "],text=True))[0]; "
        "print(json.dumps({'running':d['State']['Running'],"
        "'started_at':d['State']['StartedAt'],'finished_at':d['State']['FinishedAt']}))"
    )
    result = subprocess.run(ssh + ["sudo python3 -"], input=code,
                            text=True, capture_output=True, check=True)
    state = json.loads(result.stdout)
    assert not state["running"], "Source devbox is not frozen"
    return state

def stream_archive(pipeline, filename, remote_source=True):
    key = args.prefix + "/" + filename
    capture_path = output / (filename + ".capture.json")
    if args.resume and capture_path.is_file():
        recorded = json.loads(capture_path.read_text())
        return verify_object(key, recorded["bytes"], recorded["sha256"])
    command = (ssh + ["sudo bash -o pipefail -c " + shlex.quote(pipeline)]
               if remote_source else ["bash", "-o", "pipefail", "-c", pipeline])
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
before = source_state()
recovery = Path(args.source_recovery)
summary_bytes = subprocess.check_output(ssh + ["sudo cat " + shlex.quote(str(recovery / "inventory-summary.json"))])
summary = json.loads(summary_bytes)
progress_bytes = subprocess.check_output(ssh + ["sudo cat " + shlex.quote(str(recovery / "progress.json"))])
assert json.loads(progress_bytes)["stage"] == "inventory-complete"
summary_path = output / "inventory-summary.json"
summary_path.write_bytes(summary_bytes)
manifest["source"] = {
    "host": args.source_host, "container": args.source_container,
    "root": args.source_root, "state": before,
    "selected_regular_bytes": summary["regular_bytes"],
    "selected_entries": summary["entries"],
    "excluded_names": summary["excluded_names"],
}
upload_file(summary_path, args.prefix + "/inventory-summary.json")
tar = "tar --acls --xattrs --numeric-owner --one-file-system "
pipeline = (tar + "--no-recursion -C " + shlex.quote(args.source_root) +
            " -cf - --null --verbatim-files-from -T " +
            shlex.quote(str(recovery / "files0")) + " | zstd -T2 -3 --long=27 -q -c")
stream_archive(pipeline, "historical-workspaces.tar.zst")
assert source_state() == before, "Source devbox changed during historical capture"
pipeline = ("zstd -T2 -3 -q -c " + shlex.quote(str(recovery / "inventory.jsonl")))
stream_archive(pipeline, "historical-inventory.jsonl.zst")
pipeline = (tar + "-C " + shlex.quote(args.selected_state) + " -cf - home root | zstd -T2 -3 -q -c")
stream_archive(pipeline, "cli-and-worker-state.tar.zst", remote_source=False)
# Git metadata and any bounded bundles are prepared independently, outside the
# frozen home. Include that small completed collection when it is present.
git_ready = subprocess.run(ssh + ["sudo test -f " + shlex.quote(str(recovery / "git-complete.json"))])
if git_ready.returncode == 0:
    pipeline = (tar + "-C " + shlex.quote(str(recovery)) + " -cf - git git-complete.json | zstd -T2 -3 -q -c")
    stream_archive(pipeline, "git-recovery.tar.zst")
else:
    manifest["git_recovery_status"] = "separate-follow-up-required"
assert source_state() == before, "Source devbox changed during capture"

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
