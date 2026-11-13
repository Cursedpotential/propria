"""Expose revisioned assembly through the existing Studio app without invoking placement.

> _Byline: SurrealFS view on commit and POST /api/containers/{id}/surrealfs: Claude Code · Opus 5.5 · 2026-11-11;
> proposals and Matt's approval (owner, 23:31): Claude Code · Opus 5.5 · 2026-11-11;
> approving part of an adoption (``ApproveSelection``; owner 2026-11-13 02:17): Claude Code · Opus 5.5 · 2026-11-13;
> ``placement`` on the proposal detail: Claude Code · Opus 5.5 · 2026-11-13_

Nothing takes effect until Matt approves it (owner, 2026-11-11 23:31). ``POST /api/containers`` and the adopt, edit
and reassign routes are Matt's own propose-and-approve in one step and require his identity. Anyone else (an agent)
proposes the same command under ``/api/proposals/...``; it is recorded in ``cs_proposal`` and runs only when Matt calls
``POST /api/proposals/{id}/approve``. Matt's identity is a signed-in subject named in ``CS_OWNER_SUBJECTS``
(comma-separated), by default ``DEFAULT_OWNER_SUBJECTS``; a Keycloak service account (``keycloak-sa:``) never is.
"""
from __future__ import annotations

import json
import os
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .membership import MembershipError, MembershipStore, fingerprint
from .workspace import digest_id

# Matt's signed-in subjects (keycloak-cutover, 2026-11-12): his Tailscale login and his Keycloak user. Machine and
# device subjects (an agent's service account, a tailnet device) can never create, adopt or approve, whatever the
# setting says (owner, 2026-11-11 23:31: agents only propose). The prefixes are the Workbench identity middleware's
# (modules/Probata/probata/modules/workbench/api/app/runtime/auth.py).
DEFAULT_OWNER_SUBJECTS = ("tailscale:matt.salemnet@gmail.com", "keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620")
NEVER_OWNER_PREFIXES = ("keycloak-sa:", "authentik-sa:", "tailscale-device:")
SERVICE_ACCOUNT_PREFIX = NEVER_OWNER_PREFIXES[0]


def owner_subjects() -> set[str]:
    """The subjects named in ``CS_OWNER_SUBJECTS`` (comma-separated); empty when it is unset."""
    return {s.strip() for s in os.environ.get("CS_OWNER_SUBJECTS", "").split(",") if s.strip()}


def is_owner(subject: str, principal: str = "") -> bool:
    """Whether a signed-in subject is Matt.

    A machine or device subject (NEVER_OWNER_PREFIXES) never is. With ``CS_OWNER_SUBJECTS`` set, only the subjects it
    names are. While it is unset, Matt's two known subjects are, and so are the human sign-in paths the Workbench
    still serves until the Keycloak cutover finishes: an Authentik user (its subject carries no prefix) and the
    owner-testing tailnet bypass (principal ``tailnet-owner``). Set ``CS_OWNER_SUBJECTS`` to close those.
    """
    if not subject or subject.startswith(NEVER_OWNER_PREFIXES):
        return False
    configured = owner_subjects()
    if configured:
        return subject in configured
    return subject in DEFAULT_OWNER_SUBJECTS or ":" not in subject or principal == "tailnet-owner"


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
    operation: Literal["remove_package", "set_relative_path", "create_package", "whole_files"]
    package_id: str | None = None
    association_id: str | None = None
    path: str | None = None
    member_entry_ids: list[str] = Field(default_factory=list)
    label: str | None = Field(default=None, max_length=512)

    @model_validator(mode="after")
    def operation_fields(self):
        """Require the fields for the chosen edit so malformed requests return HTTP 422."""
        if self.operation in ("remove_package", "whole_files") and not self.package_id:
            raise ValueError("Package edit requires package_id")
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


class ApproveSelection(BaseModel):
    """What Matt keeps of an adoption when he approves it: a subset of its pinned packages, and excludes on files it
    includes. Never widens the proposal; omit it (or send ``{}``) to approve the proposal as proposed."""
    model_config = ConfigDict(extra="forbid")
    packages: list[str] | None = None
    member_decisions: list[Decision] = Field(default_factory=list)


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

    def owner(request: Request) -> str:
        """Matt's identity, or 403: only he creates containers and adopts packages, or approves a proposal to.

        See ``is_owner``: a service account or device never is Matt; ``CS_OWNER_SUBJECTS`` names him when set. The
        desktop's local owner is Matt. Identities are set by the host's authentication (keycloak-cutover), not here.
        """
        subject = actor(request)
        desktop = config.mode == "embedded" and subject == "desktop-owner"
        if not (desktop or is_owner(subject, str(getattr(request.state, "principal", "") or ""))):
            raise HTTPException(403, "Only Matt creates containers and adopts packages; propose it through "
                                     "/api/proposals and he approves it")
        return subject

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

    def create_flow(command: dict, subject: str, proposal_id: str | None = None):
        """Create the container Matt approved: database row, Unity check, ``.propria/`` (see ``create_container``)."""
        store = MembershipStore(available())
        created = invoke(store.create, command, actor=subject, approved_by="matt", proposal_id=proposal_id)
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

    def run_command(kind: str, target: str, command: dict, subject: str, proposal_id: str | None = None):
        """Run one approved command through the same code the direct route uses."""
        approved = {"actor": subject, "approved_by": "matt", "proposal_id": proposal_id}
        if kind == "create_container":
            return create_flow(command, subject, proposal_id)
        if kind == "adopt_packages":
            return with_home(invoke(MembershipStore(available()).edit, target, command, accept=True, **approved))
        if kind == "edit_membership":
            return with_home(invoke(MembershipStore(available()).edit, target, command, **approved))
        return with_home(invoke(MembershipStore(available()).reassign, target, command, **approved))

    @router.post("/containers", status_code=201)
    def create_container(body: CreateContainer, request: Request):
        """Matt creates an empty working container (propose and approve in one step) and its ``.propria/``.

        Requires Matt's identity (403 otherwise; an agent proposes it with ``POST /api/proposals/containers``).

        Steps, in order: (1) ``database``: the container row and first revision; (2) ``unity``: check that the one
        volume ``casevault.placement.vault`` is registered, EXTERNAL and at ``vault/propria-containers``; (3) ``b2_home``:
        ``containers/<ctr_id>/.propria/`` (``container.yaml``, ``manifest.json``, ``inventory.parquet``). If step 2 or
        3 fails, the response is HTTP 502 with ``error.step`` naming it and (for a first-time create) the container
        row is discarded, so nothing half-made remains; ``error.rolled_back`` says what was undone. A retry with the
        same request key replays safely. A host without Unity (``volumes`` None) skips step 2. Adopts no files and
        moves nothing; no volume is created or changed.
        """
        return create_flow(body.model_dump(), owner(request))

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
        """Matt adopts candidate packages (and exceptions) into his container; rewrites ``.propria/``, moves nothing.

        Each adopted candidate is copied into ``package`` with ``owner`` = this container. Requires Matt's identity
        (an agent proposes it with ``POST /api/proposals/containers/{id}/accept-packages``).
        """
        return run_command("adopt_packages", container_id, body.model_dump(), owner(request))

    @router.post("/containers/{container_id}/membership")
    def edit_membership(container_id: str, body: EditMembership, request: Request):
        """Matt commits revision-checked association changes and rewrites ``.propria/``; excluded files stay put.

        Requires Matt's identity (an agent proposes it with ``POST /api/proposals/containers/{id}/membership``).
        """
        return run_command("edit_membership", container_id, body.model_dump(), owner(request))

    @router.post("/packages/{package_id}/reassign")
    def reassign(package_id: str, body: ReassignPackage, request: Request):
        """Matt moves one adopted package between his containers, both revisions checked; rewrites both ``.propria/``.

        Requires Matt's identity (an agent proposes it with ``POST /api/proposals/packages/{id}/reassign``).
        """
        return run_command("reassign_package", package_id, body.model_dump(), owner(request))

    def propose(kind: str, target: str, body: BaseModel, request: Request):
        """Record one proposal from the signed-in caller (an agent or Matt); nothing else changes."""
        from .proposals import ProposalStore
        result = invoke(ProposalStore(available()).propose, kind, target, body.model_dump(),
                        proposed_by=actor(request))
        return result if not isinstance(result, dict) else JSONResponse(result, status_code=202)

    @router.post("/proposals/containers", status_code=202, tags=["proposals"])
    def propose_container(body: CreateContainer, request: Request):
        """Propose creating a container; it is created only when Matt approves (POST /api/proposals/{id}/approve).

        Input: the same body as ``POST /api/containers``. Output: the proposal (``state`` pending). Effects: one
        ``cs_proposal`` row; no container is written.
        """
        return propose("create_container", "", body, request)

    @router.post("/proposals/containers/{container_id}/accept-packages", status_code=202, tags=["proposals"])
    def propose_adoption(container_id: str, body: AcceptPackages, request: Request):
        """Propose adopting candidate packages into one of Matt's containers; nothing changes until he approves."""
        return propose("adopt_packages", container_id, body, request)

    @router.post("/proposals/containers/{container_id}/membership", status_code=202, tags=["proposals"])
    def propose_membership(container_id: str, body: EditMembership, request: Request):
        """Propose a membership edit in one of Matt's containers; nothing changes until he approves."""
        return propose("edit_membership", container_id, body, request)

    @router.post("/proposals/packages/{package_id}/reassign", status_code=202, tags=["proposals"])
    def propose_reassign(package_id: str, body: ReassignPackage, request: Request):
        """Propose moving an adopted package between Matt's containers; nothing changes until he approves."""
        return propose("reassign_package", package_id, body, request)

    @router.get("/proposals", tags=["proposals"])
    def proposals(state: str | None = None, after: str = "", limit: int = Query(100, ge=1, le=500)):
        """List proposals for Matt to review (pending, approved, rejected, failed), ordered by ID. Read-only."""
        from .proposals import ProposalStore
        return invoke(ProposalStore(available()).list, state=state, after=after, limit=limit)

    @router.get("/proposals/{proposal_id}", tags=["proposals"])
    def proposal_detail(proposal_id: str):
        """One proposal with the command it would run. Read-only.

        An adoption proposal also carries ``placement``: per file of each package, ``container_relative_path`` (where
        it lands: the package's own name, no scan folders), ``source_path``, ``source_uri`` and ``collisions``
        (another source at the same path; placement would refuse it). Byline: Claude Code · Opus 5.5 · 2026-11-13.
        """
        from .proposals import ProposalStore
        found = ProposalStore(available()).get(proposal_id)
        if found is None:
            raise HTTPException(404, "Unknown proposal")
        return found

    @router.post("/proposals/{proposal_id}/approve", tags=["proposals"])
    def approve_proposal(proposal_id: str, request: Request, body: ApproveSelection | None = None):
        """Matt approves a proposal: its command runs exactly as his direct route would, and the decision is recorded.

        Requires Matt's identity (403 otherwise). Output: the command's own result (the created container or the
        committed membership revision) plus ``proposal``. A failed command leaves the proposal ``failed`` with the
        error, and Matt can approve it again after fixing the cause; an approved or rejected proposal is final (409).

        Optional body (``ApproveSelection``): approve an adoption in part, keeping a subset of its pinned packages and
        excluding files it includes. It only narrows: a package or file the proposal does not name, an include, or an
        empty subset is a 422 (reject instead). The narrowed request runs, with the kept packages' fingerprint checks,
        and is stored on the proposal as ``approved_request`` beside the original ``request``. No body: unchanged.
        """
        from .proposals import ProposalStore, narrow_request
        subject = owner(request)
        store = ProposalStore(available())
        found = store.get(proposal_id)
        if found is None:
            raise HTTPException(404, "Unknown proposal")
        if found["state"] not in ("pending", "failed"):
            return JSONResponse({"error": {"code": "proposal_decided",
                                           "message": f"This proposal is already {found['state']}"}}, status_code=409)
        try:
            narrowed = narrow_request(found["kind"], found["request"],
                                      body.model_dump(exclude_none=True) if body else None)
        except MembershipError as exc:
            return JSONResponse({"error": exc.error}, status_code=exc.status)
        command = narrowed or found["request"]
        outcome = run_command(found["kind"], found["target"], command, subject, proposal_id)
        if isinstance(outcome, JSONResponse):
            decided = store.decide(proposal_id, state="failed", decided_by=subject, approved_request=narrowed,
                                   error=json.loads(bytes(outcome.body).decode("utf-8")))
            return JSONResponse(json.loads(bytes(outcome.body).decode("utf-8")) | {"proposal": decided},
                                status_code=outcome.status_code)
        decided = store.decide(proposal_id, state="approved", decided_by=subject, approved_request=narrowed,
                               result={k: outcome.get(k) for k in ("container_id", "membership_revision",
                                                                   "membership_revision_id", "receipt_id")})
        return outcome | {"proposal": decided}

    @router.post("/proposals/{proposal_id}/reject", tags=["proposals"])
    def reject_proposal(proposal_id: str, request: Request):
        """Matt rejects a proposal; nothing it named is written. Requires Matt's identity."""
        from .proposals import ProposalStore
        return invoke(ProposalStore(available()).decide, proposal_id, state="rejected", decided_by=owner(request))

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
