#!/usr/bin/env python3
"""Bind a private Filestash login to one read-only rclone provider root."""

import hmac
import json
import os
from pathlib import Path
import re
import sys

from provider_credentials import credential, credential_path, dav_login_key


def main():
    login = json.load(sys.stdin)
    supplied_user, supplied_password = login.get("user"), login.get("pass")
    if not isinstance(supplied_user, str) or not isinstance(supplied_password, str):
        return 1
    secrets_dir = Path(os.environ["HOLDINGS_PROVIDER_SECRET_DIR"])
    config = json.loads(Path(os.environ["HOLDINGS_PROVIDER_CONFIG"]).read_bytes())
    users = json.loads((secrets_dir / "filestash-dav-users.json").read_bytes())
    for root in config["roots"]:
        provider = root["provider"]
        if provider not in ("b2", "gdrive"):
            continue
        credentials = users[dav_login_key(root)]
        if not hmac.compare_digest(supplied_user.encode(), credentials["username"].encode()):
            continue
        if not hmac.compare_digest(supplied_password.encode(), credentials["password"].encode()):
            return 1
        secret = credential(secrets_dir, root)
        if provider == "b2":
            if (secret["bucket"] != root.get("bucket", root["account"])
                    or secret["name_prefix"] != root["locator_prefix"]):
                return 1
            region, endpoint = root["s3_region"], root["s3_endpoint"]
            if not re.fullmatch(r"[a-z0-9-]+", region) or endpoint != f"https://s3.{region}.backblazeb2.com":
                return 1
            remote = {
                "type": "s3",
                "provider": "Backblaze",
                "access_key_id": secret["application_key_id"],
                "secret_access_key": secret["application_key"],
                "region": region,
                "endpoint": endpoint,
                "force_path_style": "true",
                "no_check_bucket": "true",
                "_root": "/".join(part for part in (
                    secret["bucket"], secret["name_prefix"].rstrip("/"),
                ) if part),
            }
        else:
            remote = {
                "type": "drive",
                "scope": "drive.readonly",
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
        json.dump(remote, sys.stdout)
        return 0
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError):
        sys.exit(1)
