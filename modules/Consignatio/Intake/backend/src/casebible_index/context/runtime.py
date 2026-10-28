"""Real server connection for fresh context; no silent embedded fallback."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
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
