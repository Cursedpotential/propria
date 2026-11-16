"""Expose saved-membership placement through the mounted Studio app and Go Activities.

The owner starts one reviewed plan. Go sequences independent prepare/copy/verify/
publish calls by reference. B2 receipts and Studio catalog overlays retain both
locations; these routes never call legacy Accept, move, or source removal.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Any, Literal

import httpx
from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt

WORKFLOW = "ContainerPlacementWorkflow"


def register_internal_placement(app, studio):
    """Expose reserved-plan callbacks on the existing private worker API boundary."""
    @app.post("/v1/studio/placement/plans/{plan_id}/activities/{stage}")
    async def activity(plan_id: str, stage: Literal["prepare", "copy", "verify", "publish"],
                       body: PlacementActivityRequest):
        service = getattr(studio.app.state, "placement_service", None)
        if service is None:
            raise HTTPException(503, "Container placement is unavailable")
        return await service.activity(plan_id, stage, body)


class PlacementPlanRequest(BaseModel):
    """Name saved membership and a destination directory without supplying source coordinates."""

    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(min_length=1, max_length=256)
    membership_revision: StrictInt = Field(ge=1)
    container_directory: str = Field(min_length=1, max_length=2048)


class PlacementStartRequest(BaseModel):
    """Confirm the exact reviewed plan digest for a replayable workflow start."""

    model_config = ConfigDict(extra="forbid")
    plan_digest: str = Field(pattern=r"^[a-f0-9]{64}$")


class PlacementActivityRequest(PlacementStartRequest):
    """Carry only immutable plan and optional member references through Temporal history."""

    member_index: StrictInt | None = Field(default=None, ge=0)


class PlacementService:
    """Bind catalog planning, versioned B2 receipts and the existing Temporal runtime."""

    def __init__(self, workspace: Any, env: dict[str, str]):
        self.workspace = workspace
        self.env = env

    def store(self):
        """Return the connected Studio placement store or a useful dependency error."""
        from propria_containerkit.placement import PlacementStore

        if self.workspace is None or not self.workspace.runtime_status()["connected"]:
            raise HTTPException(503, "Container Studio workspace is unavailable; restore its existing connection")
        return PlacementStore(self.workspace)

    async def volume(self) -> dict:
        """Read the approved external volume and validate identity/type/root; never register it.

        Input: existing Unity URL configuration. Output: current destination metadata.
        Effects: one metadata GET; use before plan/start instead of credential vending.
        """
        from propria_containerkit.placement import VOLUME_NAME, VOLUME_ROOT

        base = self.env.get("PROPRIA_PLACEMENT_UNITY_URL") or self.env.get("PROPRIA_NATIVE_CHATGPT_UNITY_URL")
        if not base:
            raise HTTPException(503, "Set PROPRIA_PLACEMENT_UNITY_URL to the existing Unity service")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(base.rstrip("/") + "/api/2.1/unity-catalog/volumes/" + VOLUME_NAME)
        if response.status_code != 200:
            raise HTTPException(503, f"Registered Containers volume is unavailable (Unity HTTP {response.status_code})")
        volume = response.json()
        if (
            volume.get("full_name") != VOLUME_NAME
            or volume.get("volume_type") != "EXTERNAL"
            or volume.get("storage_location", "").rstrip("/") != VOLUME_ROOT
            or not volume.get("volume_id")
        ):
            raise HTTPException(409, "Unity Containers registration differs from the approved external destination")
        return {key: volume[key] for key in ("full_name", "volume_id", "volume_type", "storage_location")}

    @asynccontextmanager
    async def object_store(self):
        """Open the existing configured B2 client for exact-version reads and copy receipts."""
        from casebible_index.investigation.container_move import BUCKET, CaseVaultStore
        from casebible_index.object_store import configured_credentials

        credentials = configured_credentials("b2")
        async with httpx.AsyncClient(timeout=httpx.Timeout(300, connect=20)) as client:
            yield CaseVaultStore(credentials, BUCKET, client)

    async def client(self):
        """Connect to the existing Go workflow service without adding service credentials."""
        from temporalio.client import Client

        if not self.env.get("TEMPORAL_ADDRESS") or not self.env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE"):
            raise HTTPException(503, "Set TEMPORAL_ADDRESS and PROPRIA_WORKSPACE_WORKFLOW_QUEUE for placement")
        return await Client.connect(
            self.env["TEMPORAL_ADDRESS"], namespace=self.env.get("TEMPORAL_NAMESPACE", "default")
        )

    async def status(self, plan_id: str) -> dict:
        """Read saved plan/progress and Temporal execution status without replaying any work."""
        from temporalio.service import RPCError, RPCStatusCode

        plan = await asyncio.to_thread(self.store().get, plan_id)
        if plan["status"]["state"] == "planned":
            return plan
        try:
            client = await self.client()
            description = await client.get_workflow_handle(plan_id).describe(rpc_timeout=timedelta(seconds=10))
            plan["workflow"] = {"workflow_id": plan_id, "state": description.status.name.lower()}
        except RPCError as exc:
            if exc.status == RPCStatusCode.NOT_FOUND:
                plan["workflow"] = {"workflow_id": plan_id, "state": "not_started", "retryable": True}
            else:
                plan["workflow"] = {"workflow_id": plan_id, "state": "unavailable", "retryable": True}
        except HTTPException as exc:
            plan["workflow"] = {"workflow_id": plan_id, "state": "unavailable", "error": exc.detail}
        return plan

    async def plan(self, container_id: str, request: dict, actor: str) -> dict:
        """Resolve saved members through Unity's corpus index and verify pinned B2 objects.

        Writes only the reviewed placement plan; membership and source bytes stay unchanged.
        Mount paths supply search hints, never the chosen physical object location.
        """
        store = self.store()
        bundle = await asyncio.to_thread(store.membership.bundle, container_id, request["membership_revision"])
        if any(item["source"].get("internal_locator") for item in bundle["included_associations"]):
            raise HTTPException(409, "Correct legacy internal membership to whole files before consolidation")
        resolved = await self.resolve_sources(bundle)
        async with self.object_store() as objects:
            for row in resolved.values():
                pin = await objects.head_optional(row["key"], row["object_version_id"])
                current = await objects.head_optional(row["key"])
                if not pin or not current or pin["size"] != row["size"] or current["version"] != row["object_version_id"]:
                    raise HTTPException(409, "Source index is stale for a selected object; refresh and review")
        volume = await self.volume()
        return await asyncio.to_thread(store.plan, container_id, request, volume, actor=actor,
                                       resolved_sources=resolved)

    async def resolve_sources(self, bundle: dict, *, each: bool = False) -> dict:
        """Read Unity locations for the bundle's observations without changing their saved identities.

        ``each`` (task studio, Claude Code · Opus 5.5 · 2026-11-16): one result per source, ``{"error": reason}``
        for a source Unity cannot pin, instead of stopping at the first (``UnitySourceIndex.resolve_each``).
        """
        from server.studio.source_index import UnitySourceIndex

        sources = []
        for item in bundle["included_associations"]:
            source = dict(item["source"])
            occurrence = await asyncio.to_thread(self.workspace._read, "cs_occurrence", source["observation_id"])
            payload = (occurrence or {}).get("payload") or {}
            source["catalog_path"] = (occurrence or {}).get("path") or payload.get("path") or ""
            sources.append(source)
        index = UnitySourceIndex(self.env)
        return await asyncio.to_thread(index.resolve_each if each else index.resolve, sources)

    async def start(self, plan_id: str, digest: str, actor: str) -> dict:
        """Reserve exact destinations and start or reopen the plan's Go workflow.

        Inputs: reviewed plan ID/digest and trusted actor. Output: saved plan/status.
        Effects: durable reservations plus Temporal start; never transfers bytes here.
        """
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
        from temporalio.exceptions import WorkflowAlreadyStartedError

        plan = await asyncio.to_thread(self.store().get, plan_id, digest)
        if await self.volume() != plan["volume"]:
            raise HTTPException(409, "Destination registration changed; create a new placement plan")
        client = await self.client()
        await asyncio.to_thread(self.store().reserve, plan_id, digest, actor=actor)
        try:
            await client.start_workflow(
                WORKFLOW,
                {"plan_id": plan_id, "plan_digest": digest},
                id=plan_id,
                task_queue=self.env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
                execution_timeout=timedelta(days=7),
                rpc_timeout=timedelta(seconds=10),
            )
        except WorkflowAlreadyStartedError:
            pass
        return await self.status(plan_id)

    async def _locked(self, plan_id: str, operation):
        """Run one Activity while holding a PostgreSQL session lock across API processes.

        Inputs: plan ID and deferred operation. Output: operation result. Effects:
        advisory lock only in the existing journal database, no table/data writes.
        Connection loss cancels provider work; uncertain copies reconcile by receipts.
        """
        import psycopg
        from sqlalchemy.engine import make_url

        from server.core.url import db_url

        url = make_url(db_url)
        if not url.drivername.startswith("postgresql"):
            raise HTTPException(503, "Placement requires the existing PostgreSQL process journal connection")
        dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
        lock_key = int.from_bytes(
            hashlib.sha256(("container-placement:" + plan_id).encode()).digest()[:8], "big", signed=True
        )
        try:
            connection = await psycopg.AsyncConnection.connect(dsn, autocommit=True, connect_timeout=10)
        except psycopg.Error:
            raise HTTPException(
                503, "Cannot acquire placement execution lock: restore the process journal connection"
            ) from None
        async with connection:
            cursor = await connection.execute("SELECT pg_try_advisory_lock(%s)", (lock_key,))
            row = await cursor.fetchone()
            if not row or not row[0]:
                raise HTTPException(
                    409, "Another Activity is still running for this placement; retry after it finishes"
                )

            async def monitor():
                """Stop the Activity if its exclusive database session is lost."""
                while True:
                    await asyncio.sleep(5)
                    await asyncio.wait_for(connection.execute("SELECT 1"), timeout=10)

            monitor_task = asyncio.create_task(monitor(), name="placement-lock-" + plan_id)
            work_task = asyncio.create_task(operation(), name="placement-activity-" + plan_id)
            try:
                done, _ = await asyncio.wait((monitor_task, work_task), return_when=asyncio.FIRST_COMPLETED)
                if monitor_task in done:
                    raise HTTPException(
                        503, "Placement execution lock connection was lost; retry reconciles retained receipts"
                    )
                return await work_task
            finally:
                for task in (work_task, monitor_task):
                    task.cancel()
                for task in (work_task, monitor_task):
                    with suppress(asyncio.CancelledError, Exception):
                        await task
                # Closing the dedicated connection releases the session lock even on errors.

    async def _preflight(self, plan: dict, store) -> None:
        """Check every frozen source pin and destination conflict before the first copy."""
        from casebible_index.investigation.container_placement_transfer import (
            transfer_identity,
            validate_prior_placement,
        )

        if await self.volume() != plan["volume"]:
            raise HTTPException(409, "Destination volume changed since plan review")
        for member in plan["members"]:
            source = await store.head_optional(member["key"], member["b2_version"])
            current = await store.head_optional(member["key"])
            if (
                not source
                or source["size"] != member["size"]
                or not current
                or current["version"] != member["b2_version"]
            ):
                raise HTTPException(
                    409, "Selected source version changed or disappeared; review a fresh membership revision"
                )
            target = await store.head_optional(member["destination"])
            identity = transfer_identity(plan["home"], plan["plan_id"], member)
            if member["key"] == member["destination"]:
                continue
            if target and (target["operation"] != identity["member_digest"] or target["size"] != member["size"]):
                if not member.get("prior_placement"):
                    raise HTTPException(409, "A planned destination is occupied by another transfer")
                await validate_prior_placement(store, member=member, current=target)
            if not target and await store.has_retained_version(member["destination"]):
                raise HTTPException(409, "A planned destination has retained versions; choose a different path")

    async def _progress(self, plan_id: str, digest: str, state: str, **fields) -> None:
        """Expose the current step while keeping an already published receipt terminal."""
        current = await asyncio.to_thread(self.store().get, plan_id, digest)
        if current["status"]["state"] != "published":
            await asyncio.to_thread(self.store().progress, plan_id, digest, state, **fields)

    async def activity(self, plan_id: str, stage: str, body: PlacementActivityRequest) -> dict:
        """Run one Go-requested atomic placement step under a cross-process plan lock.

        Input: exact plan digest and member index for copy/verify. Output: bounded
        progress/receipt references. Effects depend on stage; no source removal exists.
        """

        async def execute():
            """Resolve frozen input and execute only the requested Activity stage."""
            from casebible_index.investigation.container_placement_transfer import (
                copy_member,
                read_member_receipt,
                verify_member,
            )

            plan = await asyncio.to_thread(self.store().get, plan_id, body.plan_digest)
            if plan["status"]["state"] == "planned":
                raise HTTPException(409, "Start the reviewed placement before invoking its Activities")
            index = body.member_index
            if stage in ("copy", "verify"):
                if index is None or index >= len(plan["members"]):
                    raise HTTPException(422, "Copy and verify require an existing frozen member_index")
            elif index is not None:
                raise HTTPException(422, "Prepare and publish do not take member_index")
            if plan["status"]["state"] == "published" and stage in ("prepare", "publish"):
                publication = plan["publication"]
                return {
                    "plan_id": plan_id,
                    "plan_digest": body.plan_digest,
                    "state": "published",
                    "member_count": len(plan["members"]),
                    "publication_receipt_id": plan["status"].get("publication_receipt_id"),
                    "receipt_key": publication["receipt_key"],
                    "receipt_version": publication["receipt_version"],
                    "source_retained": True,
                }
            if stage != "prepare" and not plan["status"].get("prepared"):
                raise HTTPException(409, "Prepare the complete frozen plan before copying, verifying or publishing")
            async with self.object_store() as store:
                if stage == "prepare":
                    await self._preflight(plan, store)
                    await self._progress(
                        plan_id, body.plan_digest, "prepared", prepared=True, member_count=len(plan["members"])
                    )
                    return {"plan_id": plan_id, "plan_digest": body.plan_digest, "member_count": len(plan["members"])}
                if stage == "publish":
                    return await self._publish(plan, store)
                member = plan["members"][index]
                kwargs = {"home": plan["home"], "operation": plan_id, "member": member}
                await self._progress(
                    plan_id,
                    body.plan_digest,
                    "copying" if stage == "copy" else "verifying",
                    member_index=index,
                    error=None,
                )
                if stage == "copy":
                    receipt = await copy_member(store, **kwargs, heartbeat=lambda: None)
                else:
                    copied = await read_member_receipt(store, **kwargs, stage="copy")
                    if copied is None:
                        raise HTTPException(409, "Copy receipt is missing; complete this member's copy first")
                    receipt = await verify_member(store, **kwargs, copy_receipt=copied, heartbeat=lambda: None)
                await self._progress(
                    plan_id,
                    body.plan_digest,
                    "copied" if stage == "copy" else "verified",
                    member_index=index,
                    receipt_key=receipt["receipt_key"],
                    receipt_version=receipt["receipt_version"],
                )
                return {
                    "plan_id": plan_id,
                    "plan_digest": body.plan_digest,
                    "member_index": index,
                    "state": receipt["state"],
                    "receipt_key": receipt["receipt_key"],
                    "receipt_version": receipt["receipt_version"],
                }

        from casebible_index.object_store import ObjectStoreError

        try:
            return await self._locked(plan_id, execute)
        except (HTTPException, ValueError, ObjectStoreError, httpx.HTTPError) as exc:
            if isinstance(exc, HTTPException) and str(exc.detail).startswith("Another Activity is still running"):
                raise
            detail = (
                exc.detail
                if isinstance(exc, HTTPException)
                else "Placement provider connection failed; retry retains both copies"
                if isinstance(exc, httpx.HTTPError)
                else str(exc)
            )
            with suppress(Exception):
                await self._progress(plan_id, body.plan_digest, "retryable_error", error=detail)
            raise

    async def _publish(self, plan: dict, store) -> dict:
        """Publish the complete verified mapping to B2 then the recoverable Studio overlay.

        Input: frozen plan and B2 client. Output: publication reference. Reads every
        retained member verification and exact current pins; writes no source objects.
        """
        from casebible_index.investigation.container_placement_transfer import read_member_receipt, transfer_identity

        if await self.volume() != plan["volume"]:
            raise HTTPException(409, "Destination registration changed before publication")
        rows = []
        for member in plan["members"]:
            verified = await read_member_receipt(
                store, home=plan["home"], operation=plan["plan_id"], member=member, stage="verification"
            )
            if verified is None or verified["identity"] != transfer_identity(plan["home"], plan["plan_id"], member):
                raise HTTPException(409, "Every included member needs its exact independent verification receipt")
            source = await store.head_optional(member["key"], member["b2_version"])
            target = await store.head_optional(member["destination"])
            if (
                not source
                or source["size"] != member["size"]
                or not target
                or target["version"] != verified["destination_version"]
                or target["size"] != member["size"]
            ):
                raise HTTPException(409, "A verified source or destination pin changed before publication")
            rows.append(
                member
                | {
                    "destination_version": verified["destination_version"],
                    "sha256": verified["sha256"],
                    "sha1": verified["sha1"],
                    "verification_receipt_key": verified["receipt_key"],
                    "verification_receipt_version": verified["receipt_version"],
                    "source_retained": True,
                }
            )
        receipt = {
            "contract": "container-studio.placement-publication/v1",
            "plan_id": plan["plan_id"],
            "plan_digest": plan["plan_digest"],
            "container_id": plan["container_id"],
            "membership_revision_id": plan["membership_revision_id"],
            "membership_revision": plan["membership_revision"],
            "manifest_digest": plan["manifest_digest"],
            "volume": plan["volume"],
            "home": plan["home"],
            "members": rows,
            "exclusions": plan["exclusions"],
            "exclusions_ref": plan["exclusions_ref"],
            "source_retained": True,
            "source_removal": "separate_owner_action",
        }
        key = plan["home"] + ".propria/placements/" + plan["plan_id"] + "/publication.json"
        version = await store.put_document(key, receipt, plan["plan_id"])
        if await store.read_document(key, version) != receipt:
            raise HTTPException(503, "Placement publication receipt failed exact-version readback")
        published = await asyncio.to_thread(
            self.store().publish,
            plan["plan_id"],
            plan["plan_digest"],
            receipt | {"receipt_key": key, "receipt_version": version},
        )
        return {
            "plan_id": plan["plan_id"],
            "plan_digest": plan["plan_digest"],
            "state": "published",
            "publication_receipt_id": published["status"]["publication_receipt_id"],
            "receipt_key": key,
            "receipt_version": version,
            "source_retained": True,
        }


def register_placement(app: FastAPI, workspace: Any, env: dict[str, str] | None = None) -> PlacementService:
    """Register placement in the existing Studio mount without changing shared app wiring.

    Inputs: mounted app, its existing workspace, runtime environment. Output: adapter.
    Effects: adds routes only. Public mutations require the existing signed-in subject;
    internal Activity calls use the established private-tailnet trust contract.
    """
    from casebible_index.object_store import ObjectStoreError
    from propria_containerkit.membership import MembershipError

    service = PlacementService(workspace, dict(os.environ) if env is None else env)
    router = APIRouter(prefix="/api", tags=["placement"])

    def actor(request: Request) -> str:
        """Read trusted host identity without accepting a caller-supplied actor body."""
        value = getattr(request.state, "subject_uid", "")
        if not value:
            raise HTTPException(403, "Placement writes require the existing signed-in Workbench session")
        return value

    def owner(request: Request) -> str:
        """Matt's own session, or 403: starting a placement moves files, and moves happen only when Matt says.

        Task gates (owner 2026-11-16 11:13 and 11:22, "NOTHING MOVES" until he says move): the one owner check is
        Container Studio's ``is_owner``; a Keycloak service account or a tailnet device is never Matt. Saving and
        reading a plan stay open to any signed-in caller (an agent may prepare a plan; only Matt starts it).
        Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        from propria_containerkit.membership_api import is_owner

        subject = actor(request)
        if not is_owner(subject, str(getattr(request.state, "principal", "") or "")):
            raise HTTPException(403, "Only Matt starts a placement (it moves files); an agent may save the plan")
        return subject

    async def invoke(operation):
        """Map scoped validation/provider failures without exposing credentials or provider bodies."""
        try:
            return await operation
        except MembershipError as exc:
            from fastapi.responses import JSONResponse

            return JSONResponse({"error": exc.error}, status_code=exc.status)
        except ObjectStoreError as exc:
            raise HTTPException(503, str(exc)) from None
        except httpx.HTTPError:
            raise HTTPException(
                503, "Placement storage or Unity request failed; check the existing service connection"
            ) from None
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @router.get("/placement/volume")
    async def volume():
        """Return the registered shared Containers destination; reads metadata, creates nothing."""
        return await invoke(service.volume())

    @router.post("/containers/{container_id}/placement-plans", status_code=201)
    async def plan(container_id: str, body: PlacementPlanRequest, request: Request):
        """Save an exact membership placement plan without moving or reserving source files."""
        subject = actor(request)

        async def save():
            """Resolve live destination metadata and persist the server-built membership plan."""
            command = body.model_dump()
            # The created container owns its home; callers cannot place it in another container's folder.
            if command["container_directory"] != container_id:
                raise HTTPException(422, "Consolidate into this container's own vault home")
            return await service.plan(container_id, command, subject)

        return await invoke(save())

    @router.get("/placement/plans/{plan_id}")
    async def read_plan(plan_id: str):
        """Read saved plan, retained publication and actual workflow status without dispatching work."""
        return await invoke(service.status(plan_id))

    @router.post("/placement/plans/{plan_id}/start", status_code=202)
    async def start(plan_id: str, body: PlacementStartRequest, request: Request):
        """Start the reviewed copy/validate/publish workflow; source removal remains a separate action.

        Matt's own session only (task gates, 2026-11-16): 403 for agents, service accounts and devices.
        """
        return await invoke(service.start(plan_id, body.plan_digest, owner(request)))

    @router.post("/placement/plans/{plan_id}/activities/{stage}")
    async def activity(
        plan_id: str, stage: Literal["prepare", "copy", "verify", "publish"], body: PlacementActivityRequest
    ):
        """Execute one private Go Activity against a previously owner-started immutable plan.

        Inputs: digest and optional member index. Outputs: bounded receipt references.
        Effects: only the named stage; no service token, source removal, or legacy Accept.
        """
        return await invoke(service.activity(plan_id, stage, body))

    app.include_router(router)
    app.state.placement_service = service
    return service
