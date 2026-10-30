"""Compose health extension; requires Brain readiness whenever enabled."""
import json
import os
import urllib.request
from brain_start import enabled


def check():
    if enabled(os.environ):
        with urllib.request.urlopen("http://127.0.0.1:8091/ready", timeout=5) as response:
            result = json.load(response)
        if result.get("ready") is not True:
            raise RuntimeError("Brain is not ready")


if __name__ == "__main__":
    check()
