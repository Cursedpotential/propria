"""Bind Synapse projection/readback Activities to the existing Superindex worker.

Inputs: authenticated source references. Outputs: bounded persisted-payload receipts.
Effects: hosted reads and locked immutable SurrealFS writes; Go owns orchestration.
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.store import ContextConflict, ContextStore
from ..projections.surrealfs_service import workspace_write_lock
from .synapse import build_snapshot, publish_snapshot, read_snapshot


@asynccontextmanager
async def graph_session(subject: str):
    """Open the existing actor-bound hosted database and filesystem without DDL.

    Input: previously authenticated subject. Output: store/filesystem/binding.
    Effects: existing credential connection only; choose for graph reads/writes.
    """
    from surrealdb import AsyncSurreal
    from surrealfs import SurrealFs

    from ..surrealfs_api import subject_binding

    binding = subject_binding(subject)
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
        yield (
            ContextStore(db, database=binding.database),
            SurrealFs(db, user=binding.actor),
            binding,
        )


@activity.defn(name="synapse_project_context_activity")
async def project_context(request: dict) -> dict:
    """Project one stored generation into an immutable hosted graph payload.

    Inputs: exact LIVE refs. Outputs: payload digest/count receipt. Effects: source reads
    and serialized SurrealFS addition; choose before independent verification.
    """
    if request.get("mode") != "LIVE":
        raise ApplicationError(
            "LIVE selection required", type="SynapseSelection", non_retryable=True
        )
    try:
        async with graph_session(request.get("subject", "")) as (store, fs, binding):
            snapshot = await build_snapshot(store, request)
            async with workspace_write_lock(
                Path(os.environ.get("PROPRIA_WORKSPACE_LOCK_DIR", "")), binding
            ):
                return await publish_snapshot(fs, binding, request, snapshot)
    except (ValueError, ContextConflict) as exc:
        raise ApplicationError(str(exc), type="SynapseSelection", non_retryable=True) from None


@activity.defn(name="synapse_verify_context_activity")
async def verify_context(request: dict) -> dict:
    """Independently reopen a published derivative through a new hosted connection.

    Inputs: exact source refs. Outputs: persisted payload digest/counts. Effects: reads
    only; choose after publication and on explicit cold-reopen checks.
    """
    async with graph_session(request.get("subject", "")) as (_, fs, binding):
        _, result = await read_snapshot(fs, binding, request)
        return result
