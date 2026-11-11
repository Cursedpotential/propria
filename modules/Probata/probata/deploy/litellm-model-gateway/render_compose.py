"""Check or apply the tracked LiteLLM model-gateway config against the live Coolify service.

The Coolify service `litellm-model-gateway` (uuid rikoni2ph5wcyv4zfedj0yve, ovh-app) carries its whole
LiteLLM config inside the service's raw compose as one gzip+base64 string, which the container's
entrypoint decodes to /tmp/propria-litellm.yaml. `config.json` beside this script is the tracked source
of that string. Usage:

    python render_compose.py check   # live decoded config sha256 vs config.json
    python render_compose.py apply   # write config.json into the live compose (redeploy separately)

The Coolify API token is read from the Coolify CLI config (context `propria`) and never printed.
Byline: Claude Code · Opus 5.5 · 2026-11-11
"""
import base64
import gzip
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

SERVICE_UUID = "rikoni2ph5wcyv4zfedj0yve"
CONFIG = Path(__file__).with_name("config.json")
PAYLOAD = re.compile(r'b64decode\("([A-Za-z0-9+/=]+)"\)')


def coolify_api():
    """Return (base_url, token) for the Coolify CLI context `propria`; the token is never printed."""
    path = Path(os.environ.get("APPDATA", "")) / "coolify" / "config.json"
    instances = json.loads(path.read_text())["instances"]
    context = next(item for item in instances if item["name"] == "propria")
    return context["fqdn"].rstrip("/"), context["token"]


def request(method, body=None):
    """Call the Coolify service endpoint and return the parsed JSON response."""
    base, token = coolify_api()
    data = None if body is None else json.dumps(body).encode()
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json", "Content-Type": "application/json"}
    req = urllib.request.Request(f"{base}/api/v1/services/{SERVICE_UUID}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def decode(compose_raw):
    """Return the config bytes embedded in a raw compose string; raise if there is not exactly one payload."""
    found = PAYLOAD.findall(compose_raw)
    if len(found) != 1:
        raise ValueError(f"expected one embedded config payload, found {len(found)}")
    return gzip.decompress(base64.b64decode(found[0]))


def embed(config_bytes, compose_raw):
    """Return compose_raw with its embedded payload replaced by config_bytes (gzip with mtime 0, base64)."""
    json.loads(config_bytes)  # refuse a config that is not valid JSON
    payload = base64.b64encode(gzip.compress(config_bytes, mtime=0)).decode()
    decode(compose_raw)
    return PAYLOAD.sub(lambda _: f'b64decode("{payload}")', compose_raw)


def main(argv):
    """Run `check` or `apply`; print hashes and sizes only, never config values or credentials."""
    mode = argv[1] if len(argv) > 1 else "check"
    tracked = CONFIG.read_bytes()
    live_raw = request("GET")["docker_compose_raw"]
    live = decode(live_raw)
    print(json.dumps({"tracked_sha256": hashlib.sha256(tracked).hexdigest(), "tracked_bytes": len(tracked),
                      "live_sha256": hashlib.sha256(live).hexdigest(), "live_bytes": len(live),
                      "same": live == tracked}))
    if mode == "apply" and live != tracked:
        new_raw = embed(tracked, live_raw)
        request("PATCH", {"docker_compose_raw": base64.b64encode(new_raw.encode()).decode()})
        after = decode(request("GET")["docker_compose_raw"])
        print(json.dumps({"applied_sha256": hashlib.sha256(after).hexdigest(), "matches_tracked": after == tracked}))
        return 0 if after == tracked else 1
    return 0 if mode == "check" or live == tracked else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
