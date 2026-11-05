"""Stage Container Studio Accept through the imported library and dispatch the Go move workflow.

The workflow marks and moves the container before it publishes to Intake. Acknowledge
Studio only when the verified transfer and catalog receipt returns.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from fastapi import FastAPI, HTTPException, Request

log = logging.getLogger(__name__)

UNIT_CONTRACT = "container-studio.unit/v1"
WORKFLOW = "ContainerAcceptWorkflowV2"
MAX_BODY = 256 * 1024 * 1024
B2_BUCKET = "salem-data"
B2_OUTBOX_PREFIX = "consignatio/.propria/runtime/container-studio/outbox/"


class AcceptError(Exception):
    """An Accept the caller must fix; ``status`` is the HTTP status it maps to."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def bundle_bytes(bundle: dict) -> bytes:
    """Encode the exact bytes whose SHA-256 identifies the Studio outbox bundle."""
    return json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def bundle_hash(bundle: dict) -> str:
    """Return the SHA-256 the kit computes for a bundle."""
    return hashlib.sha256(bundle_bytes(bundle)).hexdigest()


def retain_worker_bundle(bundle: dict, digest: str, outbox_id: str) -> str:
    """Publish an exact-version B2 handoff from Studio to the existing worker.

    Inputs: validated bundle metadata and outbox pins. Output: exact B2 version. Effects:
    reads or creates one internal object, then hashes a versioned readback. Use after the
    authoritative Studio outbox has been saved. No source bytes or Intake rows are written.
    """
    body = bundle_bytes(bundle)
    if len(body) > MAX_BODY:
        raise AcceptError(413, "Container Studio bundle metadata exceeds the handoff limit")
    if hashlib.sha256(body).hexdigest() != digest:
        raise AcceptError(409, "The staged Studio bundle differs from the requested checksum")
    from app.repo.object_store_client import get_store_client
    from botocore.exceptions import BotoCoreError, ClientError

    key = f"{B2_OUTBOX_PREFIX}{outbox_id}/{digest}.json"
    try:
        client = get_store_client("b2")
        try:
            result = client.head_object(Bucket=B2_BUCKET, Key=key)
        except ClientError as exc:
            if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") != 404:
                raise
            result = client.put_object(
                Bucket=B2_BUCKET,
                Key=key,
                Body=body,
                ContentType="application/json",
            )
        version = result.get("VersionId")
        if not version or version == "null":
            raise AcceptError(503, "B2 did not return the staged bundle's exact version")
        response = client.get_object(Bucket=B2_BUCKET, Key=key, VersionId=version)
        with response["Body"] as stream:
            readback = hashlib.sha256()
            if response.get("VersionId") != version or response.get("ContentLength") != len(body):
                raise AcceptError(409, "B2 bundle handoff length or version differs from the Studio outbox")
            while chunk := stream.read(1024 * 1024):
                readback.update(chunk)
        if readback.hexdigest() != digest:
            raise AcceptError(409, "B2 bundle handoff checksum differs from the Studio outbox")
        return version
    except (BotoCoreError, ClientError, OSError, ValueError) as exc:
        raise AcceptError(503, "Cannot stage the worker bundle through the existing Case Bible B2 binding") from exc


def outbox_id_for(container_id: str, digest: str) -> str:
    """Return the kit's outbox ID for a container and bundle hash (propria_containerkit.workspace.digest_id)."""
    raw = f"outbox\x1f{container_id}\x1f{digest}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def check_bundle(bundle: Any, digest: str, outbox_id: str) -> str:
    """Validate a staged bundle before anything is written. Output: the container ID.

    Inputs: bundle, claimed SHA-256, claimed outbox ID. Effects: none. Raises AcceptError naming the problem: wrong
    contract (422), hash mismatch (422), outbox ID that is not the kit's ID for this container and hash (422), no
    kept package (422).
    """
    if not isinstance(bundle, dict) or bundle.get("contract") != UNIT_CONTRACT:
        raise AcceptError(422, f"Bundle contract must be {UNIT_CONTRACT}")
    container = bundle.get("container") or {}
    container_id = str(container.get("id") or "")
    if not container_id:
        raise AcceptError(422, "Bundle names no container")
    if bundle_hash(bundle) != digest:
        raise AcceptError(422, "Bundle SHA-256 does not match bundle_hash; re-stage it in Container Studio")
    if outbox_id_for(container_id, digest) != outbox_id:
        raise AcceptError(422, "Idempotency-Key is not the Container Studio outbox ID for this container and hash")
    if not bundle.get("packages"):
        raise AcceptError(422, "No kept package: mark at least one package Keep in Container Studio before Accept")
    return container_id


def matter_id() -> str:
    """Return the approved matter (PROFFER_MATTER_ID), or raise AcceptError 503 naming the setting."""
    from server.case_management.authoritative_case_scope import configured_matter_id

    try:
        return configured_matter_id()
    except ValueError as exc:
        raise AcceptError(503, str(exc)) from None


@dataclass
class AcceptService:
    """Accept for the Platform API: stores bundles, starts ContainerAcceptWorkflow, acknowledges the kit outbox.

    ``workspace`` is the mounted kit's SurrealWorkspace (None when the kit is not mounted; then acknowledgement is
    left to the next Accept of the same bundle). Built once by ``register_accept``.
    """

    workspace: Any = None
    env: dict[str, str] = field(default_factory=lambda: dict(os.environ))
    _waiters: dict[str, asyncio.Task] = field(default_factory=dict, repr=False)

    async def _stage_bundle(self, outbox_id: str, digest: str) -> str:
        """Read the library's staged bundle and return its exact B2 handoff version."""
        if self.workspace is None or not self.workspace.runtime_status()["connected"]:
            raise AcceptError(503, "Container Studio library workspace is unavailable")
        stored = await asyncio.to_thread(self.workspace.get_outbox, outbox_id)
        if not stored or stored["bundle_hash"] != digest:
            raise AcceptError(409, "Stage this exact container bundle in the hosted Studio outbox before Accept")
        return await asyncio.to_thread(retain_worker_bundle, stored["payload"], digest, outbox_id)

    async def _client(self):
        """Connect to Temporal, or raise AcceptError 503 naming TEMPORAL_ADDRESS / PROPRIA_WORKSPACE_WORKFLOW_QUEUE."""
        from temporalio.client import Client

        address = self.env.get("TEMPORAL_ADDRESS", "")
        if not address:
            raise AcceptError(503, "Set TEMPORAL_ADDRESS so Accept can start ContainerAcceptWorkflow")
        if not self.env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", ""):
            raise AcceptError(503, "Set PROPRIA_WORKSPACE_WORKFLOW_QUEUE to the Go workflow task queue")
        return await Client.connect(address, namespace=self.env.get("TEMPORAL_NAMESPACE", "default"))

    async def import_bundle(self, bundle: dict, digest: str, outbox_id: str, subject: str) -> dict:
        """Accept one staged Container Studio bundle into the platform catalog.

        Inputs: the UnitBundle, its SHA-256, the kit outbox ID (the idempotency key) and the signed-in subject.
        Output: {state: "accepted", receipt} when the workflow has finished, else {state: "submitted", workflow_id}.
        Side effects: Studio outbox and version-pinned B2 handoff, one ContainerAcceptWorkflow start (existing run reused),
        and a background wait that acknowledges the kit outbox when the workflow completes. Raises AcceptError.
        Use it for the embedded Accept button; ``/v1/units/import`` wraps it for the desktop build.
        """
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
        from temporalio.exceptions import WorkflowAlreadyStartedError

        if not subject.strip():
            raise AcceptError(403, "Send X-Propria-Subject (or X-authentik-uid) with the signed-in subject")
        container_id = check_bundle(bundle, digest, outbox_id)
        matter = matter_id()
        bundle_version = await self._stage_bundle(outbox_id, digest)
        client = await self._client()
        workflow_id = "accept-v2-" + outbox_id
        command = {
            "subject": subject,
            "matter_id": matter,
            "outbox_id": outbox_id,
            "bundle_hash": digest,
            "bundle_version": bundle_version,
            "container_id": container_id,
            "activity_task_queue": self.env.get("TEMPORAL_TASK_QUEUE", "superindex"),
        }
        try:
            handle = await client.start_workflow(
                WORKFLOW,
                command,
                id=workflow_id,
                task_queue=self.env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
                execution_timeout=timedelta(hours=24),
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
                rpc_timeout=timedelta(seconds=10),
            )
        except WorkflowAlreadyStartedError:
            handle = client.get_workflow_handle(workflow_id)
        result = await self._workflow_status(handle, outbox_id)
        if result["state"] != "submitted":
            return result
        if outbox_id not in self._waiters or self._waiters[outbox_id].done():
            task = asyncio.create_task(self._ack_when_done(handle, outbox_id), name="accept-ack-" + outbox_id)
            self._waiters[outbox_id] = task
            task.add_done_callback(lambda _: self._waiters.pop(outbox_id, None))
        return result

    async def status(self, outbox_id: str) -> dict:
        """Read a Studio outbox's durable Temporal status and reconcile a verified receipt on demand."""
        from temporalio.service import RPCError, RPCStatusCode

        workflow_id = "accept-v2-" + outbox_id
        client = await self._client()
        try:
            return await self._workflow_status(client.get_workflow_handle(workflow_id), outbox_id)
        except RPCError as exc:
            if exc.status == RPCStatusCode.NOT_FOUND:
                return {"state": "staged", "outbox_id": outbox_id}
            raise

    async def _workflow_status(self, handle: Any, outbox_id: str) -> dict:
        """Map Temporal execution state to the desktop tray, acknowledging completed receipts."""
        from temporalio.client import WorkflowExecutionStatus, WorkflowFailureError

        result = {"outbox_id": outbox_id, "workflow_id": handle.id}
        status = (await handle.describe(rpc_timeout=timedelta(seconds=10))).status
        if status == WorkflowExecutionStatus.COMPLETED:
            receipt = await handle.result(follow_runs=False, rpc_timeout=timedelta(seconds=10))
            if not receipt.get("transfer_version"):
                raise AcceptError(503, "Accept returned no verified Case Vault transfer receipt")
            await self.acknowledge(outbox_id, receipt)
            return {**result, "state": "accepted", "receipt": receipt}
        if status == WorkflowExecutionStatus.RUNNING:
            return {**result, "state": "submitted"}
        try:
            await handle.result(follow_runs=False, rpc_timeout=timedelta(seconds=10))
        except WorkflowFailureError as exc:
            cause = exc.cause
            while getattr(cause, "cause", None) is not None:
                cause = cause.cause
            detail = getattr(cause, "message", None) or str(cause)
            return {**result, "state": "failed", "detail": detail}
        return {**result, "state": "submitted"}

    async def acknowledge(self, outbox_id: str, receipt: dict) -> None:
        """Acknowledge the kit outbox with the workflow receipt; no-op when the kit is not mounted here.

        The kit refuses an acknowledgement that does not echo the exact bundle hash and a platform record ID, so a
        speculative success is impossible. An already-acknowledged outbox with the same receipt is a no-op.
        """
        if self.workspace is None or not receipt.get("transfer_version"):
            return
        await asyncio.to_thread(self.workspace.acknowledge_outbox, outbox_id, receipt)

    async def _ack_when_done(self, handle: Any, outbox_id: str) -> None:
        """Wait for the workflow and acknowledge the outbox; a failure is logged and left for the next Accept."""
        try:
            receipt = await handle.result()
            await self.acknowledge(outbox_id, receipt)
        except Exception:  # the next Accept of this bundle retries; the error must not escape the task
            log.exception("container accept %s did not complete; Accept again to retry", outbox_id)

    async def stop(self) -> None:
        """Cancel pending acknowledgement waits (the workflows keep running; the next Accept acknowledges)."""
        tasks = tuple(self._waiters.values())
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError, Exception):
                await task


def subject_of(request: Request) -> str:
    """Return the signed-in subject from X-Propria-Subject or X-authentik-uid (403 when they disagree)."""
    first = request.headers.get("X-Propria-Subject", "").strip()
    second = request.headers.get("X-authentik-uid", "").strip()
    if first and second and first != second:
        raise HTTPException(403, "X-Propria-Subject and X-authentik-uid disagree")
    return (first or second)[:512]


def register_accept(app: FastAPI, service: AcceptService) -> None:
    """Add POST /v1/units/import, the desktop build's door to Accept.

    Inputs: the Platform API app and its AcceptService. Outputs: none. Side effects: one route under /v1/ (open on the
    tailnet; no token, owner rule 2026-10-31). Body and headers are exactly what the kit's PlatformPublisher sends:
    {bundle_hash, bundle}, Idempotency-Key = outbox ID, X-Unit-Contract, X-Unit-Bundle-SHA256.
    """

    @app.post("/v1/units/import", status_code=202, tags=["container-studio"])
    async def import_unit_bundle(request: Request) -> dict:
        """Accept a Container Studio UnitBundle into the platform catalog (plan C4).

        Inputs: JSON {bundle_hash, bundle}; headers Idempotency-Key (outbox ID), X-Unit-Contract,
        X-Unit-Bundle-SHA256, X-Propria-Subject. Output: {state: accepted|submitted, outbox_id, workflow_id,
        receipt?}. Side effects: import record, ContainerAcceptWorkflow start. 422 for a bad bundle, 409 for a
        different bundle under the same key, 503 naming a missing setting. Pick it only from the desktop build; the
        embedded kit calls AcceptService directly.
        """
        raw = await request.body()
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "Bundle exceeds 256 MiB; accept it from the embedded Container Studio")
        try:
            body = json.loads(raw)
        except ValueError:
            raise HTTPException(422, "Body must be JSON {bundle_hash, bundle}") from None
        digest = str(body.get("bundle_hash") or "")
        if request.headers.get("X-Unit-Contract", UNIT_CONTRACT) != UNIT_CONTRACT:
            raise HTTPException(422, f"X-Unit-Contract must be {UNIT_CONTRACT}")
        if request.headers.get("X-Unit-Bundle-SHA256", digest) != digest:
            raise HTTPException(422, "X-Unit-Bundle-SHA256 differs from bundle_hash")
        try:
            return await service.import_bundle(
                body.get("bundle"), digest, request.headers.get("Idempotency-Key", ""), subject_of(request)
            )
        except AcceptError as exc:
            raise HTTPException(exc.status, str(exc)) from None


__all__ = [
    "AcceptError",
    "AcceptService",
    "bundle_hash",
    "check_bundle",
    "outbox_id_for",
    "register_accept",
]
