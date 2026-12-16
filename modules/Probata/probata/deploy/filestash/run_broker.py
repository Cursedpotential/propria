"""Run the Holdings broker: native API, one writable WebDAV tree and the local folders."""

from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from threading import Event

from provider_dav_auth import DAV_USERS_FILE, LOCAL_MOUNTS, configured_mounts, unified_remotes


# The local-folder front owns the public DAV address and forwards cloud paths here.
INTERNAL_DAV_ADDR = "127.0.0.1:8330"


def main():
    config = json.loads(Path(os.environ["HOLDINGS_PROVIDER_CONFIG"]).read_bytes())
    secrets_dir = Path(os.environ["HOLDINGS_PROVIDER_SECRET_DIR"])
    dav_addr = os.environ["HOLDINGS_DAV_ADDR"]
    unified = config["unified"]
    include_local_mounts = unified.get("include_local_mounts", False)

    dav_env = os.environ.copy()
    for _, remote, options in unified_remotes(config, secrets_dir):
        prefix = f"RCLONE_CONFIG_{remote.upper()}_"
        dav_env.update({prefix + key.upper(): value for key, value in options.items() if key != "_root"})

    # Internal storage is outside the source tree in both the native and DAV views.
    exclusions = []
    for label, root in configured_mounts(config):
        for name in root.get("managed_directories", ()):
            exclusions.extend(["--exclude", f"/{label}/{name}/**"])

    commands = [([sys.executable, "/app/holdings_broker.py"], None)]
    if include_local_mounts:
        owner = json.loads((secrets_dir / DAV_USERS_FILE).read_bytes())[unified["dav_login"]]
        fingerprints = unified["local_mount_fingerprints"]
        local_env = {
            "HOLDINGS_LOCAL_DAV_OWNER_NAME_SHA256": sha256(owner["username"].encode()).hexdigest(),
            "HOLDINGS_LOCAL_DAV_OWNER_PASSWORD_SHA256": sha256(owner["password"].encode()).hexdigest(),
            "HOLDINGS_LOCAL_DAV_DESKTOP_STAGE_SHA256": fingerprints["desktop_stage"],
            "HOLDINGS_DESKTOP_SMB_PROFILE": str(secrets_dir / "desktop-smb.json"),
        }
        for name, label, _, _ in LOCAL_MOUNTS:
            local_env[f"HOLDINGS_LOCAL_DAV_{name.upper()}_SHA256"] = fingerprints[name]
            local_env[f"HOLDINGS_LOCAL_DAV_{name.upper()}_LABEL"] = label
        commands.append((["/app/holdings-local-dav", dav_addr], local_env))
    commands.append(([
        "rclone", "serve", "webdav",
        "--config", "/dev/null",
        "--addr", INTERNAL_DAV_ADDR if include_local_mounts else dav_addr,
        "--auth-proxy", "/app/provider_dav_auth.py",
        *exclusions,
        "--dir-cache-time", "30s", "--poll-interval", "0",
        "--vfs-cache-mode", "off", "--buffer-size", "0",
        "--vfs-read-chunk-size", "1M", "--vfs-read-chunk-size-limit", "4M",
        "--log-level", "ERROR",
    ], dav_env))

    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    children = []
    try:
        for command, env in commands:
            children.append(subprocess.Popen(command, env=env))
        while not stop.wait(1):
            for child in children:
                status = child.poll()
                if status is not None:
                    return status or 1
        return 0
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=6)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    sys.exit(main())
