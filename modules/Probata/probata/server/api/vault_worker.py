"""Authenticated metadata boundary between file workers and Studio's move journal."""

import hmac
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field


class RetainedEvents(BaseModel):
    model_config = ConfigDict(extra="forbid")
    events: list[dict] = Field(min_length=1)


class RetainedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(min_length=1)
    scope: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


def require_worker(request: Request) -> None:
    try:
        key = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_bytes().strip()
    except (OSError, KeyError) as exc:
        raise HTTPException(503, "Vault worker credentials unavailable") from exc
    supplied = request.headers.get("authorization", "").encode("utf-8")
    if not key or not hmac.compare_digest(supplied, b"Bearer " + key):
        raise HTTPException(401, "Vault worker authentication required")


def completed_move(workspace, cell_id: str, package_id: str) -> dict:
    from propria_containerkit.preview import PinnedPreviewUnavailable
    from server.studio.cell_vault import CellVault

    head = workspace.get_created_container(cell_id)
    if not head:
        raise HTTPException(404, "Unknown Cell")
    try:
        from server.studio.sms_source import HOLDER_BY_CELL

        receipt = CellVault(workspace, cell_id, head=head).require_completed(package_id)
        return receipt | {"backup_holder": HOLDER_BY_CELL.get(head["label"])}
    except PinnedPreviewUnavailable as exc:
        raise HTTPException(exc.status, str(exc)) from exc


async def index_moved_sms(service, cell_id, package_id, operation, *, replayed):
    """Queue only a newly placed SMS backup. Replaying its receipt reuses the same job."""
    import base64
    from datetime import timedelta
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    from server.api.sms_routes import NAMES, _is_original_backup, _setting, _thread_index, _known_failed_lint
    from server.studio.sms_source import resolve

    move = await run_in_threadpool(completed_move, service.workspace, cell_id, package_id)
    if move["operation"] != operation:
        raise HTTPException(409, "Package move changed before SMS indexing")
    if not move.get("backup_holder"):
        return None
    originals = [m for m in move["members"] if m["role"] == "original" and m["association_ids"]]
    if len(originals) != 1 or not _is_original_backup(originals[0]["path"].lstrip("/")):
        return None
    index_path = str(Path(move["manifest"]["path"]).with_name("threads.json"))
    if any(m["path"] == index_path for m in move["members"]):
        return "included"
    pin = await run_in_threadpool(resolve, service.workspace, cell_id, package=package_id)
    if pin.proof["operation"] != operation or not pin.key.startswith(_setting("SMSRAW_SOURCE_PREFIX")):
        raise HTTPException(409, "SMS source changed before indexing")
    if replayed:
        if await _thread_index(pin) is not None:
            return "published"
        if await _known_failed_lint(pin):
            raise HTTPException(409, "This backup failed its XML check")
    source_id = base64.urlsafe_b64encode(pin.key.encode()).decode().rstrip("=")
    payload = {"source_id": source_id, "cell_id": cell_id, "source_b2_version_id": pin.version,
               "source_size": pin.size, "source_store": pin.store, "own_lines": [],
               "backup_holder": pin.proof["holder"]}
    client = await service.client()
    job_id = "sms-intake-" + operation
    try:
        await client.start_workflow(
            NAMES["process_workflow"], payload, id=job_id, task_queue=_setting("PROPRIA_VAULT_WORKER_QUEUE"),
            execution_timeout=timedelta(seconds=int(NAMES["process_seconds"]) + 60),
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        pass
    return job_id


def register_vault_worker(app: FastAPI) -> None:
    route = "/v1/studio/cells/{cell_id}/packages/{package_id}/move-receipts"

    def placement(request):
        studio = getattr(request.app.state, "container_studio", None)
        service = getattr(studio.app.state, "placement_service", None) if studio is not None else None
        if service is None:
            raise HTTPException(503, "Studio placement is unavailable")
        if not getattr(service.workspace, "documents_ready", False):
            raise HTTPException(503, "Studio is loading Cell membership", headers={"Retry-After": "5"})
        return service

    pending_route = "/v1/studio/placement/pending/{operation_id}"

    def pending_inventory(ws, operation_id):
        from propria_containerkit.home import package_metadata
        from propria_containerkit.listing import ContainerListing
        from propria_containerkit.workspace import digest_id
        from server.api.cell_apply import read_pending_vault_apply
        from server.studio.move_journal import pending_items, pending_snapshot

        plan = read_pending_vault_apply(ws, operation_id)
        if plan is None:
            raise HTTPException(404, "Unknown pending vault placement")
        vault, expected, activated = pending_snapshot(ws, plan)
        file_rows = ContainerListing(ws)._files(plan["associations"])
        definition = plan["definition"]
        summary = {k: definition.get(k) for k in (
            "folder", "kind", "representation", "detector", "identity", "stats")}
        summary.update(package_id=plan["package"], package_revision=1, label=definition["group_key"],
                       bytes=sum(row["size"] for row in plan["files"]), file_count=len(expected))
        revision = {"membership_revision": plan["membership_revision"],
                    "membership_revision_id": digest_id(plan["cell"], str(plan["membership_revision"])),
                    "membership_digest": plan["membership_digest"]}
        metadata = package_metadata(plan["cell"], revision, summary, file_rows)
        result = dict(operation_id=operation_id, cell=plan["cell"], package=plan["package"], actor=plan["actor"],
                      home={"prefix": plan["home"], "folder": plan["cell_folder"]},
                      membership_revision=plan["membership_revision"],
                      files=[dict(association_id=aid, path=path) for aid, path in expected.items()],
                      items=pending_items(plan), completed=vault.moves.get(plan["package"]),
                      latest={k: v for k, v in vault.latest.items() if v.get("package") == plan["package"]},
                      verified={k: v for k, v in vault.verified.items() if v.get("package") == plan["package"]},
                      activated=activated,
                      extract_archive=bool(plan.get("extract_archive")),
                      **({"archive_members": plan["archive_members"]} if plan.get("archive_members") else {}),
                      package_metadata={Path(key).name: payload.decode() for key, (payload, _) in metadata.items()})
        return plan, result

    @app.get(pending_route, tags=["studio"])
    async def get_pending_move(operation_id: str, request: Request, response: Response) -> dict:
        require_worker(request)
        response.headers["Cache-Control"] = "private, no-store"
        _, result = await run_in_threadpool(pending_inventory, placement(request).workspace, operation_id)
        return result

    @app.post(pending_route, tags=["studio"])
    async def record_pending_move(operation_id: str, request: Request, body: dict) -> dict:
        from propria_containerkit.membership import MembershipError
        from server.api.cell_apply import activate_pending_vault_apply, read_pending_vault_apply
        from server.studio.move_journal import append

        require_worker(request)
        ws = placement(request).workspace
        plan = await run_in_threadpool(read_pending_vault_apply, ws, operation_id)
        if plan is None:
            raise HTTPException(404, "Unknown pending vault placement")
        result = await run_in_threadpool(
            append, ws, plan["cell"], plan["package"], body, plan["membership_revision"],
            plan["definition"]["folder"], {}, pending=plan)
        if body.get("event") == "completed move":
            try:
                await run_in_threadpool(activate_pending_vault_apply, ws, plan)
            except MembershipError as exc:
                raise HTTPException(exc.status, str(exc)) from exc
            result["activated"] = True
            job = await index_moved_sms(placement(request), plan["cell"], plan["package"],
                                        result["operation"], replayed=result["replayed"])
            if job:
                result["sms_index"] = job
        return result

    @app.post(pending_route + "/batch", tags=["studio"], include_in_schema=False,
              summary="Record pending archive extraction receipts")
    async def record_pending_archive_parts(operation_id: str, request: Request, body: RetainedEvents) -> dict:
        from server.api.cell_apply import read_pending_vault_apply
        from server.studio.move_journal import append_archive_batch

        require_worker(request)
        ws = placement(request).workspace
        plan = await run_in_threadpool(read_pending_vault_apply, ws, operation_id)
        if plan is None:
            raise HTTPException(404, "Unknown pending vault placement")
        return await run_in_threadpool(append_archive_batch, ws, plan, body.events)

    async def current_files(request, cell_id, package_id):
        service = placement(request)
        files = []
        after = ""
        revision = None
        while True:
            page = await service.placement_status(package_id=package_id, after=after, limit=500)
            if page["container_id"] != cell_id or (revision is not None and revision != page["membership_revision"]):
                raise HTTPException(409, "Cell membership changed")
            revision = page["membership_revision"]
            files.extend(page["files"])
            after = page.get("next_cursor")
            if not after:
                return service, revision, files

    cell_route = "/v1/studio/cells/{cell_id}/move-receipts"

    @app.get(cell_route, tags=["studio"], summary="Read Cell metadata versions and their operation receipts")
    async def cell_receipts(cell_id: str, request: Request, response: Response, inventory: bool = False) -> dict:
        from server.studio.move_journal import cell_inventory, cell_snapshot

        require_worker(request)
        response.headers["Cache-Control"] = "private, no-store"
        service = placement(request)
        result = await run_in_threadpool(cell_snapshot, service.workspace, cell_id)
        if inventory:
            result["items"] = await cell_inventory(service, result["home"]["prefix"])
            fresh = await run_in_threadpool(cell_snapshot, service.workspace, cell_id)
            if fresh["membership_revision_id"] != result["membership_revision_id"]:
                raise HTTPException(409, "Cell membership changed")
        return result

    @app.post(cell_route, tags=["studio"], summary="Record a verified Cell metadata operation")
    async def cell_record(cell_id: str, request: Request, body: dict) -> dict:
        from propria_containerkit.metadata_paths import CELL_METADATA
        from server.studio.move_journal import append, cell_snapshot

        require_worker(request)
        service = placement(request)
        current = await run_in_threadpool(cell_snapshot, service.workspace, cell_id)
        return await run_in_threadpool(append, service.workspace, cell_id, None, body,
                                       current["membership_revision"], CELL_METADATA, {})

    revalidation_route = "/v1/studio/cells/{cell_id}/packages/{package_id}/revalidation"

    @app.get(revalidation_route, tags=["studio"], summary="Preview exact Package receipt revalidation")
    async def preview_revalidation(cell_id: str, package_id: str, previous_operation: str, request: Request,
                                   response: Response) -> dict:
        from propria_containerkit.preview import PinnedPreviewUnavailable
        from server.studio.cell_vault import CellVault
        from server.studio.vault_revalidation import preview

        require_worker(request)
        response.headers["Cache-Control"] = "private, no-store"
        ws = placement(request).workspace

        def prepare():
            vault = CellVault(ws, cell_id)
            latest = vault.moves.get(package_id) or {}
            saved = latest.get("revalidation") or {}
            if saved.get("previous_operation") == previous_operation:
                move = vault.require_completed(package_id)
                return {"already_completed": True, "membership_revision": move["membership_revision"],
                        "operation": move["operation"], "inventory_digest": saved["inventory_digest"]}
            return preview(vault, package_id, previous_operation)

        try:
            return await run_in_threadpool(prepare)
        except (ValueError, KeyError, TypeError, AttributeError, PinnedPreviewUnavailable) as exc:
            raise HTTPException(409, "Package cannot be revalidated from the recorded inventory") from exc

    @app.post(revalidation_route, tags=["studio"], summary="Record independently verified current Package revalidation")
    async def record_revalidation(cell_id: str, package_id: str, request: Request, body: dict) -> dict:
        from propria_containerkit.preview import PinnedPreviewUnavailable
        from server.studio.cell_vault import CellVault
        from server.studio.move_journal import append
        from server.studio.vault_revalidation import event_for, preview

        require_worker(request)
        ws = placement(request).workspace

        def apply():
            submitted, proof, actor = body["plan"], body["proof"], body["actor"]
            if submitted["cell"] != cell_id or submitted["package"] != package_id:
                raise ValueError("Revalidation target changed")
            vault = CellVault(ws, cell_id)
            latest = vault.moves.get(package_id) or {}
            if latest.get("operation") != submitted["operation"]:
                plan = preview(vault, package_id, submitted["previous_operation"])
                if submitted != plan:
                    raise ValueError("Revalidation plan changed")
            else:
                plan = submitted
            event = event_for(plan, proof, actor)
            return append(ws, cell_id, package_id, event, plan["membership_revision"], plan["folder"],
                          plan["associations"], revalidation_plan=plan)

        try:
            return await run_in_threadpool(apply)
        except (ValueError, KeyError, TypeError, AttributeError, PinnedPreviewUnavailable) as exc:
            raise HTTPException(409, "Package revalidation proof differs from current inventory") from exc

    @app.get(route, tags=["studio"], summary="Read current Package membership and transfer receipts")
    async def receipts(cell_id: str, package_id: str, request: Request, response: Response,
                       inventory: bool = False, retained_sms: bool = False) -> dict:
        from server.studio.move_journal import snapshot
        require_worker(request)
        response.headers["Cache-Control"] = "private, no-store"
        service, revision, files = await current_files(request, cell_id, package_id)
        result = await run_in_threadpool(snapshot, service.workspace, cell_id, package_id)
        result["files"] = files
        if result["membership_revision"] != revision:
            raise HTTPException(409, "Cell membership changed")
        if retained_sms and (not inventory or result['completed']):
            raise HTTPException(409, "Retained parts require an active move inventory")
        if inventory and not result['completed']:
            from server.tools.repair.studio_seafile import inventory as source_inventory
            try:
                home, observed, items = await source_inventory(service, cell_id, package_id)
            except ValueError as exc:
                raise HTTPException(409, "Source inventory is incomplete") from exc
            if home != result["home"] or observed != revision:
                raise HTTPException(409, "Cell membership changed")
            result["items"] = items
            if retained_sms:
                from server.studio.retained_sms import retained_sms as selection
                result["retained_sms"] = await selection(service.workspace, result)
        return result

    @app.post(route, tags=["studio"], summary="Append one verified storage operation event")
    async def record(cell_id: str, package_id: str, request: Request, body: dict) -> dict:
        from server.studio.move_journal import append
        require_worker(request)
        service, revision, files = await current_files(request, cell_id, package_id)
        if not files or any(not row["placed"] or not row["path"] or "/" not in row["path"] for row in files):
            raise HTTPException(409, "Package needs complete placements")
        folders = {row["path"].split("/", 1)[0] for row in files}
        if len(folders) != 1 or folders.intersection(("", ".", "..")):
            raise HTTPException(409, "Ambiguous Package home")
        folder, = folders
        associations = {row["association_id"]: row["path"] for row in files}
        result = await run_in_threadpool(append, service.workspace, cell_id, package_id, body, revision, folder, associations)
        if result["event"] == "completed move" and result["recorded"]:
            job = await index_moved_sms(service, cell_id, package_id, result["operation"], replayed=result["replayed"])
            if job:
                result["sms_index"] = job
        return result

    @app.post(route + "/batch", tags=["studio"], summary="Record one group of retained SMS attachment receipts")
    async def record_parts(cell_id: str, package_id: str, request: Request, body: RetainedEvents) -> dict:
        from server.studio.retained_journal import append_parts

        require_worker(request)
        return await append_parts(placement(request), cell_id, package_id, body.events)

    @app.get("/v1/studio/cells/{cell_id}/packages/{package_id}/completed-move",
             tags=["studio"], summary="Current verified Package move for a file worker")
    async def current_move(cell_id: str, package_id: str, request: Request, response: Response,
                           retained_sms: bool = False) -> dict:
        from server.api.cell_routes import workspace

        require_worker(request)
        response.headers["Cache-Control"] = "private, no-store"
        ws = workspace(request)
        move = await run_in_threadpool(completed_move, ws, cell_id, package_id)
        if retained_sms:
            from server.studio.retained_sms import completed_media

            move["retained_sms"] = await completed_media(ws, move)
        return move

    @app.post("/v1/studio/cells/{cell_id}/packages/{package_id}/retained-sms",
              tags=["studio"], summary="Preview or normalize missing retained attachment parents")
    async def retained_parents(cell_id: str, package_id: str, body: RetainedRequest,
                               request: Request, response: Response) -> dict:
        from server.api.cell_routes import workspace
        from server.api.sms_routes import NAMES, _workflow
        from server.studio.sms_source import resolve

        require_worker(request)
        response.headers["Cache-Control"] = "private, no-store"
        pin = await run_in_threadpool(resolve, workspace(request), cell_id, package=package_id)
        if pin.proof["operation"] != body.operation or pin.proof["holder"] != "matt":
            raise HTTPException(409, "Expected Matt's current completed Package move")
        return await _workflow(NAMES["retained_workflow"], {"pin": pin.proof, "scope": body.scope},
                               timeout=NAMES["prepare_seconds"] + 30)
