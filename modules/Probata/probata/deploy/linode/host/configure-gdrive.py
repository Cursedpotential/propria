#!/usr/bin/env python3
"""Prepare a private, volatile rclone profile from Studio's mounted Drive grant."""
import configparser
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


def prepare(grant: Path, directory: Path) -> None:
    mode = directory.lstat()
    if not stat.S_ISDIR(mode.st_mode) or mode.st_uid != 0 or mode.st_mode & 0o077:
        raise PermissionError("Drive runtime directory must be private to root")
    if not os.path.ismount("/data") or grant.stat().st_dev != os.stat("/data").st_dev:
        raise RuntimeError("Drive grant must come from the mounted data volume")
    data = json.loads(grant.read_bytes())
    keys = ("client_id", "client_secret", "refresh_token", "root_folder_id")
    for key in keys:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            raise ValueError(f"Invalid Drive setting: {key}")

    profile = configparser.ConfigParser(interpolation=None)
    profile["gdrive"] = {
        "type": "drive",
        "scope": "drive",
        "root_folder_id": data["root_folder_id"],
        "client_id": data["client_id"],
        "client_secret": data["client_secret"],
        # Force rclone to request an access token with the current grant.
        "token": json.dumps({
            # rclone 1.60 discards refresh_token as legacy JSON if this is empty.
            "access_token": "expired",
            "refresh_token": data["refresh_token"],
            "token_type": "Bearer",
            "expiry": "1970-01-01T00:00:00Z",
        }),
    }
    with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as stream:
        path = Path(stream.name)
        try:
            profile.write(stream)
            stream.flush()
            os.replace(path, directory / "gdrive.conf")
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(os.environ["RUNTIME_DIRECTORY"]))
