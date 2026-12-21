#!/usr/bin/env python3
"""Bind the one Filestash WebDAV login to the combined, writable Holdings tree."""

import hmac
import json
import os
from pathlib import Path
import sys

from provider_credentials import credential_path


LOCAL_MOUNTS = (
    ("desktop", "Desktop share", "holdingslocaldesktop", "http://127.0.0.1:8331"),
    ("exchange", "Probata exchange", "holdingslocalexchange", "http://127.0.0.1:8332"),
)
DAV_USERS_FILE = "filestash-dav-users.json"


def remote_config(root, secrets_dir):
    secret = json.loads(credential_path(secrets_dir, root).read_bytes())
    if root["provider"] == "b2":
        region = root["s3_region"]
        return {
            "type": "s3",
            "provider": "Backblaze",
            "access_key_id": secret["application_key_id"],
            "secret_access_key": secret["application_key"],
            "region": region,
            "endpoint": root["s3_endpoint"],
            "force_path_style": "true",
            "no_check_bucket": "true",
            "_root": "/".join(part for part in (
                root.get("bucket", root["account"]), root["locator_prefix"].rstrip("/"),
            ) if part),
        }
    remote = {
        "type": "drive",
        "scope": "drive",
        "root_folder_id": root["folder_id"],
        "skip_shortcuts": "true",
        "_root": "",
    }
    if secret["type"] == "authorized_user":
        remote.update(
            client_id=secret["client_id"],
            client_secret=secret["client_secret"],
            token=json.dumps({
                "access_token": secret.get("token", ""),
                "refresh_token": secret["refresh_token"],
                "token_type": "Bearer",
                "expiry": secret.get("expiry", "2000-01-01T00:00:00Z"),
            }),
        )
    else:
        remote["service_account_file"] = str(credential_path(secrets_dir, root))
    return remote


def configured_mounts(config):
    """Join each displayed mount to its provider settings once."""
    def identity(item):
        return item["provider"], item["account"], item["root"]

    roots = {identity(root): root for root in config["roots"]}
    for mount in config["unified"]["mounts"]:
        yield mount["label"], {**roots[identity(mount)], **mount}


def unified_remotes(config, secrets_dir):
    """Return (label, rclone remote name, options) for every mount in the tree."""
    unified = config["unified"]
    remotes = [
        (label, f"holdings{index}", remote_config(root, secrets_dir))
        for index, (label, root) in enumerate(configured_mounts(config))
    ]
    for index, mount in enumerate(unified.get("s3", ())):
        grant = json.loads(credential_path(secrets_dir, mount).read_bytes())
        remotes.append((mount["label"], f"holdingss3{index}", {
            "type": "s3",
            "provider": mount["provider"],
            "access_key_id": grant["access_key_id"],
            "secret_access_key": grant["secret_access_key"],
            "region": grant["region"],
            "endpoint": grant["endpoint_url"],
            "force_path_style": "true",
            "no_check_bucket": "true",
            "directory_markers": "true",
            "_root": "/".join((mount["bucket"], mount["prefix"])),
        }))
    for index, mount in enumerate(unified.get("onedrive", ())):
        login = json.loads(credential_path(secrets_dir, mount).read_bytes())
        options = {key: login[key] for key in (
            "token", "drive_id", "drive_type", "client_id", "client_secret", "region", "root_folder_id", "tenant",
        ) if login.get(key)}
        if not all(isinstance(value, str) for value in options.values()) or not options.get("token"):
            raise ValueError("Invalid OneDrive connection")
        remotes.append((mount["label"], f"holdingsonedrive{index}", {
            **options, "type": "onedrive", "_root": mount.get("path", ""),
        }))
    if library := unified.get("seafile"):
        connection = json.loads(credential_path(secrets_dir, library).read_bytes())
        remotes.append((library["label"], "holdingsseafile", {
            "type": "webdav", "vendor": "other", "url": connection["url"],
            "user": connection["user"], "pass": connection["password"], "_root": "",
        }))
    if unified.get("include_local_mounts"):
        remotes.extend(
            (label, remote, {"type": "webdav", "vendor": "rclone", "url": endpoint, "_root": ""})
            for _, label, remote, endpoint in LOCAL_MOUNTS
        )
    return remotes


def main():
    login = json.load(sys.stdin)
    supplied_user, supplied_password = login.get("user"), login.get("pass")
    if not isinstance(supplied_user, str) or not isinstance(supplied_password, str):
        return 1
    secrets_dir = Path(os.environ["HOLDINGS_PROVIDER_SECRET_DIR"])
    config = json.loads(Path(os.environ["HOLDINGS_PROVIDER_CONFIG"]).read_bytes())
    users = json.loads((secrets_dir / DAV_USERS_FILE).read_bytes())
    credentials = users[config["unified"]["dav_login"]]
    if not (hmac.compare_digest(supplied_user.encode(), credentials["username"].encode())
            and hmac.compare_digest(supplied_password.encode(), credentials["password"].encode())):
        return 1
    upstreams = " ".join(
        json.dumps(f"{label}={remote}:{options['_root']}")
        for label, remote, options in unified_remotes(config, secrets_dir)
    )
    json.dump({"type": "combine", "upstreams": upstreams, "_root": ""}, sys.stdout)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError):
        sys.exit(1)
