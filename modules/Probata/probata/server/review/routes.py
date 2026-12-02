"""Matt's three review decisions on a package run, and the list of what waits on him (E1 §2c, task S2).

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2, the review decision API)

Routes (Platform API, behind the Workbench identity middleware, which sets ``request.state.subject_uid`` and
``principal``):

- ``POST /api/review/runs/{workflow_id}/metadata-decision``  P1 file metadata  → Update ``metadata_decision``
- ``POST /api/review/runs/{workflow_id}/chunk-decision``     P2 chunks         → Update ``chunk_decision``
- ``POST /api/review/runs/{workflow_id}/candidate-decision`` P3 candidates     → Update ``candidate_decision``
- ``POST /api/review/runs/{workflow_id}/commit-decision``    final commit or reject of one file → ``commit_decision``
- ``POST /api/review/runs/{workflow_id}/restart``            restart a rejected file's stage → ``restart_stage``
  (any signed-in caller, agent or Matt; not a decision, not stored, never a commit)
- ``POST /api/review/decisions/{decision_id}/send``          resend a stored decision (the retry path)
- ``GET  /api/review/pending[?workflow_id=…&limit=…]``       what waits, from the run's ``pending_reviews`` query
- ``GET  /v1/reviews/decisions/{decision_id}``               the stored decision, read by the workflow's own lookup
  Activity before it applies a decision (task S1). Under ``/v1``: tailnet boundary, no identity layer, read-only.

Who may decide: only Matt (owner 2026-11-15 17:04), by the same check Container Studio's approve route uses
(``propria_containerkit.membership_api.is_owner``, imported, not copied): Matt, or an internal tailnet caller on his
explicit direction (Matt 2026-11-25 14:19). A service account is refused with 403. The one exception is test mode (owner E5, 2026-11-16: a dedicated test client): the
principal ``keycloak-sa:<REVIEW_TEST_CLIENT_ID>`` may decide only on a run named in ``REVIEW_TEST_WORKFLOW_IDS`` (the
throwaway parity run), and its decisions are stored with ``is_test`` so they can be purged.

Order: the decision is validated, stored and committed in ``intake.package_review_decision`` first, then sent to
the run as a Temporal Update whose ID is the decision ID. If the send fails the stored decision stays (state
``send_failed`` or ``rejected``) and the answer names the retry path. Re-sending is idempotent: the same run, pause
and ``request_key`` name the same decision; an already applied decision returns its stored outcome without a send.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .journal import DecisionJournal, JournalUnavailable, PostgresDecisionJournal
from .models import (
    BODIES,
    RESTART_UPDATE,
    UPDATE_NAMES,
    RestartRequest,
    content_sha256,
    decision_content,
    decision_id,
    restart_id,
    update_payload,
)
from .temporal_client import ReviewTemporal, SendError, TemporalReviewClient

log = logging.getLogger(__name__)

WORKFLOW_PREFIX = "package-process-"
PREFIX = "/api/review"
LOOKUP_PREFIX = "/v1/reviews/decisions"
ROUTE_PAUSES = {
    "metadata-decision": "metadata",
    "chunk-decision": "chunks",
    "candidate-decision": "candidates",
    "commit-decision": "commit",
}
SEND_STATUS = {"rejected": 409, "not_found": 404, "unavailable": 503}
MAX_PENDING_LIMIT = 200


def _csv(value: str | None) -> set[str]:
    """Split a comma-separated setting into its non-blank parts."""
    return {part.strip() for part in (value or "").split(",") if part.strip()}


def test_client_principal(env: dict[str, str]) -> str | None:
    """Return the principal the dedicated test client signs in as, or None when it is not configured.

    Inputs: the environment. Output: ``keycloak-sa:<REVIEW_TEST_CLIENT_ID>`` or None. Effects: none. The Workbench
    identity middleware sets that principal for a verified service-account token whose ``azp`` is the client ID,
    so the client must also be in ``LOGTO_JWT_CLIENT_PRINCIPALS``.
    """
    # The dedicated test client (owner E5, 2026-11-16) is client ``propria-review-test``
    # (confidential, client-credentials only, audience propria-platform-api, created 2026-11-16 by task S2). Unset
    # REVIEW_TEST_CLIENT_ID means no agent can decide; a keycloak-sa: subject is never an owner (is_owner).
    client_id = (env.get("REVIEW_TEST_CLIENT_ID") or "").strip()
    return f"keycloak-sa:{client_id}" if client_id else None


def _owner_check() -> Callable[[str, str], bool]:
    """Return Container Studio's ``is_owner`` (the one owner check), or answer 503 when the kit is not installed."""
    try:
        from propria_containerkit.membership_api import is_owner  # type: ignore[import-not-found]
    except ImportError as exc:
        raise HTTPException(503, f"the owner check (propria_containerkit) is not installed: {exc}") from None
    return is_owner


def authorize_decision(request: Request, workflow_id: str, env: dict[str, str]) -> tuple[str, str, bool]:
    """Decide whether this caller may decide on this run.

    Inputs: the request (its identity was set by the middleware), the run's workflow ID, the environment.
    Output: (subject, principal, is_test). Effects: none. Raises 403 for anyone but Matt, except the dedicated test
    client on a run listed in REVIEW_TEST_WORKFLOW_IDS; raises 503 when the owner check cannot be loaded.
    """
    subject = str(getattr(request.state, "subject_uid", "") or "")
    principal = str(getattr(request.state, "principal", "") or "")
    if not subject:
        raise HTTPException(403, "Review decisions need a signed-in identity")
    if _owner_check()(subject, principal):
        return subject, principal, False
    # A named agent or service identity submits real decisions on Matt's authority (owner 2026-11-30 11:39 EST,
    # "Loosen the fucking guard."). The acting principal is stored with the decision (decided_principal) and shown
    # as ``acted_by``, so it is clear an agent submitted it for him.
    if principal and principal in _csv(env.get("REVIEW_AGENT_PRINCIPALS")):
        return subject, principal, False
    tester = test_client_principal(env)
    if tester and principal == tester and subject.startswith("keycloak-sa:"):
        if workflow_id in _csv(env.get("REVIEW_TEST_WORKFLOW_IDS")):
            return subject, principal, True
        raise HTTPException(403, "The test client may decide only on a throwaway run named in REVIEW_TEST_WORKFLOW_IDS")
    raise HTTPException(403, "Only Matt decides a review; agents and service accounts list what waits and stop there")


def _check_workflow_id(workflow_id: str) -> None:
    """Refuse a workflow ID that is not a package run, so the route cannot send Updates to other workflows."""
    if not workflow_id.startswith(WORKFLOW_PREFIX) or len(workflow_id) > 512:
        raise HTTPException(400, f"workflow_id must be a package run ({WORKFLOW_PREFIX}…)")


def decision_view(row: dict[str, Any], *, created: bool | None = None, error: str | None = None) -> dict[str, Any]:
    """Shape a stored decision for the caller: its state, outcome, error and the retry path.

    Inputs: a stored row; whether this call created it; the error of this attempt. Output: a JSON-ready dict.
    Effects: none.
    """
    state = row["delivery_state"]
    view: dict[str, Any] = {
        "decision_id": row["decision_id"],
        "workflow_id": row["workflow_id"],
        "pause": row["pause"],
        "update_name": row["update_name"],
        "target_key": row["target_key"],
        "revision": row["revision"],
        "decided_by": row["decided_by"],
        "acted_by": row.get("decided_principal"),
        "is_test": bool(row["is_test"]),
        "delivery_state": state,
        "attempts": row["attempts"],
        "run_id": row.get("run_id"),
        "outcome": row.get("outcome"),
        "error": error if error is not None else row.get("last_error"),
    }
    if created is not None:
        view["created"] = created
    if state != "applied":
        view["retry"] = {"method": "POST", "path": f"{PREFIX}/decisions/{row['decision_id']}/send"}
    return view


def lookup_view(row: dict[str, Any]) -> dict[str, Any]:
    """Shape a stored decision for the workflow's lookup Activity (the contract agreed with task S1).

    Inputs: a stored row. Output: ``{decision_id, workflow_id, pause, file_key, batch_key, revision, actor_subject,
    actor_kind, stored_at, delivery_state, payload}``; ``file_key`` is set for P1/P2 and ``batch_key`` for P3, the
    other is None; ``actor_kind`` is ``owner`` or ``test_client``, fixed when the decision was stored. Effects: none.
    """
    stored_at = row.get("decided_at")
    by_batch = row["pause"] == "candidates"
    return {
        "decision_id": row["decision_id"],
        "workflow_id": row["workflow_id"],
        "pause": row["pause"],
        "file_key": None if by_batch else row["target_key"],
        "batch_key": row["target_key"] if by_batch else None,
        "revision": row["revision"],
        "actor_subject": row["decided_by"],
        "actor_kind": "test_client" if row["is_test"] else "owner",
        "acted_by": row.get("decided_principal"),
        "stored_at": stored_at.isoformat() if isinstance(stored_at, datetime) else stored_at,
        "delivery_state": row["delivery_state"],
        "payload": update_payload(row),
    }


async def deliver(journal: DecisionJournal, temporal: ReviewTemporal, row: dict[str, Any]) -> tuple[int, dict]:
    """Send a stored decision to its run and record the attempt.

    Inputs: the journal, the Temporal client and the STORED row. Output: (HTTP status, decision view). Effects:
    one Temporal Update (none when the row is already applied) and one journal UPDATE. An applied decision returns
    200 with its stored outcome. A failed send leaves the stored decision in place, state ``rejected`` (409) or
    ``send_failed`` (404/503), with the retry path in the answer.
    """
    if row["delivery_state"] == "applied":
        return 200, decision_view(row)
    try:
        result = await temporal.send_decision(
            row["workflow_id"], row["update_name"], update_payload(row), row["decision_id"]
        )
    except SendError as exc:
        state = "rejected" if exc.kind == "rejected" else "send_failed"
        try:
            row = await journal.record_attempt(row["decision_id"], state=state, error=exc.message)
        except JournalUnavailable as journal_exc:
            log.error(
                "decision %s: send failed (%s) and the attempt was not recorded: %s",
                row["decision_id"],
                exc.message,
                journal_exc,
            )
        if row["delivery_state"] == "applied":
            return 200, decision_view(row)
        return SEND_STATUS.get(exc.kind, 503), decision_view(row, error=exc.message)
    try:
        row = await journal.record_attempt(
            row["decision_id"], state="applied", run_id=result.run_id, outcome=result.outcome
        )
    except JournalUnavailable as exc:
        # The run took the decision; only the journal's copy of the outcome is missing. Say so; a resend is safe.
        view = decision_view(row, error=f"applied by the run, but the outcome was not recorded: {exc}")
        view.update(delivery_state="applied", outcome=result.outcome, run_id=result.run_id)
        return 500, view
    return 200, decision_view(row)


async def deliver_for_review(
    journal: DecisionJournal, temporal: ReviewTemporal, row: dict[str, Any]
) -> tuple[int, dict]:
    """Schedule S5 only once the applied P3 outcome is durable. Resend can resume a closed package run."""
    status, view = await deliver(journal, temporal, row)
    if status == 200 and analysis_publication_eligible(view):
        try:
            view["analysis_publication"] = await temporal.start_analysis_publication(
                row["decision_id"], row["workflow_id"]
            )
        except SendError as exc:
            view["analysis_publication"] = {
                "state": "start_failed",
                "error": exc.message,
                "retry": analysis_publication_retry(row["decision_id"]),
            }
    return status, view


def analysis_publication_eligible(view: dict[str, Any]) -> bool:
    outcome = view.get("outcome")
    return (
        view["delivery_state"] == "applied"
        and view["pause"] == "candidates"
        and not view["is_test"]
        and isinstance(outcome, dict)
        and isinstance(outcome.get("brain_batch"), dict)
    )


def analysis_publication_retry(decision_id: str) -> dict[str, str]:
    return {"method": "POST", "path": f"{PREFIX}/decisions/{decision_id}/send"}



async def _sms_device_holder(proposal: dict[str, Any]) -> dict[str, Any] | None:
    """Suggest a holder only when every retained device-side line identifies the same confirmed person."""
    from app.repo.analysis_store import open_store, plain, store_settings
    from app.types.analysis_timeline import TimelineError

    sms = proposal.get("sms") or {}
    raw_lines = sms.get("own_lines")
    if raw_lines is None:  # Older proposals can carry only the single-line field.
        raw_lines = [sms["own_line"]] if sms.get("own_line") else []
    if not isinstance(raw_lines, list) or not raw_lines or any(
        not isinstance(line, str) or not line.strip() for line in raw_lines
    ):
        return None
    lines = list(dict.fromkeys(line.strip() for line in raw_lines))
    raw_date = next((field.get("value") for field in proposal.get("fields", [])
                     if field.get("field") == "file_created_at"), None)
    backup_at = ""
    if isinstance(raw_date, str):
        try:
            moment = datetime.fromisoformat(raw_date)
        except ValueError:
            pass
        else:
            if moment.tzinfo is not None:
                backup_at = moment.isoformat()
    try:
        target = store_settings()
        if (target.namespace, target.database) != ("analysis", "main"):
            raise HTTPException(503, "The identity projection must be read from analysis/main")
        async with open_store() as registry:
            result = plain(await registry.query(
                """
                RETURN $lines.map(|$line| {
                    LET $identifier = fn::sbr_identifier($line);
                    RETURN SELECT out AS person_id, out.name AS name FROM identifies
                    WHERE in = $identifier AND record::tb(out) = 'person' AND state = 'confirmed'
                        AND (source_status = NONE OR source_status = 'confirmed')
                        AND (valid_from = NONE OR ($backup_at != '' AND valid_from <= type::datetime($backup_at)))
                        AND (valid_to = NONE OR ($backup_at != '' AND valid_to >= type::datetime($backup_at)));
                });
                """,
                {"lines": lines, "backup_at": backup_at},
            ))
    except TimelineError as exc:
        log.warning("Device holder registry lookup unavailable (%s)", exc.status)
        raise HTTPException(503, "The device holder registry lookup is unavailable") from None

    # The Analysis SDK wraps the single RETURN statement in an outer list.
    if not isinstance(result, list) or len(result) != 1 or not isinstance(result[0], list):
        raise HTTPException(502, "Invalid response from the device holder registry")
    groups = result[0]
    if len(groups) != len(lines) or any(not isinstance(group, list) for group in groups):
        raise HTTPException(502, "Invalid response from the device holder registry")
    holder: dict[str, str] | None = None
    for group in groups:
        people = {}
        for row in group:
            if not isinstance(row, dict) or not isinstance(row.get("person_id"), str):
                raise HTTPException(502, "Invalid person in the device holder registry")
            people[row["person_id"]] = row.get("name")
        if len(people) != 1:
            return None
        person_id, name = next(iter(people.items()))
        if not isinstance(name, str) or not name.strip() or (holder and holder["person_id"] != person_id):
            return None
        holder = {"person_id": person_id, "name": name.strip()}
    return {**holder, "matched_lines": len(lines)} if holder else None


def register_review_routes(
    app: FastAPI,
    *,
    journal: Callable[[], DecisionJournal] = PostgresDecisionJournal.from_environment,
    temporal: Callable[[], ReviewTemporal] = TemporalReviewClient,
    env: Callable[[], dict[str, str]] = lambda: dict(os.environ),
) -> None:
    """Add the review decision routes to the Platform API.

    Register before the Workbench routes (its SPA catch-all stays last). The keyword arguments exist so tests can
    pass a journal and a Temporal client; production uses PostgreSQL and the configured Temporal service.
    """

    async def decide(pause: str, workflow_id: str, request: Request) -> JSONResponse:
        """Validate, authorize, store, then send one decision; the three POST routes share it."""
        _check_workflow_id(workflow_id)
        settings = env()
        subject, principal, is_test = authorize_decision(request, workflow_id, settings)
        try:
            body = BODIES[pause].model_validate_json(await request.body())
        except ValidationError as exc:
            raise HTTPException(422, "Invalid review decision: " + str(exc)) from None
        content = decision_content(body)
        row = {
            "decision_id": decision_id(workflow_id, pause, body.request_key),
            "workflow_id": workflow_id,
            "pause": pause,
            "update_name": UPDATE_NAMES[pause],
            "target_key": body.target_key,  # type: ignore[attr-defined]
            "revision": body.revision_value,  # type: ignore[attr-defined]
            "request_key": body.request_key,
            "payload": content,
            "payload_sha256": content_sha256(content),
            "decided_by": subject,
            "decided_principal": principal,
            "is_test": is_test,
        }
        try:
            book = journal()
            stored, created = await book.insert(row)
        except JournalUnavailable as exc:
            raise HTTPException(503, f"Decision not stored, nothing sent: {exc}") from None
        if stored["payload_sha256"] != row["payload_sha256"]:
            return JSONResponse(
                status_code=409,
                content={
                    "detail": "request_key already names a different decision on this run; use a new request_key",
                    "decision": decision_view(stored),
                },
            )
        if is_test and not stored["is_test"]:  # the test client never resends a decision Matt stored
            raise HTTPException(403, "The test client cannot resend Matt's decision")
        status, view = await deliver_for_review(book, temporal(), stored)
        view["created"] = created
        return JSONResponse(status_code=status, content=view)

    @app.post(PREFIX + "/runs/{workflow_id}/metadata-decision", tags=["review"])
    async def metadata_decision(workflow_id: str, request: Request) -> JSONResponse:
        """P1: Matt's file-metadata decision for one file of a package run.

        Inputs: JSON ``{request_key, file_key, revision, approved_fields[], corrections[{field, value, target?,
        raw_id?, note?}], relevance}``; the run in the path; Matt's identity. ``source_type`` takes the registry's kinds
        (messaging, ai_chat, document, media, other); ``source_party`` takes first, second, third or unresolved (with
        ``raw_id``). Output: the stored decision with
        ``delivery_state`` (``applied`` 200, ``rejected`` 409, ``send_failed`` 404/503 with ``retry``). Effects: one
        ``intake.package_review_decision`` row, then the ``metadata_decision`` Update. Pick it at P1; the run then
        releases that file to chunking. 403 for anyone but Matt (test mode aside).
        """
        return await decide("metadata", workflow_id, request)

    @app.post(PREFIX + "/runs/{workflow_id}/chunk-decision", tags=["review"])
    async def chunk_decision(workflow_id: str, request: Request) -> JSONResponse:
        """P2: Matt's chunk-plan decision for one file: approve it, or correct boundaries, speakers and dates.

        Inputs: JSON ``{request_key, file_key, plan_revision, approve, corrections[{kind, target, value, scope,
        note?}], relevance[{target, value}]}``. Output and effects as the P1 route, with the ``chunk_decision``
        Update. A boundary correction cannot ride on ``approve`` (the run re-chunks and waits again).
        """
        return await decide("chunks", workflow_id, request)

    @app.post(PREFIX + "/runs/{workflow_id}/candidate-decision", tags=["review"])
    async def candidate_decision(workflow_id: str, request: Request) -> JSONResponse:
        """P3: Matt's decision on a batch of held Brain candidates, before anything commits.

        Inputs: JSON ``{request_key, batch_key, revision, ticked[], rejected[], corrections[{candidate, field,
        value}], flags{candidate: {known_original?, evidence_candidate?, hindsight?, note?}}, relevance{candidate:
        value}, conflicts[{conflict, action, value?, note?}]}``. Output and effects as the P1 route, with the
        ``candidate_decision`` Update. Unticked items stay held.
        """
        return await decide("candidates", workflow_id, request)

    @app.post(PREFIX + "/runs/{workflow_id}/commit-decision", tags=["review"])
    async def commit_decision(workflow_id: str, request: Request) -> JSONResponse:
        """The final commit: Matt commits (or rejects) one file's context output.

        Inputs: JSON ``{request_key, file_key, revision, commit | reject, reason?, relevance?}`` (exactly one of commit
        and reject); ``revision`` is the commit-pause revision from ``pending_reviews``. Output and effects as the P1
        route, with the ``commit_decision`` Update. Commit makes the file current: the run publishes its verified
        generation to the catalog and recovers its created works (nothing about the file is current before this).
        Reject keeps every draft unpublished; the file is listed under ``restartable`` until a restart. Only Matt
        decides (403 for agents and service accounts); a test-client commit on the parity run publishes nothing.
        Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).
        """
        return await decide("commit", workflow_id, request)

    @app.post(PREFIX + "/runs/{workflow_id}/restart", tags=["review"])
    async def restart(workflow_id: str, request: Request) -> JSONResponse:
        """Restart a rejected file's stage once its cause is corrected; the file then pauses for Matt again.

        Inputs: JSON ``{request_key, file_key, stage?, reason?}`` (``stage`` metadata or chunks; empty = the stage that
        was rejected). Any signed-in caller may send it: an agent with its verified Logto token, or Matt. Output:
        ``{restart_id, workflow_id, file_key, requested_by, outcome}`` with the run's answer (``restarting`` and the
        stage). Effects: one ``restart_stage`` Update whose ID is ``rst_`` + a hash of the run and request key, so a
        resend is idempotent; nothing is stored here and nothing is committed: the re-run output is a draft again.
        409 when the file is not rejected or the stage is not allowed; 404 when the run is gone.
        Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).
        """
        _check_workflow_id(workflow_id)
        subject = str(getattr(request.state, "subject_uid", "") or "")
        if not subject:
            raise HTTPException(403, "A restart needs a signed-in identity")
        try:
            body = RestartRequest.model_validate_json(await request.body())
        except ValidationError as exc:
            raise HTTPException(422, "Invalid restart: " + str(exc)) from None
        update_id = restart_id(workflow_id, body.request_key)
        payload = {
            "request_id": update_id,
            "file_key": body.file_key,
            "stage": body.stage or "",
            "reason": body.reason or "",
            "requested_by": subject,
        }
        try:
            result = await temporal().send_decision(workflow_id, RESTART_UPDATE, payload, update_id)
        except SendError as exc:
            return JSONResponse(
                status_code=SEND_STATUS.get(exc.kind, 503),
                content={
                    "restart_id": update_id,
                    "workflow_id": workflow_id,
                    "file_key": body.file_key,
                    "requested_by": subject,
                    "error": exc.message,
                },
            )
        return JSONResponse(
            status_code=200,
            content={
                "restart_id": update_id,
                "workflow_id": workflow_id,
                "file_key": body.file_key,
                "requested_by": subject,
                "outcome": result.outcome,
                "run_id": result.run_id,
            },
        )

    @app.post(PREFIX + "/decisions/{decision_id}/send", tags=["review"])
    async def resend(decision_id: str, request: Request) -> JSONResponse:
        """Resend a stored decision to its run: the retry path after a failed send.

        Inputs: the decision ID a decision route returned; the caller's identity (Matt, or the test client for its
        own test decision on a listed run). Output: the decision view, as the decision routes answer. Effects: one
        Update (none when already applied) and one journal UPDATE. 404 when no such decision is stored.
        """
        try:
            book = journal()
            stored = await book.get(decision_id)
        except JournalUnavailable as exc:
            raise HTTPException(503, f"Decision store unavailable, nothing sent: {exc}") from None
        if stored is None:
            raise HTTPException(404, f"No stored review decision {decision_id}")
        _, _, is_test = authorize_decision(request, stored["workflow_id"], env())
        if is_test and not stored["is_test"]:
            raise HTTPException(403, "The test client cannot resend Matt's decision")
        status, view = await deliver_for_review(book, temporal(), stored)
        return JSONResponse(status_code=status, content=view)

    @app.get(LOOKUP_PREFIX + "/{decision_id}", tags=["review"])
    async def lookup(decision_id: str) -> dict[str, Any]:
        """Return one stored decision for the workflow's own check before it applies it (task S1's lookup Activity).

        Inputs: the decision ID (the Update ID the run received). Output: ``{decision_id, workflow_id, pause,
        file_key, batch_key, revision, actor_subject, actor_kind, stored_at, delivery_state, payload}``; ``payload``
        is the Update argument as sent. Effects: one journal SELECT. Under ``/v1``, so it has no identity layer (the
        tailnet is the boundary, like every ``/v1`` route) and it only reads. 404 when not stored, 503 when the
        store is unavailable. Pick it from the workflow; people use the ``/api/review`` routes.
        """
        try:
            stored = await journal().get(decision_id)
        except JournalUnavailable as exc:
            raise HTTPException(503, f"Decision store unavailable: {exc}") from None
        if stored is None:
            raise HTTPException(404, f"No stored review decision {decision_id}")
        return lookup_view(stored)

    @app.get(PREFIX + "/runs/{workflow_id}/files/{file_key}/device-holder", tags=["review"])
    async def device_holder(
        workflow_id: str, file_key: str, request: Request, revision: int = Query(ge=0),
    ) -> dict[str, Any]:
        """Read a registry suggestion for the owner's exact pending SMS metadata review."""
        _check_workflow_id(workflow_id)
        subject = str(getattr(request.state, "subject_uid", "") or "")
        principal = str(getattr(request.state, "principal", "") or "")
        if not subject or not _owner_check()(subject, principal):
            raise HTTPException(403, "The device holder suggestion needs the owner session")
        try:
            run = await temporal().pending(workflow_id)
        except SendError as exc:
            raise HTTPException(SEND_STATUS.get(exc.kind, 503), exc.message) from None
        pending = run.pending or {}
        if pending.get("workflow_id") != workflow_id:
            raise HTTPException(409, "The file is no longer waiting on this metadata review")
        for review in pending.get("reviews") or []:
            if (review.get("file_key"), review.get("pause"), review.get("revision")) != (file_key, "P1", revision):
                continue
            proposal = review.get("proposal") or {}
            if proposal.get("file_key") != file_key or proposal.get("revision") != revision:
                break
            return {"suggestion": await _sms_device_holder(proposal)}
        raise HTTPException(409, "The file is no longer waiting on this metadata review")

    @app.get(PREFIX + "/pending", tags=["review"])
    async def pending(
        request: Request,
        workflow_id: str | None = Query(default=None, max_length=512),
        limit: int = Query(default=50, ge=1, le=MAX_PENDING_LIMIT),
    ) -> dict[str, Any]:
        """List what waits on Matt: each run's ``pending_reviews`` query answer.

        Inputs: optional ``workflow_id`` (one run); otherwise up to ``limit`` running package runs. Any signed-in
        caller may read (the agent lists what waits; only Matt decides). Output: ``{runs: [{workflow_id, run_id, started_at,
        pending, error}], truncated}``; ``started_at`` is the run's start time (ISO), so the Workbench can pick the
        newest of a package's open runs. Effects: Temporal list and query calls only; nothing is stored.
        """
        if not getattr(request.state, "subject_uid", ""):
            raise HTTPException(403, "Listing reviews needs a signed-in identity")
        client = temporal()
        try:
            if workflow_id:
                _check_workflow_id(workflow_id)
                run = await client.pending(workflow_id)
                return {"runs": [vars(run)], "truncated": False}
            listing = await client.pending_all(limit)
        except SendError as exc:
            raise HTTPException(SEND_STATUS.get(exc.kind, 503), exc.message) from None
        return {"runs": [vars(run) for run in listing.runs], "truncated": listing.truncated}
