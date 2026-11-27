"""Workbench forward-auth headers and Logto machine Bearer tokens.

Byline: Claude Code · Opus 5.5 · 2026-11-11 (Keycloak replaces Authentik; owner 2026-11-09, cutover 2026-11-11)
Byline: Claude Code · Opus 5.5 · 2026-11-12 (Authentik Bearer path removed)

The fixture supplies a signing key to exercise JWT and ingress checks, including the mapping that retains
the existing Workbench machine principal and subject.
"""

from __future__ import annotations

import json
import time
from unittest.mock import patch

import jwt
import pytest
from app.config import Settings
from app.runtime import auth, machine_jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.middleware.base import BaseHTTPMiddleware

LOGTO_ISSUER = "https://login.example.com/oidc"
LOGTO_AUDIENCE = "https://workbench.example.com/api"
LOGTO_JWKS = "https://login.example.com/oidc/jwks"
LOGTO_APP_ID = "agent-app-id"
EXISTING_CLIENT_ID = "propria-agents"
EXISTING_SUBJECT = "5f0c6a1e-0000-4000-8000-000000000001"
SERVE_PEER = "100.72.169.40"
TRAEFIK_PEER = "10.201.8.1"
KID = "logto-kid"

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _jwks() -> dict:
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_KEY.public_key()))
    jwk.update({"kid": KID, "alg": "RS256", "use": "sig"})
    return {"keys": [jwk]}


def _token(key=_KEY, *, typ: str = "at+jwt", **overrides) -> str:
    now = int(time.time())
    claims = {
        "iss": LOGTO_ISSUER,
        "aud": LOGTO_AUDIENCE,
        "sub": LOGTO_APP_ID,
        "client_id": LOGTO_APP_ID,
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": KID, "typ": typ})


@pytest.fixture(autouse=True)
def _published_jwks():
    machine_jwt._jwks_client.cache_clear()
    with patch.object(jwt.PyJWKClient, "fetch_data", return_value=_jwks()):
        yield
    machine_jwt._jwks_client.cache_clear()


def _client(
    host: str,
    *,
    family: str = "oauth2-proxy",
    logto: bool = True,
    tailnet_bypass: bool = False,
) -> TestClient:
    configured = Settings(_env_file=None)
    values = {
        "trusted_auth_proxy_cidrs": f"{TRAEFIK_PEER}/32",
        "trusted_tailscale_serve_proxy_cidrs": f"{SERVE_PEER}/32",
        "tailnet_auth_bypass_enabled": tailnet_bypass,
        "trusted_proxy_identity": family,
        "logto_jwt_issuer": LOGTO_ISSUER if logto else "",
        "logto_jwt_jwks_url": LOGTO_JWKS,
        "logto_jwt_audience": LOGTO_AUDIENCE,
        "logto_jwt_client_principals": json.dumps(
            {LOGTO_APP_ID: {"client_id": EXISTING_CLIENT_ID, "subject": EXISTING_SUBJECT}}
        ),
    }
    for name, value in values.items():
        object.__setattr__(configured, name, value)

    app = FastAPI()

    async def isolated(request, call_next):
        with patch("app.runtime.auth.settings", configured):
            return await auth.authentication_middleware(request, call_next)

    app.add_middleware(BaseHTTPMiddleware, dispatch=isolated)

    @app.get("/principal")
    def principal(request: Request) -> dict[str, str]:
        return {"principal": request.state.principal, "subject_uid": request.state.subject_uid}

    return TestClient(app, client=(host, 50000))


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


OAUTH2_HEADERS = {
    "X-Auth-Request-User": "0d1f5c3a-1111-4222-8333-444455556666",
    "X-Auth-Request-Preferred-Username": "msalem85",
    "X-Auth-Request-Email": "matt@example.com",
}


# --- oauth2-proxy forward-auth headers -------------------------------------------------------------------------


def test_oauth2_proxy_headers_admit_keycloak_subject_on_traefik_door() -> None:
    response = _client(TRAEFIK_PEER).get("/principal", headers=OAUTH2_HEADERS)
    assert response.status_code == 200
    assert response.json() == {
        "principal": "msalem85",
        "subject_uid": "keycloak:0d1f5c3a-1111-4222-8333-444455556666",
    }


def test_oauth2_proxy_mode_ignores_authentik_headers() -> None:
    response = _client(TRAEFIK_PEER).get(
        "/principal", headers={"X-authentik-uid": "spoofed", "X-authentik-username": "attacker"}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Missing or invalid Keycloak identity"


def test_authentik_mode_ignores_oauth2_proxy_headers() -> None:
    response = _client(TRAEFIK_PEER, family="authentik").get("/principal", headers=OAUTH2_HEADERS)
    assert response.status_code == 403
    assert response.json()["detail"] == "Missing or invalid Authentik identity"


def test_authentik_mode_still_admits_authentik_headers() -> None:
    response = _client(TRAEFIK_PEER, family="authentik").get(
        "/principal", headers={"X-authentik-uid": "uid-1", "X-authentik-username": "msalem85"}
    )
    assert response.status_code == 200
    assert response.json() == {"principal": "msalem85", "subject_uid": "uid-1"}


def test_oauth2_proxy_headers_from_untrusted_peer_are_refused() -> None:
    response = _client("192.0.2.10").get("/principal", headers=OAUTH2_HEADERS)
    assert response.status_code == 403
    assert response.json()["detail"] == "Untrusted proxy"


def test_tailnet_caller_spoofed_identity_headers_are_ignored() -> None:
    # A direct tailnet peer is an internal caller (Matt 2026-11-24 21:19); its own identity claims are never honoured.
    response = _client("100.100.1.2").get("/principal", headers=OAUTH2_HEADERS)
    assert response.status_code == 200
    assert response.json() == {"principal": "tailnet:100.100.1.2", "subject_uid": "tailscale:100.100.1.2"}


@pytest.mark.parametrize(
    "headers",
    [
        {"X-Auth-Request-User": "sub-only"},
        {"X-Auth-Request-Preferred-Username": "name-only"},
        {"X-Auth-Request-User": "  ", "X-Auth-Request-Preferred-Username": "msalem85"},
        {"X-Auth-Request-User": "a" * 300, "X-Auth-Request-Preferred-Username": "msalem85"},
    ],
)
def test_incomplete_or_invalid_oauth2_proxy_identity_is_refused(headers: dict[str, str]) -> None:
    assert _client(TRAEFIK_PEER).get("/principal", headers=headers).status_code == 403


def test_unknown_header_family_fails_closed() -> None:
    response = _client(TRAEFIK_PEER, family="authelia").get("/principal", headers=OAUTH2_HEADERS)
    assert response.status_code == 403
    assert "TRUSTED_PROXY_IDENTITY" in response.json()["detail"]


def test_tailscale_serve_identity_is_unchanged() -> None:
    response = _client(SERVE_PEER, tailnet_bypass=True).get(
        "/principal", headers={"Tailscale-User-Login": "matt.salemnet@gmail.com"}
    )
    assert response.status_code == 200
    assert response.json() == {
        "principal": "matt.salemnet@gmail.com",
        "subject_uid": "tailscale:matt.salemnet@gmail.com",
    }


# --- Logto machine Bearer tokens -------------------------------------------------------------------------------


@pytest.mark.parametrize("peer", [SERVE_PEER, TRAEFIK_PEER])
def test_logto_machine_token_admits_existing_agent_on_both_doors(peer: str) -> None:
    response = _client(peer).get("/principal", headers=_bearer(_token()))
    assert response.status_code == 200
    assert response.json() == {
        "principal": f"keycloak-sa:{EXISTING_CLIENT_ID}",
        "subject_uid": f"keycloak-sa:{EXISTING_SUBJECT}",
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"client_id": "unenrolled-app", "sub": "unenrolled-app"},
        {"client_id": None},
        {"sub": "user-id-for-an-enrolled-client"},
        {"typ": "JWT"},
        {"aud": ["https://mcp.mitechconsult.com", "account"]},  # MCP audience only, not the Workbench's
        {"iss": "https://another-login.example.com/oidc"},
        {"exp": int(time.time()) - 120},
        {"sub": None},
    ],
)
def test_logto_token_failing_any_check_is_refused(overrides: dict) -> None:
    response = _client(SERVE_PEER).get("/principal", headers=_bearer(_token(**overrides)))
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid machine token"


def test_logto_token_signed_by_another_key_is_refused() -> None:
    assert _client(SERVE_PEER).get("/principal", headers=_bearer(_token(key=_OTHER_KEY))).status_code == 401


def test_bad_logto_token_does_not_fall_back_to_forward_auth_headers() -> None:
    headers = {**OAUTH2_HEADERS, **_bearer(_token(client_id="someone-else", sub="someone-else"))}
    assert _client(TRAEFIK_PEER).get("/principal", headers=headers).status_code == 401


def test_logto_token_from_untrusted_peer_is_not_accepted() -> None:
    response = _client("192.0.2.10").get("/principal", headers=_bearer(_token()))
    assert response.status_code == 403


def test_logto_path_off_when_unconfigured() -> None:
    # With the Bearer path off, the Bearer is ignored and forward-auth headers decide.
    response = _client(TRAEFIK_PEER, logto=False).get("/principal", headers={**OAUTH2_HEADERS, **_bearer(_token())})
    assert response.status_code == 200
    assert response.json()["subject_uid"].startswith("keycloak:0d1f5c3a")
