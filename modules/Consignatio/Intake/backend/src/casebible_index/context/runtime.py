"""Real server connection for fresh context; no silent embedded fallback."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from surrealdb import AsyncSurreal

from ..secrets import get_secret
from .store import ContextStore, ContextStoreError


@asynccontextmanager
async def connect_context_store():
    """Open intake/context using explicit server configuration and the existing secret bridge.

    Inputs: PROPRIA_CONTEXT_SURREAL_URL/DATABASE/USER/PASSWORD settings.
    Outputs: connected repository. Effects: connection/authentication only; no DDL.
    """
    endpoint = os.getenv("PROPRIA_CONTEXT_SURREAL_URL", "").strip()
    database = os.getenv("PROPRIA_CONTEXT_SURREAL_DATABASE", "context").strip()
    username = os.getenv("PROPRIA_CONTEXT_SURREAL_USER", "").strip()
    parsed = urlsplit(endpoint)
    if (
        parsed.scheme not in {"ws", "wss", "http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or not database
        or not username
    ):
        raise ContextStoreError("Fresh context database is not configured")
    password = get_secret("PROPRIA_CONTEXT_SURREAL_PASSWORD")
    password_file = os.getenv("PROPRIA_CONTEXT_SURREAL_PASSWORD_FILE", "")
    if not password and password_file:
        path = Path(password_file)
        if not path.is_absolute() or not path.is_file() or path.stat().st_size > 4098:
            raise ContextStoreError("Fresh context credential file is unavailable")
        password = path.read_text().rstrip("\r\n")
    if not password:
        raise ContextStoreError("Fresh context credentials are not configured")
    async with AsyncSurreal(endpoint) as client:
        await client.use("intake", database)
        await client.signin(
            {
                "namespace": "intake",
                "database": database,
                "username": username,
                "password": password,
            }
        )
        yield ContextStore(client, database=database)
