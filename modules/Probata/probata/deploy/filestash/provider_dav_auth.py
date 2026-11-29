#!/usr/bin/env python3
"""Bind private Filestash logins to their read-only rclone storage roots."""

import hmac
import json
import os
from pathlib import Path
import re
import sys

from provider_credentials import GOOGLE_TOKEN_URL, credential, credential_path, dav_login_key


LOCAL_MOUNTS = (
    ("desktop", "Desktop share", "holdingslocaldesktop", "http://127.0.0.1:8331"),
    ("exchange", "Probata exchange", "holdingslocalexchange", "http://127.0.0.1:8332"),
)


def local_mounts_enabled(config):
    enabled = (config.get("unified_write") or {}).get("include_local_mounts", False)
    if type(enabled) is not bool:
        raise ValueError("Invalid local WebDAV mount setting")
    return enabled


def remote_config(root, secrets_dir, writable=False):
    if writable:
        binding = dict(root, credential_file=root["write_credential_file"])
        secret = json.loads(credential_path(secrets_dir, binding).read_bytes())
        if root["provider"] == "b2" and set(secret.get("capabilities", [])) != {
            "listBuckets", "listFiles", "readFiles", "writeFiles", "deleteFiles",
        }:
            raise ValueError("Backblaze writer requires the approved bucket capabilities")
        if root["provider"] == "gdrive" and (
            secret.get("type") != "authorized_user"
            or secret.get("token_uri") != GOOGLE_TOKEN_URL
            or secret.get("scopes") != ["https://www.googleapis.com/auth/drive"]
        ):
            raise ValueError("Drive writer requires the approved Drive grant")
    else:
        secret = credential(secrets_dir, root)
    if root["provider"] == "b2":
        if (secret["bucket"] != root.get("bucket", root["account"])
                or secret["name_prefix"] != root["locator_prefix"]):
            raise ValueError("Backblaze scope differs from its configured root")
        region, endpoint = root["s3_region"], root["s3_endpoint"]
        if not re.fullmatch(r"[a-z0-9-]+", region) or endpoint != f"https://s3.{region}.backblazeb2.com":
            raise ValueError("Invalid Backblaze endpoint")
        return {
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
    if root["provider"] != "gdrive":
        raise ValueError("Unsupported storage provider")
    remote = {
        "type": "drive",
        "scope": "drive" if writable else "drive.readonly",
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


def unified_remotes(config, secrets_dir, writable=False):
    unified = config.get("unified_write" if writable else "unified")
    if unified is None:
        return []
    roots = {(r["provider"], r["account"], r["root"]): r for r in config["roots"]}
    mounts = unified["mounts"]
    identities = [(m["provider"], m["account"], m["root"]) for m in mounts]
    labels = [m["label"] for m in mounts]
    read_mounts = {
        (m["provider"], m["account"], m["root"], m["label"])
        for m in config.get("unified", {}).get("mounts", [])
    }
    requested_mounts = {
        (m["provider"], m["account"], m["root"], m["label"]) for m in mounts
    }
    if (
        not labels
        or unified["dav_login"] in {dav_login_key(r) for r in roots.values()}
        or (writable and unified["dav_login"] == config.get("unified", {}).get("dav_login"))
        or (writable and not requested_mounts.issubset(read_mounts))
        or len(set(identities)) != len(mounts)
        or len(set(labels)) != len(labels)
        or not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}", label) for label in labels)
    ):
        raise ValueError("Invalid unified WebDAV mounts")
    options = [remote_config(roots[identity], secrets_dir, writable) for identity in identities]
    remotes = [
        (label, f"holdings{'write' if writable else 'mount'}{index}", remote)
        for index, (label, remote) in enumerate(zip(labels, options, strict=True))
    ]
    if writable and local_mounts_enabled(config):
        local_labels = {label.casefold() for _, label, _, _ in LOCAL_MOUNTS}
        if local_labels.intersection(label.casefold() for label in labels):
            raise ValueError("A local WebDAV mount label conflicts with a provider mount")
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
    users = json.loads((secrets_dir / "filestash-dav-users.json").read_bytes())
    writable = os.environ.get("HOLDINGS_DAV_MODE") == "write"
    unified = config.get("unified_write" if writable else "unified")
    if unified:
        credentials = users[unified["dav_login"]]
        if hmac.compare_digest(supplied_user.encode(), credentials["username"].encode()):
            if not hmac.compare_digest(supplied_password.encode(), credentials["password"].encode()):
                return 1
            upstreams = " ".join(
                json.dumps(f"{label}={remote}:{options['_root']}")
                for label, remote, options in unified_remotes(config, secrets_dir, writable)
            )
            json.dump({"type": "combine", "upstreams": upstreams, "_root": ""}, sys.stdout)
            return 0
    if writable:
        return 1
    for root in config["roots"]:
        if root["provider"] not in ("b2", "gdrive"):
            continue
        credentials = users[dav_login_key(root)]
        if not hmac.compare_digest(supplied_user.encode(), credentials["username"].encode()):
            continue
        if not hmac.compare_digest(supplied_password.encode(), credentials["password"].encode()):
            return 1
        json.dump(remote_config(root, secrets_dir), sys.stdout)
        return 0
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError):
        sys.exit(1)
