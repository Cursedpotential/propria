"""Expose saved-membership placement (a move) through the mounted Studio app and Go Activities.

The owner's approval starts one saved plan. Go runs prepare (the file count), one move per file and record.
A publication records where the file was placed. Only the vault can confirm a completed Package move.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Any, Literal

import httpx
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt

WORKFLOW = "ContainerPlacementWorkflow"
# The workflow's Activity stages, in order; move takes a member index.
Stage = Literal["prepare", "move", "record"]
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


def vault_location(move, item):
    return {"storage_scheme": "seafile", "bucket": move["library"],
            "key": item["path"].lstrip("/"), "version": item["commit"],
            "size": item["size"], "sha256": item["sha256"], "operation": item["operation"]}


def _completed_packages(workspace, cell_id, revision, package_id, vault=None):
    """Resolve completed moves independently of processing worker availability."""
    from propria_containerkit.preview import PinnedPreviewUnavailable
    from server.studio.cell_vault import CellVault

    if vault is None:
        vault = CellVault(workspace, cell_id)
    if vault.cell != cell_id or vault.revision != revision:
        raise HTTPException(409, "Cell membership changed during placement lookup")
    moves, stale = {}, set()
    for pid in vault.moves:
        if package_id and pid != package_id:
            continue
        try:
            receipt = vault.require_completed(pid)
        except PinnedPreviewUnavailable as exc:
            if exc.status == 409:
                stale.add(pid)
                continue
            raise HTTPException(exc.status, str(exc)) from exc
        moves[pid] = receipt
    return moves, stale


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

    async def volume(self, storage: dict | None = None) -> dict:
        """Read the approved external volume and validate identity/type/root; never register it.

        Input: existing Unity URL configuration. Output: current destination metadata.
        Effects: one metadata GET; use before plan/start instead of credential vending.
        """
        from propria_containerkit.locations import primary_storage_volume_name, primary_storage_volume_root

        if storage is None:
            from propria_containerkit.locations import primary_storage_scheme

            storage = {"storage_scheme": primary_storage_scheme(self.env),
                       "volume_name": primary_storage_volume_name(self.env),
                       "volume_root": primary_storage_volume_root(self.env)}
        if storage["storage_scheme"] == "gdrive":
            from casebible_index.gdrive_store import GDriveCredentials
            from casebible_index.object_store import configured_credentials

            credentials = configured_credentials("gdrive")
            if not isinstance(credentials, GDriveCredentials) or credentials.root_folder_id == "root":
                raise HTTPException(503, "Configure the exact Google Drive folder for Studio placement")
            return {
                "full_name": storage["volume_name"],
                "volume_id": credentials.root_folder_id,
                "volume_type": "EXTERNAL",
                "storage_location": storage["volume_root"],
            }

        volume_name = storage["volume_name"] if storage else primary_storage_volume_name(self.env)
        volume_root = storage["volume_root"] if storage else primary_storage_volume_root(self.env)
        base = self.env.get("PROPRIA_PLACEMENT_UNITY_URL") or self.env.get("PROPRIA_NATIVE_CHATGPT_UNITY_URL")
        if not base:
            raise HTTPException(503, "Set PROPRIA_PLACEMENT_UNITY_URL to the existing Unity service")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(base.rstrip("/") + "/api/2.1/unity-catalog/volumes/" + volume_name)
        if response.status_code != 200:
            raise HTTPException(503, f"Registered Containers volume is unavailable (Unity HTTP {response.status_code})")
        volume = response.json()
        if (
            volume.get("full_name") != volume_name
            or volume.get("volume_type") != "EXTERNAL"
            or volume.get("storage_location", "").rstrip("/") != volume_root
            or not volume.get("volume_id")
        ):
            raise HTTPException(409, "Unity Containers registration differs from the approved external destination")
        return {key: volume[key] for key in ("full_name", "volume_id", "volume_type", "storage_location")}

    @asynccontextmanager
    async def object_store(self, scheme: str | None = None, bucket: str | None = None):
        """Open the configured primary object store (S3 or Google Drive) for exact-version reads and copy receipts."""
        from casebible_index.object_store import configured_credentials, open_object_store
        from propria_containerkit.locations import primary_storage_bucket

        from server.studio.placement_locations import active_source_stores

        if scheme is not None and (scheme, bucket) not in active_source_stores(self.env):
            raise HTTPException(409, "This placement uses retired storage and needs a verified active copy.")
        credentials = configured_credentials(scheme, bucket) if scheme else configured_credentials()
        async with httpx.AsyncClient(timeout=httpx.Timeout(300, connect=20)) as client:
            yield open_object_store(credentials, bucket or primary_storage_bucket(self.env), client, vault=True)

    def plan_storage(self, plan: dict) -> dict:
        from propria_containerkit.placement import placement_storage

        if not (scheme := plan.get("storage_scheme")):
            raise HTTPException(409, "The saved placement uses retired storage and requires a new plan")
        storage = placement_storage(
            (member | {"storage_scheme": scheme} for member in plan["members"]), self.env)
        if storage is None:
            raise HTTPException(409, "The saved placement storage provider is no longer configured")
        return storage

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
                               verify: str = "none", after: str = "", limit: int = 200, vault_only: bool = False,
                               _journal_vault=None) -> dict:
        """Resolve completed moves. Internal transfer inventory can also include historical placements.

        Public placement status uses vault_only. A head check verifies the current Seafile tree
        against the recorded revision. Membership changes during the read produce a conflict.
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
        from server.studio.placement_locations import active_stores, recovered_locations, working_location

        membership = self.store().membership
        publications, removals = await asyncio.to_thread(membership.placement_records, container_id)
        recoveries = {} if vault_only else await asyncio.to_thread(recovered_locations, membership, container_id)
        stores = set() if vault_only else active_stores(self.env)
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
        revision = header["revision"]
        moves, stale = await asyncio.to_thread(
            _completed_packages, self.workspace, container_id, revision, package_id, _journal_vault)
        members = {(pid, aid): item for pid, move in moves.items()
                   for item in move["members"] for aid in item["association_ids"]}
        definitions = {pid: item.get("definition") or {} for pid, item in json.loads(header["packages_json"]).items()}
        folders: dict[str, str | None] = {}
        for pid, definition in definitions.items():
            try:
                folders[pid] = package_folder_of(definition)
            except MembershipError:  # a label the name guard refuses: no folder until Matt renames the package
                folders[pid] = None

        def shape(entry: dict) -> dict:
            """One file's saved status without a provider request. A packaged file is placed only inside its package folder
            (``<home>/<package folder>/...``, Matt 2026-11-23), never at the old top-level layout."""
            relative = relative_path(entry["container_relative_path"]) if entry.get("container_relative_path") else None
            if relative and entry.get("package_id"):
                folder = folders.get(entry["package_id"])
                relative = in_package_folder(relative, folder) if folder else None
            expected = home["prefix"] + relative if relative else None
            member = placed.get((entry["association_id"], expected)) if expected else None
            source = entry["source"]
            location = {"source_locator": source.get("source_locator"),
                        "version": source.get("source_version_id"), "size": source.get("size")}
            pid = entry["package_id"]
            move = moves.get(pid)
            if move:
                item = members.get((pid, entry["association_id"]))
                if not item or item["path"] != f"/{home['folder']}/{relative}":
                    raise HTTPException(409, "Vault member differs from the current Package path")
                working = vault_location(move, item)
            elif vault_only or pid in stale:
                working = None
            else:
                working = working_location(member, entry["association_id"], recoveries, stores) if member else None
            recovery_required = pid in stale or (not vault_only and member is not None and working is None)
            if working is not None:
                location = working
            elif vault_only or recovery_required:
                location = {"size": member["size"] if member else source.get("size")}
            return {"association_id": entry["association_id"], "package_id": entry["package_id"],
                    "path": relative, "expected_destination": expected, "placed": working is not None,
                    "recovery_required": recovery_required,
                    "location": location,
                    "source_retained": (member["key"], member["b2_version"]) not in hidden if member else True,
                    "source": ({"key": member["key"], "version": member["b2_version"]} if member else None),
                    "moved_at": move["time"] if move else (
                        first_seen.get((member["destination"], member["destination_version"])) if member and not vault_only else None),
                    "plan_id": member["plan_id"] if member else None}

        # Package status covers every file (database reads only); the returned file list is one page.
        counts: dict[str, dict] = {}
        cursor = ""
        first_page = None
        while True:
            _, scanned_header, batch, cursor_next = await asyncio.to_thread(
                listing.entries_page, container_id, revision, cursor, 2000, package_id)
            if not cursor and not after and not cursor_next and len(batch) <= limit:
                first_page = (scanned_header, batch, None)
            for entry in batch:
                row = counts.setdefault(entry["package_id"] or "unpackaged",
                                        {"files": 0, "placed": 0, "recovery_required": 0})
                state = shape(entry)
                row["files"] += 1
                row["placed"] += state["placed"]
                row["recovery_required"] += state["recovery_required"]
            if not cursor_next:
                break
            cursor = cursor_next
        packages = [{"package_id": pid, **c,
                     "status": "placed" if c["placed"] == c["files"] else "not_placed" if not c["placed"]
                     else "partial"} for pid, c in sorted(counts.items())]
        if package_id and not packages:
            raise MembershipError("package_not_found", "That package has no included files in this container", 404)
        if first_page is None:
            _, header, entries, next_cursor = await asyncio.to_thread(
                listing.entries_page, container_id, None, after, limit, package_id)
        else:
            header, entries, next_cursor = first_page
            head = await asyncio.to_thread(listing.store._head, container_id)
            if head["membership_revision"] != revision:
                raise HTTPException(409, "Cell membership changed during placement lookup")
        if header["revision"] != revision:
            raise HTTPException(409, "Cell membership changed during placement lookup")
        worker = bool(os.environ.get("PROPRIA_VAULT_WORKER_QUEUE", "").strip())
        for package in packages:
            package["processing_ready"] = worker and package["package_id"] in moves and package["status"] == "placed"
        files = [shape(entry) for entry in entries]
        if verify == "head":
            gate = asyncio.Semaphore(8)

            async def check(objects, row: dict) -> None:
                """Verify the placed file's published version or its verified canonical SMS repair."""
                if not row["placed"]:
                    return
                location = row["location"]
                async with gate:
                    pin = await objects.head_optional(location["key"])
                    if (pin and location.get("storage_scheme") == "linode" and pin["version"] != location["version"]
                            and re.fullmatch(r"sms-[0-9]+\.xml", location["key"].rsplit("/", 1)[-1])):
                        from server.tools.repair.sms_backup import verified_root_repair

                        repair_key = location["key"].rsplit("/", 1)[0] + "/.PACK/repair.json"
                        head = await objects.head_optional(repair_key)
                        if head:
                            data = b"".join([chunk async for chunk in objects.stream(repair_key, version_id=head["version"])])
                            repaired = verified_root_repair(json.loads(data), bucket=location["bucket"], key=location["key"],
                                                            version=location["version"], size=location["size"])
                            if repaired and (pin["version"], pin["size"]) == (repaired["version"], repaired["size"]):
                                row["original_location"] = location
                                location = location | {"version": repaired["version"], "size": repaired["size"],
                                                       "sha256": repaired["sha256"]}
                                row["location"] = location
                row["verified"] = {"exists": pin is not None,
                                   "version_matches": bool(pin) and pin["version"] == location["version"],
                                   "size_matches": bool(pin) and pin["size"] == location["size"]}

            providers: dict[tuple[str, str], list[dict]] = {}
            vault_rows = {}
            for row in files:
                if row["placed"] and row["package_id"] in moves:
                    vault_rows.setdefault(row["package_id"], []).append(row)
                elif row["placed"]:
                    location = row["location"]
                    provider = (location["storage_scheme"], location["bucket"])
                    providers.setdefault(provider, []).append(row)
            if vault_rows:
                from server.studio.vault_delivery import verify_head

                for pid, rows in vault_rows.items():
                    if not await verify_head(moves[pid], [row["location"]["operation"] for row in rows]):
                        raise HTTPException(409, "Vault files differ from the completed move")
                    for row in rows:
                        row["verified"] = {"exists": True, "version_matches": True, "size_matches": True}
            for provider, rows in providers.items():
                async with self.object_store(*provider) as objects:
                    await asyncio.gather(*(check(objects, row) for row in rows))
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
        from propria_containerkit.placement import placement_storage

        store = self.store()
        # The same request again (the start route and the run's resolve step both ask for one approved move) gets the
        # plan already saved; its sources may be hidden by that move by now, so they are not checked again.
        if (saved := await asyncio.to_thread(store.saved, container_id, request, actor=actor)) is not None:
            return saved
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
                    "size": row["size"], "resolution_basis": PLACEMENT_MOVE, "moved_from": row.get("moved_from"),
                    "storage_scheme": row.get("storage_scheme")}
        storage = placement_storage(resolved.values(), self.env)
        if storage is None:
            raise HTTPException(409, "Select exact files in an active Google Drive or Linode account")
        async with self.object_store(storage["storage_scheme"], storage["bucket"]) as objects:
            for row in resolved.values():
                pin = await objects.head_optional(row["key"], row["object_version_id"])
                if not pin or pin["size"] != row["size"] or row["object_version_id"] == "null":
                    raise HTTPException(409, "A selected file changed after it was checked; review the selection")
        volume = await self.volume(storage)
        return await asyncio.to_thread(store.plan, container_id, request, volume, actor=actor,
                                       resolved_sources=resolved, storage=storage)

    async def resolve_sources(self, bundle: dict, *, each: bool = False) -> dict:
        """The B2 object each selected source names, without changing their saved identities (``source_location``).

        No search (Matt 2026-12-02: "When I say this is a package, all the searching stops"): the saved path gives the
        key and one B2 HEAD gives version and size. ``each``: one result per source, ``{"error": reason}`` for a source
        that cannot be pinned; otherwise the first error stops planning with a 409 naming it.
        """
        from server.studio.source_location import resolve_selected

        sources = [dict(item["source"]) for item in bundle["included_associations"]]
        found = await asyncio.to_thread(resolve_selected, sources, self.env)
        if not each:
            for row in found.values():
                if "error" in row:
                    raise HTTPException(409, row["error"])
        return found

    async def reserve(self, plan_id: str, digest: str, actor: str) -> dict:
        """Check the destination volume and reserve the plan's exact destinations (``PlacementStore.reserve``).

        Inputs: reviewed plan ID/digest and trusted actor. Output: the saved plan with its status. Effects: one Unity
        metadata GET and the reservation transaction; idempotent. ``start`` calls it before the Temporal start; an
        approval carried out on the Go worker calls it alone, and the Go approval workflow starts the move.
        """
        plan = await asyncio.to_thread(self.store().get, plan_id, digest)
        storage = self.plan_storage(plan)
        volume = await self.volume(storage)
        if volume != plan["volume"]:
            raise HTTPException(409, "Destination registration changed; create a new placement plan")
        return await asyncio.to_thread(self.store().reserve, plan_id, digest, actor=actor)

    async def move_approved(self, container_id: str, membership_revision: int, package_ids: list[str], actor: str,
                            request_key: str, *, start: bool = True) -> dict:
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
        saved = await self.plan(container_id, {"request_key": request_key, "membership_revision": membership_revision,
                                               "container_directory": folder,
                                               "package_ids": sorted(package_ids)}, actor)
        if start:
            status = await self.start(saved["plan_id"], saved["plan_digest"], actor)
        else:
            status = await self.reserve(saved["plan_id"], saved["plan_digest"], actor)
        return {"state": "started" if start else "reserved", "plan_id": saved["plan_id"],
                "plan_digest": saved["plan_digest"], "workflow_id": saved["plan_id"],
                "members": len(saved["members"]), "bytes": saved["counts"]["bytes"],
                "plan_state": (status.get("status") or {}).get("state")}

    def move_hook(self, *, start: bool = True):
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
                                                      request_key, start=start))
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

    async def finish_in_vault(self, plan_id: str, digest: str, actor: str) -> dict:
        """Start the file-host phase for an already verified and published plan."""
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

        plan = await self.status(plan_id)
        if plan["plan_digest"] != digest or plan["status"]["state"] != "published":
            raise HTTPException(409, "Finish the approved source placement first")
        cell = plan["container_id"]
        revision = plan["membership_revision"]
        packages = {m.get("package_id") for m in plan["members"]}
        if not packages or not all(packages):
            raise HTTPException(409, "The placement plan has no complete Packages")
        packages = sorted(packages)
        queue = self.env.get("PROPRIA_VAULT_WORKER_QUEUE")
        if not queue:
            raise HTTPException(503, "Cell file worker unavailable")
        client = await self.client()
        handle = await client.start_workflow(
            "cell_vault_placement_workflow",
            {"cell": cell, "revision": revision, "packages": packages, "actor": actor},
            id=plan_id + "-vault", task_queue=queue,
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
            execution_timeout=timedelta(days=7), rpc_timeout=timedelta(seconds=10),
        )
        return {"workflow_id": handle.id, "run_id": handle.result_run_id,
                "cell_id": cell, "membership_revision": revision, "package_ids": packages}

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

    async def _progress(self, plan_id: str, digest: str, state: str, **fields) -> None:
        """Expose the current step while keeping an already published receipt terminal."""
        current = await asyncio.to_thread(self.store().get, plan_id, digest)
        if current["status"]["state"] != "published":
            await asyncio.to_thread(self.store().progress, plan_id, digest, state, **fields)

    async def activity(self, plan_id: str, stage: str, body: PlacementActivityRequest) -> dict:
        """Run one Go-requested step of a saved plan's move under the plan's cross-process lock.

        Prepare counts files, move stages each verified destination, and record publishes, relocates,
        verifies metadata and logs each source removal after provider readback.
        (source missing, size differs, a newer source version) answers 409 in plain words, so the run stops at once;
        a provider or network error answers 503 and the step is retried. The failure is also kept on the plan's status.
        """
        from casebible_index.investigation.container_move import MoveFailed
        from casebible_index.object_store import ObjectStoreError
        from propria_containerkit.membership import MembershipError

        async def execute():
            """Read the saved plan and do only the requested step."""
            plan = await asyncio.to_thread(self.store().get, plan_id, body.plan_digest)
            if stage == "prepare":
                return {"plan_id": plan_id, "plan_digest": body.plan_digest, "member_count": len(plan["members"])}
            if stage == "record":
                return await self._record(plan)
            index = body.member_index
            if index is None or not 0 <= index < len(plan["members"]):
                raise HTTPException(422, "Move takes the index of a file in the saved plan")
            storage = self.plan_storage(plan)
            member = plan["members"][index]
            async with self.object_store(storage["storage_scheme"], storage["bucket"]) as store:
                if plan["publication"]:
                    moved = plan["publication"]["members"][index]
                elif storage["storage_scheme"] == "gdrive":
                    from casebible_index.investigation.container_move import move_file

                    if member["key"] != member["destination"]:
                        await store.require_move_source(member["key"], member["b2_version"], member["size"])
                    moved = await move_file(store, member)
                else:
                    moved = await self._linode_copy(store, member)
            return {"plan_id": plan_id, "plan_digest": body.plan_digest, "member_index": index, "state": "moved",
                    "destination": plan["members"][index]["destination"],
                    "destination_version": moved["destination_version"]}

        try:
            return await self._locked(plan_id, execute)
        except (MoveFailed, MembershipError, ObjectStoreError, httpx.HTTPError) as exc:
            status = (409 if isinstance(exc, MoveFailed) else exc.status if isinstance(exc, MembershipError)
                      else 503)
            detail = str(exc) if not isinstance(exc, httpx.HTTPError) else "The object store could not be reached; the move retries"
            with suppress(Exception):
                await self._progress(plan_id, body.plan_digest, "failed" if status == 409 else "retrying", error=detail)
            raise HTTPException(status, detail) from None

    @staticmethod
    async def _linode_copy(store, member: dict) -> dict:
        """Copy the exact source version and retain its key for later verified publication."""
        from casebible_index.investigation.container_move import MoveFailed

        source = await store.head_optional(member["key"], member["b2_version"])
        if not source or source["size"] != member["size"]:
            raise MoveFailed(f"{member['path']}: Linode did not confirm the pinned source and size")
        destination = await store.head_optional(member["destination"])
        if destination is None:
            await store.copy_object(member["key"], member["b2_version"], member["size"],
                                    member["destination"], source["copy_metadata"])
            destination = await store.head_optional(member["destination"])
        if not destination or destination["size"] != member["size"] or destination["version"] == "null":
            raise MoveFailed(f"{member['path']}: Linode did not confirm a destination version and size")
        return {"destination_version": destination["version"], "hidden": None}

    @staticmethod
    async def _linode_sha256(store, key: str, version: str, size: int) -> str:
        from casebible_index.investigation.container_move import MoveFailed

        digest = hashlib.sha256()
        read = 0
        async for data in store.stream(key, version_id=version):
            digest.update(data)
            read += len(data)
        if read != size:
            raise MoveFailed(f"{key}: exact Linode version returned {read} of {size} bytes")
        return digest.hexdigest()

    async def _record(self, plan: dict) -> dict:
        """Record where every moved file now lives: the placement record, then the package members (``_relocate``).

        Primary storage reads the destination version. Linode also streams the exact pinned source and destination
        versions for SHA-256 verification. Repeating the step writes no additional records.
        """
        from casebible_index.gdrive_store import GoogleDriveStore
        from casebible_index.investigation.container_move import MoveFailed

        rows = []
        storage = self.plan_storage(plan)
        async with self.object_store(storage["storage_scheme"], storage["bucket"]) as store:
            for member in plan["members"]:
                if plan["publication"]:
                    # Resume a partial cleanup from its durable pins, even after Trash succeeded.
                    rows = plan["publication"]["members"]
                    break
                if isinstance(store, GoogleDriveStore):
                    current = await store.verified_placement(member["key"], member["b2_version"],
                                                             member["size"], member["destination"])
                    rows.append(member | {"destination_version": current["version"],
                                          "destination_sha256": current["sha256"], "storage_scheme": "gdrive"})
                    continue
                current = await store.head_optional(member["destination"])
                if current is None or current["size"] != member["size"]:
                    raise MoveFailed(f"{member['path']}: destination does not have the expected {member['size']} bytes")
                if current["version"] == "null":
                    raise MoveFailed(f"{member['path']}: Linode did not return an exact destination version")
                expected = await self._linode_sha256(store, member["key"], member["b2_version"], member["size"])
                actual = await self._linode_sha256(store, member["destination"], current["version"], member["size"])
                if expected != actual:
                    raise MoveFailed(f"{member['path']}: Linode destination SHA-256 differs from the pinned source")
                rows.append(member | {"destination_version": current["version"], "destination_sha256": actual,
                                      "storage_scheme": storage["storage_scheme"]})
        record = {key: plan[key] for key in ("plan_id", "plan_digest", "container_id", "membership_revision_id",
                                              "membership_revision", "manifest_digest", "volume", "home",
                                              "exclusions", "exclusions_ref")}
        record |= {"contract": "container-studio.placement-publication/v1", "members": rows}
        await asyncio.to_thread(self.store().publish, plan["plan_id"], plan["plan_digest"], record)
        relocation = await self._relocate(plan)
        if storage["storage_scheme"] == "gdrive":
            from propria_containerkit.home import write_home

            from server.studio.cell_bucket import DriveHomeWriter

            result = await asyncio.to_thread(write_home, self.workspace, plan["container_id"], DriveHomeWriter(),
                                             package_ids=plan["package_ids"])
            if result["state"] != "written":
                raise HTTPException(503, result["error"])
        await self._finish_move(plan, storage, rows)
        return relocation | {"state": "recorded"}

    async def _finish_move(self, plan: dict, storage: dict, rows: list[dict]) -> None:
        """Remove originals only after publication, relocation and metadata readback."""
        from casebible_index.investigation.container_move import MoveFailed
        from propria_containerkit.metadata_paths import package_metadata_prefix

        audit = self.store()
        saved = await asyncio.to_thread(audit.source_removals, plan["plan_id"])
        done = {row["member_index"] for row in saved}
        async with self.object_store(storage["storage_scheme"], storage["bucket"]) as store:
            if storage["storage_scheme"] == "gdrive":
                for pid, folder in {(m["package_id"], m["package_folder"]) for m in rows}:
                    await store.verify_package_metadata(plan["home"] + package_metadata_prefix(pid, folder))
            for index, row in enumerate(rows):
                key, target = row["key"], row["destination"]
                if key == target or index in done:
                    continue
                if any(target_row["destination"] == key for target_row in rows):
                    raise MoveFailed(f"{key}: original is also a Package destination")
                version = row["destination_version"]
                current = await store.head_optional(target)
                if (not current or current["version"] != version or current["size"] != row["size"]
                        or (storage["storage_scheme"] == "gdrive" and
                            (current["sha256"] != row["destination_sha256"]
                             or version.split(":")[0] == row["b2_version"].split(":")[0]))):
                    raise MoveFailed(f"{target}: could not verify a separate, unchanged destination")
                hidden = await store.hide_version(key, row["b2_version"])
                if await store.head_optional(key) is not None:
                    raise MoveFailed(f"{key}: old location still occupied after placement")
                await asyncio.to_thread(audit.record_source_removal, plan["plan_id"], plan["plan_digest"],
                                        index, hidden | {"destination_version": version})

    def _project_view(self, container_id: str) -> dict:
        """Rewrite the container's SurrealFS view (``SurrealWorkspace.project_surrealfs``); report, never raise.

        The ``container``/``package`` documents are the truth and are already relocated; a view that cannot be
        written here (embedded store, SurrealFS unavailable) is reported in the Activity result.
        """
        try:
            return self.workspace.project_surrealfs(container_id)
        except Exception as exc:  # the documents stay the truth; a failed view is reported, not raised
            return {"state": "failed", "error": f"{type(exc).__name__}: {exc}"}

    async def _relocate(self, plan: dict) -> dict:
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
        view = await asyncio.to_thread(self._project_view, plan["container_id"])
        return {"plan_id": plan["plan_id"], "plan_digest": plan["plan_digest"], "state": "relocated",
                "member_count": len(plan["members"]), "relocated_members": len(relocation["members"]),
                "relocation_receipt_id": relocation["unit_id"], "surrealfs": view}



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
        Container Studio's ``is_owner``: Matt, or an internal tailnet caller on his explicit direction (Matt
        2026-11-25 14:19); a service account never is. Saving and reading a plan stay open to any signed-in caller.
        Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        from propria_containerkit.membership_api import is_owner

        subject = actor(request)
        if not is_owner(subject, str(getattr(request.state, "principal", "") or "")):
            raise HTTPException(403, "A service account cannot start a placement (it moves files); it may save the plan")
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
        ``<home>/<package name>/`` with ``.PACK/`` beside the original). Output (``PlacementStore.relayout_plan``):
        ``{container_id, home, membership_revision, count, bytes, objects: [{package_id, package_folder, source,
        destination, size, placed}], refused}``. Nothing is planned or moved; Matt signs the list off separately."""
        return await invoke(asyncio.to_thread(service.store().relayout_plan, container_id))

    @router.get("/containers/{container_id}/placement-plans")
    async def list_plans(container_id: str, limit: int = Query(50, ge=1, le=200)):
        """List this container's placement plans, newest first, with plan status, workflow state and members.

        Read-only. Each plan: ``plan_id``, ``created_at``, ``status {state, error}``, ``workflow {state}`` and
        ``members [{key, source_uri, destination, verified}]``. ``verified`` is True once the move recorded that
        member's destination version; ask ``/placement-status?verify=head`` for where the bytes are right now.
        """
        return await invoke(service.list_plans(container_id, limit))

    @router.get("/placement/plans/{plan_id}")
    async def read_plan(plan_id: str):
        """Read saved plan, retained publication and actual workflow status without dispatching work."""
        return await invoke(service.status(plan_id))

    @router.post("/placement/plans/{plan_id}/start", status_code=202)
    async def start(plan_id: str, body: PlacementStartRequest, request: Request):
        """Start the saved move: each file copied inside B2, checked at the same size, its old name hidden, then recorded.

        Matt, or an internal tailnet caller on his explicit direction (``is_owner``); 403 for service accounts.
        """
        return await invoke(service.start(plan_id, body.plan_digest, owner(request)))

    @router.get("/placement/plans/{plan_id}/vault")
    async def vault_status(plan_id: str):
        """Read the Temporal status for the approved plan's vault phase."""
        await invoke(service.status(plan_id))
        return await invoke(service.workflow_state(plan_id + "-vault"))

    @router.post("/placement/plans/{plan_id}/vault", status_code=202)
    async def finish_in_vault(plan_id: str, body: PlacementStartRequest, request: Request):
        """Finish this approved placement in the managed Cell vault."""
        return await invoke(service.finish_in_vault(plan_id, body.plan_digest, owner(request)))

    @router.post("/placement/plans/{plan_id}/activities/{stage}")
    async def activity(
        plan_id: str, stage: Stage, body: PlacementActivityRequest
    ):
        """Execute one private Go Activity against a previously owner-started immutable plan.

        Inputs: digest and, for ``move``, the file's index. Outputs: small step answers.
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
