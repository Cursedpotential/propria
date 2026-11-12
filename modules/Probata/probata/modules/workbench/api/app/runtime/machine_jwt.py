"""Verify Authentik-issued access tokens presented by machine clients.

Byline: Claude Code · Opus 5.5 · 2026-09-28 (DF-30: Authentik service accounts for machines)
Byline: Claude Code · Opus 5.5 · 2026-11-11 (Keycloak service-account tokens beside the Authentik path)

A machine client (the devbox first) authenticates to Authentik with the
client-credentials grant, as an Authentik service account holding an app
password, and presents the access token as ``Authorization: Bearer <JWT>``.
The Workbench accepts it only when every check passes: signature against
Authentik's published JWKS (cached), exact issuer, audience, expiry, and
membership of an allowlisted group. Anything else is ``None`` (fail closed).
The JWT path is off unless all four settings are configured.

Keycloak (which replaces Authentik) is verified separately: an agent's
confidential client uses the client-credentials grant and presents its access
token. Accepted only with a valid signature from the realm's JWKS, the exact
realm issuer, the Workbench-only audience, and an ``azp`` (the client ID) on
the allowlist. The allowlist is required because the realm accepts anonymous
dynamic client registration: any self-registered client can mint a signed
token, but it cannot choose its client ID or add an audience mapper.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

import jwt
from app.config import Settings
from starlette.concurrency import run_in_threadpool

_ALGORITHMS = ["RS256", "ES256"]
_LEEWAY_SECONDS = 30
_MAX_TOKEN_LEN = 8192
_JWKS_CACHE_SECONDS = 300
_USERNAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,149}")


@dataclass(frozen=True)
class MachinePrincipal:
    username: str
    subject: str


def _csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def machine_jwt_enabled(settings: Settings) -> bool:
    """True only when issuer, audience, JWKS URL and allowed groups are all set."""
    return bool(
        _csv(settings.machine_jwt_issuers)
        and settings.machine_jwt_audience.strip()
        and settings.machine_jwt_jwks_url.strip()
        and _csv(settings.machine_jwt_allowed_groups)
    )


@lru_cache(maxsize=4)
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_jwk_set=True, lifespan=_JWKS_CACHE_SECONDS, timeout=5)


def _verify(token: str, settings: Settings) -> MachinePrincipal | None:
    if not machine_jwt_enabled(settings) or not token or len(token) > _MAX_TOKEN_LEN:
        return None
    try:
        signing_key = _jwks_client(settings.machine_jwt_jwks_url.strip()).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=_ALGORITHMS,
            audience=settings.machine_jwt_audience.strip(),
            issuer=_csv(settings.machine_jwt_issuers),
            leeway=_LEEWAY_SECONDS,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
    groups = claims.get("groups")
    if not isinstance(groups, list) or not set(_csv(settings.machine_jwt_allowed_groups)) & {
        group for group in groups if isinstance(group, str)
    }:
        return None
    username = claims.get("preferred_username")
    subject = claims.get("sub")
    if not isinstance(username, str) or not _USERNAME_RE.fullmatch(username):
        return None
    if not isinstance(subject, str) or not subject or len(subject) > 256:
        return None
    return MachinePrincipal(username=username, subject=subject)


async def verify_machine_token(token: str, settings: Settings) -> MachinePrincipal | None:
    """Verify off the event loop: a JWKS refresh is a blocking HTTP call."""
    return await run_in_threadpool(_verify, token, settings)


def keycloak_jwt_enabled(settings: Settings) -> bool:
    """True only when the Keycloak issuer, JWKS URL, audience and client allowlist are all set."""
    return bool(
        settings.keycloak_jwt_issuer.strip()
        and settings.keycloak_jwt_jwks_url.strip()
        and settings.keycloak_jwt_audience.strip()
        and _csv(settings.keycloak_jwt_allowed_clients)
    )


def token_issuer(token: str) -> str | None:
    """Read ``iss`` WITHOUT verifying, only to pick which verifier runs. Never trust the result by itself."""
    if not token or len(token) > _MAX_TOKEN_LEN:
        return None
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
    issuer = claims.get("iss") if isinstance(claims, dict) else None
    return issuer if isinstance(issuer, str) else None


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
    if not _USERNAME_RE.fullmatch(client_id):
        return None
    if not isinstance(subject, str) or not subject or len(subject) > 256:
        return None
    return MachinePrincipal(username=client_id, subject=subject)


async def verify_keycloak_token(token: str, settings: Settings) -> MachinePrincipal | None:
    """Verify a Keycloak service-account access token off the event loop.

    Inputs: the raw Bearer credential and settings. Output: the principal (``username`` = the client ID from
    ``azp``, ``subject`` = the service-account user's ``sub``) or None when any check fails. Side effects: a
    cached JWKS fetch. Pick this over :func:`verify_machine_token` when the token's issuer is the Keycloak realm.
    """
    return await run_in_threadpool(_verify_keycloak, token, settings)
