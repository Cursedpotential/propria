"""Expose revisioned assembly through the existing Studio app without invoking placement."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .membership import MembershipError, MembershipStore, fingerprint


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


def membership_router(available, config, roots) -> APIRouter:
    """Build in-process membership routes on the existing workspace.

Inputs: workspace accessor/config. Output: router. Effects occur only on explicit
commands; hosted writes use the existing signed-in subject, desktop uses local owner.
"""
    router = APIRouter(prefix="/api", tags=["membership"])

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
        """Create an empty working container; returns its saved revision without adopting files."""
        return invoke(MembershipStore(available()).create, body.model_dump(), actor=actor(request))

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
        """Accept package membership and explicit exceptions; no processing, seal or move occurs."""
        return invoke(MembershipStore(available()).edit, container_id, body.model_dump(),
                      actor=actor(request), accept=True)

    @router.post("/containers/{container_id}/membership")
    def edit_membership(container_id: str, body: EditMembership, request: Request):
        """Commit revision-checked association changes; excluded files remain at source."""
        return invoke(MembershipStore(available()).edit, container_id, body.model_dump(), actor=actor(request))

    @router.post("/packages/{package_id}/reassign")
    def reassign(package_id: str, body: ReassignPackage, request: Request):
        """Transfer one package owner atomically with both membership revisions checked."""
        return invoke(MembershipStore(available()).reassign, package_id, body.model_dump(), actor=actor(request))

    @router.get("/containers/{container_id}/membership/{revision}/bundle")
    def bundle(container_id: str, revision: int):
        """Read the exact accepted manifest of a saved revision without invoking old Accept."""
        return invoke(MembershipStore(available()).bundle, container_id, revision)

    return router
