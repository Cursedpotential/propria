"""Exercise patched ContextForge HTTP discovery without production data or credentials.

Run serve/probe inside a network-disabled, tmpfs-only VPS fixture container. The
probe translates only network destinations and declared ingress rewrites. It
follows the actual WWW-Authenticate URL and preserves the returned metadata for
the separate, byte-exact installed-client SDK validation fixture.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from mcpgateway.propria_resource_identity import RESOURCE_ALIASES

ORIGIN = "https://mcp.mitechconsult.com"
LOCAL = "http://127.0.0.1:14445"
PREFIX = "/.well-known/oauth-protected-resource"


def serve() -> None:
    """Start real ContextForge handlers over a disposable metadata-only SQLite file."""
    if os.environ.get("DATABASE_URL") != "sqlite:////tmp/oauth-metadata-fixture.db":
        raise SystemExit("Fixture database guard failed")
    # Satisfy settings validation without creating accounts or reusing any real secret.
    for name in ("PLATFORM_ADMIN_PASSWORD", "DEFAULT_USER_PASSWORD", "BASIC_AUTH_PASSWORD"):
        os.environ.setdefault(name, "Aa1!" + secrets.token_urlsafe(32))
    from mcpgateway.db import Base, Server, SessionLocal, engine
    import uvicorn

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for server_id in set(RESOURCE_ALIASES.values()):
            db.add(Server(id=server_id, name="fixture-" + server_id, enabled=True, visibility="public",
                          oauth_enabled=True, oauth_config={
                              "authorization_servers": ["https://id.int.mitechconsult.com/realms/propria"],
                              "resource": ORIGIN,
                              "scopes_supported": ["openid", "profile", "email", "offline_access"],
                          }))
        db.commit()
    # No application lifecycle jobs, default users, or upstream connection jobs.
    # Only real unauthenticated auth middleware and metadata routes are exercised.
    uvicorn.run("mcpgateway.main:app", host="127.0.0.1", port=14445, lifespan="off", access_log=False)


def fetch_external(url: str, forged: str | None = None) -> tuple[int, dict[str, str], bytes]:
    """Route a public URL to the fixture using the exact declared alias rewrite."""
    parsed = urlsplit(url)
    path = parsed.path
    headers = {"Host": parsed.netloc, "X-Forwarded-Proto": "https", "Accept": "application/json, text/event-stream"}
    if forged is not None:
        headers["X-MCP-Resource"] = forged
    if url in RESOURCE_ALIASES:
        path = "/servers/" + RESOURCE_ALIASES[url] + "/mcp"
        headers["X-MCP-Resource"] = url  # ingress overwrites the caller's value
    elif path.startswith(PREFIX):
        candidate = "https://" + parsed.netloc + path[len(PREFIX):]
        if candidate in RESOURCE_ALIASES:
            path = PREFIX + "/servers/" + RESOURCE_ALIASES[candidate] + "/mcp"
            headers["X-MCP-Resource"] = candidate
    request = urllib.request.Request(LOCAL + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()


def probe_case(case: tuple[str, str | None, str]) -> dict:
    """Follow one actual 401 challenge; do not substitute an expected metadata URL."""
    endpoint, forged, label = case
    status, headers, _ = fetch_external(endpoint, forged)
    challenge = next((v for k, v in headers.items() if k.lower() == "www-authenticate"), "")
    result = {"endpoint": endpoint, "status": status, "label": label, "actualChallenge": challenge}
    match = re.search(r'resource_metadata="([^"]+)"', challenge)
    if endpoint == ORIGIN + "/mcp":
        result["rootUnchanged"] = status == 401 and match is None
        return result
    if status != 401 or not match:
        result["error"] = "Expected actual 401 resource_metadata challenge"
        return result
    metadata_url = match[1]
    metadata_status, _, body = fetch_external(metadata_url)
    result.update({"actualMetadataUrl": metadata_url, "metadataStatus": metadata_status})
    if metadata_status != 200:
        result["error"] = "Advertised metadata endpoint failed"
    else:
        result["metadata"] = json.loads(body)
    return result


def probe() -> None:
    """Probe aliases, direct URLs, root, concurrency, and forged headers over real HTTP."""
    canonical = [ORIGIN + "/servers/" + sid + "/mcp" for sid in sorted(set(RESOURCE_ALIASES.values()))]
    cases = [(url, None, "normal") for url in list(RESOURCE_ALIASES) + canonical]
    think = ORIGIN + "/think/mcp"
    surreal = ORIGIN + "/surrealdb/mcp"
    direct = ORIGIN + "/servers/" + RESOURCE_ALIASES[think] + "/mcp"
    for round_number in range(3):
        cases.extend((url, None, "interleaved-" + str(round_number)) for url in [think, surreal, direct, ORIGIN + "/mcp"])
    for endpoint in [think, direct]:
        cases.extend((endpoint, forged, "forged") for forged in ["https://attacker.invalid/mcp", ORIGIN + "/unknown/mcp", surreal])
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(probe_case, cases))
    print(json.dumps({"mode": "actual-patched-http-challenge-follow", "aliases": len(RESOURCE_ALIASES),
                      "canonicalPaths": len(canonical), "results": results}))
    if any(r.get("error") or r.get("rootUnchanged") is False for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    {"serve": serve, "probe": probe}[sys.argv[1]]()
