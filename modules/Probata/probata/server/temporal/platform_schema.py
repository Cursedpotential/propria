"""The platform store's schema setup, run once per schema version by the Go worker (step ``platform_schema_setup_activity``).

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps). Matt, 2026-11-16 11:15, "Stop." to the schema DDL every
Python child step ran on each call: each step is a fresh process, so Intake's once-per-process cache never held and
``graph_session`` re-ran every DEFINE and REMOVE INDEX statement, and the chunk plan re-ran its DEFINE TABLE.

The Go step runner (``engine/steprunner``, Step.Setup) runs this step once per worker, at worker start and again
before the first store step if that failed, and hands every dependent child step the ``ready`` marker it returns as
``PROPRIA_SCHEMA_READY``. A child whose marker names its store and its code's schema digest runs no DDL.
"""

from __future__ import annotations

from typing import Any

ACTIVITY_NAME = "platform_schema_setup_activity"


async def platform_schema_setup_activity(request: dict[str, Any]) -> dict[str, Any]:
    """Apply the platform store's schema parts once per schema version and return the ready marker.

    Inputs: an empty object (nothing is chosen by the caller; the store is the worker's PROPRIA_PLATFORM_SURREAL_*
    login, pinned to propria/platform). Output: ``{"ready", "store", "parts": {part: {"digest", "applied"}},
    "catalog"}`` from Intake's ``setup_schemas``; the parts are the ledger itself, Intake's tables and indexes and the
    chunk plan table. Effects: one connection; DDL only for a part whose ``schema_migrations:[part, digest]`` row is
    missing, then that row; then the ``schema_catalog`` rows of every table, read from INFO; a second run at the same
    code applies no DDL and only moves the catalog's ``last_seen_at``. Pick it only through the Go runner's setup hook
    or by an operator; the store steps never call it themselves. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task
    surrealfix: ledger renamed, catalog).
    """
    from casebible_index.investigation.synapse_activity import setup_schemas
    from temporalio.exceptions import ApplicationError

    from server.temporal.package_chunk_plan_activities import SCHEMA_PART, TABLE_DDL

    if request:
        raise ApplicationError(
            "platform_schema_setup_activity takes an empty object", type="SchemaSetupInvalid", non_retryable=True
        )
    return await setup_schemas({SCHEMA_PART: list(TABLE_DDL)})
