"""Invoke atomic placement steps on the existing Platform, as child-process steps of the Go worker.

Since 2026-11-16 (task pymove) the Go worker runs each function below as a capped child process
(``python -m server.pystep <name>``, engine/steprunner); the Intake Python worker is gone.

The Go workflow supplies frozen plan references only. The existing Platform owns
membership and B2 placement; these Activities do not infer source membership,
start legacy Accept or add another execution service. A placement is a move
(Matt 2026-11-23): after publish, relocate points the package members at the new
home and delete-source hides one exact planned source key per call.
"""

from __future__ import annotations

import asyncio
import os
import re
from contextlib import suppress

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError


def placement_request(command: dict, stage: str) -> tuple[str, dict]:
    """Validate immutable plan/index references and return path ID plus the API body.

    Inputs: workflow reference and atomic stage. Output: bounded coordinates.
    Effects: none; no object paths, source payloads or runtime URLs are accepted.
    """
    if not isinstance(command, dict) or set(command) - {"plan_id", "plan_digest", "member_index"}:
        raise ValueError(
            "Placement Activities accept only saved plan references and an optional index"
        )
    plan = command.get("plan_id")
    digest = command.get("plan_digest")
    if not isinstance(plan, str) or not re.fullmatch(r"placement_[a-f0-9]{32}", plan):
        raise ValueError("An exact saved placement plan ID is required")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("The reviewed placement plan digest is required")
    body = {"plan_digest": digest}
    if stage in ("copy", "verify", "delete_source"):
        index = command.get("member_index")
        if type(index) is not int or index < 0:
            raise ValueError("Copy/verify/delete_source requires a non-negative frozen member index")
        body["member_index"] = index
    elif stage not in ("prepare", "publish", "relocate") or "member_index" in command:
        raise ValueError("Prepare/publish/relocate do not accept a member index")
    return plan, body


async def _invoke(command: dict, stage: str) -> dict:
    """Call one existing Platform operation while heartbeating its immutable reference.

    Inputs: plan reference/stage. Output: bounded receipt reference. Effects: one
    private-tailnet HTTP request; server owns locking, copy verification and receipts.
    """
    try:
        plan, body = placement_request(command, stage)
    except ValueError as exc:
        raise ApplicationError(str(exc), type="PlacementInvalid", non_retryable=True) from None
    base = os.getenv("PROPRIA_PLACEMENT_PLATFORM_URL") or os.getenv("PLATFORM_API_URL")
    if not base:
        raise ApplicationError(
            "Set PROPRIA_PLACEMENT_PLATFORM_URL to the existing private Platform API",
            type="PlacementConfiguration",
            non_retryable=True,
        )

    async def heartbeat():
        """Keep one long-running HTTP Activity observable without sending source payloads.

        Outside a Temporal Activity (a Go python-step child, engine/pystep, which heartbeats for the
        child) there is nothing to report to, so it only waits. Claude Code · Opus 5.5 · 2026-11-16.
        """
        while True:
            if activity.in_activity():
                activity.heartbeat(
                    {"plan_id": plan, "stage": stage, "member_index": body.get("member_index")}
                )
            await asyncio.sleep(15)

    pulse = asyncio.create_task(heartbeat())
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(None, connect=20, pool=20)) as client:
            response = await client.post(
                base.rstrip("/") + f"/v1/studio/placement/plans/{plan}/activities/{stage}",
                json=body,
            )
        if response.status_code != 200:
            try:
                error = response.json()
                message = str(
                    error.get("detail")
                    or error.get("error", {}).get("message")
                    or "Placement failed"
                )
            except (ValueError, AttributeError):
                message = f"Platform placement returned HTTP {response.status_code}"
            busy = "Another Activity is still running" in message
            raise ApplicationError(
                message,
                type="PlacementActivityFailed",
                non_retryable=response.status_code in (400, 403, 404, 409, 422) and not busy,
            )
        result = response.json()
        if result.get("plan_id") != plan or result.get("plan_digest") != body["plan_digest"]:
            raise ApplicationError(
                "Platform returned a different placement reference",
                type="PlacementReceiptMismatch",
                non_retryable=True,
            )
        return result
    except httpx.HTTPError:
        raise ApplicationError(
            "Platform placement connection failed; retry reconciles retained receipts",
            type="PlacementConnection",
        ) from None
    finally:
        pulse.cancel()
        with suppress(asyncio.CancelledError):
            await pulse


@activity.defn(name="prepare_container_placement")
async def prepare_container_placement(command: dict) -> dict:
    """Validate all frozen source/destination pins and return count; performs no source copies."""
    return await _invoke(command, "prepare")


@activity.defn(name="copy_container_placement_member")
async def copy_container_placement_member(command: dict) -> dict:
    """Copy one pinned member and return its durable receipt; retain the original version."""
    return await _invoke(command, "copy")


@activity.defn(name="verify_container_placement_member")
async def verify_container_placement_member(command: dict) -> dict:
    """Compare exact source/destination bytes and return proof; do not publish or remove sources."""
    return await _invoke(command, "verify")


@activity.defn(name="publish_container_placement")
async def publish_container_placement(command: dict) -> dict:
    """Publish verified location mappings and a receipt, retaining originals and membership."""
    return await _invoke(command, "publish")


@activity.defn(name="relocate_container_placement")
async def relocate_container_placement(command: dict) -> dict:
    """Point the published files' package members at their verified home; idempotent, no B2 call."""
    return await _invoke(command, "relocate")


@activity.defn(name="delete_container_placement_source")
async def delete_container_placement_source(command: dict) -> dict:
    """Hide one relocated member's exact source key after re-checking its destination; B2 keeps the version."""
    return await _invoke(command, "delete_source")


ACTIVITIES = [
    prepare_container_placement,
    copy_container_placement_member,
    verify_container_placement_member,
    publish_container_placement,
    relocate_container_placement,
    delete_container_placement_source,
]
