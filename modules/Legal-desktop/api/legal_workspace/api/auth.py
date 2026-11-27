"""Authentication adapters for the private advocatio API.

Traefik protects the public UI through oauth2-proxy. The Next.js BFF signs
requests carrying a Logto portal ID token. The API validates the BFF signature
and the token's signature, issuer, audience and lifetime before routing. Direct
requests observed on the tailnet retain device-level access. Neither a tailnet
address nor the BFF request signature establishes a human review actor.

Byline: Codex · GPT-5 · 2026-09-12
Auth ordering amendment: Codex · GPT-6 · 2026-09-23
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from jwt import InvalidTokenError, PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError
from starlette.middleware.base import BaseHTTPMiddleware

from legal_workspace.config import Settings, get_settings

_TAILNET = ipaddress.ip_network("100.64.0.0/10")
_BFF_MAX_AGE_SECONDS = 30
_BFF_SIGNATURE_HEADERS = (
    "x-legal-bff-timestamp",
    "x-legal-bff-nonce",
    "x-legal-bff-signature",
)


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Minimal identity made available to request handlers and audit adapters."""

    subject: str
    username: str | None
    email: str | None
    groups: tuple[str, ...]
    source: str


class AuthenticationUnavailable(RuntimeError):
    """Raised when production authentication has not been configured."""


class AuthenticationDenied(ValueError):
    """Raised when supplied credentials do not satisfy the auth contract."""


class PrincipalAuthorizationDenied(PermissionError):
    """Raised when an authenticated identity is ineligible for an action."""


def require_human_review_actor(
    principal: AuthenticatedPrincipal,
    *,
    settings: Settings | None = None,
) -> str:
    """Return a stable audit actor only for an eligible verified human.

    Gateway, BFF, network/device, bypass, and agent identities authenticate a
    transport or service. They do not prove that a human adopted legal work.
    """

    current = settings or get_settings()
    eligible_roles = {
        item.strip()
        for item in current.oidc_review_roles.split(",")
        if item.strip()
    }
    if principal.source == "tailnet":
        raise PrincipalAuthorizationDenied(
            "Tailnet human attestation required for review; contact the ingress owner"
        )
    if principal.source != "logto":
        raise PrincipalAuthorizationDenied(
            "an eligible authenticated human must record the review verdict"
        )
    if not eligible_roles.intersection(principal.groups):
        raise PrincipalAuthorizationDenied(
            "authenticated human does not have an eligible review role"
        )
    subject = principal.subject.strip()
    if not subject:
        raise PrincipalAuthorizationDenied("authenticated human has no stable subject")
    return f"logto:{subject}"


def require_investigation_actor(principal: AuthenticatedPrincipal) -> str:
    """Authorize an explicit planning request under the existing portal trust lane.

    Dispatch does not adopt evidence, approve a draft, or execute work. Persist
    transport identities truthfully; they never become substantive review actors.
    """
    if principal.source not in {"logto", "signed-bff", "tailnet"}:
        raise PrincipalAuthorizationDenied(
            "An authenticated planning portal principal is required."
        )
    identity = f"{principal.source}:{principal.subject.strip()}"
    for value in (identity, principal.username or identity):
        if (
            not principal.subject.strip()
            or not 1 <= len(value) <= 200
            or re.search(r"[\x00-\x1f\x7f]", value)
        ):
            raise PrincipalAuthorizationDenied("Investigation actor identity is invalid.")
    return identity


class PortalIdentityVerifier:
    """Verify the ID token issued to the registered portal application."""

    def __init__(self, settings: Settings, *, jwks_client: PyJWKClient | None = None) -> None:
        if not settings.oidc_issuer:
            raise AuthenticationUnavailable("LEGAL_OIDC_ISSUER is required")
        if not settings.oidc_audience:
            raise AuthenticationUnavailable("LEGAL_OIDC_AUDIENCE is required")
        if not settings.oidc_jwks_url:
            raise AuthenticationUnavailable("LEGAL_OIDC_JWKS_URL is required")
        self._settings = settings
        self._jwks = jwks_client or _jwks_client(settings.oidc_jwks_url)

    def verify(self, token: str) -> AuthenticatedPrincipal:
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != self._settings.oidc_algorithm:
                raise AuthenticationDenied("unexpected portal ID token algorithm")
            signing_key = self._jwks.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=[self._settings.oidc_algorithm],
                audience=self._settings.oidc_audience,
                issuer=self._settings.oidc_issuer,
                leeway=self._settings.auth_clock_skew_seconds,
                options={
                    "require": ["aud", "exp", "iat", "iss", "sub"],
                    "verify_signature": True,
                    "verify_aud": True,
                    "strict_aud": True,
                    "verify_exp": True,
                    "verify_iat": True,
                    "verify_iss": True,
                },
            )
        except AuthenticationDenied:
            raise
        except PyJWKClientConnectionError as exc:
            raise AuthenticationUnavailable("portal signing keys are unavailable") from exc
        except (InvalidTokenError, PyJWKClientError, ValueError, TypeError) as exc:
            raise AuthenticationDenied("invalid portal ID token") from exc

        roles = _claim_values(claims.get("roles"))
        allowed = {
            item.strip()
            for item in self._settings.oidc_allowed_roles.split(",")
            if item.strip()
        }
        if allowed and not allowed.intersection(roles):
            raise AuthenticationDenied("user does not have an allowed portal role")

        subject = str(claims.get("sub") or "").strip()
        if not subject:
            raise AuthenticationDenied("portal token has no subject")
        username = _optional_claim(claims, "preferred_username") or _optional_claim(claims, "username")
        return AuthenticatedPrincipal(
            subject=subject,
            username=username,
            email=_optional_claim(claims, "email"),
            groups=tuple(roles),
            source="logto",
        )


@lru_cache(maxsize=8)
def _jwks_client(url: str) -> PyJWKClient:
    """Reuse the issuer's bounded JWKS cache across requests."""

    return PyJWKClient(url, lifespan=300, timeout=5)


def _optional_claim(claims: dict[str, Any], name: str) -> str | None:
    value = claims.get(name)
    return str(value) if value is not None else None


def _claim_values(value: object) -> list[str]:
    if isinstance(value, str):
        return [item for item in value.split("|") if item]
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    return []


def _direct_tailnet_client(request: Request) -> bool:
    """Use the socket peer only; forwarded headers are attacker-controlled here."""

    if request.client is None:
        return False
    try:
        return ipaddress.ip_address(request.client.host) in _TAILNET
    except ValueError:
        return False


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, separator, credentials = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not credentials.strip():
        return None
    return credentials.strip()


def _is_mcp_gateway_token(token: str, settings: Settings) -> bool:
    """Service credential ContextForge presents to the /mcp face. Off when unset."""
    secret = settings.mcp_gateway_token
    if len(secret.encode()) < 32:
        return False
    return hmac.compare_digest(token.encode(), secret.encode())


def _canonical_bff_message(
    request: Request, timestamp: str, nonce: str, body: bytes, identity_token: str | None
) -> bytes:
    # Sign the path as sent on the wire: the web bridge percent-encodes each
    # segment (":" becomes "%3A"), and request.url.path is already decoded, so
    # every colon route (/v1/documents:convert, /v1/bates:stamp) failed to verify.
    raw_path = request.scope.get("raw_path")
    target = raw_path.decode("ascii") if raw_path else request.url.path
    if request.url.query:
        target = f"{target}?{request.url.query}"
    body_hash = hashlib.sha256(body).hexdigest()
    message = f"{timestamp}\n{nonce}\n{request.method.upper()}\n{target}\n{body_hash}"
    if identity_token is not None:
        message += "\n" + hashlib.sha256(identity_token.encode()).hexdigest()
    return message.encode()


async def _verify_bff_signature(
    request: Request, settings: Settings, identity_token: str | None = None
) -> bool:
    timestamp = request.headers.get("x-legal-bff-timestamp", "")
    nonce = request.headers.get("x-legal-bff-nonce", "")
    supplied = request.headers.get("x-legal-bff-signature", "")
    secret = settings.legal_bff_signing_secret
    if not timestamp or not nonce or not supplied:
        return False
    if len(secret.encode()) < 32:
        raise AuthenticationUnavailable("LEGAL_BFF_SIGNING_SECRET must be at least 32 bytes")
    try:
        issued_at = int(timestamp)
    except ValueError:
        return False
    if abs(int(time.time()) - issued_at) > _BFF_MAX_AGE_SECONDS:
        return False
    body = await request.body()
    expected = hmac.new(
        secret.encode(),
        _canonical_bff_message(request, timestamp, nonce, body, identity_token),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(supplied, expected)


class LegalWorkspaceAuthMiddleware(BaseHTTPMiddleware):
    """Apply the two-lane ingress contract at the private API boundary."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.url.path == "/health":
            return await call_next(request)

        # Collabora callbacks carry a document-scoped capability.
        # Validate before all transport/test bypasses, only on the exact WOPI surface.
        wopi = re.fullmatch(r"/wopi/files/([^/]+)(?:/contents)?", request.url.path)
        if wopi:
            from legal_workspace.api.office_routes import editor, token_for
            from legal_workspace.services.office_editor import OfficeError

            try:
                session = editor().authorize(wopi.group(1), token_for(request))
            except OfficeError:
                return JSONResponse(status_code=401, content={"detail": "Invalid editor session"},
                                    headers={"Cache-Control": "no-store"})
            request.state.auth = AuthenticatedPrincipal(
                subject=session["actor"], username=None, email=None,
                groups=(), source="office-session",
            )
            return await call_next(request)

        settings = get_settings()
        if settings.bypass_auth:
            request.state.auth = AuthenticatedPrincipal(
                subject="test-bypass",
                username=None,
                email=None,
                groups=(),
                source="explicit-test-bypass",
            )
            return await call_next(request)

        try:
            # Check presented credentials before allowing device-level access.
            authorization = request.headers.get("authorization")
            signed_bff = any(name in request.headers for name in _BFF_SIGNATURE_HEADERS)
            if authorization is not None:
                token = _bearer_token(authorization)
                if token is None:
                    raise AuthenticationDenied("invalid authorization header")
                if not signed_bff and _is_mcp_gateway_token(token, settings):
                    request.state.auth = AuthenticatedPrincipal(
                        subject="contextforge-gateway",
                        username=None,
                        email=None,
                        groups=(),
                        source="mcp-gateway",
                    )
                else:
                    if not await _verify_bff_signature(request, settings, token):
                        raise AuthenticationDenied("invalid BFF signature")
                    request.state.auth = PortalIdentityVerifier(settings).verify(token)
                return await call_next(request)

            if signed_bff:
                if not await _verify_bff_signature(request, settings):
                    raise AuthenticationDenied("invalid BFF signature")
                request.state.auth = AuthenticatedPrincipal(
                    subject="legal-web-bff",
                    username=None,
                    email=None,
                    groups=(),
                    source="signed-bff",
                )
                return await call_next(request)

            if settings.tailnet_owner_access and _direct_tailnet_client(request):
                request.state.auth = AuthenticatedPrincipal(
                    subject="tailnet-device",
                    username=None,
                    email=None,
                    groups=(),
                    source="tailnet",
                )
                return await call_next(request)
            raise AuthenticationDenied("authentication required")
        except AuthenticationUnavailable as exc:
            return JSONResponse(status_code=503, content={"detail": str(exc)})
        except AuthenticationDenied:
            return JSONResponse(
                status_code=401,
                content={"detail": "Valid Legal Workspace identity required"},
                headers={"WWW-Authenticate": 'Bearer realm="advocatio"'},
            )
