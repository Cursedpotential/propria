"""Bind dataset operations to the existing hosted intake/workspaces database.

Inputs: trusted service-authenticated subject and mounted workspace settings.
Outputs: connected canonical SurrealFS repository. Effects: connections and
existing host-wide writer locks; no schema/database/container creation.
"""

import hashlib
import os
from contextlib import asynccontextmanager
from pathlib import Path

from ..projections.surrealfs_runtime import SurrealWorkspaceBinding
from ..projections.surrealfs_service import workspace_write_lock
from .store import DatasetError, DatasetStore


def workspace_binding(subject: str) -> SurrealWorkspaceBinding:
    """Build a private actor binding from a verified service-propagated identity.

    Inputs: authenticated subject and configured hosted credentials. Outputs:
    explicit existing DB binding. Effects: mounted password read only; choose
    here instead of the absent historical surrealfs_api helper.
    """
    if not isinstance(subject, str) or not subject.strip() or len(subject) > 512:
        raise DatasetError("Authenticated dataset subject is required", 401)
    namespace = os.getenv("PROPRIA_WORKSPACE_SURREAL_NAMESPACE") or os.getenv(
        "PROPRIA_WORKSPACE_NAMESPACE", "intake"
    )
    database = os.getenv("PROPRIA_WORKSPACE_SURREAL_DATABASE") or os.getenv(
        "PROPRIA_WORKSPACE_DATABASE", "workspaces"
    )
    if namespace != "intake" or database != "workspaces":
        raise DatasetError("Datasets require the existing intake/workspaces database", 503)
    password_path = Path(
        os.getenv("PROPRIA_WORKSPACE_SURREAL_PASSWORD_FILE")
        or os.getenv("PROPRIA_WORKSPACE_PASSWORD_FILE", "")
    )
    if (
        not password_path.is_absolute()
        or not password_path.is_file()
        or password_path.stat().st_size > 4098
    ):
        raise DatasetError("Existing hosted workspace credential is unavailable", 503)
    password = password_path.read_text().rstrip("\r\n")
    try:
        return SurrealWorkspaceBinding(
            endpoint=os.getenv("PROPRIA_WORKSPACE_SURREAL_URL")
            or os.getenv("PROPRIA_WORKSPACE_ENDPOINT", ""),
            namespace=namespace,
            database=database,
            username=os.getenv("PROPRIA_WORKSPACE_SURREAL_USER")
            or os.getenv("PROPRIA_WORKSPACE_USERNAME", ""),
            password=password,
            actor="dataset_" + hashlib.sha256(subject.encode()).hexdigest(),
        )
    except ValueError as exc:
        raise DatasetError("Existing hosted workspace binding is invalid", 503) from exc


@asynccontextmanager
async def dataset_session(subject: str, matter_id: str):
    """Open the actual hosted filesystem with a shared same-host writer lock.

    Inputs: trusted actor subject. Outputs: dataset repository. Effects:
    connection/authentication only until a repository operation; no local fallback,
    DDL or accepted-unit gate is involved in context dataset access.
    """
    from surrealdb import AsyncSurreal
    from surrealfs import SurrealFs

    if not matter_id or len(matter_id) > 512:
        raise DatasetError("Server-approved dataset matter is required", 403)
    binding = workspace_binding(subject)
    async with AsyncSurreal(binding.endpoint) as db:
        await db.signin(
            {
                "namespace": binding.namespace,
                "database": binding.database,
                "username": binding.username,
                "password": binding.password,
            }
        )
        await db.use(binding.namespace, binding.database)
        fs = SurrealFs(db, user=binding.actor)
        lock_path = Path(os.getenv("PROPRIA_WORKSPACE_LOCK_DIR", ""))

        def lock():
            return workspace_write_lock(lock_path, binding)

        yield DatasetStore(fs, binding.actor, lock, matter_id)
