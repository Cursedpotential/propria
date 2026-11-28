"""Keep the native API and private protocol adapter in one managed service."""

import os
import signal
import subprocess
import sys
from threading import Event


def main():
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
        ]))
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
