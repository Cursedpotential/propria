"""Read one staged bundle from the existing Studio outbox without initializing a schema."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .workspace import WorkspaceConfig


async def read_hosted_outbox(outbox_id: str, environment: Mapping[str, str]) -> dict | None:
    """Return one exact outbox row using the hosted Container Studio library binding.

    Inputs: an outbox ID and the configured Studio connection. Output: its stored row or None.
    Effects: one scoped lookup in the Studio working database. Use from a worker that must not
    open Intake SurrealDB before the Case Vault move completes.
    """
    from surrealdb import AsyncSurreal, RecordID

    env = dict(environment)
    password_file = env.get("CS_DB_PASSWORD_FILE")
    if password_file:
        env["CS_DB_PASSWORD"] = Path(password_file).read_text(encoding="utf-8").strip()
    config = WorkspaceConfig.load(env)
    if (
        config.mode != "hosted"
        or (config.namespace, config.database) != ("container_studio", "workspace")
        or not config.username
        or not config.password
    ):
        raise ValueError("Configure the hosted Container Studio working-database binding")
    async with AsyncSurreal(config.url) as db:
        await db.signin(config.signin_credentials())
        await db.use(config.namespace, config.database)
        return (
            await db.query(
                "SELECT * FROM ONLY $record;", {"record": RecordID("cs_outbox", outbox_id)}
            )
        )[0]
