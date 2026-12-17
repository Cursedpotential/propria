"""Run with Python 3 on a tailnet host. No credentials or writes.

Check DNS, trusted TLS, HTTP routing and anonymous access, including the
resource in each OAuth challenge. This does not certify signed-in operations.
The list is the reviewed inventory from TASK-293, independent of DNS records.
"""

import json
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

HETZNER = "100.77.129.19"
LINODE = "100.124.0.81"
OVH = "100.72.169.40"
EDGE = "5.222.78.62"
ISSUER = "https://login.mitechconsult.com/oidc"
PUBLIC_MCP = (
    "agent-workers coolify dev-docs docstore holdings-personal search seafile "
    "propria-surreal-db storage-read storage-write surreal-agent-memory surreal-cloud-db surrealdb think"
).split()
PRIVATE_MCP = (
    "custom-runtime file-toolkit holdings-read holdings-write people-discovery propria-surreal-db"
).split()
PRIVATE = {
    "contextforge": (HETZNER, "/health", {200}),
    "contextforge-ui": (HETZNER, "/", {301, 302, 307, 308}),
    "coolify": (HETZNER, "/login", {200}),
    "logto": (HETZNER, "/console", {200}),
    "dawarich": (LINODE, "/users/sign_in", {200}),
    "devbox": (LINODE, "/a2a/", {401}),
    "docstore-api": (LINODE, "/health", {200}),
    "filestash": (HETZNER, "/oauth2/auth", {401}),
    "holdings": (LINODE, "/", {401}),
    "legal-api": (LINODE, "/health", {200}),
    "litellm": (LINODE, "/v1/models", {401}),
    "opencode": (LINODE, "/global/health", {401}),
    "seafile": (HETZNER, "/api2/ping/", {200}),
    "spacedrive": (LINODE, "/oauth2/auth", {401}),
    "surreal": (LINODE, "/version", {200}),
    "surreal-docs": (LINODE, "/version", {200}),
    "surreal-intake": (LINODE, "/version", {200}),
    "unity-catalog": (LINODE, "/api/2.1/unity-catalog/catalogs", {200}),
    "workbench": (LINODE, "/health", {200}),
    # The two VPS probes are outside the workstation's owner allowlist.
    "legal": (OVH, "/", {403}),
    "temporal": (OVH, "/api/v1/namespaces", {200}),
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(url, address, post=False):
    if set(socket.gethostbyname_ex(urlsplit(url).hostname)[2]) != {address}:
        raise ValueError("unexpected DNS answer")
    req = Request(url, data=b"{}" if post else None, headers={"Content-Type": "application/json"})
    try:
        response = build_opener(NoRedirect).open(req, timeout=12)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, response.headers, response.read(65536)


def check(name):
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
        status, _, _ = fetch(f"https://contextforge.int.mitechconsult.com/{name}/mcp", HETZNER)
        return status == 401, f"private MCP HTTP {status}"
    if name == "litellm-public":
        status, headers, _ = fetch("https://litellm.mitechconsult.com/ui/", EDGE)
        return status == 302 and headers.get("Location", "").startswith(ISSUER + "/auth?"), f"HTTP {status}"
    name = name.removesuffix(".int")
    address, path, expected = PRIVATE[name]
    status, _, body = fetch(f"https://{name}.int.mitechconsult.com{path}", address, name == "devbox")
    valid = status in expected
    if name.startswith("surreal"):
        valid = valid and body.startswith(b"surrealdb-")
    if name == "seafile":
        valid = valid and body.strip() == b'"pong"'
    return valid, f"private HTTP {status}"


def inspect_route(name):
    try:
        ok, detail = check(name)
    except Exception as exc:
        ok, detail = False, type(exc).__name__
    return ok, f"{'PASS' if ok else 'FAIL'} {name} {detail}"


if __name__ == "__main__":
    names = [*PUBLIC_MCP, *("private/" + key for key in PRIVATE_MCP), *(key + ".int" for key in PRIVATE), "litellm-public"]
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(inspect_route, names))
    for _, message in results:
        print(message)
    print(f"{sum(ok for ok, _ in results)}/{len(results)} route checks passed")
    sys.exit(int(any(not ok for ok, _ in results)))
