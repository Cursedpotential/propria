"""Keep the native API and private protocol adapter in one managed service."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from threading import Event

from provider_dav_auth import unified_remotes


def main():
    config = json.loads(Path(os.environ["HOLDINGS_PROVIDER_CONFIG"]).read_bytes())
    secrets_dir = Path(os.environ["HOLDINGS_PROVIDER_SECRET_DIR"])
    dav_env = os.environ.copy()
    dav_env.pop("HOLDINGS_DAV_MODE", None)
    for _, remote, options in unified_remotes(config, secrets_dir):
        prefix = f"RCLONE_CONFIG_{remote.upper()}_"
        dav_env.update({
            prefix + key.upper(): value for key, value in options.items() if key != "_root"
        })
    write_env = None
    if config.get("unified_write"):
        users = json.loads((secrets_dir / "filestash-dav-users.json").read_bytes())
        writer_login = config["unified_write"]["dav_login"]
        writer = users[writer_login]
        username, password = writer.get("username"), writer.get("password")
        if (
            not isinstance(username, str) or not username
            or not isinstance(password, str) or not password
            or any(entry.get("username") == username for key, entry in users.items() if key != writer_login)
        ):
            raise ValueError("Invalid or reused writer DAV identity")
        write_addr = os.environ["HOLDINGS_DAV_WRITE_ADDR"]
        if not write_addr or write_addr == os.environ.get("HOLDINGS_DAV_ADDR", "127.0.0.1:8315"):
            raise ValueError("Writer DAV listener requires a distinct address")
        write_env = os.environ.copy()
        write_env["HOLDINGS_DAV_MODE"] = "write"
        for _, remote, options in unified_remotes(config, secrets_dir, writable=True):
            prefix = f"RCLONE_CONFIG_{remote.upper()}_"
            write_env.update({
                prefix + key.upper(): value for key, value in options.items() if key != "_root"
            })
    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    children = []
    try:
        children.append(subprocess.Popen([sys.executable, "/app/holdings_broker.py"]))
        children.append(subprocess.Popen([
            "rclone", "serve", "webdav",
            "--config", "/dev/null",
            "--addr", os.environ.get("HOLDINGS_DAV_ADDR", "127.0.0.1:8315"),
            "--auth-proxy", "/app/provider_dav_auth.py", "--read-only",
            "--dir-cache-time", "30s", "--poll-interval", "0",
            "--vfs-cache-mode", "off", "--buffer-size", "0",
            "--vfs-read-chunk-size", "1M", "--vfs-read-chunk-size-limit", "4M",
            "--log-level", "ERROR",
        ], env=dav_env))
        if write_env is not None:
            children.append(subprocess.Popen([
                "rclone", "serve", "webdav",
                "--config", "/dev/null",
                "--addr", write_addr,
                "--auth-proxy", "/app/provider_dav_auth.py",
                "--dir-cache-time", "30s", "--poll-interval", "0",
                "--vfs-cache-mode", "off", "--buffer-size", "0",
                "--vfs-read-chunk-size", "1M", "--vfs-read-chunk-size-limit", "4M",
                "--log-level", "ERROR",
            ], env=write_env))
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
