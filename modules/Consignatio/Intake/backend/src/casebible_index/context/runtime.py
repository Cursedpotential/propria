"""Real server connection for fresh context; no silent embedded fallback."""

from __future__ import annotations

from contextlib import asynccontextmanager

from surrealdb import AsyncSurreal

from ..platform_connection import platform_connection
from .store import ContextStore


@asynccontextmanager
async def connect_context_store():
    """Open the canonical platform context store through existing credential mounts.

    Inputs: explicit platform or existing search/workspace connection settings.
    Outputs: connected repository. Effects: connection/authentication only; no DDL.
    """
    connection = platform_connection()
    async with AsyncSurreal(connection.endpoint) as client:
        await client.signin(connection.signin())
        await client.use(connection.namespace, connection.database)
        await client.query("INFO FOR DB;")
        yield ContextStore(client, namespace=connection.namespace, database=connection.database)
