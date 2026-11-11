"""Compose health extension; requires Brain readiness whenever enabled."""
import json
import os
import urllib.request
from brain_start import enabled


def check():
    """Raise unless the enabled Brain answers /ready with ready=true on loopback (BRAIN_LISTEN_PORT, default 8091)."""
    if enabled(os.environ):
        port = os.environ.get("BRAIN_LISTEN_PORT", "8091")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=5) as response:
            result = json.load(response)
        if result.get("ready") is not True:
            raise RuntimeError("Brain is not ready")


if __name__ == "__main__":
    check()
