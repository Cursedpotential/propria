"""Read routes for the stored P2 chunk plan and for an already applied decision (E1 gaps G1 and G2).

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task p2read; Codex review finding 3)

Routes (Platform API, behind the Workbench identity middleware, same identity rule as ``GET /api/review/pending``:
any signed-in caller may read; deciding stays Matt's, see ``routes.py``):

- ``GET /api/review/runs/{workflow_id}/chunk-plan?file_key=…&plan_ref=…[&revision=…]``  the stored plan, lossless
- ``GET /api/review/decisions/{decision_id}``  the stored decision for the signed-in owner's browser (the
  ``/v1/reviews/decisions/{id}`` route is the tailnet machine lookup and has no identity layer)
- ``GET /api/review/runs/{workflow_id}/held-batch?batch_key=…``  P3: the run's held Brain batch, each candidate mapped
  to its native turn and role (held_batch.py; task brainwire, Claude Code · Opus 5.5 · 2026-11-22)

The plan is read by ``PlanStore.get`` (server/temporal/package_chunk_plan_activities.py) from the platform store, as
soon as the Activity has stored it, so it is readable while the run still waits at P2. A plan record is never
changed once written; its ``plan_ref`` hashes everything it depends on, so the ref names one exact revision. The
revision number the workflow counts (a first plan is 1, each boundary re-chunk adds 1) is stored on the plan row at
write (``previous_plan`` link, ``revision``; task surrealfix, Claude Code · Opus 5.5 · 2026-11-16) and read here in one
SELECT; passing ``revision`` makes the read refuse (409) when the stored plan is at another revision, so the browser
never decides on a stale plan. The route checks ``file_key`` against the plan; it cannot check ``workflow_id``,
because the Go ``ChunkPlanRequest`` does not carry it into the plan (adding it changes reviews_types.go and
workflow_reviews.go, owned by the gates task).
"""

from __future__ import annotations

import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool

from .journal import DecisionJournal, JournalUnavailable, PostgresDecisionJournal
from .routes import (
    PREFIX,
    SEND_STATUS,
    _check_workflow_id,
    analysis_publication_eligible,
    analysis_publication_retry,
    decision_view,
    lookup_view,
)
from .temporal_client import ReviewTemporal, SendError, TemporalReviewClient

try:
    from temporalio.exceptions import ApplicationError
except ImportError:  # pragma: no cover - temporalio is installed beside the Platform API
    ApplicationError = RuntimeError  # type: ignore[assignment,misc]

StoreOpener = Callable[[str], AbstractContextManager[Any]]


def _open_store(platform_store: str) -> AbstractContextManager[Any]:
    """Open the platform store as the Activity does (``open_store``); imported late so the API starts without it."""
    from server.temporal.package_chunk_plan_activities import open_store

    return open_store(platform_store)


def _review_brain() -> Any:
    """The Platform API's Brain reader for P3: BRAIN_BASE_URL and BRAIN_REVIEW_KEY_FILE (brain:read, brain:read_pii)."""
    from server.temporal.package_brain_activities import BrainClient

    return BrainClient.from_env(key_env="BRAIN_REVIEW_KEY_FILE")


def _require_identity(request: Request) -> None:
    """Refuse an unsigned caller with 403, as the pending list does."""
    if not getattr(request.state, "subject_uid", ""):
        raise HTTPException(403, "Reading a review needs a signed-in identity")


def read_plan(platform_store: str, plan_ref: str, opener: StoreOpener) -> tuple[dict[str, Any], int]:
    """Return the stored plan named by ``plan_ref`` and its stored revision number (first plan = 1).

    Inputs: ``namespace/database``, the ref, a store opener. Output: (plan document, revision). Effects: one SELECT,
    read-only: the revision is stored on the plan row when it is written (``PlanStore.put``: previous plan's revision
    + 1), so no chain walk (Surreal advisor review 2026-11-16; task surrealfix, Claude Code · Opus 5.5). Raises
    HTTPException 400 (malformed ref), 404 (not stored) or 503 (store unreachable or unconfigured). Pick it from the
    chunk-plan route; the Activity reads plans through ``PlanStore.read`` itself.
    """
    from server.temporal.package_chunk_plan_activities import PlanStore

    try:
        with opener(platform_store) as client:
            found = PlanStore(client).read(plan_ref)
            if found is None:
                raise HTTPException(404, f"No stored chunk plan {plan_ref}")
            return found
    except HTTPException:
        raise
    except Exception as exc:  # ApplicationError from the Activity module (bad ref, unconfigured store), driver errors
        kind = getattr(exc, "type", "") or type(exc).__name__
        status = 400 if kind == "ChunkPlanInvalid" else 503
        raise HTTPException(status, f"Chunk plan store: {kind}: {exc}") from None


def register_plan_routes(
    app: FastAPI,
    *,
    journal: Callable[[], DecisionJournal] = PostgresDecisionJournal.from_environment,
    opener: StoreOpener = _open_store,
    env: Callable[[], dict[str, str]] = lambda: dict(os.environ),
    temporal: Callable[[], ReviewTemporal] = TemporalReviewClient,
    brain: Callable[[], Any] = _review_brain,
) -> None:
    """Add the chunk-plan and decision read-back routes to the Platform API.

    Register beside ``register_review_routes`` (before the Workbench SPA catch-all). Keyword arguments let tests pass
    a journal and a store opener; production uses PostgreSQL and the platform SurrealDB login.
    """

    @app.get(PREFIX + "/runs/{workflow_id}/chunk-plan", tags=["review"])
    async def chunk_plan(
        workflow_id: str,
        request: Request,
        file_key: str = Query(max_length=512),
        plan_ref: str = Query(max_length=128),
        revision: int | None = Query(default=None, ge=1),
    ) -> dict[str, Any]:
        """Return one stored P2 chunk plan at its exact revision, for the review screen.

        Inputs: the package run in the path; ``file_key`` and ``plan_ref`` (both from the run's pending review);
        optional ``revision`` (the plan revision the caller expects). Any signed-in caller may read. Output: the
        lossless plan (``chunks`` with turn range, offsets, speakers and dates, ``segments``, ``turns``, ``basis``,
        ``corrections``, ``plan_ref``, ``digest``) plus ``plan_revision``. Effects: read-only store SELECTs. 404 when
        no such plan, 409 when ``file_key`` is not this plan's file or ``revision`` is not its revision. Readable
        while the run is still waiting at P2; pick the decision routes to answer it.
        """
        _require_identity(request)
        _check_workflow_id(workflow_id)
        store = env().get("PLATFORM_STORE", "propria/platform").strip() or "propria/platform"
        plan, number = await run_in_threadpool(read_plan, store, plan_ref, opener)
        if plan.get("file_key") != file_key:
            raise HTTPException(409, f"plan {plan_ref} is for another file than {file_key}")
        if revision is not None and revision != number:
            raise HTTPException(409, f"plan {plan_ref} is at revision {number}, not {revision}")
        return {**plan, "plan_revision": number, "workflow_id": workflow_id}

    @app.get(PREFIX + "/runs/{workflow_id}/held-batch", tags=["review"])
    async def held_batch(workflow_id: str, request: Request, batch_key: str = Query(max_length=128)) -> dict[str, Any]:
        """P3: read one held Brain batch of a package run, each candidate tied to its native turn and role.

        Inputs: the package run in the path and ``batch_key`` (from the run's pending P3 review or its progress).
        Any signed-in caller may read; only Matt decides, through ``candidate-decision``. Output: the file and its
        source and plan pins, the S3c counts (left behind, unsent for no source time), the applied P3 decision or the
        run's live state, and per recorded document its chunk and held candidates (span, review overlay, quote with
        the review key's brain:read_pii) with ``source`` (the native turns the span covers, their roles, and
        ``generated`` when a role is not a person's) and, after a decision, ``p3``. Effects: one journal SELECT, a
        Temporal query only while no decision is applied, one plan SELECT, Brain GETs; read-only. A decided batch is
        read from the decision store, so it outlives Temporal's history. 404 when the run or batch is unknown, 409
        when the plan or a document does not match the record, 503 when a store or the Brain is unavailable.
        """
        from server.review.held_batch import read_held_batch, record_from_decision, record_from_progress

        _require_identity(request)
        _check_workflow_id(workflow_id)
        row: dict[str, Any] | None = None
        try:
            row = await journal().latest_applied(workflow_id, "candidates", batch_key)
        except JournalUnavailable as exc:
            log_note = f"decision store unavailable: {exc}"
        else:
            log_note = ""
        record = record_from_decision(row, batch_key)
        state: dict[str, Any] | None = None
        if record is None:
            try:
                progress = await temporal().progress(workflow_id)
            except SendError as exc:
                detail = exc.message + (f"; {log_note}" if log_note else "")
                raise HTTPException(SEND_STATUS.get(exc.kind, 503), detail) from None
            record, state = record_from_progress(progress, batch_key)
            row = None
        store = env().get("PLATFORM_STORE", "propria/platform").strip() or "propria/platform"

        def read() -> dict[str, Any]:
            try:
                client = brain()
            except (ApplicationError, RuntimeError) as exc:  # BrainStageUnconfigured names the missing setting
                raise HTTPException(503, f"Brain review reader: {exc}") from None
            try:
                return read_held_batch(record, workflow_id, store, opener, client, decision=row, state=state)
            except HTTPException:
                raise
            except (ApplicationError, RuntimeError, ValueError) as exc:  # Brain refusals, transport, bad answers
                raise HTTPException(503, f"Brain held read: {type(exc).__name__}: {exc}") from None

        return await run_in_threadpool(read)

    @app.get(PREFIX + "/decisions/{decision_id}", tags=["review"])
    async def decision_readback(decision_id: str, request: Request) -> dict[str, Any]:
        """Return one stored review decision with its delivery state, for the signed-in owner's browser.

        Inputs: the decision ID a decision route returned. Any signed-in caller may read. Output: the decision view
        (``delivery_state``, ``outcome``, ``error``, ``retry``) merged with the stored decision (``file_key`` or
        ``batch_key``, ``revision``, ``actor_*``, ``stored_at``, ``payload`` as sent). Effects: one journal SELECT.
        404 when not stored, 503 when the store is unavailable. The tailnet ``/v1/reviews/decisions/{id}`` lookup
        serves the workflow; people use this one.
        """
        _require_identity(request)
        try:
            stored = await journal().get(decision_id)
        except JournalUnavailable as exc:
            raise HTTPException(503, f"Decision store unavailable: {exc}") from None
        if stored is None:
            raise HTTPException(404, f"No stored review decision {decision_id}")
        view = {**decision_view(stored), **lookup_view(stored)}
        if analysis_publication_eligible(view):
            try:
                publication = await temporal().analysis_publication_status(decision_id)
            except SendError as exc:
                publication = {"state": "unavailable", "error": exc.message}
            if publication["state"] in {"not_scheduled", "failed", "timed_out", "terminated", "canceled"}:
                publication["retry"] = analysis_publication_retry(decision_id)
            view["analysis_publication"] = publication
        return view
