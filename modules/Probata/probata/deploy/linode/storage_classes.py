#!/usr/bin/env python3
"""Materialize Seafile Pro storage classes from the same gateway settings as Filestash."""
import configparser
import json
import os
from pathlib import Path

base = Path("/shared/seafile")
conf = base / "conf"
classes = conf / "seafile_storage_classes.json"
gateway = {key.removeprefix("FILESTASH_SEAFILE_S3_"): value
           for key, value in os.environ.items() if key.startswith("FILESTASH_SEAFILE_S3_")}
blocks = {
    "backend": "s3",
    "host": gateway["HOST"],
    "bucket": gateway["BUCKET"],
    "key_id": gateway["ACCESS_KEY_ID"],
    "key": gateway["SECRET_ACCESS_KEY"],
    "aws_region": gateway["REGION"],
    "use_https": False,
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
search["INDEX FILES"].update({"es_host": os.environ.get("SEAFILE_ES_HOST") or os.environ["SEAFILE_METADATA_HOST"],
                              "es_port": os.environ["SEAFILE_ES_PORT"]})
with events.open("w") as stream:
    search.write(stream)
