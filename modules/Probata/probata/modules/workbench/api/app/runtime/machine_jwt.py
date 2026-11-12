"""Verify Keycloak service-account access tokens presented by machine clients and agents.

Byline: Claude Code · Opus 5.5 · 2026-09-28 (DF-30: machine clients)
Byline: Claude Code · Opus 5.5 · 2026-11-11 (Keycloak service-account tokens)
Byline: Claude Code · Opus 5.5 · 2026-11-12 (Authentik verifier removed with Authentik, owner "kill authentik")

A machine client (the devbox, an agent) uses a Keycloak confidential client with the client-credentials grant
and presents the access token as ``Authorization: Bearer <JWT>``. Accepted only with a valid signature from the
realm's JWKS (cached), the exact realm issuer, the Workbench-only audience, and an ``azp`` (the client ID) on
the allowlist. The allowlist is required because the realm accepts anonymous dynamic client registration: any
self-registered client can mint a signed token, but it cannot choose its client ID or add an audience mapper.
The path is off unless all four settings are configured; anything else is ``None`` (fail closed).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

import jwt
from starlette.concurrency import run_in_threadpool

from app.config import Settings

_ALGORITHMS = ["RS256", "ES256"]
_LEEWAY_SECONDS = 30
_MAX_TOKEN_LEN = 8192
_JWKS_CACHE_SECONDS = 300
_CLIENT_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,149}")


@dataclass(frozen=True)
class MachinePrincipal:
    username: str
    subject: str


def _csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


@lru_cache(maxsize=4)
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_jwk_set=True, lifespan=_JWKS_CACHE_SECONDS, timeout=5)


def keycloak_jwt_enabled(settings: Settings) -> bool:
    """True only when the Keycloak issuer, JWKS URL, audience and client allowlist are all set."""
    return bool(
        settings.keycloak_jwt_issuer.strip()
        and settings.keycloak_jwt_jwks_url.strip()
        and settings.keycloak_jwt_audience.strip()
        and _csv(settings.keycloak_jwt_allowed_clients)
    )


def _verify_keycloak(token: str, settings: Settings) -> MachinePrincipal | None:
    if not keycloak_jwt_enabled(settings) or not token or len(token) > _MAX_TOKEN_LEN:
        return None
    try:
        signing_key = _jwks_client(settings.keycloak_jwt_jwks_url.strip()).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=_ALGORITHMS,
            audience=settings.keycloak_jwt_audience.strip(),
            issuer=settings.keycloak_jwt_issuer.strip(),
            leeway=_LEEWAY_SECONDS,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "azp"]},
        )
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
    client_id = claims.get("azp")
    subject = claims.get("sub")
    if not isinstance(client_id, str) or client_id not in set(_csv(settings.keycloak_jwt_allowed_clients)):
        return None
    if not _CLIENT_ID_RE.fullmatch(client_id):
        return None
    if not isinstance(subject, str) or not subject or len(subject) > 256:
        return None
    return MachinePrincipal(username=client_id, subject=subject)


async def verify_keycloak_token(token: str, settings: Settings) -> MachinePrincipal | None:
    """Verify a Keycloak service-account access token off the event loop.

    Inputs: the raw Bearer credential and settings. Output: the principal (``username`` = the client ID from
    ``azp``, ``subject`` = the service-account user's ``sub``) or None when any check fails. Side effects: a
    cached JWKS fetch (a blocking HTTP call, hence the thread pool).
    """
    return await run_in_threadpool(_verify_keycloak, token, settings)
