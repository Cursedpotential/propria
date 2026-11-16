"""Carry out Container Studio approvals for the Go approval workflow by calling the Platform API.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S4 of E1; owner 2026-11-15 23:58:
> "Needs to be a temporal activity")_

The Go workflow ``ContainerStudioProposalWorkflow`` (``modules/engine/studioproposal``) waits for
Matt and passes only references (proposal ID, stored decision ID). The Platform API, where
Container Studio is mounted, owns the stored decision and the create/adopt code; these Activities
make one private-tailnet call each, the same way the placement Activities do
(``container_placement_activities``), and start nothing else.
"""

from __future__ import annotations

import asyncio
import os
import re
from contextlib import suppress

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

EXECUTE_ACTIVITY = "execute_container_studio_proposal"
REMIND_ACTIVITY = "remind_container_studio_proposal"
_PROPOSAL = re.compile(r"prop_[a-f0-9]{32}")
_DECISION = re.compile(r"dec_[a-f0-9]{32}")


def proposal_reference(command: dict, *, decision: bool) -> tuple[str, str | None]:
    """Check a workflow's reference and return the proposal ID (and decision ID when ``decision``).

    Inputs: ``{"proposal_id"}`` or ``{"proposal_id", "decision_id"}``, nothing else. Output: the
    IDs. Raises ValueError for any other key or a malformed ID, so nothing can be interpolated
    into the route. Pure.
    """
    allowed = {"proposal_id", "decision_id"} if decision else {"proposal_id"}
    if not isinstance(command, dict) or set(command) - allowed:
        raise ValueError(
            "Proposal Activities accept only a proposal ID and, to carry one out, a decision ID"
        )
    proposal = command.get("proposal_id")
    if not isinstance(proposal, str) or not _PROPOSAL.fullmatch(proposal):
        raise ValueError("An exact proposal ID is required")
    if not decision:
        return proposal, None
    chosen = command.get("decision_id")
    if not isinstance(chosen, str) or not _DECISION.fullmatch(chosen):
        raise ValueError("An exact stored decision ID is required")
    return proposal, chosen


async def _post(path: str, heartbeat: dict) -> dict:
    """POST one private Platform route while heartbeating; refusals become final Activity errors.

    Output: the route's JSON. 400/403/404/409/422 are final (the decision is unknown, not Matt's,
    or already decided); 5xx and connection failures are retried by the workflow's retry policy.
    """
    base = os.getenv("PROPRIA_PLACEMENT_PLATFORM_URL") or os.getenv("PLATFORM_API_URL")
    if not base:
        raise ApplicationError(
            "Set PROPRIA_PLACEMENT_PLATFORM_URL to the existing private Platform API",
            type="ProposalConfiguration",
            non_retryable=True,
        )

    async def pulse():
        """Keep the call observable without sending any payload."""
        while True:
            activity.heartbeat(heartbeat)
            await asyncio.sleep(15)

    task = asyncio.create_task(pulse())
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(None, connect=20, pool=20)) as client:
            response = await client.post(base.rstrip("/") + path, json={})
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code != 200:
            error = data.get("error") if isinstance(data, dict) else None
            message = error.get("message") if isinstance(error, dict) else None
            raise ApplicationError(
                message or f"Platform returned HTTP {response.status_code}",
                type="ProposalActivityFailed",
                non_retryable=response.status_code in (400, 403, 404, 409, 422),
            )
        return data
    except httpx.HTTPError:
        raise ApplicationError(
            "Platform connection failed; the retry replays the stored decision",
            type="ProposalConnection",
        ) from None
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


@activity.defn(name=EXECUTE_ACTIVITY)
async def execute_container_studio_proposal(command: dict) -> dict:
    """Carry out Matt's stored decision once; output ``{"status", "body"}`` (references only).

    Input: ``{"proposal_id", "decision_id"}``. Effects: the Platform API runs the approved
    create/adopt and records the outcome on the proposal; a repeat returns the recorded outcome.
    A failed command is an outcome, not an error.
    """
    try:
        proposal, decision = proposal_reference(command, decision=True)
    except ValueError as exc:
        raise ApplicationError(str(exc), type="ProposalInvalid", non_retryable=True) from None
    return await _post(
        f"/v1/studio/proposals/{proposal}/decisions/{decision}/execute",
        {"proposal_id": proposal, "decision_id": decision},
    )


@activity.defn(name=REMIND_ACTIVITY)
async def remind_container_studio_proposal(command: dict) -> dict:
    """Count one 24-hour reminder on a waiting proposal; ``waiting`` False ends the workflow.

    Input: ``{"proposal_id"}``. Effects: the proposal row's reminder count. Push notifications
    are later (owner, 2026-11-16 C6: "send links for now").
    """
    try:
        proposal, _ = proposal_reference(command, decision=False)
    except ValueError as exc:
        raise ApplicationError(str(exc), type="ProposalInvalid", non_retryable=True) from None
    return await _post(f"/v1/studio/proposals/{proposal}/reminders", {"proposal_id": proposal})


ACTIVITIES = [execute_container_studio_proposal, remind_container_studio_proposal]
