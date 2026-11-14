"""Resolve the existing canonical platform connection without adopting legacy database names.

Working context and derived records belong in propria.platform. Container Studio,
Brain, discovery, Docstore and evidence keep their existing independent scopes.
Existing transport/credential mounts may be reused; old intake.context coordinates
never redirect a new platform write.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


@dataclass(frozen=True)
class PlatformConnection:
    """Pin the canonical database and explicit authentication level, excluding secrets from repr."""

    endpoint: str
    username: str
    password: str = field(repr=False)
    auth_level: str = "database"
    namespace: str = "propria"
    database: str = "platform"

    def signin(self) -> dict:
        """Build the provider login at its actual scope; no namespace/database is created."""
        result = {"username": self.username, "password": self.password}
        if self.auth_level in {"namespace", "database"}:
            result["namespace"] = self.namespace
        if self.auth_level == "database":
            result["database"] = self.database
        return result


def platform_connection() -> PlatformConnection:
    """Resolve explicit platform settings, then existing search or workspace credential mounts.

    Inputs: server-owned environment only. Output: propria.platform connection.
    Effects: bounded mounted-secret read. Credentials still need permission in the
    canonical database; a legacy account is never treated as permission to create it.
    """
    env = os.environ
    if env.get("PROPRIA_PLATFORM_SURREAL_URL"):
        endpoint, user, password, auth = (
            "PROPRIA_PLATFORM_SURREAL_URL",
            "PROPRIA_PLATFORM_SURREAL_USER",
            "PROPRIA_PLATFORM_SURREAL_PASSWORD",
            "PROPRIA_PLATFORM_SURREAL_AUTH_LEVEL",
        )
        default_auth = "database"
    elif env.get("SEARCH_SURREAL_URL"):
        endpoint, user, password, auth = (
            "SEARCH_SURREAL_URL",
            "SEARCH_SURREAL_USER",
            "SEARCH_SURREAL_PASSWORD",
            "SEARCH_SURREAL_AUTH_LEVEL",
        )
        if not env.get(password) and not env.get(password + "_FILE"):
            password = "SEARCH_SURREAL_PASS"
        default_auth = "root"
    else:
        endpoint, user, password, auth = (
            "PROPRIA_WORKSPACE_ENDPOINT",
            "PROPRIA_WORKSPACE_USERNAME",
            "PROPRIA_WORKSPACE_PASSWORD",
            "PROPRIA_WORKSPACE_AUTH_LEVEL",
        )
        default_auth = "database"
    parsed = urlsplit(env.get(endpoint, "").strip())
    if (
        parsed.scheme not in {"http", "https", "ws", "wss"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError(
            f"Set {endpoint} to the existing hosted SurrealDB endpoint for propria.platform"
        )
    username = env.get(user, "").strip()
    if user_file := env.get(user + "_FILE"):
        user_path = Path(user_file)
        if not user_path.is_absolute():
            raise RuntimeError(f"{user}_FILE must be an absolute mounted credential path")
        with user_path.open("rb") as handle:
            user_data = handle.read(513)
        if len(user_data) > 512:
            raise RuntimeError(f"{user}_FILE exceeds its credential budget")
        username = user_data.decode().strip()
    value = env.get(password, "")
    if filename := env.get(password + "_FILE"):
        path = Path(filename)
        if not path.is_absolute():
            raise RuntimeError(f"{password}_FILE must be an absolute mounted secret path")
        with path.open("rb") as handle:
            data = handle.read(4097)
        if len(data) > 4096:
            raise RuntimeError(f"{password}_FILE exceeds its credential budget")
        value = data.decode().strip()
    level = env.get(auth, default_auth).strip()
    if not username or not value or level not in {"root", "namespace", "database"}:
        raise RuntimeError(
            f"Configure {user}, {password}_FILE and {auth} with access to existing propria.platform"
        )
    scheme = {"http": "ws", "https": "wss"}.get(parsed.scheme, parsed.scheme)
    return PlatformConnection(
        urlunsplit((scheme, parsed.netloc, "/rpc", "", "")), username, value, level
    )
