"""Expose saved-membership placement (a move) through the mounted Studio app and Go Activities.

The owner starts one reviewed plan. Go sequences independent prepare/copy/verify/
publish/relocate/delete-source calls by reference. A placement is a move (Matt
2026-11-23: "ITS A MOVE"): after the copy is verified and published, relocate points
the package members at the new home and delete-source hides each exact source key
(B2 keeps the version hidden). These routes never call legacy Accept.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Any, Literal

import httpx
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt

WORKFLOW = "ContainerPlacementWorkflow"
# The workflow's Activity stages, in order; copy, verify and delete_source take a member index.
Stage = Literal["prepare", "copy", "verify", "publish", "relocate", "delete_source"]
MEMBER_STAGES = ("copy", "verify", "delete_source")
PLACEMENT_STATUS_CONTRACT = "container-studio.placement-status/v1"


def register_internal_placement(app, studio):
    """Expose reserved-plan callbacks on the existing private worker API boundary."""
    @app.post("/v1/studio/placement/plans/{plan_id}/activities/{stage}")
    async def activity(plan_id: str, stage: Stage,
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
    # Only these packages' files (the packages one approval adopted); omitted: every included file (2026-11-23).
    package_ids: list[str] | None = Field(default=None, min_length=1, max_length=500)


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

    async def workflow_state(self, plan_id: str) -> dict:
        """Ask Temporal for one plan's workflow state: ``{workflow_id, state, retryable?, error?}``. Read-only."""
        from temporalio.service import RPCError, RPCStatusCode

        try:
            client = await self.client()
            description = await client.get_workflow_handle(plan_id).describe(rpc_timeout=timedelta(seconds=10))
            # Progress, attempts and failures come from the workflow's own Temporal state (Matt 2026-11-23 09:00),
            # not from rows we keep: each pending Activity carries its attempt number and its last failure.
            pending = [
                {"activity": item.activity_type.name, "attempt": item.attempt,
                 "state": item.state.name.lower() if hasattr(item.state, "name") else str(item.state),
                 "last_failure": (item.last_failure.message or None) if item.HasField("last_failure") else None}
                for item in getattr(description.raw_description, "pending_activities", [])]
            return {"workflow_id": plan_id, "state": description.status.name.lower(),
                    "run_id": description.run_id, "pending_activities": pending,
                    "close_time": description.close_time.isoformat() if description.close_time else None}
        except RPCError as exc:
            if exc.status == RPCStatusCode.NOT_FOUND:
                return {"workflow_id": plan_id, "state": "not_started", "retryable": True}
            return {"workflow_id": plan_id, "state": "unavailable", "retryable": True}
        except HTTPException as exc:
            return {"workflow_id": plan_id, "state": "unavailable", "error": exc.detail}

    async def status(self, plan_id: str) -> dict:
        """Read saved plan/progress and Temporal execution status without replaying any work."""
        plan = await asyncio.to_thread(self.store().get, plan_id)
        if plan["status"]["state"] == "planned":
            return plan
        plan["workflow"] = await self.workflow_state(plan_id)
        return plan

    async def list_plans(self, container_id: str, limit: int) -> dict:
        """List a container's saved placement plans, newest first, with each plan's workflow state.

        Inputs: container ID, ``limit`` 1-200. Output: ``{container_id, plans: [{plan_id, created_at, status:
        {state, error}, workflow: {state}, members: [{key, source_uri, destination, verified}], ...}]}``.
        Effects: catalog reads plus one Temporal describe per started plan (8 at a time); nothing is dispatched.
        """
        plans = await asyncio.to_thread(self.store().list_plans, container_id, limit)
        gate = asyncio.Semaphore(8)

        async def attach(plan: dict) -> None:
            """Add the live workflow state of a plan that was started; a planned one has no workflow."""
            plan["status"] = {"state": plan["status"].get("state"), "error": plan["status"].get("error"),
                              **{k: v for k, v in plan["status"].items() if k not in ("state", "error")}}
            if plan["status"]["state"] == "planned":
                plan["workflow"] = {"workflow_id": plan["plan_id"], "state": "not_started"}
                return
            async with gate:
                plan["workflow"] = await self.workflow_state(plan["plan_id"])

        await asyncio.gather(*(attach(plan) for plan in plans))
        return {"container_id": container_id, "plans": plans}

    async def home_folder(self, container_id: str) -> str:
        """The container's STORED home folder (the legacy ``<ctr_id>`` when it has none); never recomputed."""
        from propria_containerkit.listing import stored_home_folder

        row = await asyncio.to_thread(self.workspace.get_container, container_id)
        return stored_home_folder(row, container_id)

    async def placement_status(self, *, container_id: str | None = None, package_id: str | None = None,
                               verify: str = "none", after: str = "", limit: int = 200) -> dict:
        """Say whether each member file has been placed in the container home, from the saved publication.

        Inputs: a container ID or a package ID, ``verify`` ``none`` (catalog only) or ``head`` (one B2 HEAD per
        placed file, asking whether the destination object still has the published version and size), a page
        cursor and ``limit`` 1-500 files. Output: ``{contract, container_id, home, package_id, package_status,
        packages: [{package_id, status, files, placed}], files, next_cursor, verify}``. ``status`` is ``placed``,
        ``not_placed``, ``partial`` or (package route only) ``not_adopted``. Each file: ``association_id``,
        ``package_id``, ``path``, ``expected_destination`` (stored home + container path), ``placed``, ``location``
        (the destination when placed, else the membership source), ``source_retained``, ``source``, ``moved_at``,
        ``plan_id`` and, with ``head``, ``verified {exists, version_matches, size_matches}``.
        Truth is the ``cs_audit`` ``placement_publication`` row written only after hash match and B2 HEAD; the
        status of a package is computed over all its files, the file list is paged. Read-only; never 409.
        """
        from propria_containerkit.listing import ContainerListing, home_for
        from propria_containerkit.membership import MembershipError, relative_path

        if verify not in ("none", "head"):
            raise HTTPException(422, "verify must be none or head")
        self.store()  # 503 when the Studio workspace is not connected
        if container_id is None:
            package = await asyncio.to_thread(self.workspace.package_document, package_id, member_limit=1)
            if not package or not package.get("adopted"):
                return {"contract": PLACEMENT_STATUS_CONTRACT, "container_id": None, "package_id": package_id,
                        "package_status": "not_adopted", "packages": [], "files": [], "next_cursor": None,
                        "verify": verify}
            container_id = package["owner_container_id"]
        listing = ContainerListing(self.workspace)
        home = await asyncio.to_thread(home_for, self.workspace, container_id)
        publications, removals = await asyncio.to_thread(self.store().membership.placement_records, container_id)
        hidden = {(row["key"], row["source_version"]) for row in removals}
        placed: dict[tuple[str, str], dict] = {}  # (association_id, destination) -> latest member row
        first_seen: dict[tuple[str, str], str] = {}  # (destination, destination_version) -> first published_at
        for row in sorted(publications, key=lambda r: r["published_at"]):
            receipt = json.loads(row["receipt_json"])
            for member in receipt["members"]:
                first_seen.setdefault((member["destination"], member["destination_version"]), row["published_at"])
                for association in member["association_ids"]:
                    placed[(association, member["destination"])] = member | {
                        "plan_id": row["plan_id"], "published_at": row["published_at"]}

        from propria_containerkit.placement import in_package_folder, package_folder_of

        header = await asyncio.to_thread(listing.store._revision, container_id)
        definitions = {pid: item.get("definition") or {} for pid, item in json.loads(header["packages_json"]).items()}
        folders: dict[str, str | None] = {}
        for pid, definition in definitions.items():
            try:
                folders[pid] = package_folder_of(definition)
            except MembershipError:  # a label the name guard refuses: no folder until Matt renames the package
                folders[pid] = None

        def shape(entry: dict) -> dict:
            """One file's saved status, with no B2 call. A packaged file is placed only inside its package folder
            (``<home>/<package folder>/...``, Matt 2026-11-23), never at the old top-level layout."""
            relative = relative_path(entry["container_relative_path"]) if entry.get("container_relative_path") else None
            if relative and entry.get("package_id"):
                folder = folders.get(entry["package_id"])
                relative = in_package_folder(relative, folder) if folder else None
            expected = home["prefix"] + relative if relative else None
            member = placed.get((entry["association_id"], expected)) if expected else None
            source = entry["source"]
            return {"association_id": entry["association_id"], "package_id": entry["package_id"],
                    "path": relative, "expected_destination": expected, "placed": member is not None,
                    "location": ({"bucket": home["bucket"], "key": member["destination"],
                                  "version": member["destination_version"], "size": member["size"]} if member
                                 else {"source_locator": source.get("source_locator"),
                                       "version": source.get("source_version_id"), "size": source.get("size")}),
                    "source_retained": (member["key"], member["b2_version"]) not in hidden if member else True,
                    "source": ({"key": member["key"], "version": member["b2_version"]} if member else None),
                    "moved_at": first_seen.get((member["destination"], member["destination_version"]))
                    if member else None,
                    "plan_id": member["plan_id"] if member else None}

        # Package status covers every file (database reads only); the returned file list is one page.
        counts: dict[str, dict] = {}
        cursor = ""
        while True:
            _, _, batch, cursor_next = await asyncio.to_thread(
                listing.entries_page, container_id, None, cursor, 2000, package_id)
            for entry in batch:
                row = counts.setdefault(entry["package_id"] or "unpackaged", {"files": 0, "placed": 0})
                row["files"] += 1
                row["placed"] += shape(entry)["placed"]
            if not cursor_next:
                break
            cursor = cursor_next
        packages = [{"package_id": pid, "files": c["files"], "placed": c["placed"],
                     "status": "placed" if c["placed"] == c["files"] else "not_placed" if not c["placed"]
                     else "partial"} for pid, c in sorted(counts.items())]
        if package_id and not packages:
            raise MembershipError("package_not_found", "That package has no included files in this container", 404)
        _, header, entries, next_cursor = await asyncio.to_thread(
            listing.entries_page, container_id, None, after, limit, package_id)
        files = [shape(entry) for entry in entries]
        if verify == "head":
            gate = asyncio.Semaphore(8)

            async def check(objects, row: dict) -> None:
                """HEAD one placed file's destination: is the published version and size still there?"""
                if not row["placed"]:
                    return
                location = row["location"]
                async with gate:
                    pin = await objects.head_optional(location["key"])
                row["verified"] = {"exists": pin is not None,
                                   "version_matches": bool(pin) and pin["version"] == location["version"],
                                   "size_matches": bool(pin) and pin["size"] == location["size"]}

            async with self.object_store() as objects:
                await asyncio.gather(*(check(objects, row) for row in files))
        return {"contract": PLACEMENT_STATUS_CONTRACT, "container_id": container_id,
                "home": {k: home[k] for k in ("bucket", "prefix", "folder")},
                "membership_revision": header["revision"], "package_id": package_id,
                "package_status": packages[0]["status"] if package_id else None,
                "packages": packages, "files": files, "next_cursor": next_cursor, "verify": verify}

    async def plan(self, container_id: str, request: dict, actor: str) -> dict:
        """Resolve saved members through Unity's corpus index and verify pinned B2 objects.

        Writes only the reviewed placement plan; membership and source bytes stay unchanged.
        Mount paths supply search hints, never the chosen physical object location.
        A file an earlier move already took home (its source hidden) is pinned to that home as the move recorded it
        (``pins.placed_pins``), not looked up in Unity, so re-planning a moved container works: its key equals its
        destination and the copy step's ``already_present`` path keeps it where it is (2026-11-23).
        """
        from propria_containerkit.pins import PLACEMENT_MOVE, placed_pins

        store = self.store()
        bundle = await asyncio.to_thread(store.membership.bundle, container_id, request["membership_revision"])
        scope = request.get("package_ids")
        included = [item for item in bundle["included_associations"]
                    if scope is None or item.get("package_id") in scope]
        if any(item["source"].get("internal_locator") for item in included):
            raise HTTPException(409, "Correct legacy internal membership to whole files before consolidation")
        records = await asyncio.to_thread(store.membership.placement_records, container_id)
        moved = {oid: row for oid, row in placed_pins(*records).items() if row.get("resolution_basis") == PLACEMENT_MOVE}
        pending = [item for item in included if item["source"]["observation_id"] not in moved]
        resolved = await self.resolve_sources(bundle | {"included_associations": pending}) if pending else {}
        for item in included:
            row = moved.get(item["source"]["observation_id"])
            if row:
                resolved[item["source"]["observation_id"]] = {
                    "bucket": row["bucket"], "key": row["key"], "object_version_id": row["object_version_id"],
                    "size": row["size"], "resolution_basis": PLACEMENT_MOVE, "moved_from": row.get("moved_from")}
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

    async def reserve(self, plan_id: str, digest: str, actor: str) -> dict:
        """Check the destination volume and reserve the plan's exact destinations (``PlacementStore.reserve``).

        Inputs: reviewed plan ID/digest and trusted actor. Output: the saved plan with its status. Effects: one Unity
        metadata GET and the reservation transaction; idempotent. ``start`` calls it before the Temporal start; an
        approval carried out on the Go worker calls it alone, and the Go approval workflow starts the move.
        """
        plan = await asyncio.to_thread(self.store().get, plan_id, digest)
        if await self.volume() != plan["volume"]:
            raise HTTPException(409, "Destination registration changed; create a new placement plan")
        return await asyncio.to_thread(self.store().reserve, plan_id, digest, actor=actor)

    async def move_approved(self, container_id: str, membership_revision: int, package_ids: list[str], actor: str,
                            request_key: str, *, start: bool = True, retain_source: bool = False) -> dict:
        """Matt approved adding these packages: plan their move into the container home and start it.

        Matt 2026-11-23 17:03 (``docs/OWNER-RULES.md``): "it is already gotten moved once I once I approve it". Called
        by the kit right after the approved command committed (``membership_api.run_command``, through the hook that
        ``register_placement`` and ``server/studio/steps.py`` set), never on an agent's say-so: ``actor`` is Matt's own
        signed-in subject on his direct route, or the ``decided_by`` of his stored approval decision; the kit checked
        both before the command ran. Inputs: the committed revision, the packages the approval adopted or changed,
        and a request key derived from the approval (approving again replays the same plan). Steps: the one existing
        ``plan`` (digest-checked), then ``start`` (reserve + ``ContainerPlacementWorkflow``), or with ``start`` False
        only ``reserve``: the Go approval workflow then starts the move as its child workflow (ID = plan ID).
        Output: ``{state: "started" | "reserved", plan_id, plan_digest, workflow_id, members, bytes, plan_state}``.
        Byline: Claude Code · Opus 5.5 · 2026-11-23.
        """
        folder = await self.home_folder(container_id)
        request = {"request_key": request_key, "membership_revision": membership_revision,
                   "container_directory": folder, "package_ids": sorted(package_ids)}
        if retain_source:
            request["retain_source"] = True
        saved = await self.plan(container_id, request, actor)
        if start:
            status = await self.start(saved["plan_id"], saved["plan_digest"], actor)
        else:
            status = await self.reserve(saved["plan_id"], saved["plan_digest"], actor)
        return {"state": "started" if start else "reserved", "plan_id": saved["plan_id"],
                "plan_digest": saved["plan_digest"], "workflow_id": saved["plan_id"],
                "members": len(saved["members"]), "bytes": saved["counts"]["bytes"],
                "plan_state": (status.get("status") or {}).get("state")}

    def move_hook(self, *, start: bool = True, retain_source: bool = False):
        """The kit's ``move`` hook: ``move_approved`` run to completion from the kit's synchronous command path.

        The kit calls it from a worker thread (Platform route) or a child step (Go worker), where no event loop runs.
        An HTTPException becomes the kit's MembershipError with the same status and message.
        """
        def move(container_id: str, membership_revision: int, package_ids: list[str], actor: str,
                 request_key: str) -> dict:
            """Plan and start (or only reserve) one approved move; see ``move_approved``."""
            from propria_containerkit.membership import MembershipError

            try:
                return asyncio.run(self.move_approved(container_id, membership_revision, package_ids, actor,
                                                      request_key, start=start, retain_source=retain_source))
            except HTTPException as exc:
                raise MembershipError("move_not_started", str(exc.detail), exc.status_code) from None

        return move

    async def start(self, plan_id: str, digest: str, actor: str) -> dict:
        """Reserve exact destinations and start or reopen the plan's Go workflow.

        Inputs: reviewed plan ID/digest and trusted actor. Output: saved plan/status.
        Effects: durable reservations plus Temporal start; never transfers bytes here.
        """
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
        from temporalio.exceptions import WorkflowAlreadyStartedError

        client = await self.client()
        await self.reserve(plan_id, digest, actor)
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

        Input: exact plan digest and member index for copy/verify/delete_source. Output:
        bounded progress/receipt references. Effects depend on stage; only delete_source
        hides a source, one exact planned key, after verify, publish and relocate.
        """

        async def execute():
            """Resolve frozen input and execute only the requested Activity stage."""
            from casebible_index.investigation.container_placement_transfer import (
                copy_member,
                read_member_receipt,
                verify_member,
            )
            from propria_containerkit.placement import SOURCE_RETAINED

            plan = await asyncio.to_thread(self.store().get, plan_id, body.plan_digest)
            retain_source = plan.get("source_removal") == SOURCE_RETAINED
            if stage == "delete_source" and retain_source:
                raise HTTPException(409, "The reviewed placement plan preserves the original source key")
            if plan["status"]["state"] == "planned":
                raise HTTPException(409, "Start the reviewed placement before invoking its Activities")
            index = body.member_index
            if stage in MEMBER_STAGES:
                if index is None or index >= len(plan["members"]):
                    raise HTTPException(422, "Copy, verify and delete_source require an existing frozen member_index")
            elif index is not None:
                raise HTTPException(422, "Prepare, publish and relocate do not take member_index")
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
                    "retain_source": retain_source,
                }
            if stage != "prepare" and not plan["status"].get("prepared"):
                raise HTTPException(409, "Prepare the complete frozen plan before copying, verifying or publishing")
            if stage in ("relocate", "delete_source") and plan["status"]["state"] != "published":
                raise HTTPException(409, "Relocate and delete the source only after the verified publication")
            if stage == "relocate":
                return await self._relocate(plan, retain_files=retain_source)
            async with self.object_store() as store:
                if stage == "delete_source":
                    return await self._delete_source(plan, index, store)
                if stage == "prepare":
                    await self._preflight(plan, store)
                    await self._progress(
                        plan_id, body.plan_digest, "prepared", prepared=True, member_count=len(plan["members"])
                    )
                    return {"plan_id": plan_id, "plan_digest": body.plan_digest,
                            "member_count": len(plan["members"]), "retain_source": retain_source}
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

    def _project_view(self, container_id: str, *, retain_files: bool = False) -> dict:
        """Rewrite the container's SurrealFS view (``SurrealWorkspace.project_surrealfs``); report, never raise.

        The ``container``/``package`` documents are the truth and are already relocated; a view that cannot be
        written here (embedded store, SurrealFS unavailable) is reported in the Activity result.
        """
        try:
            if retain_files:
                return self.workspace.project_surrealfs(container_id, retain_files=True)
            return self.workspace.project_surrealfs(container_id)
        except Exception as exc:  # the documents stay the truth; a failed view is reported, not raised
            return {"state": "failed", "error": f"{type(exc).__name__}: {exc}"}

    async def _relocate(self, plan: dict, *, retain_files: bool = False) -> dict:
        """Point the published files' package members at their verified home, then rewrite the SurrealFS view.

        Input: a published plan. Output: ``{plan_id, plan_digest, state: "relocated", member_count,
        relocated_members, relocation_receipt_id, surrealfs}``. Effects: ``PlacementStore.relocate`` (idempotent,
        one transaction) and the SurrealFS view; no B2 call. A refusal keeps its status (409 names the file, so the
        workflow fails visibly; 503 for a concurrent package change, so the step retries).
        """
        from propria_containerkit.membership import MembershipError

        try:
            relocation = await asyncio.to_thread(self.store().relocate, plan["plan_id"], plan["plan_digest"])
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from None
        view = await asyncio.to_thread(self._project_view, plan["container_id"], retain_files=retain_files)
        return {"plan_id": plan["plan_id"], "plan_digest": plan["plan_digest"], "state": "relocated",
                "member_count": len(plan["members"]), "relocated_members": len(relocation["members"]),
                "relocation_receipt_id": relocation["unit_id"], "surrealfs": view}

    async def _delete_source(self, plan: dict, index: int, store) -> dict:
        """Hide one member's source key after its destination is re-checked; record it; idempotent.

        Inputs: a published, relocated plan, the frozen member index and the B2 store. Output: ``{plan_id,
        plan_digest, member_index, state: "source_deleted" | "already_home", key, source_version,
        delete_marker_version, removal_receipt_id}``. Rules: only the exact ``key`` of this digest-checked plan
        member is touched, never a prefix; a member already at its home (key = destination) is left alone; the
        member must be relocated; right before the delete, a HEAD must show the destination's current version and
        size equal to the published ones, and the source's current version must still be the moved one. Any failed
        check deletes nothing and answers 409 naming the file, which fails the workflow and keeps the source. The
        delete is keyed (no versionId), so B2 keeps the source version hidden; the removal is recorded in
        ``cs_audit`` (``placement_source_removal``: key, source version, destination pins, hide marker).
        """
        plan_id, digest = plan["plan_id"], plan["plan_digest"]
        member = plan["members"][index]
        published = plan["publication"]["members"][index]
        name, key = member["path"], member["key"]
        result = {"plan_id": plan_id, "plan_digest": digest, "member_index": index, "key": key,
                  "source_version": member["b2_version"]}
        if any(published.get(field) != member[field] for field in ("key", "b2_version", "destination", "size")):
            raise HTTPException(409, f"{name}: the publication differs from the frozen plan; source kept at {key}")
        if key == member["destination"]:
            return result | {"state": "already_home", "delete_marker_version": None, "removal_receipt_id": None}
        recorded = await asyncio.to_thread(self.store().source_removal, plan_id, index)
        if recorded:
            return result | {"state": "source_deleted", "delete_marker_version": recorded["delete_marker_version"],
                             "removal_receipt_id": recorded["unit_id"]}
        relocation = await asyncio.to_thread(self.store().relocation, plan_id)
        if not relocation or index not in {row["member_index"] for row in relocation["members"]}:
            raise HTTPException(409, f"{name}: not relocated to its new home yet; source kept at {key}")
        target = await store.head_optional(member["destination"])
        if (not target or target["version"] != published["destination_version"]
                or target["size"] != member["size"]):
            raise HTTPException(409, f"{name}: {member['destination']} no longer has the verified version and size; "
                                     f"nothing deleted, source kept at {key}")
        current = await store.head_optional(key)
        if current is not None and current["version"] != member["b2_version"]:
            raise HTTPException(409, f"{name}: {key} has a newer version than the one moved; nothing deleted")
        try:
            hidden = await store.hide_version(key, member["b2_version"])
        except ValueError as exc:
            raise HTTPException(409, f"{name}: {exc}; source kept at {key}") from None
        row = await asyncio.to_thread(self.store().record_source_removal, plan_id, digest, index, hidden)
        return result | {"state": "source_deleted", "delete_marker_version": row["delete_marker_version"],
                         "removal_receipt_id": row["unit_id"]}

    async def _publish(self, plan: dict, store) -> dict:
        """Publish the complete verified mapping to B2 then the recoverable Studio overlay.

        Input: frozen plan and B2 client. Output: publication reference. Reads every
        retained member verification and exact current pins; writes no source objects
        (the later relocate and delete_source stages finish the move).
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
            "source_removal": "hidden_after_verify_publish_relocate",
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
            # package_ids is left out when absent, so a plan saved before it existed replays under its request key.
            command = body.model_dump(exclude={"package_ids"} if body.package_ids is None else None)
            # The created container owns its home; callers cannot place it in another container's folder. The home
            # folder is the one STORED at creation (Name__ctr_xxxxxxxx, or the legacy <ctr_id> for older containers).
            # The web still sends the container ID as the directory, so that value means "my stored home".
            folder = await service.home_folder(container_id)
            if command["container_directory"] not in (container_id, folder):
                raise HTTPException(422, "Consolidate into this container's own vault home")
            command["container_directory"] = folder
            return await service.plan(container_id, command, subject)

        return await invoke(save())

    @router.get("/containers/{container_id}/placement-relayout-plan")
    async def relayout_plan(container_id: str):
        """Read-only: every object that would move to give this container the package-folder layout (Matt 2026-11-23:
        ``<home>/<package name>/`` with ``.propria/`` beside the original). Output (``PlacementStore.relayout_plan``):
        ``{container_id, home, membership_revision, count, bytes, objects: [{package_id, package_folder, source,
        destination, size, placed}], refused}``. Nothing is planned or moved; Matt signs the list off separately."""
        return await invoke(asyncio.to_thread(service.store().relayout_plan, container_id))

    @router.get("/containers/{container_id}/placement-plans")
    async def list_plans(container_id: str, limit: int = Query(50, ge=1, le=200)):
        """List this container's placement plans, newest first, with plan status, workflow state and members.

        Read-only. Each plan: ``plan_id``, ``created_at``, ``status {state, error}``, ``workflow {state}`` and
        ``members [{key, source_uri, destination, verified}]``. ``verified`` is True once the plan is published with
        that member's verification receipt; ask ``/placement-status?verify=head`` for where the bytes are right now.
        """
        return await invoke(service.list_plans(container_id, limit))

    @router.get("/placement/plans/{plan_id}")
    async def read_plan(plan_id: str):
        """Read saved plan, retained publication and actual workflow status without dispatching work."""
        return await invoke(service.status(plan_id))

    @router.post("/placement/plans/{plan_id}/start", status_code=202)
    async def start(plan_id: str, body: PlacementStartRequest, request: Request):
        """Start the reviewed move: copy, verify, publish, relocate, then hide each verified source.

        Matt's own session only (task gates, 2026-11-16): 403 for agents, service accounts and devices.
        """
        return await invoke(service.start(plan_id, body.plan_digest, owner(request)))

    @router.post("/placement/plans/{plan_id}/activities/{stage}")
    async def activity(
        plan_id: str, stage: Stage, body: PlacementActivityRequest
    ):
        """Execute one private Go Activity against a previously owner-started immutable plan.

        Inputs: digest and optional member index. Outputs: bounded receipt references.
        Effects: only the named stage; no service token or legacy Accept.
        """
        return await invoke(service.activity(plan_id, stage, body))

    app.include_router(router)
    app.state.placement_service = service
    # Approval starts the move (Matt 2026-11-23 17:03): the kit runs this hook right after an approved adoption
    # commits, on Matt's direct routes and when an approval is carried out in this process.
    hooks = getattr(app.state, "membership_hooks", None)
    if isinstance(hooks, dict):
        hooks["move"] = service.move_hook()
    return service
