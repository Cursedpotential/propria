"""Verify Logto client-credentials access tokens presented by machine clients.

Byline: Claude Code · Opus 5.5 · 2026-09-28 (DF-30: machine clients)
Byline: Claude Code · Opus 5.5 · 2026-11-11 (Keycloak service-account tokens)
Byline: Claude Code · Opus 5.5 · 2026-11-12 (Authentik verifier removed with Authentik, owner "kill authentik")

A machine client requests a token for the Workbench API resource and presents it as ``Authorization: Bearer``.
The token must be signed by the configured issuer, have the Workbench audience, and identify an enrolled
Logto application. The configured application map preserves existing Workbench principals and subjects.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache

import jwt
from starlette.concurrency import run_in_threadpool

from app.config import Settings

_ALGORITHMS = ["RS256", "ES256", "ES384"]
_LEEWAY_SECONDS = 30
_MAX_TOKEN_LEN = 8192
_JWKS_CACHE_SECONDS = 300
_CLIENT_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,149}")


@dataclass(frozen=True)
class MachinePrincipal:
    username: str
    subject: str


@lru_cache(maxsize=4)
def _client_principals(value: str) -> dict[str, MachinePrincipal]:
    try:
        entries = json.loads(value)
    except ValueError:
        return {}
    if not isinstance(entries, dict):
        return {}

    principals = {}
    for app_id, entry in entries.items():
        if not _CLIENT_ID_RE.fullmatch(app_id) or not isinstance(entry, dict):
            return {}
        client_id = entry.get("client_id")
        subject = entry.get("subject")
        if not isinstance(client_id, str) or not _CLIENT_ID_RE.fullmatch(client_id):
            return {}
        if not isinstance(subject, str) or not subject.strip() or len(subject) > 256 or not subject.isprintable():
            return {}
        principals[app_id] = MachinePrincipal(username=client_id, subject=subject)
    return principals


@lru_cache(maxsize=4)
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(
        url,
        cache_jwk_set=True,
        lifespan=_JWKS_CACHE_SECONDS,
        timeout=5,
        headers={"Accept": "application/json", "User-Agent": "Propria-Platform-API/1.0"},
    )


def logto_jwt_enabled(settings: Settings) -> bool:
    """True when the Logto machine token verifier is configured."""
    return bool(
        settings.logto_jwt_issuer.strip()
        and settings.logto_jwt_jwks_url.strip()
        and settings.logto_jwt_audience.strip()
        and settings.logto_jwt_client_principals.strip()
    )


def _verify_logto(token: str, settings: Settings) -> MachinePrincipal | None:
    if not logto_jwt_enabled(settings) or not token or len(token) > _MAX_TOKEN_LEN:
        return None
    principals = _client_principals(settings.logto_jwt_client_principals)
    if not principals:
        return None
    try:
        if jwt.get_unverified_header(token).get("typ") != "at+jwt":
            return None
        signing_key = _jwks_client(settings.logto_jwt_jwks_url.strip()).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=_ALGORITHMS,
            audience=settings.logto_jwt_audience.strip(),
            issuer=settings.logto_jwt_issuer.strip(),
            leeway=_LEEWAY_SECONDS,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "client_id"]},
        )
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
    # Logto client-credentials tokens identify the application as their subject.
    client_id = claims.get("client_id")
    if not isinstance(client_id, str) or claims.get("sub") != client_id:
        return None
    return principals.get(client_id)


async def verify_logto_token(token: str, settings: Settings) -> MachinePrincipal | None:
    """Return the enrolled Workbench identity after verifying the Logto token off the event loop."""
    return await run_in_threadpool(_verify_logto, token, settings)
