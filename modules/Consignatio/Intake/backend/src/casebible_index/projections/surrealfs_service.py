"""Publish and reopen private unit pointers in the existing Superindex process.

Inputs: server-selected DB credentials, the caller's subject and exact PG receipt.
Outputs: readback manifests/pointers. Effects: immutable SurrealFS projections only.
Choose for package workspaces; this does not admit context, ingest or promote evidence.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from .surrealfs_runtime import SurrealWorkspaceBinding
from .surrealfs_units import (
    AcceptedUnitReader,
    UnitProjectionConflict,
    UnitProjectionError,
    prepare_unit_projection,
    project_accepted_unit,
)


async def describe_workspace(fs, authority, binding, unit_id: str, revision: str) -> dict:
    """Compare every persisted pointer with one fresh authoritative PG snapshot.

    Inputs: bound filesystem, authority and exact selection. Output: verified manifest
    and full member pointers. Effects: reads only; choose for open and cold reopen.
    """
    snapshot = await authority.read_accepted_unit(unit_id, revision)
    if snapshot is None:
        raise UnitProjectionError("selected authoritative package revision is unavailable")
    return await verify_workspace(fs, binding, unit_id, revision, snapshot)


async def verify_workspace(fs, binding, unit_id: str, revision: str, snapshot: Mapping[str, Any]) -> dict:
    """Check all persisted pointers against an authoritative accepted package snapshot."""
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


async def open_workspace(fs, binding, unit_id: str, revision: str) -> dict:
    """Read a persisted workspace back from SurrealFS without consulting any placement receipt.

    Inputs: bound filesystem and exact unit/revision. Output: the stored manifest and member
    pointers, as written. Effects: reads only. A missing manifest or pointer raises
    UnitProjectionError naming the path, so an unprepared or half-written workspace is visible.
    """
    root = f"{binding.base_path}/{unit_id}/revisions/{revision}"
    manifest_path = f"{root}/manifest.json"
    if not await fs.exists(manifest_path):
        raise UnitProjectionError(
            f"workspace is not prepared: {manifest_path} does not exist; POST to prepare it"
        )
    manifest = json.loads(await fs.read_text(manifest_path))
    members = []
    for summary in manifest["members"]:
        pointer = f"{root}/{summary['pointer']}"
        if not await fs.exists(pointer):
            raise UnitProjectionError(f"workspace is incomplete: {pointer} is missing; retry POST")
        members.append(json.loads(await fs.read_text(pointer)))
    return {
        "status": "opened",
        "workspace_path": root,
        "files_verified": len(members) + 1,
        "manifest": manifest,
        "members": members,
    }


async def access_workspace(
    binding: SurrealWorkspaceBinding,
    authority: AcceptedUnitReader,
    *,
    unit_id: str,
    revision: str,
    publish: bool = False,
) -> dict:
    """Connect actual SurrealFS and optionally finish an interrupted pointer projection.

    Inputs: actor binding and PG authority. Output: complete verified workspace.
    Effects: DB connection and reads, plus add-only pointers on publish (retries are
    idempotent). Choose publish for explicit prepare/retry; ordinary reopen never repairs.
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
            await project_accepted_unit(
                fs,
                authority,
                unit_id=unit_id,
                revision=revision,
                base_path=binding.base_path,
            )
            return await describe_workspace(fs, authority, binding, unit_id, revision)
        return await describe_workspace(fs, authority, binding, unit_id, revision)


async def open_persisted_workspace(
    binding: SurrealWorkspaceBinding, unit_id: str, revision: str, *,
    accepted_unit: Mapping[str, Any] | None = None,
) -> dict:
    """Connect SurrealFS and read a prepared workspace back with no placement receipt.

    Inputs: actor binding and exact unit/revision. Output: stored manifest and member pointers.
    Effects: DB connection and reads only. Choose it to open; use access_workspace(publish=True)
    only to prepare or retry, because that is the step that needs the placement authority.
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
        if accepted_unit is not None:
            return await verify_workspace(fs, binding, unit_id, revision, accepted_unit)
        return await open_workspace(fs, binding, unit_id, revision)
