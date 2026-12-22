#!/usr/bin/env python3
"""Materialize Seafile Pro storage classes from the configured block store."""
import base64
import configparser
import json
import os
import ssl
import tempfile
from pathlib import Path

base = Path("/shared/seafile")
conf = base / "conf"
classes = conf / "seafile_storage_classes.json"
prefix = "SEAFILE_BLOCK_S3_" if "SEAFILE_BLOCK_S3_HOST" in os.environ else "FILESTASH_SEAFILE_S3_"
store = {key.removeprefix(prefix): value
           for key, value in os.environ.items() if key.startswith(prefix)}
blocks = {
    "backend": "s3",
    "host": store["HOST"],
    "bucket": store["BUCKET"],
    "key_id": store["ACCESS_KEY_ID"],
    "key": store["SECRET_ACCESS_KEY"],
    "aws_region": store["REGION"],
    "use_https": prefix == "SEAFILE_BLOCK_S3_",
    "use_v4_signature": True,
    "path_style_request": True,
}
# Migrated libraries and new writes share the Cells backend.
managed = {"backend": "fs", "dir": "/shared/managed-metadata"}
# Seafile Pro 13 compares all three bucket identifiers for S3 block classes.
# Use each mounted metadata store's actual distinct directory as its identity.
def metadata(kind):
    directory = Path(managed["dir"]) / "storage" / kind
    if not directory.is_dir():
        raise FileNotFoundError(directory)
    return {**managed, "bucket": str(directory)}


tiers = [
    {"storage_id": "cells", "name": "Cells", "is_default": True,
     "commits": metadata("commits"), "fs": metadata("fs"), "blocks": blocks},
]
os.umask(0o077)
classes.write_text(json.dumps(tiers, indent=2) + "\n")
server = conf / "seafile.conf"
settings = configparser.ConfigParser(interpolation=None)
settings.read(server)
if not settings.has_section("storage"):
    settings.add_section("storage")
settings["storage"].update({"enable_storage_classes": "true", "storage_classes_file": str(classes)})
if "SEAFILE_INDEX_THREADS" in os.environ:
    threads = int(os.environ["SEAFILE_INDEX_THREADS"])
    if threads < 1:
        raise ValueError("SEAFILE_INDEX_THREADS must be positive")
    if not settings.has_section("fileserver"):
        settings.add_section("fileserver")
    settings.set("fileserver", "max_indexing_threads", str(threads))
with server.open("w") as stream:
    settings.write(stream)

events = conf / "seafevents.conf"
search = configparser.ConfigParser(interpolation=None)
search.read(events)
index_files = search["INDEX FILES"]
index_files.update({"es_host": os.environ.get("SEAFILE_ES_HOST") or os.environ["SEAFILE_METADATA_HOST"],
                    "es_port": os.environ["SEAFILE_ES_PORT"]})
for option, variable in (
    ("scheme", "SEAFILE_ES_SCHEME"),
    ("username", "SEAFILE_ES_USERNAME"),
    ("password", "SEAFILE_ES_PASSWORD"),
):
    value = os.environ.get(variable)
    if value:
        index_files[option] = value

encoded_ca = os.environ.get("SEAFILE_ES_CA_B64")
if encoded_ca:
    certificate = base64.b64decode(encoded_ca.strip(), validate=True)
    ssl.create_default_context(cadata=certificate.decode("ascii"))
    ca_path = conf / "elasticsearch-ca.pem"
    with tempfile.NamedTemporaryFile(dir=conf, delete=False) as temporary:
        candidate = Path(temporary.name)
        try:
            temporary.write(certificate)
            temporary.flush()
            os.fsync(temporary.fileno())
            os.replace(candidate, ca_path)
        finally:
            candidate.unlink(missing_ok=True)
    index_files["cafile"] = str(ca_path)

with events.open("w") as stream:
    search.write(stream)
