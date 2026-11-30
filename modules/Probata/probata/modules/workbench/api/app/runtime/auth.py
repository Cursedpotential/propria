"""Inbound authentication for the operator Workbench behind Traefik forward-auth and Tailscale Serve.

Byline: Codex · GPT-5 · 2026-08-15
Byline: Codex · GPT-5 · 2026-08-29 (passwordless direct-tailnet owner access)
Byline: Codex · GPT-5 · 2026-08-29 (strict trusted-proxy + Authentik identity headers)
Byline: Claude Code · Opus 5.5 · 2026-09-28 (DF-30: Authentik service-account Bearer JWTs for machine clients)
Byline: Claude Code · Opus 5.5 · 2026-11-11 (Keycloak cutover: oauth2-proxy headers, Keycloak service-account tokens)
Byline: Claude Code · Opus 5.5 · 2026-11-12 (Authentik Bearer path removed with Authentik)
Byline: Claude Code · Opus 5.5 · 2026-11-24 (internal tailnet callers admitted without a login; Matt 21:19)
"""

from __future__ import annotations

import ipaddress
import json
import re
from email.header import decode_header
from collections.abc import Awaitable, Callable

from app.config import settings
from app.runtime.machine_jwt import logto_jwt_enabled, verify_logto_token
from fastapi import Request, Response
from fastapi.responses import JSONResponse

_AUTHENTIK_UID_HEADER = "x-authentik-uid"
_AUTHENTIK_USERNAME_HEADER = "x-authentik-username"
# oauth2-proxy (Logto OIDC) forward-auth response headers that Traefik copies onto the request. Traefik deletes
# any client-sent copy of each listed authResponseHeader before setting it, so these are the proxy's values.
_OAUTH2_PROXY_USER_HEADER = "x-auth-request-user"  # the identity provider `sub` (oauth2-proxy's default user claim)
_OAUTH2_PROXY_USERNAME_HEADER = "x-auth-request-preferred-username"
_TRAEFIK_CLIENT_IP_HEADER = "x-real-ip"
_TAILSCALE_LOGIN_HEADER = "tailscale-user-login"
_TAILSCALE_CAPABILITIES_HEADER = "tailscale-app-capabilities"
_AUTHORIZATION_HEADER = "authorization"
_MAX_CAPABILITIES_HEADER_LEN = 8192
_MAX_HEADER_VALUE_LEN = 256
_CTRL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def _client_ip(request: Request) -> str | None:
    """Return the socket peer IP. Forwarded headers are intentionally ignored."""
    if request.client is None:
        return None
    return request.client.host


def _ip_in_cidrs(ip_str: str, cidrs: list[ipaddress.IPv4Network | ipaddress.IPv6Network]) -> bool:
    """Check if an IP address is within any of the configured CIDR networks."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return any(ip in cidr for cidr in cidrs)


def _validate_identity_header(value: str | None) -> str | None:
    """Validate Authentik identity header: non-empty, no control chars, length limit."""
    if not value:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if len(stripped) > _MAX_HEADER_VALUE_LEN:
        return None
    if _CTRL_CHARS_RE.search(stripped):
        return None
    return stripped


def _tailscale_device_principal(value: str | None) -> str | None:
    """Read an explicit device grant supplied by Serve, never a client claim.

    Caller must first verify the socket peer is the exact Serve proxy. Serve
    strips incoming capability headers and builds this header from tailnet
    grants. The principal identifies the authorized device tag, not a human.
    """
    capability = settings.tailscale_device_capability.strip()
    if not capability or not value or len(value) > _MAX_CAPABILITIES_HEADER_LEN:
        return None
    try:
        parts = decode_header(value)
        decoded = "".join(
            part.decode(charset or "ascii", errors="strict") if isinstance(part, bytes) else part
            for part, charset in parts
        )
        if len(decoded) > _MAX_CAPABILITIES_HEADER_LEN:
            return None
        document = json.loads(decoded)
        grants = document.get(capability) if isinstance(document, dict) else None
        if not isinstance(grants, list):
            return None
        for grant in grants:
            if not isinstance(grant, dict) or grant.get("access") is not True:
                continue
            principal = grant.get("principal")
            if isinstance(principal, str) and re.fullmatch(r"tag:[a-z0-9][a-z0-9-]{0,62}", principal):
                return principal
    except (ValueError, UnicodeError, LookupError):
        return None
    return None


def _bearer_token(value: str | None) -> str | None:
    """Return the credential of an ``Authorization: Bearer`` header, else None."""
    if not value:
        return None
    scheme, _, credential = value.strip().partition(" ")
    if scheme.lower() != "bearer":
        return None
    return credential.strip() or None


def _on_machine_door(client_ip: str | None) -> bool:
    """True when the socket peer is the Serve door or the Traefik door."""
    if not client_ip:
        return False
    doors = settings.trusted_tailscale_serve_proxy_cidrs_parsed + settings.trusted_auth_proxy_cidrs_parsed
    return bool(doors) and _ip_in_cidrs(client_ip, doors)


async def authentication_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Authenticate every Workbench surface except the exact health path.

    1. /health is the only public exception.
    1b. Internal callers: a socket peer directly on the tailnet (TAILNET_AUTH_BYPASS_CIDRS, inside 100.64.0.0/10)
        is admitted as ``tailnet:<ip>`` with no login (Matt 2026-11-24 21:19: "Internal calls should not be gated
        like this"). Public traffic reaches this app only through Traefik, whose socket peer is a Docker-network
        address, so it still needs its forward-auth identity below.
    1a. On the Serve or Traefik door, a verified Logto machine token admits
        the existing principal and subject mapped to the enrolled application.
    2. Every other request must have socket peer inside explicitly configured
       trusted proxy CIDRs (fail-closed on empty/invalid config).
    3. Only after trusted peer verification, require the forward-auth identity
       headers of the configured family: oauth2-proxy's X-Auth-Request-User
       (identity provider ``sub``, stored as ``keycloak:<sub>``) and
       X-Auth-Request-Preferred-Username, or Authentik's X-authentik-uid and
       X-authentik-username. Both non-blank, no control chars.
    4. Store principal (username) and immutable subject UID in request.state.
    5. Reject untrusted non-tailnet peers, missing identity, blank
       identity, spoofed identity from untrusted peers. Ignore X-Forwarded-For.
    """
    if request.url.path == "/health":
        return await call_next(request)

    client_ip = _client_ip(request)

    # Machine clients (the devbox, agents): a Logto application's access
    # token. Accepted on either door, independent of the tailnet bypass flag,
    # and verified cryptographically. A Bearer that fails verification is
    # refused outright rather than falling through to a weaker identity path.
    bearer = _bearer_token(request.headers.get(_AUTHORIZATION_HEADER))
    if bearer and logto_jwt_enabled(settings) and _on_machine_door(client_ip):
        machine = await verify_logto_token(bearer, settings)
        if machine is None:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid machine token"},
                headers={"WWW-Authenticate": "Bearer"},
            )
        # Membership and review records already use this principal namespace.
        request.state.principal = f"keycloak-sa:{machine.username}"
        request.state.subject_uid = f"keycloak-sa:{machine.subject}"
        return await call_next(request)

    # Internal callers on the tailnet (agents, the devbox, other servers): the socket peer itself is a tailnet
    # address, never a proxy door, so no proxy stands between it and this app. Matt 2026-11-24 21:19:
    # "Internal calls should not be gated like this."
    tailnet = settings.tailnet_auth_bypass_cidrs_parsed
    if client_ip and tailnet and _ip_in_cidrs(client_ip, tailnet) and not _on_machine_door(client_ip):
        request.state.principal = f"tailnet:{client_ip}"
        request.state.subject_uid = f"tailscale:{client_ip}"
        return await call_next(request)

    # Tailscale Serve terminates the private svc:workbench HTTPS endpoint and
    # connects directly through the host-loopback port. It strips spoofed
    # identity headers before supplying Tailscale-User-Login. Trust that
    # header only from explicitly configured single-host proxy addresses.
    if settings.tailnet_auth_bypass_enabled:
        serve_cidrs = settings.trusted_tailscale_serve_proxy_cidrs_parsed
        login = _validate_identity_header(request.headers.get(_TAILSCALE_LOGIN_HEADER))
        if client_ip and serve_cidrs and _ip_in_cidrs(client_ip, serve_cidrs):
            if login:
                request.state.principal = login
                request.state.subject_uid = f"tailscale:{login}"
                return await call_next(request)
            device = _tailscale_device_principal(
                request.headers.get(_TAILSCALE_CAPABILITIES_HEADER)
            )
            if device:
                request.state.principal = device
                request.state.subject_uid = f"tailscale-device:{device}"
                return await call_next(request)

    # Trusted proxy CIDR check (fail-closed)
    trusted_cidrs = settings.trusted_auth_proxy_cidrs_parsed
    if not trusted_cidrs:
        return JSONResponse(
            status_code=403,
            content={"detail": "Authentication gateway not configured"},
        )

    if not client_ip or not _ip_in_cidrs(client_ip, trusted_cidrs):
        return JSONResponse(
            status_code=403,
            content={"detail": "Untrusted proxy"},
        )

    # Explicit owner-testing feature flag. X-Real-IP is consulted only after
    # the socket peer is proven to be the configured Traefik proxy. The
    # forwarded client must be inside the configured Tailscale subset.
    if settings.tailnet_auth_bypass_enabled:
        tailnet_cidrs = settings.tailnet_auth_bypass_cidrs_parsed
        forwarded_ip = _validate_identity_header(request.headers.get(_TRAEFIK_CLIENT_IP_HEADER))
        if tailnet_cidrs and forwarded_ip and _ip_in_cidrs(forwarded_ip, tailnet_cidrs):
            request.state.principal = "tailnet-owner"
            request.state.subject_uid = f"tailscale:{forwarded_ip}"
            return await call_next(request)

    # Forward-auth identity headers (case-insensitive via Starlette Headers).
    # Exactly one family is honoured, chosen by TRUSTED_PROXY_IDENTITY.
    family = settings.trusted_proxy_identity.strip().lower()
    if family == "oauth2-proxy":
        sub = _validate_identity_header(request.headers.get(_OAUTH2_PROXY_USER_HEADER))
        name = _validate_identity_header(request.headers.get(_OAUTH2_PROXY_USERNAME_HEADER))
        if not sub or not name:
            return JSONResponse(
                status_code=403,
                content={"detail": "Missing or invalid identity"},
            )
        request.state.principal = name
        request.state.subject_uid = f"keycloak:{sub}"
        return await call_next(request)
    if family != "authentik":
        return JSONResponse(
            status_code=403,
            content={"detail": "TRUSTED_PROXY_IDENTITY must be 'oauth2-proxy' or 'authentik'"},
        )

    uid = _validate_identity_header(request.headers.get(_AUTHENTIK_UID_HEADER))
    username = _validate_identity_header(request.headers.get(_AUTHENTIK_USERNAME_HEADER))

    if not uid or not username:
        return JSONResponse(
            status_code=403,
            content={"detail": "Missing or invalid Authentik identity"},
        )

    # Store principal and immutable subject UID
    request.state.principal = username
    request.state.subject_uid = uid

    return await call_next(request)
