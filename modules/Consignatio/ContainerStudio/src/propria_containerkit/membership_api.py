"""Expose revisioned assembly through the existing Studio app without invoking placement.

> _Byline: SurrealFS view on commit and POST /api/containers/{id}/surrealfs: Claude Code · Opus 5.5 · 2026-11-11_
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .membership import MembershipError, MembershipStore, fingerprint
from .workspace import digest_id


class Command(BaseModel):
    """Validate one idempotent metadata command; caller identity comes from the host."""
    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(min_length=1, max_length=256)


class CreateContainer(Command):
    """Name a logical container, optionally citing a concrete enumeration basis."""
    label: str = Field(min_length=1, max_length=512)
    basis_enumeration_id: str | None = None


class EnumerateScope(Command):
    """Name one authorized directory and explicit selection depth."""
    root_id: str
    subpath: str = ""
    scope: Literal["direct", "recursive"]
    include_hidden: bool = False


class SelectedPackage(BaseModel):
    """Pin an existing saved proposal by its canonical metadata fingerprint."""
    model_config = ConfigDict(extra="forbid")
    proposal_id: str
    proposal_revision: str


class Decision(BaseModel):
    """Select an existing association or saved observation, never client-authored source coordinates."""
    model_config = ConfigDict(extra="forbid")
    association_id: str | None = None
    entry_id: str | None = None
    decision: Literal["include", "exclude"]

    @model_validator(mode="after")
    def one_reference(self):
        """Reject ambiguous or absent references before any workspace operation."""
        if bool(self.association_id) == bool(self.entry_id):
            raise ValueError("Name exactly one association_id or entry_id")
        return self


class Edit(BaseModel):
    """Describe one association removal or logical layout edit without moving source bytes."""
    model_config = ConfigDict(extra="forbid")
    operation: Literal["remove_package", "set_relative_path", "create_package"]
    package_id: str | None = None
    association_id: str | None = None
    path: str | None = None
    member_entry_ids: list[str] = Field(default_factory=list)
    label: str | None = Field(default=None, max_length=512)

    @model_validator(mode="after")
    def operation_fields(self):
        """Require the fields for the chosen edit so malformed requests return HTTP 422."""
        if self.operation == "remove_package" and not self.package_id:
            raise ValueError("remove_package requires package_id")
        if self.operation == "set_relative_path" and (
            not self.association_id or "path" not in self.model_fields_set
        ):
            raise ValueError("set_relative_path requires association_id and path (null clears it)")
        if self.operation == "create_package" and (
            not self.label or not self.label.strip() or not self.member_entry_ids
        ):
            raise ValueError("create_package requires label and member_entry_ids")
        return self


class EditMembership(Command):
    """Require an exact current head for saved association edits."""
    expected_membership_revision: StrictInt = Field(ge=1)
    member_decisions: list[Decision] = Field(default_factory=list)
    edits: list[Edit] = Field(default_factory=list)


class AcceptPackages(EditMembership):
    """Adopt exact proposal revisions into a target, with explicit individual exceptions."""
    packages: list[SelectedPackage] = Field(default_factory=list)


class ReassignPackage(Command):
    """Require both container heads and package revision for a single ownership transfer."""
    source_container_id: str
    target_container_id: str
    expected_source_revision: StrictInt = Field(ge=1)
    expected_target_revision: StrictInt = Field(ge=1)
    expected_package_revision: StrictInt = Field(ge=1)
    reason: str = ""


def membership_router(available, config, roots, home_writer=None, volumes=None) -> APIRouter:
    """Build in-process membership routes on the existing workspace.

Inputs: workspace accessor/config, the host's ``home_writer`` (B2 put/delete/list for ``.propria/``; None in
a host without B2) and ``volumes`` (a ``unity.ContainersVolume``, the one external volume; None in a host without
Unity, such as the desktop).
Output: router. Effects occur only on explicit commands; hosted writes use the existing signed-in subject, desktop
uses local owner. Creating a container also checks the one Unity volume and writes its ``.propria/``; every later
committed revision rewrites ``.propria/``. The response's ``home`` says whether that write happened.
"""
    router = APIRouter(prefix="/api", tags=["membership"])

    def unity_record():
        """The one external containers volume, or None (not configured or Unity down)."""
        if volumes is None:
            return None
        try:
            return volumes.check()
        except Exception:  # the read route reports Unity errors; a rewrite must not fail because of them
            return None

    def project(container_id: str) -> dict:
        """Rewrite ``/containers/<ctr_id>/`` in SurrealFS (plan Step 6b); never fails the membership write.

        Output: the projection result, ``{state: 'not_available', error}`` where documents or SurrealFS are not
        available (embedded desktop store), or ``{state: 'failed', error}``. Byline: Claude Code · Opus 5.5 ·
        2026-11-11.
        """
        from .workspace import WorkspaceUnavailable
        try:
            return available().project_surrealfs(container_id)
        except (WorkspaceUnavailable, ImportError) as exc:
            return {"state": "not_available", "error": str(exc)}
        except Exception as exc:  # the documents stay the truth; a failed view is reported, not raised
            return {"state": "failed", "error": f"{type(exc).__name__}: {exc}"}

    def with_home(result):
        """Write ``.propria/`` and the SurrealFS view for each committed head; leave error responses alone."""
        if not isinstance(result, dict):
            return result
        from .home import write_home
        heads = result.get("heads") or [result]
        homes = {head["container_id"]: write_home(available(), head["container_id"], home_writer,
                                                  unity_record())
                 for head in heads if head.get("container_id")}
        views = {cid: project(cid) for cid in homes}
        return result | {"home": homes.get(result.get("container_id")), "homes": homes,
                         "surrealfs": views.get(result.get("container_id")), "surrealfs_views": views}

    def actor(request: Request) -> str:
        """Resolve trusted identity without adding service tokens or accepting a body actor."""
        subject = getattr(request.state, "subject_uid", "")
        if subject:
            return subject
        if config.mode == "embedded":
            return "desktop-owner"
        raise HTTPException(403, "Membership writes require the existing signed-in Workbench session")

    def invoke(operation, *args, **kwargs):
        """Map typed membership failures to stable HTTP errors without exposing internal exceptions."""
        try:
            return operation(*args, **kwargs)
        except MembershipError as exc:
            return JSONResponse({"error": exc.error}, status_code=exc.status)

    @router.post("/membership/enumerations")
    def enumerate_scope(body: EnumerateScope, request: Request):
        """Persist a complete scoped directory enumeration; does not discover or accept packages."""
        from .api import resolve_scoped
        from .membership_enumeration import MembershipEnumeration
        try:
            _, _, folder = resolve_scoped(roots, body.root_id, body.subpath)
        except (PermissionError, ValueError) as exc:
            raise HTTPException(403, str(exc)) from exc
        if not folder.is_dir():
            raise HTTPException(404, "Source directory is unavailable")
        return invoke(MembershipEnumeration(available()).enumerate, body.model_dump(), folder, actor=actor(request))

    @router.get("/membership/enumerations/{enumeration_id}")
    def enumeration_page(enumeration_id: str, after: str = "", limit: int = Query(250, ge=1, le=1000)):
        """Read an immutable enumeration page and honest coverage without relisting the source."""
        from .membership_enumeration import MembershipEnumeration
        return invoke(MembershipEnumeration(available()).page_enumeration, enumeration_id, after, limit)

    @router.post("/containers", status_code=201)
    def create_container(body: CreateContainer, request: Request):
        """Create an empty working container inside the one external Unity volume and write its ``.propria/``.

        Steps, in order: (1) ``database``: the container row and first revision; (2) ``unity``: check that the one
        volume ``casevault.placement.vault`` is registered, EXTERNAL and at ``vault/propria-containers``; (3) ``b2_home``:
        ``containers/<ctr_id>/.propria/`` (``container.yaml``, ``manifest.json``, ``inventory.parquet``). If step 2 or
        3 fails, the response is HTTP 502 with ``error.step`` naming it and (for a first-time create) the container
        row is discarded, so nothing half-made remains; ``error.rolled_back`` says what was undone. A retry with the
        same request key replays safely. A host without Unity (``volumes`` None) skips step 2. Adopts no files and
        moves nothing; no volume is created or changed.
        """
        store = MembershipStore(available())
        created = invoke(store.create, body.model_dump(), actor=actor(request))
        if not isinstance(created, dict):
            return created
        cid, replay = created["container_id"], bool(created.get("idempotent"))
        from .home import write_home
        volume, undone = None, []

        def fail(step: str, message: str):
            """Undo this call's work, then report the failed step (an error response, never a success)."""
            if not replay:
                try:
                    store.discard_new(created)
                    undone.append("container_row")
                except Exception as exc:
                    undone.append(f"container_row_not_removed: {exc}")
            return JSONResponse({"error": {"code": "create_step_failed", "step": step, "message": message,
                                            "container_id": cid, "rolled_back": undone}}, status_code=502)

        if volumes is not None:
            try:
                volume = volumes.check()
            except Exception as exc:
                return fail("unity", f"{type(exc).__name__}: {exc}")
        home = write_home(available(), cid, home_writer, volume)
        if home["state"] == "write_failed" or (home["state"] == "not_configured" and volumes is not None):
            if home_writer is not None:
                for key in home.get("keys", []):
                    try:
                        home_writer.delete(home["bucket"], key)
                    except Exception:
                        pass
                undone.append("b2_home_keys_hidden")
            return fail("b2_home", home.get("error") or "B2 home write failed")
        return created | {"home": home, "homes": {cid: home}, "unity": volume, "surrealfs": project(cid)}

    @router.get("/containers/{container_id}/volume")
    def container_volume(container_id: str):
        """Show one container: its row, the one external Unity volume it sits in, and its ``.propria/`` listing in B2.

        Output: ``{container, unity, propria, home}``. ``unity`` is the volume from Unity's API (or an error
        object), ``propria`` the B2 objects under ``containers/<ctr_id>/.propria/``,
        ``home`` the last write record. Each part reports its own error instead of failing the route. Read-only.
        """
        from .home import list_home
        row = available().get_created_container(container_id)
        if not row:
            return JSONResponse({"error": {"code": "container_not_found", "message": "Unknown container"}},
                                status_code=404)
        if volumes is None:
            unity = {"state": "not_configured"}
        else:
            try:
                unity = volumes.check()
            except Exception as exc:
                unity = {"state": "error", "error": f"{type(exc).__name__}: {exc}"}
        return {"container": available()._strip(row), "unity": unity,
                "propria": list_home(home_writer, container_id),
                "home": (available()._read("cs_meta", digest_id("home-write", container_id)) or {}).get("result")}

    @router.get("/membership/proposals/{package_id}")
    def proposal(package_id: str):
        """Read the exact saved proposal fingerprint for acceptance; does not change selection."""
        package = available().get_package(package_id)
        if package is None:
            raise HTTPException(404, "Unknown package proposal")
        return {"proposal_id": package_id, "proposal_revision": fingerprint(package["payload"]),
                "package": package, "owner_container_id": package.get("owner_container_id")}

    @router.get("/membership/proposals/{package_id}/rescans")
    def rescan_proposals(package_id: str, after: str = "", limit: int = Query(250, ge=1, le=1000)):
        """List retained detector proposal references; reads only metadata and changes no membership."""
        from .membership_proposals import MembershipProposals
        return invoke(MembershipProposals(available()).list_rescans, package_id, after, limit)

    @router.get("/membership/proposals/{package_id}/rescans/{proposal_id}")
    def rescan_comparison(package_id: str, proposal_id: str, after: str = "",
                          limit: int = Query(250, ge=1, le=1000)):
        """Read paged definition differences against accepted pins; never rescans or adopts changes."""
        from .membership_proposals import MembershipProposals
        return invoke(MembershipProposals(available()).compare, package_id, proposal_id, after, limit)

    @router.get("/containers/{container_id}/membership")
    def membership(container_id: str, revision: int | None = Query(None, ge=1),
                   after: str = "", limit: int = Query(250, ge=1, le=1000)):
        """Read a revision-bound page of saved membership with complete counts and cursor."""
        return invoke(MembershipStore(available()).page, container_id, revision, after, limit)

    @router.post("/containers/{container_id}/accept-packages")
    def accept_packages(container_id: str, body: AcceptPackages, request: Request):
        """Add proposed packages and explicit exceptions to a container; rewrites ``.propria/``, moves nothing."""
        return with_home(invoke(MembershipStore(available()).edit, container_id, body.model_dump(),
                                actor=actor(request), accept=True))

    @router.post("/containers/{container_id}/membership")
    def edit_membership(container_id: str, body: EditMembership, request: Request):
        """Commit revision-checked association changes and rewrite ``.propria/``; excluded files stay at source."""
        return with_home(invoke(MembershipStore(available()).edit, container_id, body.model_dump(),
                                actor=actor(request)))

    @router.post("/packages/{package_id}/reassign")
    def reassign(package_id: str, body: ReassignPackage, request: Request):
        """Transfer one package owner atomically with both revisions checked; rewrites both ``.propria/``."""
        return with_home(invoke(MembershipStore(available()).reassign, package_id, body.model_dump(),
                                actor=actor(request)))

    @router.post("/containers/{container_id}/home")
    def rewrite_home(container_id: str, request: Request):
        """Write ``.propria/`` again for the head revision (after a write_failed); changes no membership."""
        actor(request)
        from .home import write_home
        try:
            return write_home(available(), container_id, home_writer)
        except MembershipError as exc:
            return JSONResponse({"error": exc.error}, status_code=exc.status)

    @router.post("/containers/{container_id}/surrealfs")
    def rewrite_surrealfs(container_id: str, request: Request):
        """Rewrite ``/containers/<ctr_id>/`` in SurrealFS from the documents (plan Step 6b); changes no membership.

        Inputs: container ID (detector or working container). Output: ``{state, path, written, removed,
        packages}``; ``not_available`` on the embedded desktop store. Requires the signed-in Workbench session.
        Every committed revision already does this; use it to project a container that predates the projection.
        """
        actor(request)
        return project(container_id)

    @router.get("/listing/containers")
    def listing_containers(after: str = "", limit: int = Query(100, ge=1, le=500)):
        """List working containers with a committed revision (contract container-studio.listing/v1)."""
        from .listing import ContainerListing
        return invoke(ContainerListing(available()).containers, after, limit)

    @router.get("/listing/containers/{container_id}")
    def listing_container(container_id: str, revision: int | None = Query(None, ge=1), after: str = "",
                          limit: int = Query(500, ge=1, le=2000)):
        """One container's packages and a page of its included files with B2 locators and hashes."""
        from .listing import ContainerListing
        return invoke(ContainerListing(available()).container, container_id, revision, after, limit)

    @router.get("/containers/{container_id}/membership/{revision}/bundle")
    def bundle(container_id: str, revision: int):
        """Read the exact accepted manifest of a saved revision without invoking old Accept."""
        return invoke(MembershipStore(available()).bundle, container_id, revision)

    return router
