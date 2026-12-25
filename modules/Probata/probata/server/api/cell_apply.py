"""Apply one owner-approved package from saved whole-file source occurrences."""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from propria_containerkit.membership import MembershipError, MembershipStore, fingerprint, relative_path
from propria_containerkit.workspace import digest_id
from server.api.cell_routes import CreateCell
from server.studio.placement import PlacementService


class ApplyMember(BaseModel):
    model_config = ConfigDict(extra="forbid")

    occurrence_id: str = Field(min_length=1)
    shown_version_id: str = Field(min_length=1)


class ArchiveSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    member: str = Field(min_length=1)
    size: int = Field(ge=0, strict=True)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    crc32: str = Field(pattern=r"^[0-9a-f]{8}$")


class PackageApplySelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    description: str | None = None
    package_format: str | None = None
    extract_archive: bool = False
    archive_members: list[ArchiveSelection] | None = Field(default=None, min_length=1)
    request_key: str = Field(min_length=1, pattern=r"\S")
    members: list[ApplyMember] = Field(min_length=1)


class PackageApplyRequest(PackageApplySelection):
    expected_membership_revision: str = Field(pattern=r"^[1-9][0-9]*$")
    placement_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class ReviewPlacementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_membership_revision: str = Field(pattern=r"^[1-9][0-9]*$")
    packages: list[PackageApplySelection] = Field(min_length=1)


class ReviewNewCellPlacementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cell: CreateCell
    packages: list[PackageApplySelection] = Field(min_length=1)


class DestinationMember(BaseModel):
    relative_path: str
    path: str


class PackageDestination(BaseModel):
    package_path: str
    metadata_path: str
    members: list[DestinationMember]
    placement_digest: str


class ReviewPlacementResponse(BaseModel):
    packages: list[PackageDestination]


class ReviewNewCellPlacementResponse(ReviewPlacementResponse):
    cell_id: str
    index_revision: str


def _saved_occurrence(ws: Any, occurrence_id: str) -> tuple[dict, dict]:
    """Read one stored Studio observation by its public ID, retaining missing metadata."""
    from propria_containerkit.membership import source_reference

    prefix = "studio-observation:"
    if occurrence_id.startswith(prefix):
        row = ws._read("cs_occurrence", occurrence_id.removeprefix(prefix))
        rows = [row] if row else []
    else:
        rows = ws._query(
            "SELECT * FROM cs_occurrence WHERE "
            "(payload.metadata.source_occurrence_id ?? payload.metadata.occurrence_id) = $occurrence "
            "LIMIT 2;",
            {"occurrence": occurrence_id},
        )
    if not rows:
        raise HTTPException(404, "Selected source occurrence is not saved")
    if len(rows) != 1:
        raise HTTPException(409, "Selected source occurrence resolves to multiple saved observations")
    row = rows[0]
    source = source_reference(row)
    if source["source_occurrence_id"] != occurrence_id:
        raise HTTPException(404, "Selected source occurrence is not saved")
    return row, source


def _stored_source_id(row: dict) -> str | None:
    payload = row.get("payload") or {}
    source_id = payload.get("source_id") or (payload.get("metadata") or {}).get("source_id")
    return source_id if isinstance(source_id, str) and source_id.strip() else None


def _source_detail(ws: Any, occurrence_id: str) -> dict:
    row, source = _saved_occurrence(ws, occurrence_id)
    payload = row.get("payload") or {}
    metadata = payload.get("metadata") or {}
    path = row.get("path") or payload.get("path")
    uri = urlsplit(source["source_locator"] or "")
    kind = row.get("kind") or payload.get("kind")
    detail = {
        "occurrence_id": occurrence_id,
        "version_id": source["source_version_id"],
        "source_id": _stored_source_id(row),
        "location": f"{uri.scheme}:{uri.netloc}" if uri.scheme else None,
        "path": path,
        "name": path.rsplit("/", 1)[-1] if path else None,
        "type": metadata.get("type") or kind,
        "size": source["size"],
        "is_folder": kind == "directory",
        "device": metadata.get("device"),
    }
    version = {"version_id": source["source_version_id"], "observed_at": row.get("observed_at"),
               "size": source["size"]}
    return {key: value for key, value in detail.items() if value is not None} | {
        "versions": [{key: value for key, value in version.items() if value is not None}]
        if version["version_id"] else [],
        "copies": [],
    }


def _saved_members(ws: Any, members: list[ApplyMember], *, retain_archive=False) -> list[dict]:
    """Resolve the selected public IDs to existing, exact, whole-file Studio observations."""
    from propria_containerkit.pins import b2_key, is_pinned
    from server.studio.placement_locations import active_source_stores
    from propria_containerkit.storage_config import authorized_drive_source

    saved: list[dict] = []
    stores = active_source_stores()
    for member in members:
        occurrence_id = member.occurrence_id
        row, source = _saved_occurrence(ws, occurrence_id)
        if source["internal_locator"] or row.get("kind") not in (None, "file"):
            raise HTTPException(409, "Choose the saved occurrence of the whole source file")
        if not is_pinned(source) or type(source["size"]) is not int or source["size"] < 0:
            raise HTTPException(409, "Selected source occurrence has no saved exact provider version and size")
        if source["source_version_id"] != member.shown_version_id:
            raise HTTPException(409, "Selected source version changed. Review the current source before applying")
        location = urlsplit(source["source_locator"])
        native_id = (row.get("payload") or {}).get("metadata", {}).get("native_file_id")
        if location.scheme == "seafile":
            if not native_id:
                raise HTTPException(409, "Native file must be prepared through the managed library")
        elif (location.scheme, location.netloc) not in stores:
            raise HTTPException(409, "Recover this source to its active storage before placing it")
        key = b2_key(source)
        if not key or location.fragment or location.query:
            raise HTTPException(409, "Selected source occurrence has no exact saved provider key")
        if location.scheme == "gdrive" and not authorized_drive_source(location.netloc, key):
            raise HTTPException(409, "Selected file is outside the registered Drive source roots")
        source_id = _stored_source_id(row)
        saved.append({
            "observation_id": source["observation_id"], "occurrence_id": occurrence_id,
            "version_id": source["source_version_id"],
            "bucket": location.netloc, "key": key, "provider_version": source["provider_version"],
            "size": source["size"],
            **({"storage_scheme": location.scheme} if location.scheme in ("gdrive", "linode", "seafile") else {}),
            **({"native_file_id": native_id} if location.scheme == "seafile" else {}),
            **({"source_id": source_id} if source_id else {}),
        })
    ids = [member["observation_id"] for member in saved]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Select each saved source occurrence once")
    async def check_drive() -> None:
        from casebible_index.investigation.container_move import MoveFailed
        from casebible_index.object_store import ObjectStoreError
        import httpx

        service = PlacementService(ws, dict(os.environ))
        try:
            for bucket in {m["bucket"] for m in saved if m.get("storage_scheme") == "gdrive"}:
                async with service.object_store("gdrive", bucket) as drive:
                    for m in saved:
                        if m.get("storage_scheme") == "gdrive" and m["bucket"] == bucket:
                            if retain_archive:
                                m.update(await drive.require_archive_source(m["key"], m["provider_version"], m["size"]))
                            else:
                                m["sha256"] = await drive.require_move_source(m["key"], m["provider_version"], m["size"])
        except MoveFailed as exc:
            raise HTTPException(409, str(exc)) from exc
        except (ObjectStoreError, httpx.HTTPError) as exc:
            raise HTTPException(502, "Drive could not confirm source move permissions") from exc

    asyncio.run(check_drive())
    return saved


class ApplyPlacement(PlacementService):
    """Use only the saved provider version when building the existing placement plan."""

    async def resolve_sources(self, bundle: dict, *, each: bool = False) -> dict:
        from propria_containerkit.pins import b2_key, is_pinned

        resolved = {}
        for item in bundle["included_associations"]:
            source = item["source"]
            parsed = urlsplit(source["source_locator"] or "")
            key = b2_key(source)
            if not is_pinned(source) or not key or parsed.query or parsed.fragment:
                raise HTTPException(409, "Saved membership no longer has an exact source pin")
            resolved[source["observation_id"]] = {
                "bucket": parsed.netloc, "key": key, "object_version_id": source["provider_version"],
                "size": source["size"], "resolution_basis": "saved_occurrence",
                **({"storage_scheme": parsed.scheme} if parsed.scheme in ("gdrive", "linode") else {}),
            }
        return resolved


def _apply_storage(sources):
    """The native Cell path uses the shared member planner, not an object-store move."""
    from propria_containerkit.placement import placement_storage

    rows = list(sources)
    if any(row.get("storage_scheme") == "seafile" for row in rows):
        buckets = {row["bucket"] for row in rows}
        if len(buckets) != 1 or any(row.get("storage_scheme") != "seafile" for row in rows):
            raise MembershipError("destination_changed", "Select files in one managed Cell library", 409)
        return {"storage_scheme": "seafile", "bucket": next(iter(buckets))}
    if any(row.get("storage_scheme") == "gdrive" for row in rows):
        from propria_containerkit.locations import primary_storage_bucket, primary_storage_scheme
        from propria_containerkit.storage_config import authorized_drive_source

        buckets = {row["bucket"] for row in rows}
        if (len(buckets) != 1 or any(row.get("storage_scheme") != "gdrive"
                or not authorized_drive_source(row["bucket"], row["key"]) for row in rows)):
            raise MembershipError("destination_changed", "Select one registered Google Drive source account", 409)
        bucket = next(iter(buckets))
        if (primary_storage_scheme(), primary_storage_bucket()) != ("gdrive", bucket):
            # This is a source account for the native vault worker, not a new same-store destination.
            return {"storage_scheme": "gdrive", "bucket": bucket}
    return placement_storage(rows)


class ApplyMembership(MembershipStore):
    """Keep exact saved pins and validate the displayed paths before writing membership."""

    def __init__(self, ws: Any, members: list[dict], *, home: str, expected: str | None = None, archive_members=None):
        super().__init__(ws)
        self.selected = {member["observation_id"]: member for member in members}
        self.home = home
        self.expected = expected
        self.archive_members = archive_members
        self.pending = None

    def _decision(self, row, *args, **kwargs):
        entry = super()._decision(row, *args, **kwargs)
        source = entry["source"]
        from propria_containerkit.pins import b2_key

        pin = self.selected.get(source["observation_id"])
        if pin is None or (pin.get("storage_scheme") and
                           urlsplit(source["source_locator"] or "").scheme != pin["storage_scheme"]) or (
            source["source_occurrence_id"],
            source["source_version_id"],
            urlsplit(source["source_locator"] or "").netloc,
            b2_key(source),
            source["provider_version"],
            source["size"],
        ) != (
            pin["occurrence_id"],
            pin["version_id"],
            pin["bucket"],
            pin["key"],
            pin["provider_version"],
            pin["size"],
        ):
            raise HTTPException(409, "Saved source changed before adoption. Review the current source")
        source["source_id"] = pin.get("source_id")
        # A manual preparation saved the paths under its exact selected boundary.
        # Keep that boundary when only one file, or one deep branch, survived the listing.
        metadata = (row.get("payload") or {}).get("metadata") or {}
        prepared_path = metadata.get("apply_relative_path") if row.get("enumeration_id") else None
        if prepared_path and (folder := kwargs.get("folder")):
            entry["container_relative_path"] = relative_path(f"{folder}/{prepared_path}")
        return entry

    def destination(self, package_id: str, entries, packages: dict) -> dict:
        from propria_containerkit.metadata_paths import package_metadata_prefix
        from propria_containerkit.placement import package_folder_of, placement_members

        definition = packages[package_id]["definition"]
        folder = package_folder_of(definition)
        prefix = self.home + folder + "/"
        associations = [entry for entry in entries if entry["package_id"] == package_id]
        resolved = {oid: member | {"object_version_id": member["provider_version"]}
                    for oid, member in self.selected.items()}
        planned = placement_members(self.home, associations, {package_id: definition}, resolved,
                                   storage=_apply_storage(resolved.values()))
        if resolved and all(row.get("storage_scheme") == "seafile" for row in resolved.values()):
            cell_folder = self.home.rstrip("/").rsplit("/", 1)[-1]
            for row in planned:
                if row["key"] != cell_folder + "/" + row["destination"].removeprefix(self.home):
                    raise HTTPException(409, "In-place adoption must retain the exact existing Cell and Package path")
        paths = {"package_path": prefix, "metadata_path": self.home + package_metadata_prefix(package_id, folder),
                 "members": [{"relative_path": row["destination"][len(prefix):], "path": row["destination"]}
                             for row in planned]}
        if self.archive_members:
            from server.studio.vault_archive import archive_member_fields

            original, = planned
            for selection in self.archive_members:
                path = archive_member_fields({"path": original["destination"], "operation": ""},
                                             selection["member"], selection["size"], selection["sha256"])["path"]
                paths["members"].append({"relative_path": path[len(prefix):], "path": path})
        return paths | {"placement_digest": fingerprint({"package_id": package_id, "paths": paths,
                                                           **({"archive_members": self.archive_members} if self.archive_members else {}),
                                                           "members": sorted(self.selected.values(),
                                                                             key=lambda row: row["occurrence_id"])})}

    def _commit(self, changes, owners, receipt_id, request_digest, actor, **kwargs):
        if self.pending is not None:
            head, entries, packages = changes[0]
            pending = self.pending
            package_id = pending["package"]
            actual = sorted((row for row in entries if row["package_id"] == package_id),
                            key=lambda row: row["association_id"])
            expected = sorted(pending["associations"], key=lambda row: row["association_id"])
            if (head["membership_revision"] != pending["base_revision"]
                    or receipt_id != pending["receipt_id"] or actual != expected
                    or packages[package_id]["definition"] != pending["definition"]
                    or fingerprint({"entries": sorted(entries, key=lambda row: row["association_id"]),
                                    "packages": packages}) != pending["membership_digest"]):
                raise HTTPException(409, "Membership changed before vault activation")
        if self.expected is not None:
            _, entries, packages = changes[0]
            package_id = "pkg_" + digest_id(receipt_id, "0")
            if self.destination(package_id, entries, packages)["placement_digest"] != self.expected:
                raise HTTPException(409, "Destination changed. Review placement again")
        return super()._commit(changes, owners, receipt_id, request_digest, actor, **kwargs)


def _apply_command(cell_id: str, body: PackageApplySelection, members: list[dict],
                   revision: int, request_digest: str | None = None) -> dict:
    package_edit = {"operation": "create_package", "label": body.name, "folder": body.name,
                    "description": body.description,
                    "member_entry_ids": [member["observation_id"] for member in members]}
    if body.package_format is not None:
        from propria_containerkit.package_types import PackageTypes
        from propria_containerkit.proposals import _package_format
        from server.studio.mount import FORMAT_REGISTRY

        types = PackageTypes(os.environ.get("CS_FORMAT_REGISTRY_FILE") or FORMAT_REGISTRY)
        package_edit["package_format"] = _package_format(body.package_format, types)
    return {"request_key": digest_id("cell-apply", cell_id, body.request_key),
            "expected_membership_revision": revision, "edits": [package_edit],
            **({"apply_request_digest": request_digest} if request_digest else {})}


def _apply_digest(body: PackageApplyRequest) -> str:
    data = body.model_dump()
    for field in ("package_format", "placement_digest", "archive_members"):
        if data[field] is None:
            data.pop(field)
    if not data["extract_archive"]:
        data.pop("extract_archive")  # Preserve the fingerprint of existing Apply requests.
    return fingerprint(data)


def _review_destinations(ws: Any, cell_id: str, review: ReviewPlacementRequest, actor: str) -> dict:
    from server.api.cell_routes import _head, _location

    head = _head(ws, cell_id)
    revision = int(review.expected_membership_revision)
    membership = MembershipStore(ws)
    membership._check_expected(membership._head(cell_id), revision)
    _, entries, packages = membership.snapshot(cell_id, revision)
    _, location = _location(head)
    return _preview_packages(ws, cell_id, review.packages, actor, location["prefix"], revision,
                             {entry["association_id"]: entry for entry in entries}, packages)


def _archive_scope(body):
    from server.studio.vault_archive import validate_selection

    if body.archive_members is None:
        return None
    if not body.extract_archive or len(body.members) != 1:
        raise HTTPException(422, "Select one ZIP and explicitly approve extraction")
    try:
        return validate_selection([item.model_dump() for item in body.archive_members])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def _check_archive_source(body, members, scope):
    if body.extract_archive and (len(members) != 1 or
            members[0].get("storage_scheme") not in (("seafile", "gdrive") if scope else ("seafile",))
            or not members[0]["key"].lower().endswith(".zip")):
        raise HTTPException(422, "Extract one pinned ZIP in the selected Cell or retain a selected Drive archive")


def _preview_packages(ws, cell_id, selections, actor, prefix, revision, decisions, packages) -> dict:
    from propria_containerkit.membership import package_folder

    home = prefix.rstrip("/") + "/"
    names = [package_folder(item.name).casefold() for item in selections if item.name.strip()]
    if len(names) != len(set(names)) or len({item.request_key for item in selections}) != len(selections):
        raise HTTPException(422, "Use a distinct name and request key for every Package")
    destinations = []
    folders: dict[str, str] = {}
    for item in selections:
        scope = _archive_scope(item)
        members = _saved_members(ws, item.members, retain_archive=bool(scope)) if scope else _saved_members(ws, item.members)
        _check_archive_source(item, members, scope)
        store = ApplyMembership(ws, members, home=home, archive_members=scope)
        command = _apply_command(cell_id, item, members, revision)
        rid, _, replay = store._receipt("edit", cell_id, command, actor)
        if replay:
            raise HTTPException(409, "This Package request was already applied")
        package = store._create_package(cell_id, command["edits"][0], rid, 0, decisions, packages, folders)
        destinations.append(store.destination(package["unit_id"], decisions.values(), packages))
    return {"packages": destinations}


def _save_once(ws: Any, key: str, record: dict) -> None:
    """Create one immutable binding and accept concurrent equal replays."""
    from propria_containerkit.workspace import writes

    @writes
    def create(store):
        try:
            store._query("CREATE $id CONTENT $record;", {"id": store._rid("cs_meta", key), "record": record})
        except Exception:
            old = store._read("cs_meta", key)
            if not old or any(old.get(name) != value for name, value in record.items()):
                raise

    create(ws)


def pending_vault_apply(ws: Any, cell_id: str, body: PackageApplyRequest, actor: str) -> dict:
    """Freeze the preview as an exact transfer plan while the Package remains unregistered."""
    from propria_containerkit.placement import placement_members
    from server.api.cell_routes import _head, _location

    request_digest = _apply_digest(body)
    operation = digest_id("cell-apply", cell_id, body.request_key)
    key = digest_id("cell-apply-vault-pending", operation)
    previous = ws._read("cs_meta", key)
    if previous:
        if previous.get("request_digest") != request_digest:
            raise HTTPException(409, "Request key already names a different Apply")
        return _checked_pending_plan(previous, operation)

    revision = int(body.expected_membership_revision)
    head = _head(ws, cell_id)
    folder, location = _location(head)
    home = location["prefix"].rstrip("/") + "/"
    scope = _archive_scope(body)
    members = _saved_members(ws, body.members, retain_archive=bool(scope)) if scope else _saved_members(ws, body.members)
    _check_archive_source(body, members, scope)
    store = ApplyMembership(ws, members, home=home, archive_members=scope)
    store._check_expected(head, revision)
    header, entries, packages = store.snapshot(cell_id, revision)
    decisions = {row["association_id"]: row for row in entries}
    command = _apply_command(cell_id, body, members, revision, request_digest)
    receipt_id, _, replay = store._receipt("edit", cell_id, command, actor)
    if replay:
        raise HTTPException(409, "This Apply already has a Studio membership receipt")
    package_head = store._create_package(cell_id, command["edits"][0], receipt_id, 0, decisions, packages, {})
    package = package_head["unit_id"]
    destination = store.destination(package, decisions.values(), packages)
    if body.placement_digest and destination["placement_digest"] != body.placement_digest:
        raise HTTPException(409, "Destination changed. Review placement again")
    resolved = {oid: member | {"object_version_id": member["provider_version"]}
                for oid, member in store.selected.items()}
    storage = _apply_storage(resolved.values())
    if storage is None:
        raise HTTPException(409, "Select exact files in an active storage account")
    associations = [row for row in decisions.values() if row["package_id"] == package]
    files = placement_members(home, associations, {package: packages[package]["definition"]},
                              resolved, storage=storage)
    if not files:
        raise HTTPException(409, "Placement has no files")
    if body.extract_archive and len(files) != 1:
        raise HTTPException(422, "Extract one ZIP")
    plan = {
        "operation": operation, "cell": cell_id, "package": package,
        "cell_folder": folder, "home": home, "actor": actor,
        "base_revision": revision, "base_revision_id": header["unit_id"],
        "membership_revision": revision + 1, "receipt_id": receipt_id,
        "request": command, "request_digest": request_digest,
        "membership_digest": fingerprint({
            "entries": sorted(decisions.values(), key=lambda row: row["association_id"]),
            "packages": packages,
        }),
        "definition": packages[package]["definition"], "associations": associations,
        "members": members, "files": files, "destination": destination,
        "source_storage": storage,
        **({"extract_archive": True} if body.extract_archive else {}),
        **({"archive_members": scope} if scope else {}),
    }
    plan["plan_digest"] = fingerprint(plan)
    _save_once(ws, key, {"kind": "cell_apply_vault_pending", "unit_id": key,
                        "container_id": cell_id, "package_id": package,
                        "request_digest": request_digest, "operation_id": operation,
                          "plan_json": json.dumps(plan, sort_keys=True, separators=(",", ":"),
                                                  ensure_ascii=False)})
    return plan



def read_pending_vault_apply(ws: Any, operation: str) -> dict | None:
    row = ws._read("cs_meta", digest_id("cell-apply-vault-pending", operation))
    if not row or row.get("kind") != "cell_apply_vault_pending":
        return None
    return _checked_pending_plan(row, operation)


def _checked_pending_plan(row: dict, operation: str) -> dict:
    try:
        serialized = row.get("plan_json")
        plan = json.loads(serialized) if serialized is not None else row.get("plan")
    except (TypeError, ValueError) as exc:
        raise HTTPException(409, "Pending vault plan is inconsistent") from exc
    if not isinstance(plan, dict) or plan.get("operation") != operation or fingerprint(
            {k: v for k, v in plan.items() if k != "plan_digest"}) != plan.get("plan_digest"):
        raise HTTPException(409, "Pending vault plan is inconsistent")
    return plan


def activate_pending_vault_apply(ws: Any, plan: dict) -> dict:
    """Register only a Package with a previously fsynced, verified completed move."""
    from propria_containerkit.documents import APPROVER
    from server.studio.move_journal import pending_snapshot

    vault, expected, activated = pending_snapshot(ws, plan)
    receipt = vault.moves.get(plan["package"])
    if not receipt:
        raise HTTPException(409, "The verified vault receipt is missing")
    vault._check_move(receipt, set(expected))
    if activated:
        return receipt
    store = ApplyMembership(ws, plan["members"], home=plan["home"],
                            expected=plan["destination"]["placement_digest"], archive_members=plan.get("archive_members"))
    store.pending = plan
    result = store.edit(plan["cell"], plan["request"], actor=plan["actor"], approved_by=APPROVER)
    if result["membership_revision"] != plan["membership_revision"]:
        raise HTTPException(409, "Vault activation committed a different Cell revision")
    return receipt


def register_cell_apply(app: FastAPI) -> None:
    @app.get("/v1/sources/occurrences/{occurrence_id}", tags=["sources"], operation_id="getSourceOccurrence")
    def get_source_occurrence(occurrence_id: str, request: Request):
        from server.api.cell_routes import workspace

        return _source_detail(workspace(request), occurrence_id)

    @app.post("/v1/cells/placement-preview", tags=["cells"], response_model=ReviewNewCellPlacementResponse,
              operation_id="previewNewCellPlacement")
    def preview_new_cell(body: ReviewNewCellPlacementRequest, request: Request):
        """Preview a new Cell and its exact Package paths without creating the Cell."""
        from propria_containerkit.documents import where_it_is
        from propria_containerkit.naming import check_name, check_unique
        from server.api.cell_routes import owner, workspace

        actor = owner(request).subject
        ws = workspace(request)
        membership = MembershipStore(ws)
        name = body.cell.name
        command = {"label": name, "request_key": body.cell.request_key, "description": body.cell.description}
        try:
            receipt, _, replay = membership._receipt("create", "", command, actor)
            cell_id, folder = membership.new_cell_location(receipt, name)
            if replay:
                head = membership._head(cell_id)
                revision = str(head["membership_revision"])
                result = _review_destinations(
                    ws, cell_id, ReviewPlacementRequest(expected_membership_revision=revision, packages=body.packages),
                    actor,
                )
            else:
                check_name(name, "container")
                check_unique(ws, name, "container", kind="container")
                revision = "1"
                home = where_it_is(cell_id, {"home_folder": folder})["prefix"]
                result = _preview_packages(ws, cell_id, body.packages, actor, home, 1, {}, {})
            return result | {"cell_id": cell_id, "index_revision": revision}
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from exc

    @app.post("/v1/cells/{cell_id}/packages/placement-preview", tags=["cells"],
              response_model=ReviewPlacementResponse, operation_id="previewPackagePlacement")
    def preview_package_placement(cell_id: str, body: ReviewPlacementRequest, request: Request):
        """Compute exact destination paths from saved source pins without changing Cell membership."""
        from server.api.cell_routes import owner, workspace

        actor = owner(request)
        try:
            return _review_destinations(workspace(request), cell_id, body, actor.subject)
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from exc

    @app.post("/v1/cells/{cell_id}/packages", status_code=202, tags=["cells"], operation_id="applyPackage")
    async def apply_package(cell_id: str, body: PackageApplyRequest, request: Request):
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
        from temporalio.exceptions import WorkflowAlreadyStartedError
        from server.api.cell_routes import owner, workspace

        actor = owner(request)
        ws = workspace(request)
        queue = os.environ.get("PROPRIA_VAULT_WORKER_QUEUE")
        if not queue:
            raise HTTPException(503, "Cell file worker unavailable")
        try:
            plan = await asyncio.to_thread(pending_vault_apply, ws, cell_id, body, actor.subject)
            client = await ApplyPlacement(ws, dict(os.environ)).client()
            await client.start_workflow(
                "cell_vault_placement_workflow", {"operation_id": plan["operation"]},
                id=plan["operation"], task_queue=queue,
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
            )
        except WorkflowAlreadyStartedError:
            pass
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        return {"operation_id": plan["operation"], "package_id": plan["package"],
                "decision_id": plan["receipt_id"]}


def pending_package_receipt(ws: Any, plan: dict) -> dict | None:
    """Read genuinely activated pending placements through the normal public receipt shape."""
    from server.studio.cell_vault import CellVault
    from propria_containerkit.preview import PinnedPreviewUnavailable

    cell, package = plan["cell"], plan["package"]
    vault = CellVault(ws, cell)
    try:
        move = vault.require_completed(package)
    except PinnedPreviewUnavailable as exc:
        if exc.status != 409:
            raise
        return None
    if move["membership_revision"] != plan["membership_revision"]:
        return None
    by_id = {aid: row for row in move["members"] for aid in row["association_ids"]}
    sources = {p["observation_id"]: p for p in plan["members"]}
    members = []
    for association in plan["associations"]:
        row = by_id[association["association_id"]]
        source = sources[association["source"]["observation_id"]]
        key = row["path"].lstrip("/")
        members.append({"source_id": source.get("source_id"), "version_id": source["version_id"],
                        "b2_key": plan["home"] + association["container_relative_path"],
                        "storage_uri": f"seafile://{move['library']}/{quote(key, safe='/')}",
                        "storage_scheme": "seafile", "bucket": move["library"], "key": key,
                        "version": row["commit"], "destination_version": row["commit"],
                        "sha256": row["sha256"], "size": row["size"]})
    archive = {}
    if plan.get("archive_members"):
        derived = [row for row in move["members"] if row.get("archive_operation")]
        failed = [row for row in vault.latest.values() if row.get("package") == package
                  and row.get("archive_operation") and row["event"] == "failed"]
        archive = {"archive_extraction": {"status": "partial" if failed else "complete",
                                          "selected_members": plan["archive_members"],
                                          "verified": derived,
                                          "failed": [{key: row.get(key) for key in
                                                      ("operation", "archive_member", "size", "sha256", "error", "observed")}
                                                     for row in failed]}}
    return {**archive, "package_id": package, "cell_id": cell, "pack_path": plan["destination"]["metadata_path"],
            "membership_revision": str(move["membership_revision"]), "plan_digest": plan["plan_digest"],
            "receipt_id": move["operation"], "members": members, "placed_at": move["time"],
            "source_count": len(plan["files"]),
            **({"placement_mode": move["placement_mode"]} if move.get("placement_mode") in ("in_place", "copy_retained") else {}),
            "sources_removed": 0 if move.get("placement_mode") in ("in_place", "copy_retained") else len(plan["files"])}


def operation_receipt(ws: Any, operation_id: str, *, completed: bool = False) -> dict | None:
    """Read this Apply's verified publication, relocation, and live Cell bucket files."""
    from propria_containerkit.placement import PlacementStore
    from propria_containerkit.workspace import digest_id

    pending = read_pending_vault_apply(ws, operation_id)
    if pending:
        receipt = pending_package_receipt(ws, pending)
        if completed and receipt is None:
            raise HTTPException(502, "Completed Apply has no activated vault receipt")
        return receipt
    marker = ws._read("cs_meta", digest_id("cell-apply-operation", operation_id))
    if not marker or marker.get("kind") != "cell_apply_operation":
        return None
    store = PlacementStore(ws)
    plan = store.get(operation_id, marker["plan_digest"])
    publication = plan["publication"]
    relocation = store.relocation(operation_id)
    if not publication or not relocation:
        if completed:
            raise HTTPException(502, "Completed Apply has no committed publication and relocation receipt")
        return None
    package_id = marker["package_id"]
    placed = publication["members"]
    if any(m["package_id"] != package_id for m in placed):
        raise HTTPException(502, "Published placement does not describe this Apply's package")
    source_ids = {(m["occurrence_id"], m["version_id"]): m.get("source_id") for m in marker["context"]["members"]}
    return _verify_package_placement(ws, plan, relocation, package_id, placed, source_ids)


async def _verify_drive_placement(placed: list[dict], pack_path: str) -> None:
    import httpx
    from casebible_index.gdrive_store import GoogleDriveStore
    from casebible_index.object_store import ObjectStoreError, configured_credentials

    try:
        credentials = configured_credentials("gdrive")
        async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=20)) as client:
            store = GoogleDriveStore(credentials, placed[0]["bucket"], client)
            for name in ("package.yaml", "manifest.json"):
                metadata = await store.head_optional(pack_path + name)
                if not metadata or not metadata["size"]:
                    raise HTTPException(409, f"Restore .PACK/{name} at the published Drive location and retry.")
            for member in placed:
                head = await store.head_optional(member["destination"], member["destination_version"])
                if (head is None or head["size"] != member["size"]
                        or head["sha256"] != member["destination_sha256"]):
                    raise HTTPException(502, "The published member failed Google Drive revision and SHA-256 readback")
    except (ObjectStoreError, httpx.HTTPError) as exc:
        raise HTTPException(502, "Google Drive could not verify the published Package") from exc


async def _verify_linode_placement(placed: list[dict]) -> None:
    import httpx
    from casebible_index.object_store import ObjectStoreError

    service = PlacementService(None, dict(os.environ))
    try:
        async with service.object_store("linode", placed[0]["bucket"]) as store:
            for member in placed:
                head = await store.head_optional(member["destination"], member["destination_version"])
                if (not head or head["size"] != member["size"]
                        or head["version"] != member["destination_version"]):
                    raise HTTPException(502, "The published member failed Linode version and size readback")
    except (ObjectStoreError, httpx.HTTPError) as exc:
        raise HTTPException(502, "Linode could not verify the published package member") from exc


def _authorized_linode_repair(bucket, pack_path: str, member: dict, current: dict | None) -> bool:
    """Accept a changed canonical SMS XML only when its native Package record proves the exact replacement."""
    if (not current or not pack_path.startswith(bucket.prefix)
            or not member.get("destination", "").lower().endswith(".xml")):
        return False
    import httpx

    from server.analysis.surreal_client import load_analysis_db_config

    cfg = load_analysis_db_config()
    receipt_key = pack_path.removeprefix(bucket.prefix) + "repair.json"
    try:
        with httpx.Client(timeout=httpx.Timeout(30, connect=10), auth=cfg.basic_auth,
                          headers=cfg.auth_headers) as client:
            response = client.get(bucket.bucket_url(receipt_key))
        if response.status_code != 200:
            return False
        record = response.json()
    except (httpx.HTTPError, ValueError):
        return False
    from server.tools.repair.sms_backup import verified_root_repair

    repaired = verified_root_repair(record, bucket=member["bucket"], key=member["destination"],
                                    version=member["destination_version"], size=member["size"])
    return repaired is not None and current.get("size") == repaired["size"]


def _verify_package_placement(ws: Any, plan: dict, relocation: dict, package_id: str, placed: list[dict],
                              source_ids: dict[tuple[str, str], str | None]) -> dict:
    """Read operational metadata from the Cell bucket and verify each member at its recorded provider."""
    from propria_containerkit.metadata_paths import package_metadata_prefix

    from server.studio.cell_bucket import CellBucket, CellBucketError
    from server.studio.placement_locations import active_stores, recovered_locations, working_location

    cell_id = plan["container_id"]
    recoveries = recovered_locations(MembershipStore(ws), cell_id)
    stores = active_stores()
    resolved = []
    for member in placed:
        locations = [working_location(member, aid, recoveries, stores) for aid in member["association_ids"]]
        if not locations or not locations[0] or any(loc != locations[0] for loc in locations):
            raise HTTPException(409, "Package needs verified storage recovery before it can be opened")
        loc = locations[0]
        resolved.append(member | {"storage_scheme": loc["storage_scheme"], "bucket": loc["bucket"],
                                  "destination": loc["key"], "destination_version": loc["version"],
                                  "destination_sha256": loc.get("sha256")})
    placed = resolved
    folders = {m["package_folder"] for m in placed}
    if len(folders) != 1:
        raise HTTPException(502, "Published placement does not have one Package folder")
    pack_path = plan["home"] + package_metadata_prefix(package_id, folders.pop())
    members = []
    try:
        drive_members = [member for member in placed if member.get("storage_scheme") == "gdrive"]
        if drive_members:
            asyncio.run(_verify_drive_placement(drive_members, pack_path))
        if len(drive_members) != len(placed):
            bucket = CellBucket(cell_id, plan["home"])
            for name in ("package.yaml", "manifest.json"):
                if not bucket.head(pack_path + name):
                    raise HTTPException(502, "The committed package metadata is missing from the Cell bucket")
        linode_members = [member for member in placed if member.get("storage_scheme") == "linode"]
        if linode_members:
            asyncio.run(_verify_linode_placement(linode_members))
        for member in placed:
            key = member["destination"]
            scheme = member.get("storage_scheme")
            if scheme == "gdrive":
                published = {"storage_uri": f"{scheme}://{member['bucket']}/{quote(key, safe='/')}",
                             "storage_scheme": scheme, "bucket": member["bucket"], "key": key,
                             "version": member["destination_version"], "size": member["size"],
                             "destination_version": member["destination_version"],
                             "sha256": member["destination_sha256"]}
            else:
                head = bucket.head(key)
                if (not head or (head.get("size") != member["size"]
                                 and (scheme != "linode" or not _authorized_linode_repair(
                                     bucket, pack_path, member, head)))):
                    raise HTTPException(502, "The published member failed Cell bucket readback")
                published = {"bucket_file": bucket.file(key)}
                if scheme == "linode":
                    published |= {"storage_scheme": scheme, "bucket": member["bucket"], "key": key,
                                  "version": member["destination_version"], "size": member["size"],
                                  "sha256": member["destination_sha256"]}
            for source in member["source_refs"]:
                pin = (source["source_occurrence_id"], source["source_version_id"])
                members.append({"source_id": source_ids[pin], "version_id": pin[1], "b2_key": key} | published)
    except CellBucketError as exc:
        raise HTTPException(502, str(exc)) from exc
    return _package_placement_receipt(ws, plan, relocation, package_id, placed, members, pack_path,
                                      str(plan["membership_revision"]))


def _package_placement_receipt(ws, plan, relocation, package_id, placed, members, pack_path, revision):
    from propria_containerkit.placement import PlacementStore

    pins = {(m["key"], m["b2_version"], m["destination"]) for m in placed if m["key"] != m["destination"]}
    removed = {(r["key"], r["source_version"], r["destination"])
               for r in PlacementStore(ws).source_removals(plan["plan_id"])}
    return {"package_id": package_id, "cell_id": plan["container_id"], "pack_path": pack_path,
            "source_count": len(pins), "sources_removed": len(pins & removed),
            "membership_revision": revision, "plan_digest": plan["plan_digest"],
            "receipt_id": relocation["unit_id"], "members": members, "placed_at": relocation["relocated_at"]}


def _verify_vault_package_placement(ws, store, vault, plan, relocation, package_id, placed, source_ids,
                                    folder):
    """Read the committed vault originals after Studio has sealed the Package move."""
    from anyio import from_thread

    from propria_containerkit.metadata_paths import PACKAGE_METADATA, package_metadata_prefix
    from server.studio.placement import vault_location
    from server.studio.vault_delivery import verify_head
    from server.studio.workspace_snapshot import read_workspace_catalog

    if {member["package_folder"] for member in placed} != {folder}:
        raise HTTPException(409, "Published placement differs from the current Package folder")
    revision = str(vault.revision)
    selection = (ws, store, package_id, revision, plan["plan_id"])
    snapshot = read_workspace_catalog(*selection, vault=vault)
    move = snapshot["_move"]
    operations = [item["operation"] for item in move["members"]
                  if item["association_ids"] or item["path"].endswith(f"/{PACKAGE_METADATA}/package.yaml")]
    from_thread.run(verify_head, move, operations)
    if snapshot != read_workspace_catalog(*selection):
        raise HTTPException(409, "Studio placement changed during Package verification")

    by_association = {aid: vault_location(move, item) for item in move["members"]
                      for aid in item["association_ids"]}
    members = []
    for row in placed:
        locations = [by_association.get(aid) for aid in row["association_ids"]]
        if not locations or not locations[0] or any(value != locations[0] for value in locations):
            raise HTTPException(409, "The vault receipt differs from the published Package member")
        location = locations[0]
        uri = f"seafile://{location['bucket']}/{quote(location['key'], safe='/')}"
        for source in row["source_refs"]:
            pin = (source["source_occurrence_id"], source["source_version_id"])
            members.append({"source_id": source_ids[pin], "version_id": pin[1], "b2_key": row["destination"],
                            "storage_uri": uri, "storage_scheme": location["storage_scheme"],
                            "bucket": location["bucket"], "key": location["key"], "version": location["version"],
                            "destination_version": location["version"], "size": location["size"],
                            "sha256": location["sha256"]})
    pack_path = plan["home"] + package_metadata_prefix(package_id, folder)
    return _package_placement_receipt(ws, plan, relocation, package_id, placed, members, pack_path, revision)


def _package_operation(ws: Any, package_id: str) -> str | None:
    rows = ws._query(
        "SELECT operation_id FROM cs_meta WHERE kind = 'cell_apply_operation' "
        "AND package_id = $package LIMIT 1;", {"package": package_id}
    )
    return rows[0]["operation_id"] if rows else None


def package_receipt(ws: Any, cell_id: str, home: str, package_id: str, definition: dict,
                    members: list[dict]) -> dict | None:
    """Resolve the current Package against Studio's committed placement and relocation."""
    pending = ws._query(
        "SELECT VALUE operation_id FROM cs_meta WHERE kind = 'cell_apply_vault_pending' "
        "AND package_id = $package LIMIT 1;", {"package": package_id})
    if pending and pending[0]:
        plan = read_pending_vault_apply(ws, pending[0])
        return pending_package_receipt(ws, plan) if plan else None
    from propria_containerkit.placement import PlacementStore, in_package_folder, package_folder_of

    rows = ws._query(
        "SELECT plan_id, relocated_at FROM cs_audit WHERE kind = 'placement_relocation' "
        "AND container_id = $cell AND $package IN package_ids ORDER BY relocated_at DESC LIMIT 1;",
        {"cell": cell_id, "package": package_id},
    )
    if not rows:
        return None
    plan_id = rows[0]["plan_id"]
    store = PlacementStore(ws)
    plan = store.get(plan_id)
    publication, relocation = plan["publication"], store.relocation(plan_id)
    if publication is None or relocation is None or plan["home"].rstrip("/") != home.rstrip("/"):
        return None
    placed = [m for m in publication["members"] if m["package_id"] == package_id]
    folder = package_folder_of(definition)
    saved = {(m["occurrence_id"], m["version_id"], in_package_folder(m["relative_path"], folder))
             for m in members if m["relative_path"]}
    published = {(s["source_occurrence_id"], s["source_version_id"], m["path"])
                 for m in placed for s in m["source_refs"]}
    if not placed or published != saved:
        return None
    source_ids = {(m["occurrence_id"], m["version_id"]): m["source_id"] for m in members}
    if os.environ.get("PROPRIA_CELL_RECEIPTS"):
        from server.studio.cell_vault import CellVault

        vault = CellVault(ws, cell_id)
        if (vault.moves.get(package_id) or {}).get("event") == "completed move":
            return _verify_vault_package_placement(ws, store, vault, plan, relocation, package_id, placed,
                                                   source_ids, folder)
    return _verify_package_placement(ws, plan, relocation, package_id, placed, source_ids)


def package_apply_status(ws: Any, package_id: str) -> str:
    """Expose a failed plan or an Apply still waiting for a verified receipt."""
    from propria_containerkit.placement import PlacementStore

    operation_id = _package_operation(ws, package_id)
    if operation_id and PlacementStore(ws).get(operation_id)["status"]["state"] == "failed":
        return "failed"
    return "pending"
