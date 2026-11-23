"""Matt's upload button: files and folders go straight to B2 in parts, then a Temporal workflow places them.

> _Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload)_

Matt, 2026-11-23 10:03: "I also need an upload button.  That will handle large file and directories and zips". 10:24:
skip "the detection process and the candidate process and just allow me to place it in the in the container and select
what it is". Landing ``salem-data/uploads/<date>/<batch>/`` (his pick). 09:00: "shouldn't all of that be handled [by]
temporal?"

Routes (on the mounted kit, so under ``/api/studio/api/uploads``; behind the Workbench identity middleware). Every
write needs Matt's identity, the check the kit's create/adopt routes use (``membership_api.is_owner``):

- ``POST   /batches``                                   create a batch with its placement chosen up front
- ``GET    /batches/{batch_id}``                        the batch, its file counts and its workflow's state
- ``POST   /batches/{batch_id}/files``                  start one file's multipart upload (or resume it)
- ``GET    /batches/{batch_id}/files/{file_id}/part-urls?first=&count=``   a page of presigned part URLs
- ``GET    /batches/{batch_id}/files/{file_id}/parts``  the parts B2 already has (resume)
- ``POST   /batches/{batch_id}/files/{file_id}/complete``                  finish one file
- ``POST   /batches/{batch_id}/files/{file_id}/abort``  abort one file
- ``POST   /batches/{batch_id}/abort``                  close the batch without placing it
- ``POST   /batches/{batch_id}/complete``               seal it and start ``ContainerStudioUploadPlaceWorkflow``

Errors are ``{"error": {"code", "message", ...}, "retryable": bool}``. The browser PUTs parts straight to B2; this
module signs and makes every other B2 call (``app.repo.upload_store_client``). Sibling followed:
``server/studio/detection.py`` (Temporal start and describe from the Platform API) and ``server/studio/placement.py``
(routes on the kit app with its workspace).
"""

from __future__ import annotations

import asyncio
import os
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

WORKFLOW = "ContainerStudioUploadPlaceWorkflow"
WORKFLOW_PREFIX = "container-studio-upload-"
PROGRESS_QUERY = "progress"


def workflow_id_for(batch_id: str) -> str:
    """The one workflow ID of a batch: a second complete joins the run already going. Pure."""
    return WORKFLOW_PREFIX + batch_id


def error(status: int, code: str, message: str, retryable: bool = False, **details: Any) -> JSONResponse:
    """The upload routes' error shape: ``{"error": {"code", "message", ...}, "retryable"}``."""
    return JSONResponse({"error": {"code": code, "message": message, **details}, "retryable": retryable},
                        status_code=status)


class CreateBatch(BaseModel):
    """Matt's batch: an existing ``container_id`` or a new ``container_label``, the package type and package name."""

    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(min_length=1, max_length=256)
    container_id: str | None = Field(default=None, max_length=200)
    container_label: str | None = Field(default=None, max_length=512)
    package_type: str = Field(min_length=1, max_length=200)
    package_label: str = Field(min_length=1, max_length=200)


class AddFile(BaseModel):
    """One file: its path inside the batch (folders kept as picked), its size in bytes and its content type."""

    model_config = ConfigDict(extra="forbid")
    relative_path: str = Field(min_length=1, max_length=1024)
    size: StrictInt = Field(ge=0)
    content_type: str | None = Field(default=None, max_length=255)


class Part(BaseModel):
    """One uploaded part: its number and the ETag B2 answered the browser's PUT with."""

    model_config = ConfigDict(extra="forbid")
    part_number: StrictInt = Field(ge=1, le=10_000)
    etag: str = Field(min_length=1, max_length=200)


class CompleteFile(BaseModel):
    """Every part of the file, as the browser collected them."""

    model_config = ConfigDict(extra="forbid")
    parts: list[Part] = Field(min_length=1, max_length=10_000)


class UploadWorkflowService:
    """Start ``ContainerStudioUploadPlaceWorkflow`` for a sealed batch and read its run (as ``DetectionWorkflowService``).

    Inputs: ``TEMPORAL_ADDRESS``, ``TEMPORAL_NAMESPACE``, ``PROPRIA_WORKSPACE_WORKFLOW_QUEUE``. Raises ``RuntimeError``
    with the reason when Temporal is not configured or cannot be reached; never runs the work in the request.
    """

    def __init__(self, env: dict[str, str]):
        self.env = env

    async def _client(self):
        if not self.env.get("TEMPORAL_ADDRESS") or not self.env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE"):
            raise RuntimeError("Set TEMPORAL_ADDRESS and PROPRIA_WORKSPACE_WORKFLOW_QUEUE on the Platform API")
        from temporalio.client import Client

        return await Client.connect(self.env["TEMPORAL_ADDRESS"], namespace=self.env.get("TEMPORAL_NAMESPACE", "default"))

    def start(self, batch_id: str) -> dict[str, Any]:
        """Start (or join) the batch's workflow. Output: ``{workflow, workflow_id, run_id}``."""

        async def run() -> dict[str, Any]:
            from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

            client = await self._client()
            handle = await client.start_workflow(
                WORKFLOW, {"batch_id": batch_id}, id=workflow_id_for(batch_id),
                task_queue=self.env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE, rpc_timeout=timedelta(seconds=10))
            return {"workflow": WORKFLOW, "workflow_id": handle.id, "run_id": handle.result_run_id}

        return asyncio.run(run())

    def status(self, batch_id: str) -> dict[str, Any]:
        """The run's state (Temporal's, lower case, or ``not_found``), its progress query while running, and its result
        or error once ended. Effects: one describe, one query or result fetch; nothing is replayed or started."""

        async def run() -> dict[str, Any]:
            from temporalio.client import WorkflowFailureError
            from temporalio.service import RPCError, RPCStatusCode

            client = await self._client()
            handle = client.get_workflow_handle(workflow_id_for(batch_id))
            try:
                described = await handle.describe(rpc_timeout=timedelta(seconds=10))
            except RPCError as exc:
                if exc.status == RPCStatusCode.NOT_FOUND:
                    return {"workflow_id": handle.id, "state": "not_found"}
                raise
            state = described.status.name.lower() if described.status else "unknown"
            out: dict[str, Any] = {"workflow_id": handle.id, "run_id": described.run_id, "state": state}
            if state == "running":
                out["progress"] = await handle.query(PROGRESS_QUERY, rpc_timeout=timedelta(seconds=10))
                return out
            try:
                out["result"] = await handle.result(rpc_timeout=timedelta(seconds=10))
            except WorkflowFailureError as exc:
                cause = getattr(exc, "cause", None)
                out["error"] = str(getattr(cause, "message", None) or cause or exc)
            return out

        return asyncio.run(run())


def _objects():
    """The B2 multipart helpers (``app.repo.upload_store_client``), imported when a route first needs them."""
    from app.repo import upload_store_client

    return upload_store_client


def register_uploads(studio_app: FastAPI, workspace: Any, env: dict[str, str] | None = None, *,
                     format_registry: str | None = None, objects=None, workflows=None) -> APIRouter:
    """Add the upload routes to the mounted kit app.

    Inputs: the kit app, its workspace, the environment, the format registry file (package types), and for tests the
    B2 helpers (``objects``, default ``app.repo.upload_store_client``) and the workflow service. Output: the router.
    Effects: none until a route is called.
    """
    env = dict(os.environ) if env is None else env
    workflows = workflows or UploadWorkflowService(env)
    router = APIRouter(prefix="/api/uploads", tags=["uploads"])

    def b2():
        return objects or _objects()

    def store():
        from propria_containerkit.uploads import UploadStore

        reason = getattr(studio_app.state, "database_error", None)
        if reason:
            raise _Refused(error(503, "database_unavailable", reason, True))
        return UploadStore(workspace)

    def signed_in(request: Request) -> tuple[str, str]:
        """The signed-in subject and principal, or a 401 refusal."""
        subject = str(getattr(request.state, "subject_uid", "") or "")
        principal = str(getattr(request.state, "principal", "") or "")
        if not subject:
            raise _Refused(error(401, "not_signed_in", "Sign in to upload"))
        return subject, principal

    def matt(request: Request) -> tuple[str, str]:
        """Matt's subject and principal, or a 401/403 refusal (the kit's own owner check)."""
        from propria_containerkit.membership_api import is_owner

        subject, principal = signed_in(request)
        if not is_owner(subject, principal):
            raise _Refused(error(403, "owner_only", "Only Matt uploads and places packages"))
        return subject, principal

    def guarded(handler):
        """Run a route body, turning kit refusals and B2 errors into the error shape."""
        from propria_containerkit.membership import MembershipError

        try:
            return handler()
        except _Refused as refused:
            return refused.response
        except MembershipError as exc:
            body = dict(exc.error)
            return error(exc.status, body.pop("code", "refused"), body.pop("message", str(exc)),
                         exc.status in (502, 503), **body)
        except Exception as exc:  # B2 helper errors carry their own code and retry flag
            if type(exc).__name__ == "UploadStoreError":
                return error(exc.status, exc.code, str(exc), exc.retryable)
            if isinstance(exc, ValueError):
                return error(422, "invalid_request", str(exc))
            raise

    def file_view(row: dict) -> dict:
        return {k: row.get(k) for k in ("file_id", "relative_path", "key", "size", "content_type", "state",
                                        "upload_id", "part_size", "part_count", "version_id", "sha256")}

    @router.post("/batches", status_code=201)
    def create_batch(body: CreateBatch, request: Request):
        """Create a batch: the placement (container, package type, package name) is chosen and checked now."""
        def run():
            subject, principal = matt(request)
            from propria_containerkit.package_types import PackageTypes

            batch = store().create_batch(body.model_dump(exclude_none=True), actor=subject, principal=principal,
                                         package_types=PackageTypes(format_registry))
            return JSONResponse(_batch_view(batch), status_code=201)
        return guarded(run)

    @router.get("/batches/{batch_id}")
    def read_batch(batch_id: str, request: Request):
        """The batch, its files by state (counts and bytes) and its workflow's state. Any signed-in caller; read-only."""
        def run():
            signed_in(request)
            uploads = store()
            batch = uploads.batch(batch_id)
            out = _batch_view(batch) | {"files": uploads.counts(batch_id)}
            if batch.get("workflow_id"):
                try:
                    out["workflow"] = workflows.status(batch_id)
                except Exception as exc:  # noqa: BLE001 - Temporal down: the batch still reads, the reason is shown
                    out["workflow"] = {"state": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
            return out
        return guarded(run)

    @router.post("/batches/{batch_id}/files", status_code=201)
    def add_file(batch_id: str, body: AddFile, request: Request):
        """Start one file's multipart upload, or hand back the one already started for this path (resume)."""
        def run():
            matt(request)
            uploads, objects_ = store(), b2()
            plan = uploads.plan_file(batch_id, relative_path=body.relative_path, size=body.size,
                                     content_type=body.content_type)
            existing = plan["existing"]
            if existing and existing.get("state") in ("uploading", "complete"):
                row = existing
            else:
                part_size, part_count = objects_.part_plan(body.size)
                if body.size == 0:
                    version = objects_.put_empty(plan["key"], body.content_type)
                    row = uploads.add_file(batch_id, relative_path=body.relative_path, size=0,
                                           content_type=body.content_type, key=plan["key"], upload_id=None,
                                           part_size=0, part_count=0, version_id=version)
                else:
                    upload_id = objects_.create_upload(plan["key"], body.content_type)
                    row = uploads.add_file(batch_id, relative_path=body.relative_path, size=body.size,
                                           content_type=body.content_type, key=plan["key"], upload_id=upload_id,
                                           part_size=part_size, part_count=part_count)
            out = file_view(row) | {"parts": [], "next_part": None, "expires_in": objects_.PRESIGN_SECONDS}
            if row["state"] == "uploading":
                parts = objects_.presign_parts(row["key"], row["upload_id"], first=1, count=objects_.MAX_URLS_PER_PAGE,
                                               part_count=row["part_count"])
                out |= {"parts": parts, "next_part": _next(parts, row["part_count"])}
            return JSONResponse(out, status_code=201)
        return guarded(run)

    @router.get("/batches/{batch_id}/files/{file_id}/part-urls")
    def part_urls(batch_id: str, file_id: str, request: Request, first: int = Query(1, ge=1, le=10_000),
                  count: int = Query(100, ge=1, le=100)):
        """A page of presigned UploadPart URLs (at most 100), fresh for 4 hours."""
        def run():
            matt(request)
            row = store().file(batch_id, file_id)
            if row["state"] != "uploading":
                return error(409, "file_not_uploading", f"This file is {row['state']}")
            objects_ = b2()
            parts = objects_.presign_parts(row["key"], row["upload_id"], first=first, count=count,
                                           part_count=row["part_count"])
            return {"file_id": file_id, "parts": parts, "next_part": _next(parts, row["part_count"]),
                    "expires_in": objects_.PRESIGN_SECONDS}
        return guarded(run)

    @router.get("/batches/{batch_id}/files/{file_id}/parts")
    def uploaded_parts(batch_id: str, file_id: str, request: Request):
        """The parts B2 already holds for this file (to resume after a reload)."""
        def run():
            matt(request)
            row = store().file(batch_id, file_id)
            if row["state"] != "uploading":
                return {"file_id": file_id, "state": row["state"], "parts": []}
            return {"file_id": file_id, "state": row["state"], "part_count": row["part_count"],
                    "parts": b2().list_parts(row["key"], row["upload_id"])}
        return guarded(run)

    @router.post("/batches/{batch_id}/files/{file_id}/complete")
    def complete_file(batch_id: str, file_id: str, body: CompleteFile, request: Request):
        """Finish one file from its parts; B2's version and stored size are recorded (a size mismatch is refused)."""
        def run():
            matt(request)
            uploads = store()
            row = uploads.file(batch_id, file_id)
            if row["state"] == "complete":
                return file_view(row)
            if len(body.parts) != row["part_count"]:
                return error(409, "parts_incomplete", f"{len(body.parts)} of {row['part_count']} parts were sent")
            objects_ = b2()
            try:
                done = objects_.complete_upload(row["key"], row["upload_id"], [p.model_dump() for p in body.parts])
            except Exception as exc:
                # B2 finished an earlier attempt whose answer was lost: the upload is gone and the object is there.
                # Record it when its size is the declared one; anything else keeps B2's refusal.
                if getattr(exc, "code", "") != "b2_NoSuchUpload":
                    raise
                done = objects_.head_upload(row["key"])
                if not done or done.get("size") != row["size"] or not done.get("version_id"):
                    raise
            return file_view(uploads.complete_file(batch_id, file_id, version_id=done["version_id"],
                                                   etag=done.get("etag"), size=done.get("size")))
        return guarded(run)

    @router.post("/batches/{batch_id}/files/{file_id}/abort")
    def abort_file(batch_id: str, file_id: str, request: Request):
        """Abort one file's multipart upload; B2 drops its parts."""
        def run():
            matt(request)
            uploads = store()
            row = uploads.file(batch_id, file_id)
            if row["state"] == "uploading":
                b2().abort_upload(row["key"], row["upload_id"])
            return file_view(uploads.abort_file(batch_id, file_id))
        return guarded(run)

    @router.post("/batches/{batch_id}/abort")
    def abort_batch(batch_id: str, request: Request):
        """Close an open batch without placing it; open multipart uploads are aborted, finished files stay in B2."""
        def run():
            subject, _ = matt(request)
            uploads, objects_ = store(), b2()
            for row in uploads.files(batch_id, limit=10_000, state="uploading"):
                objects_.abort_upload(row["key"], row["upload_id"])
                uploads.abort_file(batch_id, row["file_id"])
            return _batch_view(uploads.abort_batch(batch_id, actor=subject))
        return guarded(run)

    @router.post("/batches/{batch_id}/complete", status_code=202)
    def complete_batch(batch_id: str, request: Request):
        """Seal the batch and start the workflow that hashes every file from B2 and places the package."""
        def run():
            subject, _ = matt(request)
            uploads = store()
            batch = uploads.seal(batch_id, actor=subject, workflow_id=workflow_id_for(batch_id))
            if batch["state"] == "placed":
                return JSONResponse(_batch_view(batch), status_code=200)
            try:
                started = workflows.start(batch_id)
            except Exception as exc:  # noqa: BLE001 - the batch stays sealed; completing again retries the start
                return error(503, "workflow_not_started", f"{type(exc).__name__}: {exc}", True,
                             batch_id=batch_id, workflow_id=workflow_id_for(batch_id))
            return JSONResponse(_batch_view(batch) | {"workflow": started}, status_code=202)
        return guarded(run)

    studio_app.include_router(router)
    studio_app.state.upload_workflow = workflows
    _upload_validation_errors(studio_app)
    return router


def _upload_validation_errors(studio_app: FastAPI) -> None:
    """Answer a malformed upload request body or query in the upload error shape; every other route keeps its own.

    FastAPI has no per-router validation handler, so this app-level handler checks the path and hands anything outside
    ``/api/uploads`` to the handler that was there before (FastAPI's default ``{"detail": ...}``).
    """
    from fastapi.exception_handlers import request_validation_exception_handler
    from fastapi.exceptions import RequestValidationError

    previous = studio_app.exception_handlers.get(RequestValidationError, request_validation_exception_handler)

    async def handler(request: Request, exc: RequestValidationError):
        path = request.url.path
        if "/api/uploads/" not in path and not path.endswith("/api/uploads"):
            return await previous(request, exc)
        problems = "; ".join(".".join(str(part) for part in item.get("loc", ())) + ": " + str(item.get("msg", ""))
                             for item in exc.errors())
        return error(422, "invalid_request", problems or "The request is malformed")

    studio_app.add_exception_handler(RequestValidationError, handler)


class _Refused(Exception):
    """Carries a ready error response out of a route body."""

    def __init__(self, response: JSONResponse):
        super().__init__("refused")
        self.response = response


def _next(parts: list[dict], part_count: int) -> int | None:
    """The first part number after this page, or None when the page reached the last part. Pure."""
    last = parts[-1]["part_number"] if parts else 0
    return last + 1 if last < part_count else None


def _batch_view(batch: dict) -> dict:
    """The batch fields the Workbench reads (no fingerprint or internal request). Pure."""
    keys = ("batch_id", "state", "bucket", "landing_prefix", "container_id", "container_label", "package_type",
            "package_label", "created_at", "created_by", "attempt", "workflow_id", "outcome", "error")
    return {k: batch.get(k) for k in keys}


__all__ = ["WORKFLOW", "UploadWorkflowService", "register_uploads", "workflow_id_for"]
