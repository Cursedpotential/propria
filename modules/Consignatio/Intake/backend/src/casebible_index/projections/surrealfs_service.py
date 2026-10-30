"""Publish and reopen private unit pointers in the existing Superindex process.

Inputs: server-selected DB credentials, authenticated subject and exact PG receipt.
Outputs: readback manifests/pointers. Effects: immutable SurrealFS projections only.
Choose for package workspaces; this does not admit context, ingest or promote evidence.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from .surrealfs_runtime import SurrealWorkspaceBinding
from .surrealfs_units import (
    AcceptedUnitReader,
    UnitProjectionConflict,
    UnitProjectionError,
    prepare_unit_projection,
    project_accepted_unit,
)


@asynccontextmanager
async def workspace_write_lock(
    directory: Path,
    binding: SurrealWorkspaceBinding,
    timeout: float = 30,
) -> AsyncIterator[None]:
    """Serialize same-host workers sharing a preprovisioned persistent lock volume.

    Inputs: trusted absolute directory and database binding. Output: held kernel lock.
    Effects: creates one retained lock file; crash/close releases the lock automatically.
    All publishers of this DB must share this volume; multi-host publishing is unsupported.
    DB-wide scope also protects shared home/directory creation across different actors.
    """
    import fcntl

    if not directory.is_absolute() or not directory.is_dir():
        raise UnitProjectionError("workspace shared lock directory is unavailable")
    key = hashlib.sha256(
        json.dumps([binding.endpoint, binding.namespace, binding.database]).encode()
    ).hexdigest()
    fd = os.open(directory / f"{key}.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        "workspace publisher is busy; retry the same revision"
                    ) from None
                await asyncio.sleep(0.05)
        yield
    finally:
        os.close(fd)


async def describe_workspace(fs, authority, binding, unit_id: str, revision: str) -> dict:
    """Compare every persisted pointer with one fresh authoritative PG snapshot.

    Inputs: bound filesystem, authority and exact selection. Output: verified manifest
    and full member pointers. Effects: reads only; choose for open and cold reopen.
    """
    snapshot = await authority.read_accepted_unit(unit_id, revision)
    if snapshot is None:
        raise UnitProjectionError("selected authoritative package revision is unavailable")
    plan = prepare_unit_projection(
        snapshot,
        requested_unit_id=unit_id,
        requested_revision=revision,
        base_path=binding.base_path,
    )
    for path, expected in plan.files:
        if not await fs.exists(path):
            raise UnitProjectionError(
                "workspace is incomplete; retry preparation for this revision"
            )
        if await fs.read_text(path) != expected:
            raise UnitProjectionConflict("persisted workspace differs from authoritative package")
    return {
        "status": "verified",
        "workspace_path": plan.base_path,
        "files_verified": len(plan.files),
        "manifest": json.loads(plan.files[-1][1]),
        "members": [json.loads(payload) for _, payload in plan.files[:-1]],
    }


async def access_workspace(
    binding: SurrealWorkspaceBinding,
    authority: AcceptedUnitReader,
    *,
    unit_id: str,
    revision: str,
    publish: bool = False,
    lock_directory: Path | None = None,
) -> dict:
    """Connect actual SurrealFS and optionally finish an interrupted pointer projection.

    Inputs: trusted actor binding and PG authority. Output: complete verified workspace.
    Effects: DB connection and reads, plus add-only pointers under a kernel lock on publish.
    Choose publish for explicit prepare/retry; ordinary reopen never repairs silently.
    """
    from surrealdb import AsyncSurreal
    from surrealfs import SurrealFs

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
        if publish:
            if lock_directory is None:
                raise UnitProjectionError("a shared publisher lock directory is required")
            async with workspace_write_lock(lock_directory, binding):
                await project_accepted_unit(
                    fs,
                    authority,
                    unit_id=unit_id,
                    revision=revision,
                    base_path=binding.base_path,
                )
                return await describe_workspace(fs, authority, binding, unit_id, revision)
        return await describe_workspace(fs, authority, binding, unit_id, revision)
