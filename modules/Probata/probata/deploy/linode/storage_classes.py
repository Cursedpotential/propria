#!/usr/bin/env python3
"""Materialize Seafile Pro storage classes from the same gateway settings as Filestash."""
import configparser
import json
import os
from pathlib import Path

base = Path("/shared/seafile")
conf = base / "conf"
classes = conf / "seafile_storage_classes.json"
local = {"backend": "fs", "dir": str(base / "seafile-data")}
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
# Existing unmapped libraries must continue to resolve to the pre-existing filesystem.
tiers = [
    {"storage_id": "existing", "name": "Existing storage", "is_default": True,
     "commits": local, "fs": local, "blocks": local},
    {"storage_id": "cells", "name": "Cells", "is_default": False,
     "commits": local, "fs": local, "blocks": blocks},
]
os.umask(0o077)
classes.write_text(json.dumps(tiers, indent=2) + "\n")
server = conf / "seafile.conf"
settings = configparser.ConfigParser(interpolation=None)
settings.read(server)
if not settings.has_section("storage"):
    settings.add_section("storage")
settings["storage"].update({"enable_storage_classes": "true", "storage_classes_file": str(classes)})
with server.open("w") as stream:
    settings.write(stream)
