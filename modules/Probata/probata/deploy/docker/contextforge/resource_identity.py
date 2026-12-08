"""Keep OAuth discovery identity consistent with the ingress-published MCP URL.

The proxy overwrites X-MCP-Resource for each declared alias. These helpers use
only a same-origin HTTPS value with a plain MCP path; they never change token
issuers, accepted audiences, authentication, or entity authorization.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import MappingProxyType
from urllib.parse import urlsplit, urlunsplit


RESOURCE_ALIASES = MappingProxyType(json.loads(Path(__file__).with_name("propria_resource_aliases.json").read_text(encoding="utf-8")))

# Explicit operator opt-in for TEAM endpoints that publish OAuth challenges
# and ingress aliases. Only their login-discovery documents are public.
# Server/tool/entity authorization and membership remain enforced separately.
TEAM_METADATA_DISCOVERY_IDS = frozenset(
    RESOURCE_ALIASES[alias]
    for alias in (
        "https://mcp.mitechconsult.com/agent-workers/mcp",
        "https://mcp.mitechconsult.com/storage-read/mcp",
        "https://mcp.mitechconsult.com/storage-write/mcp",
        "https://mcp.mitechconsult.com/surreal-cloud-db/mcp",
        "https://mcp.mitechconsult.com/surreal-agent-memory/mcp",
    )
)

# Think is owner-private. Only its pre-login OAuth metadata is discoverable.
THINK_PRIVATE_DISCOVERY_ID = RESOURCE_ALIASES["https://mcp.mitechconsult.com/think/mcp"]


def metadata_visibility_allowed(server_id: str, visibility: str) -> bool:
    """Allow public metadata and the explicitly approved minimal login documents.

    Server, tool, and entity authorization are enforced separately.
    Disabled and nonexistent servers are excluded by the caller.
    """
    return (
        visibility == "public"
        or (visibility == "team" and server_id in TEAM_METADATA_DISCOVERY_IDS)
        or (visibility == "private" and server_id == THINK_PRIVATE_DISCOVERY_ID)
    )


def public_resource_url(forwarded: str, public_base: str, fallback: str, server_id: str) -> str:
    """Select a well-formed same-origin ingress resource, otherwise retain fallback.

    Inputs are the proxy resource header, request public base, and the original
    canonical URL. No I/O or state mutation occurs. Use for discovery only,
    never as an access-token audience or issuer trust anchor.
    """
    if not forwarded or forwarded != forwarded.strip():
        return fallback
    # This allowlist is checked against the canonical Traefik declarations by tests.
    # An arbitrary header cannot select an unknown route or a different server.
    if RESOURCE_ALIASES.get(forwarded) != server_id:
        return fallback
    if any(ord(char) <= 32 or ord(char) >= 127 for char in forwarded):
        return fallback
    try:
        resource = urlsplit(forwarded)
        base = urlsplit(public_base)
        if resource.scheme != "https" or base.scheme != "https":
            return fallback
        if resource.username is not None or resource.password is not None:
            return fallback
        if resource.query or resource.fragment:
            return fallback
        if (resource.hostname, resource.port or 443) != (base.hostname, base.port or 443):
            return fallback
        path = resource.path
        if not re.fullmatch(r"/[A-Za-z0-9_./-]+", path):
            return fallback
        if "//" in path or any(part in {".", ".."} for part in path.split("/")):
            return fallback
        if not path.rstrip("/").endswith("/mcp"):
            return fallback
        prefix = base.path.rstrip("/")
        if prefix and not path.startswith(prefix + "/"):
            return fallback
    except (TypeError, ValueError):
        return fallback
    return forwarded


def public_resource_metadata_url(resource_url: str) -> str:
    """Insert the RFC 9728 well-known prefix before the validated resource path.

    Input must already have passed public_resource_url. Returns a discovery URL
    without querying a registry or modifying OAuth authorization settings.
    """
    resource = urlsplit(resource_url)
    path = "/.well-known/oauth-protected-resource" + resource.path.rstrip("/")
    return urlunsplit((resource.scheme, resource.netloc, path, "", ""))
