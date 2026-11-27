"""Exercise patched ContextForge HTTP discovery without production data or credentials.

Run serve/probe inside a network-disabled, tmpfs-only VPS fixture container. The
probe translates only network destinations and declared ingress rewrites. It
follows the actual WWW-Authenticate URL and preserves the returned metadata for
the separate, byte-exact installed-client SDK validation fixture.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import asyncio
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import secrets
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from mcpgateway.propria_resource_identity import RESOURCE_ALIASES, TEAM_METADATA_DISCOVERY_IDS

ORIGIN = "https://mcp.mitechconsult.com"
LOCAL = "http://127.0.0.1:14445"
PREFIX = "/.well-known/oauth-protected-resource"
APPROVED_TEAM = "f990cae48500447d8e7339782ced64a2"
HIDDEN_IDS = ["1" * 32, "2" * 32, "3" * 32, "4" * 32]


def serve() -> None:
    """Start real ContextForge handlers over a disposable metadata-only SQLite file."""
    if os.environ.get("DATABASE_URL") != "sqlite:////tmp/oauth-metadata-fixture.db":
        raise SystemExit("Fixture database guard failed")
    # Satisfy settings validation without creating accounts or reusing any real secret.
    for name in ("PLATFORM_ADMIN_PASSWORD", "DEFAULT_USER_PASSWORD", "BASIC_AUTH_PASSWORD"):
        os.environ.setdefault(name, "Aa1!" + secrets.token_urlsafe(32))
    from mcpgateway.db import Base, Server, SessionLocal, engine
    from mcpgateway.services.server_service import ServerError, ServerNotFoundError, ServerService
    import uvicorn

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for server_id in set(RESOURCE_ALIASES.values()):
            db.add(Server(id=server_id, name="fixture-" + server_id, enabled=True,
                          visibility="team" if server_id in TEAM_METADATA_DISCOVERY_IDS else "public",
                          oauth_enabled=True, oauth_config={
                              "authorization_servers": ["https://id.int.mitechconsult.com/realms/propria"],
                              "resource": ORIGIN,
                              "scopes_supported": ["openid", "profile", "email", "offline_access"],
                              "client_secret": "fixture-marker-never-publish",
                          }))
        for server_id, visibility, enabled in [(HIDDEN_IDS[0], "team", True), (HIDDEN_IDS[1], "private", True), (HIDDEN_IDS[2], "public", False)]:
            db.add(Server(id=server_id, name="hidden-fixture", enabled=enabled, visibility=visibility,
                          oauth_enabled=True, oauth_config={"authorization_servers": ["https://id.int.mitechconsult.com/realms/propria"]}))
        db.commit()
        team = db.get(Server, APPROVED_TEAM)
        metadata = ServerService.get_oauth_protected_resource_metadata(None, db, APPROVED_TEAM, ORIGIN + "/agent-workers/mcp")
        assert set(metadata) == {"resource", "authorization_servers", "scopes_supported", "bearer_methods_supported"}
        assert "fixture-marker-never-publish" not in json.dumps(metadata)
        # These are uncommitted fixture changes: prove the opt-in cannot override
        # PRIVATE or disabled state, then restore the original TEAM fixture.
        for visibility, enabled, oauth_enabled in [("private", True, True), ("team", False, True), ("team", True, False)]:
            team.visibility, team.enabled, team.oauth_enabled = visibility, enabled, oauth_enabled
            try:
                ServerService.get_oauth_protected_resource_metadata(None, db, APPROVED_TEAM, ORIGIN + "/agent-workers/mcp")
            except (ServerNotFoundError, ServerError):
                pass
            else:
                raise AssertionError("Opt-in overrode a private/disabled guard")
        db.rollback()

    async def check_team_access():
        """Exercise the unchanged real visibility guard with isolated trusted principal contexts."""
        entity = Server(id=APPROVED_TEAM, visibility="team", team_id="fixture-team", owner_email="owner@example.invalid")
        member = await ServerService._check_server_access(None, None, entity, "member@example.invalid", ["fixture-team"])
        nonmember = await ServerService._check_server_access(None, None, entity, "other@example.invalid", ["other-team"])
        public_only = await ServerService._check_server_access(None, None, entity, "other@example.invalid", [])
        assert member is True and nonmember is False and public_only is False
        return {"member_allowed": member, "nonmember_denied": not nonmember, "public_only_denied": not public_only}

    policy = asyncio.run(check_team_access())
    policy.update({"minimal_metadata_keys_only": True, "listed_private_hidden": True, "listed_disabled_hidden": True,
                   "oauth_disabled_hidden": True,
                   "access_guard_sha256": hashlib.sha256(inspect.getsource(ServerService._check_server_access).encode()).hexdigest(),
                   "scope": "real handler guards with fixture principal contexts, not browser OAuth"})
    Path("/tmp/metadata-policy-proof.json").write_text(json.dumps(policy))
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
        if set(result["metadata"]) - {"resource", "authorization_servers", "scopes_supported", "bearer_methods_supported"}:
            result["error"] = "Unexpected metadata fields"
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
    for server_id in HIDDEN_IDS:
        endpoint = ORIGIN + PREFIX + "/servers/" + server_id + "/mcp"
        status, _, _ = fetch_external(endpoint)
        results.append({"endpoint": endpoint, "label": "hidden-metadata", "metadataHidden": status == 404, "status": status})
    print(json.dumps({"mode": "actual-patched-http-challenge-follow", "aliases": len(RESOURCE_ALIASES),
                      "canonicalPaths": len(canonical), "policyProof": json.loads(Path("/tmp/metadata-policy-proof.json").read_text()), "results": results}))
    if any(r.get("error") or r.get("rootUnchanged") is False or r.get("metadataHidden") is False for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    {"serve": serve, "probe": probe}[sys.argv[1]]()
