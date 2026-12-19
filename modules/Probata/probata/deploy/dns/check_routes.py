"""Run with Python 3 on a tailnet host. No credentials or writes.

Check DNS, trusted TLS, HTTP routing and anonymous access, including the
resource in each OAuth challenge. This does not certify signed-in operations.
The list is the reviewed inventory from TASK-293, independent of DNS records.

Route targets (Tailscale service identities + paths + expected statuses) are
loaded from a runtime config JSON: ROUTE_TARGETS_CONFIG env var, defaulting to
deploy/dns/route-targets.json next to this file. No physical 100.x tailnet
address is hardcoded here. EDGE (5.222.78.62) is kept only for public MCP
discovery checks, which target the public edge.
"""

from __future__ import annotations

import json
import os
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
DEFAULT_CONFIG = HERE / "route-targets.json"

EDGE = "5.222.78.62"
ISSUER = "https://login.mitechconsult.com/oidc"
PUBLIC_MCP = (
    "agent-workers coolify dev-docs docstore holdings-personal search seafile "
    "propria-surreal-db storage-read storage-write surreal-agent-memory surreal-cloud-db surrealdb think"
).split()
PRIVATE_MCP = (
    "custom-runtime file-toolkit holdings-read holdings-write people-discovery propria-surreal-db"
).split()


def load_targets(config_path: Path | None = None) -> dict[str, tuple[str, str, tuple[int, ...]]]:
    """Load route targets from the runtime config JSON.

    Each private entry maps a service name to
    (tailscale_service_identity, path, expected_statuses). Falls back to the
    checked-in route-targets.json unless ROUTE_TARGETS_CONFIG is set.
    """
    path = Path(config_path) if config_path else Path(
        os.environ.get("ROUTE_TARGETS_CONFIG", DEFAULT_CONFIG)
    )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"check_routes: cannot load route config {path}: {exc}")
    targets: dict[str, tuple[str, str, tuple[int, ...]]] = {}
    for name, entry in (data.get("private") or {}).items():
        tsnet_name, http_path, expected = entry
        targets[name] = (tsnet_name, http_path, tuple(int(status) for status in expected))
    return targets


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(url: str, address: str | None = None, post: bool = False):
    """Open url; when address is given, assert the OS resolution matches it.

    Private services drop the address parameter and resolve via the OS resolver
    (tailnet hosts resolve *.ts.net and *.int.mitechconsult.com through
    Tailscale DNS / CoreDNS). Public MCP discovery still pins EDGE.
    """
    if address is not None:
        if set(socket.gethostbyname_ex(urlsplit(url).hostname)[2]) != {address}:
            raise ValueError("unexpected DNS answer")
    req = Request(url, data=b"{}" if post else None, headers={"Content-Type": "application/json"})
    try:
        response = build_opener(NoRedirect).open(req, timeout=12)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, response.headers, response.read(65536)


def check(name: str, targets: dict[str, tuple[str, str, tuple[int, ...]]]):
    if name in PUBLIC_MCP:
        base = f"https://{name}.mcp.mitechconsult.com"
        resource = base + "/mcp"
        metadata = base + "/.well-known/oauth-protected-resource/mcp"
        status, headers, _ = fetch(resource, EDGE)
        if status != 401 or f'resource_metadata="{metadata}"' not in headers.get("WWW-Authenticate", ""):
            return False, f"challenge HTTP {status}"
        status, _, body = fetch(metadata, EDGE)
        data = json.loads(body)
        matched = data.get("resource") == resource and data.get("authorization_servers") == [ISSUER]
        return status == 200 and matched, f"metadata HTTP {status}, resource match {matched}"
    if name.startswith("private/"):
        name = name.removeprefix("private/")
        status, _, _ = fetch(f"https://contextforge.int.mitechconsult.com/{name}/mcp")
        return status == 401, f"private MCP HTTP {status}"
    if name == "litellm-public":
        status, headers, _ = fetch("https://litellm.mitechconsult.com/ui/", EDGE)
        return status == 302 and headers.get("Location", "").startswith(ISSUER + "/auth?"), f"HTTP {status}"
    name = name.removesuffix(".int")
    tsnet_name, path, expected = targets[name]
    status, _, body = fetch(f"https://{tsnet_name}{path}", post=name == "devbox")
    valid = status in expected
    if name.startswith("surreal"):
        valid = valid and body.startswith(b"surrealdb-")
    if name == "seafile":
        valid = valid and body.strip() == b'"pong"'
    return valid, f"private HTTP {status}"


def inspect_route(name: str, targets):
    try:
        ok, detail = check(name, targets)
    except Exception as exc:
        ok, detail = False, type(exc).__name__
    return ok, f"{'PASS' if ok else 'FAIL'} {name} {detail}"


if __name__ == "__main__":
    targets = load_targets()
    names = [*PUBLIC_MCP, *("private/" + key for key in PRIVATE_MCP), *(key + ".int" for key in targets), "litellm-public"]
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda n: inspect_route(n, targets), names))
    for _, message in results:
        print(message)
    print(f"{sum(ok for ok, _ in results)}/{len(results)} route checks passed")
    sys.exit(int(any(not ok for ok, _ in results)))
