"""Expose revisioned assembly through the existing Studio app without invoking placement.

> _Byline: SurrealFS view on commit and POST /api/containers/{id}/surrealfs: Claude Code · Opus 5.5 · 2026-11-11;
> proposals and Matt's approval (owner, 23:31): Claude Code · Opus 5.5 · 2026-11-11;
> approving part of an adoption (``ApproveSelection``; owner 2026-11-13 02:17): Claude Code · Opus 5.5 · 2026-11-13;
> ``placement`` on the proposal detail: Claude Code · Opus 5.5 · 2026-11-13;
> block proposals, stored decisions and the Temporal approval workflow (``ProposalRunner``, ``proposal_workflow``):
> Claude Code · Opus 5.5 · 2026-11-16_

Nothing takes effect until Matt approves it (owner, 2026-11-11 23:31). ``POST /api/containers`` and the adopt, edit
and reassign routes are Matt's own propose-and-approve in one step and require his identity. Anyone else (an agent)
proposes the same command under ``/api/proposals/...``; it is recorded in ``cs_proposal`` and runs only when Matt calls
``POST /api/proposals/{id}/approve``. Matt's identity is a signed-in subject named in ``CS_OWNER_SUBJECTS``
(comma-separated), by default ``DEFAULT_OWNER_SUBJECTS``; a Keycloak service account (``keycloak-sa:``) never is.

Block proposals (owner, 2026-11-16 00:22, C1): ``POST /api/proposals/blocks`` records one container block and any
number of package blocks; one approval covers them all (``proposals.validate_blocks`` has the shape).

Temporal (owner, 2026-11-15 23:58: "Needs to be a temporal activity. That way it can be paused, it can wait, it can wait
for me for three days"): the host may set ``app.state.proposal_workflow`` (the Platform API does, in
``server/studio/approvals.py``). Then proposing starts ``ContainerStudioProposalWorkflow``, which waits for Matt with no
timeout and a reminder every 24 hours, and approving stores Matt's decision first and then sends it to that run as a
Temporal Update; the run carries it out as an Activity that calls ``ProposalRunner.execute`` through the Platform API's
private route. A host without that service (the desktop's embedded store, the tests) calls the same
``ProposalRunner.execute`` in the request. The kit itself never imports Temporal.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Annotated, Any, Callable, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_serializer, model_validator

from .membership import MembershipError, MembershipStore, fingerprint
from .workspace import digest_id, utcnow

# Matt's signed-in subjects (keycloak-cutover, 2026-11-12): his Tailscale login and his Keycloak user. Internal
# callers on the tailnet (an agent, the devbox, another server, a tagged device) act on Matt's explicit direction and
# are not refused (Matt 2026-11-25 14:19: "If I tell you to do it, you should be. I just don't want you to do it. If I
# don't tell you to do it. ... Explicit fucking. direction. Not block every other fucking mechanism that allows anybody
# else to fucking do it"); this supersedes 2026-11-11 23:31 "agents only propose" and 2026-11-16 "only Matt starts a
# placement". The prefixes are the Workbench identity middleware's
# (modules/Probata/probata/modules/workbench/api/app/runtime/auth.py): ``tailnet:`` is the principal of a socket peer
# directly on the tailnet, ``tailscale-device:`` the subject of a tagged device through Tailscale Serve.
DEFAULT_OWNER_SUBJECTS = ("tailscale:matt.salemnet@gmail.com", "keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620")
NEVER_OWNER_PREFIXES = ("keycloak-sa:", "authentik-sa:")
SERVICE_ACCOUNT_PREFIX = NEVER_OWNER_PREFIXES[0]
INTERNAL_PRINCIPAL_PREFIX = "tailnet:"
INTERNAL_SUBJECT_PREFIX = "tailscale-device:"


def owner_subjects() -> set[str]:
    """The subjects named in ``CS_OWNER_SUBJECTS`` (comma-separated); empty when it is unset."""
    return {s.strip() for s in os.environ.get("CS_OWNER_SUBJECTS", "").split(",") if s.strip()}


def is_owner(subject: str, principal: str = "") -> bool:
    """Whether a caller may carry out Matt's actions (create, adopt, approve, start a move).

    Matt himself, or an internal tailnet caller acting on his explicit direction (principal ``tailnet:<ip>`` or
    subject ``tailscale-device:<name>``; Matt 2026-11-25 14:19, above). A service-account subject
    (NEVER_OWNER_PREFIXES) never is. Otherwise, with ``CS_OWNER_SUBJECTS`` set, only the subjects it names are. While
    it is unset, Matt's two known subjects are, and so are the human sign-in paths the Workbench still serves until
    the Keycloak cutover finishes: an Authentik user (its subject carries no prefix) and the owner-testing tailnet
    bypass (principal ``tailnet-owner``).
    """
    if not subject or subject.startswith(NEVER_OWNER_PREFIXES):
        return False
    if principal.startswith(INTERNAL_PRINCIPAL_PREFIX) or subject.startswith(INTERNAL_SUBJECT_PREFIX):
        return True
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


class QueuePackage(BaseModel):
    """Matt's queue request for one adopted package: optionally its place in the queue (1 or more)."""
    model_config = ConfigDict(extra="forbid")
    order: StrictInt | None = Field(default=None, ge=1, le=10**9)


class EnumerateScope(Command):
    """Name one authorized directory and explicit selection depth."""
    root_id: str
    subpath: str = ""
    scope: Literal["direct", "recursive"]
    include_hidden: bool = False


class SelectedPackage(BaseModel):
    """Pin an existing saved proposal by its canonical metadata fingerprint.

    ``label`` (2026-11-16): the package/folder name Matt approved; the package's files land under that folder and it
    becomes the package's name (``membership.package_folder`` checks it). ``exclude_member_ids``: files of the package
    he unticked (``membership.member_key``); they are recorded as excluded and do not land.
    """
    model_config = ConfigDict(extra="forbid")
    proposal_id: str
    proposal_revision: str
    label: str | None = Field(default=None, max_length=200)
    exclude_member_ids: list[str] = Field(default_factory=list)

    @model_serializer(mode="wrap")
    def _omit_defaults(self, handler):
        """Leave the two new fields out when unused, so older request keys keep their exact fingerprints."""
        data = handler(self)
        if data.get("label") is None:
            data.pop("label", None)
        if not data.get("exclude_member_ids"):
            data.pop("exclude_member_ids", None)
        return data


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
    # create_package only (2026-11-16): the folder the new package's files land under (``membership.package_folder``).
    folder: str | None = Field(default=None, max_length=200)

    @model_serializer(mode="wrap")
    def _omit_folder(self, handler):
        """Leave ``folder`` out when unused, so older request keys keep their exact fingerprints."""
        data = handler(self)
        if data.get("folder") is None:
            data.pop("folder", None)
        return data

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


class ContainerBlock(BaseModel):
    """The container block of a block proposal: create a new container (``label``) or use an existing one.

    Create: ``mode`` 'create', ``label`` (the suggested name, Matt's template C4: ``SMS-K_KINZEL``), optional
    ``basis_enumeration_id``. Existing: ``mode`` 'existing', ``container_id``, ``expected_membership_revision``.
    Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    model_config = ConfigDict(extra="forbid")
    block: Literal["container"]
    mode: Literal["create", "existing"]
    label: str | None = Field(default=None, max_length=512)
    basis_enumeration_id: str | None = None
    container_id: str | None = None
    expected_membership_revision: StrictInt | None = Field(default=None, ge=1)


class PackageBlock(BaseModel):
    """One package block: a candidate package pinned by fingerprint, with its suggested package/folder name.

    ``label`` follows Matt's template (C4: ``SMS-KK-8102689630-021825``); he can edit it at approval.
    Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    model_config = ConfigDict(extra="forbid")
    block: Literal["package"]
    proposal_id: str = Field(min_length=1)
    proposal_revision: str = Field(min_length=1)
    label: str | None = Field(default=None, max_length=200)


class SelectedItem(BaseModel):
    """One file or folder Matt selected: an authorized root and the path inside it (a search hit is located first)."""
    model_config = ConfigDict(extra="forbid")
    root_id: str = Field(min_length=1)
    path: str = Field(min_length=1)


class SelectionBlock(BaseModel):
    """A package made from files and folders Matt selected in Search or Browse (2026-11-21, Matt 01:23).

    ``items``: what he selected; the route adds every file that depends on them (``selection.expand``). ``label``:
    the package and folder name; ``package_format``: the package type (a format registry ID), both editable at
    approval. Byline: Claude Code · Opus 5.5 · 2026-11-21.
    """
    model_config = ConfigDict(extra="forbid")
    block: Literal["selection"]
    items: list[SelectedItem] = Field(min_length=1, max_length=100)
    label: str | None = Field(default=None, max_length=200)
    package_format: str | None = Field(default=None, max_length=200)


class ExpandSelection(BaseModel):
    """The items of one package block, for the read-only expansion (``POST /api/selections/expand``)."""
    model_config = ConfigDict(extra="forbid")
    items: list[SelectedItem] = Field(min_length=1, max_length=100)


class PrepareManualApply(Command):
    items: list[SelectedItem] = Field(min_length=1)


class PrepareCandidateApply(Command):
    candidate_id: str = Field(min_length=1)
    proposal_revision: str = Field(min_length=1)


class PreparedApplyMember(BaseModel):
    path: str
    size: int
    occurrence_id: str
    shown_version_id: str


class PreparedApply(BaseModel):
    name: str
    package_format: str | None = None
    members: list[PreparedApplyMember]


class BlockProposal(Command):
    """A proposal made of blocks: the container block first, then one package block per package (owner C1)."""
    blocks: list[Annotated[ContainerBlock | PackageBlock | SelectionBlock, Field(discriminator="block")]] = \
        Field(min_length=1)


class ApproveSelection(BaseModel):
    """What Matt approves. Never widens the proposal; omit it (or send ``{}``) to approve it as proposed.

    Older adoption proposals: ``packages`` (a subset of the pinned packages) and ``member_decisions`` (excludes on files
    the request includes). Block proposals: ``blocks``, each ``{"block": "container", "label"}`` or ``{"block":
    "package", "proposal_id", "label", "adopt", "exclude_member_ids"}``: the names he typed, the packages he unticked and
    the files he unticked (``proposals.approve_blocks``).
    """
    model_config = ConfigDict(extra="forbid")
    packages: list[str] | None = None
    member_decisions: list[Decision] = Field(default_factory=list)
    blocks: list[dict[str, Any]] | None = None


@dataclass
class ProposalRunner:
    """Carry out a stored decision and count reminders: the two calls the approval workflow's Activities make.

    ``execute(proposal_id, decision_id) -> (http_status, body)`` runs the approved command (or blocks) exactly once
    per decision and records the outcome on the ``cs_proposal`` row; a repeat returns the recorded outcome.
    ``remind(proposal_id) -> dict`` counts a 24-hour reminder. Built by ``membership_router``; the host reaches it as
    ``app.state.proposal_runner`` (the Platform API's private ``/v1/studio/proposals/...`` routes call it). Byline:
    Claude Code · Opus 5.5 · 2026-11-16.
    """
    execute: Callable[[str, str], tuple[int, dict]]
    remind: Callable[[str], dict]
    # ``place_upload(batch_id) -> (http_status, body)``: place one sealed, hashed upload batch (``uploads``) into its
    # container as one package of the type Matt chose, through ``run_blocks`` (task upload, 2026-11-23).
    place_upload: Callable[[str], tuple[int, dict]] | None = None


def _body(response: JSONResponse) -> dict:
    """The JSON body of an error response the membership code returned. Pure."""
    return json.loads(bytes(response.body).decode("utf-8"))


class RenamePackage(BaseModel):
    """One adopted package's new name (also its folder name), passing the name guard (``naming.check_name``)."""
    model_config = ConfigDict(extra="forbid")
    package_id: str = Field(min_length=1)
    label: str = Field(min_length=1, max_length=200)


class RenameRequest(Command):
    """Rename an adopted container and/or its packages (task studioproc, Matt 2026-11-16 10:30).

    ``expected_membership_revision`` is the head the names were chosen against; ``container_label`` the container's
    new name (omit to keep it); ``packages`` the packages' new names. Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    expected_membership_revision: StrictInt = Field(ge=1)
    container_label: str | None = Field(default=None, max_length=512)
    packages: list[RenamePackage] = Field(default_factory=list)

    @model_serializer(mode="wrap")
    def _omit_unset(self, handler):
        """Leave out an unset container name and an empty package list so the request key's fingerprint is stable."""
        data = handler(self)
        if data.get("container_label") is None:
            data.pop("container_label", None)
        if not data.get("packages"):
            data.pop("packages", None)
        return data


def membership_router(available, config, roots, home_writer=None, volumes=None, *,
                      source_resolver=None, package_types=None, gate=None) -> APIRouter:
    """Build in-process membership routes on the existing workspace.

``gate`` (2026-11-24): returns the app's ``quality.CopyQualityGate``; selection expansion, saved enumerations and
``/vault/locate`` leave out or refuse files Unity marks excluded (Matt 2026-11-24 16:05). None checks nothing.

``package_types`` (2026-11-21): a ``package_types.PackageTypes`` over the host's format registry; it lists the
package types (``GET /api/package-types``) and checks the type Matt chooses at approval.

Inputs: workspace accessor/config, the host's ``home_writer`` (B2 put/delete/list for ``.CELL/``; None in
a host without B2) and ``volumes`` (a ``unity.ContainersVolume``, the one external volume; None in a host without
Unity, such as the desktop).
Output: router. Effects occur only on explicit commands; hosted writes use the existing signed-in subject, desktop
uses local owner. Creating a container also checks the one Unity volume and writes its ``.CELL/``; every later
committed revision rewrites ``.CELL/``. The response's ``home`` says whether that write happened.
The returned router carries ``proposal_runner`` (``ProposalRunner``), which ``create_app`` puts on
``app.state.proposal_runner`` for the host's approval workflow (2026-11-16).
``source_resolver`` (task studioproc, 2026-11-16): the host's Unity file-index resolver; every MembershipStore here
gets it, so adoption pins members to their real B2 key and version and the location repair dry run (read-only; no apply) can run.
"""
    router = APIRouter(prefix="/api", tags=["membership"])
    # Host hooks the kit calls without importing the host (2026-11-23): ``move(container_id, membership_revision,
    # package_ids, actor, request_key) -> dict`` plans and starts an approved move (``run_command``). The Platform API
    # and the Go worker's approval step set it; None in a host without placement.
    hooks: dict = {"move": None}
    router.hooks = hooks

    def members() -> MembershipStore:
        """The membership store on the current workspace, with the host's source resolver."""
        return MembershipStore(available(), resolver=source_resolver)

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
        """Write ``.CELL/`` and the SurrealFS view for each committed head; leave error responses alone."""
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

    from .package_types import PackageTypes
    types = package_types if package_types is not None else PackageTypes()

    def locations():
        """Where a B2 key or stored URI sits under the authorized roots (``locations.SourceLocations``; read-only)."""
        from .api import superindex_prefixes
        from .locations import SourceLocations, retired_key_prefixes
        from .preview import mount_aliases
        return SourceLocations(roots=roots, prefixes=superindex_prefixes(), mount_aliases=mount_aliases(),
                               retired_prefixes=retired_key_prefixes())

    def root_hide():
        """``CopyQualityGate.paths`` (root ID, root-relative paths) with a failed lookup as a 502 MembershipError."""
        if gate is None:
            return None
        from .quality import CopyQualityUnavailable

        def hide(root_id: str, paths: list[str]):
            try:
                return gate().paths(root_id, paths)
            except CopyQualityUnavailable as exc:
                raise MembershipError("copy_quality_unavailable", str(exc), 502) from None
        return hide

    def folder_hide(root_id: str, folder: str):
        """``root_hide`` for paths relative to ``folder`` inside ``root_id`` (what an enumeration records)."""
        inner = root_hide()
        if inner is None:
            return None
        lead = folder.strip("/") + "/" if folder.strip("/") else ""

        def hide(paths: list[str]):
            gone, summary = inner(root_id, [lead + p for p in paths])
            return {g[len(lead):] for g in gone}, summary
        return hide

    @router.get("/package-types", tags=["proposals"])
    def list_package_types():
        """The package types Matt can assign: the format registry's IDs, read from the file now (read-only).

        Output: ``PackageTypes.list``: ``{configured, version, types: [{id, route, source_type, aliases}]}``.
        Byline: Claude Code · Opus 5.5 · 2026-11-21.
        """
        return types.list()

    @router.get("/vault/locate")
    def locate_key(key: str = Query(min_length=1, max_length=4096)):
        """Where one B2 key (a search hit) sits under the authorized roots, so it can be previewed and packaged.

        Input: a key in the source bucket, bare or as ``b2:salem-data/<key>`` / ``b2://salem-data/<key>``. Output:
        ``{root_id, path, kind}`` (``kind`` ``file`` or ``directory``). 404 when no configured root shows that key or
        nothing is there now. Reads one ``stat``; writes nothing. Byline: Claude Code · Opus 5.5 · 2026-11-21.
        """
        from .locations import current_key, retired_key_prefixes
        place = locations()
        bare = key
        for head in (f"b2://{place.bucket}/", f"b2:{place.bucket}/"):
            if bare.startswith(head):
                bare = bare[len(head):]
        hit = place.local_for_key(current_key(bare.strip("/"), retired_key_prefixes()))
        if hit is None:
            raise HTTPException(404, "No source root shows this key")
        root_id, local, rel = hit
        if not local.exists():
            raise HTTPException(404, "Nothing is at this key now")
        if gate is not None and local.is_file():
            from .quality import CopyQualityUnavailable
            try:
                row = gate().excluded_path(root_id, rel)
            except CopyQualityUnavailable as exc:
                raise HTTPException(502, str(exc)) from None
            if row is not None:  # Matt 2026-11-24 16:05: a bad copy is never offered for packaging
                raise HTTPException(409, f"This copy is {row['copy_quality']}; Container Studio keeps bad copies out")
        return {"root_id": root_id, "path": rel, "kind": "directory" if local.is_dir() else "file"}

    @router.post("/selections/expand", tags=["proposals"])
    async def expand_selection(body: ExpandSelection, request: Request):
        """What a package made from these items holds: the items, a folder's contents and every dependent file.

        Output: ``selection.expand`` (``files`` capped for display; ``file_count`` and ``bytes`` complete; each file
        says whether it is ``dependent``). Reads names and sizes only; writes nothing. Byline: Claude Code · Opus 5.5 ·
        2026-11-21.
        """
        from .selection import expand
        items = [item.model_dump() for item in body.items]
        browser = getattr(request.app.state, "browser_selection", None)
        if browser:
            result = await browser(request, items)
            if result is not None:
                return result
        return await run_in_threadpool(invoke, expand, roots, items, hide=root_hide())

    @router.post("/selections/prepare-apply", tags=["proposals"], response_model=PreparedApply)
    async def prepare_apply_selection(body: PrepareManualApply | PrepareCandidateApply, request: Request):
        """Freeze the full whole-file selection's saved occurrence IDs and versions for direct Apply."""
        from .selection_apply import prepare_apply

        subject = owner(request)
        data = body.model_dump()
        browser = getattr(request.app.state, "browser_selection", None)
        expected = None
        native_pins = None
        if browser and "items" in data:
            mapped = await browser(request, data["items"], apply=True)
            if mapped is not None:
                data["items"], expected = mapped[:2]
                native_pins = mapped[2] if len(mapped) == 3 else None
        return await run_in_threadpool(invoke, prepare_apply, available(), data, actor=subject, roots=roots,
                                       resolver=source_resolver, hide=root_hide(), gate=gate, expected=expected,
                                       native_pins=native_pins)

    def expand_blocks(request: dict, subject: str) -> dict:
        """Turn each selection block of a block proposal into its stored shape before it is recorded.

        Each block's items are expanded (``selection.expand``: dependents included) and listed as one saved
        enumeration (``selection.enumerate_expansion``); the block keeps ``selection_id``, ``enumeration_id``,
        ``root_id``, ``folder``, ``items`` and ``file_count``. The request key derives the enumeration's key, so a
        retry with the same body records the same proposal. Raises MembershipError (422/404) for a bad selection.
        """
        from .selection import enumerate_expansion, enumeration_files, expand
        out = []
        for index, block in enumerate(request.get("blocks") or []):
            if block.get("block") != "selection":
                out.append(block)
                continue
            expanded = expand(roots, block["items"], hide=root_hide())
            listed = enumerate_expansion(available(), roots, expanded, actor=subject,
                                         hide=folder_hide(expanded["root_id"], expanded["folder"]),
                                         request_key=f"{request['request_key']}:selection:{index}")
            # Every file the expansion found must be on the saved listing, or the package would silently lack some.
            found = len(enumeration_files(available(), listed["enumeration_id"]))
            if listed.get("coverage") != "complete" or found != expanded["file_count"]:
                raise MembershipError("listing_incomplete", f"The listing of {expanded['root_id']}/"
                                      f"{expanded['folder']} is incomplete ({found} of {expanded['file_count']} files)"
                                      "; nothing was proposed. Try again.", 409,
                                      findings=listed.get("findings") or [])
            stored = {"block": "selection", "selection_id": "sel_" + digest_id(request["request_key"], str(index)),
                      "enumeration_id": listed["enumeration_id"], "root_id": expanded["root_id"],
                      "folder": expanded["folder"], "items": expanded["items"],
                      "file_count": expanded["file_count"]}
            for key in ("label", "package_format"):
                if block.get(key):
                    stored[key] = block[key]
            out.append(stored)
        return {**request, "blocks": out}

    @router.post("/membership/enumerations")
    def enumerate_scope(body: EnumerateScope, request: Request):
        """Persist a complete scoped directory enumeration; does not discover or accept packages."""
        from .api import resolve_scoped
        from .membership_enumeration import MembershipEnumeration
        try:
            root_id, sub, folder = resolve_scoped(roots, body.root_id, body.subpath)
        except (PermissionError, ValueError) as exc:
            raise HTTPException(403, str(exc)) from exc
        if not folder.is_dir():
            raise HTTPException(404, "Source directory is unavailable")
        return invoke(MembershipEnumeration(available()).enumerate, body.model_dump(), folder, actor=actor(request),
                      hide=folder_hide(root_id, sub))

    @router.get("/membership/enumerations/{enumeration_id}")
    def enumeration_page(enumeration_id: str, after: str = "", limit: int = Query(250, ge=1, le=1000)):
        """Read an immutable enumeration page and honest coverage without relisting the source."""
        from .membership_enumeration import MembershipEnumeration
        return invoke(MembershipEnumeration(available()).page_enumeration, enumeration_id, after, limit)

    def create_flow(command: dict, subject: str, proposal_id: str | None = None, project_view: bool = True):
        """Create the container Matt approved: database row, Unity check, ``.CELL/`` (see ``create_container``).

        ``project_view`` False skips the SurrealFS view, for a block approval whose adoption step writes it right after
        (2026-11-16).
        """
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
            if home_writer is not None and not replay:
                for key in home.get("written_keys", []):
                    try:
                        home_writer.delete(home["bucket"], key)
                    except Exception:
                        pass
                undone.append("b2_home_keys_hidden")
            return fail("b2_home", home.get("error") or "B2 home write failed")
        view = project(cid) if project_view else {"state": "deferred_to_adoption"}
        return created | {"home": home, "homes": {cid: home}, "unity": volume, "surrealfs": view}

    def undo_create(created: dict) -> list[str]:
        """Undo a container this approval just created, when a later block of the same approval failed.

        Same steps as ``create_flow``'s own rollback: hide the ``.CELL/`` keys it wrote in B2, then discard the
        first-revision container row (``MembershipStore.discard_new``). Output: what was undone, or why not. Byline:
        Claude Code · Opus 5.5 · 2026-11-16.
        """
        undone = []
        home = created.get("home") or {}
        if home_writer is not None and not created.get("idempotent") and home.get("written_keys"):
            for key in home["written_keys"]:
                try:
                    home_writer.delete(home["bucket"], key)
                except Exception:
                    pass
            undone.append("b2_home_keys_hidden")
        try:
            MembershipStore(available()).discard_new(created)
            undone.append("container_row")
        except Exception as exc:
            undone.append(f"container_row_not_removed: {exc}")
        return undone

    def run_blocks(request: dict, subject: str, proposal_id: str):
        """Carry out an approved block proposal: create or use the container, then adopt every kept package block.

        Input: the approved request (``proposals.approve_blocks`` output: names resolved). Request keys are derived
        from the proposal ID, so an Activity retry replays the committed steps instead of repeating them. The
        container is created with the name Matt approved; each package lands under the folder name he approved, with
        his unticked files excluded, and each package he composed at approval (``compose`` block: a split, a merge,
        the whole export or a higher folder) is created under its own name, all in one membership revision. The two
        HARD RULES (never split a file; never rip apart a dependent file structure: a file and the folders that depend
        on it stay in one package) were already checked by ``proposals.approve_blocks`` before this runs. If the adoption fails after this approval created the
        container, the container is undone (``undo_create``) and the error names ``rolled_back``, so nothing half-made
        stays and a new approval starts clean. Output: the adoption's result (or the create's, with no package blocks)
        plus ``container_id``; or an error JSONResponse. Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        head = request["blocks"][0]
        packages = [b for b in request["blocks"][1:] if b.get("block") == "package"]
        composes = [b for b in request["blocks"][1:] if b.get("block") == "compose"]
        # A package made from Matt's selection (2026-11-21) is a named create_package of its enumerated files, less
        # the ones he unticked, carrying the package type he chose; the same path a composed package takes.
        from .selection import enumeration_files
        for block in [b for b in request["blocks"][1:] if b.get("block") == "selection"]:
            gone = set(block.get("exclude_member_ids") or [])
            composes.append({"block": "compose", "label": block["label"], "package_format": block["package_format"],
                             "member_ids": [r["unit_id"] for r in enumeration_files(available(),
                                                                                    block["enumeration_id"])
                                            if r["unit_id"] not in gone]})
        created = None
        if head["mode"] == "create":
            command = {"request_key": f"{proposal_id}:container", "label": head["label"],
                       "basis_enumeration_id": head.get("basis_enumeration_id")}
            created = create_flow(command, subject, proposal_id, project_view=not (packages or composes))
            if not isinstance(created, dict) or not (packages or composes):
                return created
            cid, expected = created["container_id"], created["membership_revision"]
        else:
            cid, expected = head["container_id"], head["expected_membership_revision"]
        # A package Matt composed at approval (split, merge, whole export, higher folder) is a named create_package
        # in the same revision; its files are excluded from the candidates they came from (approve_blocks).
        adopt = {"request_key": f"{proposal_id}:adopt", "expected_membership_revision": expected,
                 "member_decisions": [],
                 "edits": [{"operation": "create_package", "label": b["label"], "folder": b["label"],
                            "member_entry_ids": b["member_ids"],
                            **({"package_format": b["package_format"]} if b.get("package_format") else {})}
                           for b in composes],
                 "packages": [{"proposal_id": b["proposal_id"], "proposal_revision": b["proposal_revision"],
                               **({"label": b["label"]} if b.get("label") else {}),
                               **({"package_format": b["package_format"]} if b.get("package_format") else {}),
                               **({"exclude_member_ids": b["exclude_member_ids"]}
                                  if b.get("exclude_member_ids") else {})} for b in packages]}
        outcome = with_home(invoke(members().edit, cid, adopt, accept=True, actor=subject,
                                   approved_by="matt", proposal_id=proposal_id))
        if isinstance(outcome, JSONResponse):
            body = _body(outcome)
            if created is not None and not created.get("idempotent"):
                body["error"] = (body.get("error") or {}) | {"step": "adopt", "container_id": cid,
                                                           "rolled_back": undo_create(created)}
            return JSONResponse(body, status_code=outcome.status_code)
        return outcome | {"container_id": cid}

    def run_command(kind: str, target: str, command: dict, subject: str, proposal_id: str | None = None):
        """Run one approved command through the same code the direct route uses, then start the move it approved.

        Approving a package IS the move (Matt 2026-11-23 17:03, ``docs/OWNER-RULES.md``): after the command commits,
        ``move_approved`` moves the packages it adopted or changed into their folders in the container home.
        """
        approved = {"actor": subject, "approved_by": "matt", "proposal_id": proposal_id}
        if kind == "blocks":
            outcome = run_blocks(command, subject, proposal_id or "")
        elif kind == "create_container":
            return create_flow(command, subject, proposal_id)
        elif kind == "adopt_packages":
            outcome = with_home(invoke(members().edit, target, command, accept=True, **approved))
        elif kind == "edit_membership":
            outcome = with_home(invoke(members().edit, target, command, **approved))
        elif kind == "rename":
            outcome = with_home(invoke(members().rename, target, command, **approved))
        else:
            outcome = with_home(invoke(members().reassign, target, command, **approved))
        return move_approved(outcome, subject, proposal_id or command.get("request_key") or "")

    def move_approved(outcome, subject: str, approval_key: str):
        """Start the move of every package an approved command adopted or changed; the approval's last step.

        Inputs: the committed outcome (an error response is returned unchanged), the actor (Matt's own subject on his
        direct route, or his stored decision's ``decided_by``) and a key naming the approval (the proposal ID, or the
        direct route's request key), so approving again replays the same plan. For each committed container head the
        packages are those new in the revision or whose package revision changed (``MembershipStore.
        changed_packages``); the host's ``move`` hook plans and starts their move (``hooks["move"]``, set by the
        Platform API; ``server.studio.placement.PlacementService.move_approved``). Output: the outcome plus
        ``placements`` ``{container_id: {state, plan_id, plan_digest, workflow_id, ...}}`` and ``placement`` (this
        container's). ``state`` is ``started``, ``reserved`` (the Go approval workflow starts it), ``nothing_to_move``
        or ``not_configured`` (a host with no placement, such as the desktop). A move that cannot start is an error
        response (``step: move``) naming the committed revision; the adoption stays, and approving again retries the
        move. Byline: Claude Code · Opus 5.5 · 2026-11-23.
        """
        if not isinstance(outcome, dict):
            return outcome
        mover = hooks.get("move")
        placements = {}
        for head in outcome.get("heads") or [outcome]:
            cid, revision = head.get("container_id"), head.get("membership_revision")
            if not cid or not revision:
                continue
            changed = members().changed_packages(cid, revision)
            if not changed:
                placements[cid] = {"state": "nothing_to_move"}
            elif mover is None:
                placements[cid] = {"state": "not_configured", "packages": changed,
                                   "message": "This host has no placement service; nothing was moved"}
            else:
                try:
                    placements[cid] = mover(cid, revision, changed, subject, f"{approval_key}:move:{cid}")
                except Exception as exc:  # the adoption is committed; the move's failure is the approval's answer
                    error = exc.error if isinstance(exc, MembershipError) else {
                        "code": "move_not_started", "message": f"{type(exc).__name__}: {exc}"}
                    status = exc.status if isinstance(exc, MembershipError) else 503
                    return JSONResponse({"error": error | {
                        "step": "move", "container_id": cid, "membership_revision": revision, "packages": changed,
                        "message": f"The packages were added (membership revision {revision}) but their move into "
                                   f"the container did not start: {error.get('message')}. Approve again to retry."},
                        "container_id": cid, "membership_revision": revision}, status_code=status)
        return outcome | {"placements": placements, "placement": placements.get(outcome.get("container_id"))}

    @router.post("/containers", status_code=201)
    def create_container(body: CreateContainer, request: Request):
        """Matt creates an empty working container (propose and approve in one step) and its ``.CELL/``.

        Requires Matt's identity (403 otherwise; an agent proposes it with ``POST /api/proposals/containers``).

        Steps, in order: (1) ``database``: the container row and first revision; (2) ``unity``: check that the one
        volume ``casevault.placement.vault`` is registered, EXTERNAL and at ``vault/propria-containers``; (3) ``b2_home``:
        ``containers/<ctr_id>/.CELL/`` (``container.yaml``, ``manifest.json``, ``inventory.parquet``). If step 2 or
        3 fails, the response is HTTP 502 with ``error.step`` naming it and (for a first-time create) the container
        row is discarded, so nothing half-made remains; ``error.rolled_back`` says what was undone. A retry with the
        same request key replays safely. A host without Unity (``volumes`` None) skips step 2. Adopts no files and
        moves nothing; no volume is created or changed.
        """
        return create_flow(body.model_dump(), owner(request))

    @router.get("/containers/{container_id}/volume")
    def container_volume(container_id: str):
        """Show one Cell: its row, known external volume and current/legacy metadata listing.

        Output: ``{container, unity, propria, home}``. ``unity`` is the volume from Unity's API (or an error
        object), ``propria`` the B2 objects under ``containers/<ctr_id>/.CELL/``,
        ``home`` the last write record. Each part reports its own error instead of failing the route. Read-only.
        """
        from .home import list_home
        from .listing import stored_home_folder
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
        metadata = list_home(home_writer, container_id, stored_home_folder(row, container_id))
        return {"container": available()._strip(row), "unity": unity,
                "metadata": metadata, "propria": metadata,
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
        """Matt adopts candidate packages (and exceptions) into his container; rewrites ``.CELL/``, then moves them.

        Approving a package IS the move (Matt 2026-11-23 17:03): the adopted packages move into their folders in the
        container home through the one placement workflow (``move_approved``); the answer carries ``placement``.

        Each adopted candidate is copied into ``package`` with ``owner`` = this container. Requires Matt's identity
        (an agent proposes it with ``POST /api/proposals/containers/{id}/accept-packages``).
        """
        return run_command("adopt_packages", container_id, body.model_dump(), owner(request))

    @router.post("/containers/{container_id}/membership")
    def edit_membership(container_id: str, body: EditMembership, request: Request):
        """Matt commits revision-checked association changes and rewrites ``.CELL/``; excluded files stay put.

        Requires Matt's identity (an agent proposes it with ``POST /api/proposals/containers/{id}/membership``).
        """
        return run_command("edit_membership", container_id, body.model_dump(), owner(request))

    @router.post("/packages/{package_id}/reassign")
    def reassign(package_id: str, body: ReassignPackage, request: Request):
        """Matt moves one adopted package between his containers, both revisions checked; rewrites both ``.CELL/``.

        Requires Matt's identity (an agent proposes it with ``POST /api/proposals/packages/{id}/reassign``).
        """
        return run_command("reassign_package", package_id, body.model_dump(), owner(request))

    def workflow_service(request: Request):
        """The host's Temporal approval service (``app.state.proposal_workflow``), or None where the host has none.

        The service is duck-typed so the kit never imports Temporal: ``start(proposal_id) -> dict`` starts (or finds)
        the proposal's ``ContainerStudioProposalWorkflow``; ``decide(proposal_id, decision_id, action) -> dict`` sends
        the stored decision as an Update and returns ``{"status": int, "body": dict}`` once the run has carried it out,
        or ``{"status": 202, "body": {...}}`` while it is still running. It raises MembershipError (503 when Temporal
        cannot be reached, 409 when the run refuses the decision). Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        return getattr(request.app.state, "proposal_workflow", None)

    def start_workflow(service, store, proposal_id: str) -> dict:
        """Start the proposal's approval workflow and note it on the row; a failure is noted, never raised.

        A proposal whose workflow did not start is still recorded; approving it starts the workflow then.
        """
        try:
            info = service.start(proposal_id)
        except MembershipError as exc:
            info = {"state": "not_started", "error": exc.error}
        except Exception as exc:  # the proposal is recorded either way; the reason is shown on it
            info = {"state": "not_started", "error": {"code": "workflow_start_failed",
                                                      "message": f"{type(exc).__name__}: {exc}"}}
        store.note(proposal_id, workflow=info)
        return info

    def propose(kind: str, target: str, body: BaseModel, request: Request):
        """Record one proposal from the signed-in caller (an agent or Matt), and start its approval workflow.

        Effects: one ``cs_proposal`` row; where the host runs Temporal, one ``ContainerStudioProposalWorkflow`` that
        waits for Matt (no container or package is written). The response's ``workflow`` says whether it started.
        A block proposal's selection blocks are expanded first (``expand_blocks``: their files listed as saved
        enumerations; 2026-11-21).
        """
        from .proposals import ProposalStore
        store = ProposalStore(available())
        subject = actor(request)
        command = body.model_dump(exclude_none=kind == "blocks")
        if kind == "blocks":
            try:
                command = expand_blocks(command, subject)
            except MembershipError as exc:
                return JSONResponse({"error": exc.error}, status_code=exc.status)
        result = invoke(store.propose, kind, target, command, proposed_by=subject)
        if not isinstance(result, dict):
            return result
        service = workflow_service(request)
        if service is not None and result.get("state") in ("pending", "approving", "failed"):
            result = result | {"workflow": start_workflow(service, store, result["proposal_id"])}
        return JSONResponse(result, status_code=202)

    def owner_decision(decision: dict) -> bool:
        """Whether a stored decision was made by Matt (checked again before it is carried out)."""
        subject = decision.get("decided_by") or ""
        if config.mode == "embedded" and subject == "desktop-owner":
            return True
        return is_owner(subject, decision.get("decided_principal") or "")

    def execute(proposal_id: str, decision_id: str) -> tuple[int, dict]:
        """Carry out one stored approval exactly once and record the outcome on the proposal row.

        Inputs: the proposal ID and the ID of Matt's stored decision (the workflow passes only these references).
        Output: ``(http_status, body)``: 200 with the command's result and ``proposal`` when every step landed, or the
        failing step's status and error with ``proposal`` (then the row is ``failed`` and Matt can approve again). The
        actor is the stored decision's ``decided_by``, never the caller. Refuses (MembershipError) a decision that is
        not an approval, was not Matt's, or belongs to a rejected proposal. A repeat for an already approved decision
        returns the recorded outcome. Effects: the approved command (create, adopt, edit, move or blocks) and the
        ``cs_proposal`` row. Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        from .proposals import ProposalStore
        store = ProposalStore(available())
        row, decision = store.decision(proposal_id, decision_id)
        if decision.get("action") != "approve":
            raise MembershipError("not_an_approval", "This decision is not an approval", 409)
        if not owner_decision(decision):
            raise MembershipError("approval_required", "Only a decision Matt made can be carried out", 403)
        if row["state"] == "approved":
            if (row.get("result") or {}).get("decision_id") == decision_id:
                return 200, dict(row.get("result") or {}) | {"proposal": row, "idempotent": True}
            raise MembershipError("proposal_decided", "This proposal was already approved by another decision")
        if row["state"] == "rejected":
            raise MembershipError("proposal_decided", "This proposal is rejected")
        subject = decision["decided_by"]
        command = decision.get("approved_request") or row["request"]
        outcome = run_command(row["kind"], row["target"], command, subject, proposal_id)
        if isinstance(outcome, JSONResponse):
            body = _body(outcome)
            decided = store.decide(proposal_id, state="failed", decided_by=subject,
                                   approved_request=decision.get("approved_request"),
                                   error=(body.get("error") or body) | {"decision_id": decision_id})
            return outcome.status_code, body | {"proposal": decided}
        decided = store.decide(proposal_id, state="approved", decided_by=subject,
                               approved_request=decision.get("approved_request"),
                               result={k: outcome.get(k) for k in ("container_id", "membership_revision",
                                                                   "membership_revision_id", "receipt_id",
                                                                   "placements")}
                               | {"decision_id": decision_id})
        return 200, outcome | {"proposal": decided}

    def remind(proposal_id: str) -> dict:
        """Count one 24-hour reminder (``ProposalStore.remind``); ``waiting`` False tells the workflow to stop."""
        from .proposals import ProposalStore
        return ProposalStore(available()).remind(proposal_id)

    def place_upload(batch_id: str) -> tuple[int, dict]:
        """Place one upload batch into its container as one package, the way Matt chose when he created it.

        Matt, 2026-11-23 10:24: skip "the detection process and the candidate process and just allow me to place it in
        the in the container and select what it is". Input: the batch ID (the only reference the upload workflow
        passes). Output: ``(http_status, body)``: 200 with the adoption result plus ``batch_id``, ``container_id`` and
        ``package_id``, or the failing step's status and error (the batch is then ``failed``; completing it again starts
        a new attempt). Effects: the same code a block approval runs (``run_blocks``): a new container is created with
        its Name+ID home (``create_flow``) or the existing one is used at its current revision, and every hashed file
        of the batch is adopted, pinned to its exact B2 version, as one ``create_package`` of the chosen type and name;
        ``.CELL/`` and the SurrealFS view are rewritten. No detector, no candidate, no move. Refuses (403) a batch
        whose stored creator is not Matt, and (409) a batch with a file that has no recorded hash. The request keys
        come from the batch ID and its attempt, so an Activity retry replays the committed steps. A placed batch
        returns its recorded outcome. Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload).
        """
        from .uploads import UploadStore
        uploads = UploadStore(available())
        batch = uploads.batch(batch_id)
        if batch["state"] == "placed":
            return 200, dict(batch.get("outcome") or {}) | {"batch_id": batch_id, "idempotent": True}
        subject = batch["created_by"]
        desktop = config.mode == "embedded" and subject == "desktop-owner"
        if not (desktop or is_owner(subject, batch.get("created_principal") or "")):
            raise MembershipError("approval_required", "Only an upload batch Matt made can be placed", 403)
        attempt = int(batch.get("attempt") or 1)
        if batch["state"] == "placing" and batch.get("placement_attempt") == attempt and batch.get("placement_request"):
            request = batch["placement_request"]  # a retry replays the exact request its keys were first used with
        else:
            batch, request = uploads.placement_blocks(batch_id)
            uploads.mark(batch_id, "placing", placement_attempt=attempt, placement_request=request)
        key = f"{batch_id}.{attempt}"
        outcome = run_blocks(request, subject, key)
        if isinstance(outcome, JSONResponse):
            body = _body(outcome)
            uploads.mark(batch_id, "failed", error=(body.get("error") or body), placement_request=None)
            return outcome.status_code, body | {"batch_id": batch_id}
        cid = outcome["container_id"]
        rid = digest_id("membership-command", "accept", cid, f"{key}:adopt")
        package_id = "pkg_" + digest_id(rid, "0")  # create_package's ID for the first edit of that command
        listed = {p.get("package_id") for p in outcome.get("package_revisions") or []}
        refs = {"container_id": cid, "package_id": package_id if package_id in listed else None,
                "membership_revision": outcome.get("membership_revision"),
                "membership_revision_id": outcome.get("membership_revision_id"),
                "receipt_id": outcome.get("receipt_id"), "files": (outcome.get("counts") or {}).get("included_associations")}
        uploads.mark(batch_id, "placed", outcome=refs, placed_at=utcnow(), error=None)
        return 200, outcome | refs | {"batch_id": batch_id}

    router.proposal_runner = ProposalRunner(execute=execute, remind=remind, place_upload=place_upload)

    @router.post("/proposals/blocks", status_code=202, tags=["proposals"])
    def propose_blocks(body: BlockProposal, request: Request):
        """Propose a container and its packages as blocks; nothing changes until Matt approves all of it at once.

        Input (``BlockProposal``): ``request_key`` and ``blocks``: first ``{"block": "container", "mode": "create",
        "label"}`` or ``{"block": "container", "mode": "existing", "container_id", "expected_membership_revision"}``,
        then any number of ``{"block": "package", "proposal_id", "proposal_revision", "label"}``. Labels are the
        suggested names (Matt's template C4: container ``SMS-K_KINZEL``, package and folder
        ``SMS-KK-8102689630-021825``); Matt edits them on the approval page. Output: the proposal (``state`` pending,
        ``blocks``) and ``workflow``. Effects: one ``cs_proposal`` row and, where the host runs Temporal, its approval
        workflow. Byline: Claude Code · Opus 5.5 · 2026-11-16.
        """
        head = body.blocks[0]
        target = head.container_id if isinstance(head, ContainerBlock) and head.mode == "existing" else ""
        return propose("blocks", target or "", body, request)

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

    @router.post("/proposals/containers/{container_id}/rename", status_code=202, tags=["proposals"])
    def propose_rename(container_id: str, body: RenameRequest, request: Request):
        """Propose new names for an adopted container and its packages; nothing changes until Matt approves.

        Input (``RenameRequest``): ``request_key``, ``expected_membership_revision``, optional ``container_label`` and
        ``packages`` ``[{package_id, label}]``. Every name passes the name guard (only ``A-Z a-z 0-9 _ -``, at most
        100 characters; 422 otherwise). On approval (``POST /api/proposals/{id}/approve``, Matt may change the names
        with ``blocks``) one membership revision renames the container and moves each renamed package's files under its
        new folder (``MembershipStore.rename``), and the approval moves the placed files there (2026-11-23).
        Output: the proposal.
        Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studioproc).
        """
        return propose("rename", container_id, body, request)

    @router.get("/containers/{container_id}/location-repair", tags=["proposals"])
    def location_repair_dry_run(container_id: str):
        """The dry run of a location repair: each adopted member's current record and the B2 pin it would get.

        Output: ``MembershipStore.location_repair_plan``: ``{container_id, membership_revision, resolver, rows,
        counts}``; each row ``already_pinned``, ``pin`` (``after``: ``b2://`` locator, version, ``pinned``) or
        ``unresolved`` (``reason``). Resolves through this container's placement records and the host's Unity file
        index. Read-only. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studioproc).
        """
        def plan():
            """Run the dry run and drop the full new sources (the rows carry what Matt reads)."""
            result = members().location_repair_plan(container_id)
            return result | {"rows": [{k: v for k, v in row.items() if k != "source"} for row in result["rows"]]}
        return invoke(plan)

    @router.get("/packages/{package_id}/name-suggestion", tags=["proposals"])
    def name_suggestion(package_id: str):
        """What Matt's naming template makes of one package: container and package names, or the missing inputs.

        Output: ``naming.suggest_for_package``: ``{container: {value, gaps}, package: {value, gaps}, template,
        inputs}``. Read-only. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studioproc).
        """
        from .naming import suggest_for_package
        return suggest_for_package(available(), package_id)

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
        A block proposal takes ``blocks`` instead (``proposals.approve_blocks``): the container and package names Matt
        typed (used exactly), packages and files he unticked; the resolved request is stored as ``approved_request``.

        Order (2026-11-16, owner 2026-11-15 23:58): Matt's decision is stored on the row first (state ``approving``),
        then carried out. Where the host runs Temporal it is sent to the proposal's workflow as an Update and an
        Activity carries it out (``ProposalRunner.execute``); the answer is the outcome, or 202 with the proposal still
        ``approving`` when the run has not finished within the host's wait. Without Temporal the same function runs in
        this request. If the decision never reaches the run (Temporal unreachable, or the Activity fails before the
        Platform answers), the row is marked ``failed`` with the error, the stored decision stays, and Matt can
        approve again. A decision refused because another one is being carried out (409) changes nothing.
        """
        from .proposals import OPEN_STATES, ProposalStore, approve_blocks, narrow_request
        subject = owner(request)
        store = ProposalStore(available())
        found = store.get(proposal_id)
        if found is None:
            raise HTTPException(404, "Unknown proposal")
        if found["state"] not in OPEN_STATES:
            return JSONResponse({"error": {"code": "proposal_decided",
                                           "message": f"This proposal is already {found['state']}"}}, status_code=409)
        selection = body.model_dump(exclude_none=True) if body else {}
        try:
            if found["kind"] == "blocks":
                if selection.get("packages") is not None or selection.get("member_decisions"):
                    raise MembershipError("invalid_approval", "A block proposal is approved with 'blocks'", 422)
                from .proposals import block_id
                place = locations()

                def same_file(uri):
                    """One identity per file (the mount path), so a b2:// and a file:// URI of one file match; a
                    member inside an archive keeps its ``#member=`` fragment, so two members stay two files."""
                    base_uri, _, fragment = (uri or "").partition("#")
                    try:
                        hit = place._from_uri(base_uri)
                    except (OSError, ValueError):
                        hit = None
                    return (str(hit[1]) + ("#" + fragment if fragment else "")) if hit else uri

                known = {block_id(b): {f["member_id"]: {"path": f.get("source_path"),
                                                        "uri": same_file(f.get("source_uri"))}
                                       for f in b.get("files") or [] if f.get("member_id")}
                         for b in found["blocks"] if b.get("block") in ("package", "selection")}
                approved = approve_blocks(found["request"], selection, known, types)
            elif found["kind"] == "rename":
                # Matt may change any proposed name before approving (task studioproc, 2026-11-16).
                if selection.get("packages") is not None or selection.get("member_decisions"):
                    raise MembershipError("invalid_approval", "A rename is approved with 'blocks' names", 422)
                from .proposals import approve_rename
                approved = approve_rename(found["request"], selection) if selection.get("blocks") else None
            else:
                if selection.get("blocks"):
                    raise MembershipError("invalid_approval", "Only a block proposal takes 'blocks'", 422)
                approved = narrow_request(found["kind"], found["request"],
                                          {k: v for k, v in selection.items() if k != "blocks"} or None)
        except MembershipError as exc:
            return JSONResponse({"error": exc.error}, status_code=exc.status)
        decision = {"decision_id": "dec_" + digest_id(proposal_id, subject, utcnow(), fingerprint(approved or {})),
                    "action": "approve", "decided_by": subject,
                    "decided_principal": str(getattr(request.state, "principal", "") or ""),
                    "approved_request": approved}
        recorded = invoke(store.record_decision, proposal_id, decision)  # stored first, then carried out
        if not isinstance(recorded, dict):
            return recorded
        service = workflow_service(request)
        try:
            if service is None:
                status, out = execute(proposal_id, decision["decision_id"])
            else:
                sent = service.decide(proposal_id, decision["decision_id"], "approve")
                # The run returns references only (Temporal history carries no payloads); the row is read back here.
                status, out = int(sent.get("status") or 502), dict(sent.get("body") or {})
                if status not in (200, 202):
                    stuck(store, proposal_id, decision, out.get("error") or out)
                out = out | {"proposal": store.get(proposal_id), "decision_id": decision["decision_id"]}
        except MembershipError as exc:
            if exc.error.get("code") != "decision_refused":  # a refused decision leaves the running one alone
                stuck(store, proposal_id, decision, exc.error)
            return JSONResponse({"error": exc.error | {"decision_id": decision["decision_id"]},
                                 "proposal": store.get(proposal_id)}, status_code=exc.status)
        return out if status == 200 else JSONResponse(out, status_code=status)

    def stuck(store, proposal_id: str, decision: dict, error) -> None:
        """Mark a stored approval that never reached the run as failed, so Matt can approve again.

        Applies only while the row is still ``approving`` on this decision (the run never recorded an outcome:
        Temporal unreachable, or the Activity failed before the Platform answered). Byline: Claude Code · Opus 5.5 ·
        2026-11-16.
        """
        row = store.get(proposal_id) or {}
        if row.get("state") == "approving" and row.get("decision_id") == decision["decision_id"]:
            store.decide(proposal_id, state="failed", decided_by=decision["decided_by"],
                         approved_request=decision.get("approved_request"),
                         error=(error if isinstance(error, dict) else {"message": str(error)})
                         | {"decision_id": decision["decision_id"], "step": "workflow"})

    @router.post("/proposals/{proposal_id}/reject", tags=["proposals"])
    def reject_proposal(proposal_id: str, request: Request):
        """Matt rejects a proposal; nothing it named is written. Requires Matt's identity.

        The rejection is stored first. Where the host runs Temporal it is then sent to the proposal's workflow, which
        ends; while an approval is being carried out the workflow refuses it (409) and nothing changes. If Temporal
        cannot be reached, a waiting proposal is still rejected (its workflow stops at its next reminder) and
        ``workflow`` names the error; a proposal whose approval is running is not (503). Output: the proposal row.
        """
        from .proposals import ProposalStore
        subject = owner(request)
        store = ProposalStore(available())
        decision_id = "dec_" + digest_id(proposal_id, subject, utcnow(), "reject")
        recorded = invoke(store.record_decision, proposal_id,
                          {"decision_id": decision_id, "action": "reject", "decided_by": subject,
                           "decided_principal": str(getattr(request.state, "principal", "") or "")})
        if not isinstance(recorded, dict):
            return recorded
        service, sent = workflow_service(request), None
        if service is not None:
            try:
                sent = service.decide(proposal_id, decision_id, "reject")
            except MembershipError as exc:
                if exc.status != 503 or recorded["state"] == "approving":
                    return JSONResponse({"error": exc.error, "proposal": store.get(proposal_id)},
                                        status_code=exc.status)
                sent = {"status": 503, "body": {"error": exc.error}}
        decided = invoke(store.decide, proposal_id, state="rejected", decided_by=subject,
                         result={"decision_id": decision_id})
        if isinstance(decided, dict) and sent is not None:
            decided = decided | {"workflow": sent}
        return decided

    @router.post("/containers/{container_id}/home")
    def rewrite_home(container_id: str, request: Request):
        """Write ``.CELL/`` again for the head revision (after a write_failed); changes no membership."""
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
    async def listing_containers(request: Request, after: str = "", limit: int = Query(100, ge=1, le=500)):
        """List working containers with a committed revision (contract container-studio.listing/v1)."""
        native = getattr(request.app.state, "list_committed_containers", None)
        if native is not None:
            return await native(after, limit)
        from .listing import ContainerListing
        return await run_in_threadpool(lambda: invoke(ContainerListing(available()).containers, after, limit))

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

    # Matt's processing queue (Claude Code · Opus 5.5 · 2026-11-20, task queuebuild; Matt 16:42-16:45). The mark is a
    # field on the package he adopted (processing_queue.py); the engine's queue loop reads it every 15 minutes while
    # its switch is on, or at once when he asks, and starts a batch of queued packages up to their next pause. The
    # switch and the on-demand run are the host's Temporal schedule service (``app.state.processing_queue_schedule``,
    # server/studio/queue.py), duck-typed so the kit never imports Temporal: ``ensure()``, ``status()``,
    # ``enable(subject)``, ``disable(subject)``, ``run_now(subject)``, each a dict or an HTTPException.

    def queue_schedule(request: Request):
        """The host's processing-queue schedule service, or 503 where the host has none (desktop, tests)."""
        service = getattr(request.app.state, "processing_queue_schedule", None)
        if service is None:
            raise HTTPException(503, "This host runs no processing-queue schedule (Temporal is not configured here)")
        return service

    def queue_call(operation, *args, **kwargs):
        """Run one queue write or read; a store without documents is a 503, a typed refusal its own status."""
        from .workspace import WorkspaceUnavailable
        try:
            return invoke(operation, *args, **kwargs)
        except WorkspaceUnavailable as exc:
            raise HTTPException(503, str(exc)) from None

    def with_queue_workflow_id(request: Request, entry: dict) -> dict:
        """Add the host's stable workflow address for this mark, not proof that the run started."""
        resolver = getattr(request.app.state, "processing_queue_workflow_id", None)
        if resolver is None or not entry.get("package_id") or not entry.get("processing_queued_at"):
            return entry
        return entry | {"workflow_id": resolver(entry["package_id"], entry["processing_queued_at"])}

    @router.post("/packages/{package_id}/processing-queue", tags=["processing-queue"])
    def queue_package(package_id: str, request: Request, body: QueuePackage | None = None):
        """Matt puts one package he adopted on the processing queue. Requires Matt's identity (403 otherwise).

        Inputs: the package ID and ``{order?}`` (its queue place, 1 or more; default after the last one). Output: the
        queue entry ``{package_id, container_id, group_key, kind, processing_queued_by, processing_queue_order,
        processing_queued_at, queued, already_queued}`` plus ``schedule`` (the queue schedule's state, created switched
        off the first time, or the error that kept it from being read). Effects: the three queue fields on the adopted
        package document and one audit row; a candidate is refused (404 ``not_adopted``). Nothing starts here: the
        engine's queue loop starts it, at its next 15-minute run while the switch is on, or when Matt runs it now.
        """
        subject = owner(request)
        if config.mode != "embedded":
            from anyio import from_thread

            reader = getattr(request.app.state, "studio_processing_input", None)
            if reader is None:
                raise HTTPException(503, "Cell placement is unavailable")
            # Use exactly the same verified inputs as Process, before creating a queue mark or schedule.
            from_thread.run(reader.read, package_id)
        entry = queue_call(members().queue_for_processing, package_id, actor=subject, approved_by="matt",
                           order=body.order if body else None)
        if not isinstance(entry, dict):
            return entry
        service = getattr(request.app.state, "processing_queue_schedule", None)
        try:
            schedule = service.ensure() if service is not None else {"state": "not_available"}
        except HTTPException as exc:
            schedule = {"state": "error", "error": exc.detail}
        return with_queue_workflow_id(request, entry) | {"schedule": schedule}

    @router.delete("/packages/{package_id}/processing-queue", tags=["processing-queue"])
    def unqueue_package(package_id: str, request: Request):
        """Matt takes one package off the processing queue. Requires Matt's identity (403 otherwise).

        Output: ``{package_id, queued: false, was_queued}``. Effects: the three queue fields set to NONE and one audit
        row. A run the queue already started goes on; stop it with that run's cancel.
        """
        return queue_call(members().unqueue_from_processing, package_id, actor=owner(request), approved_by="matt")

    @router.get("/processing-queue", tags=["processing-queue"])
    def processing_queue(request: Request, limit: int = Query(1000, ge=1, le=1000)):
        """List the packages Matt queued, in queue order. Requires a signed-in session; read-only.

        Output: ``{defined, packages: [queue entry], truncated}`` (``defined`` false while the queue fields are not in
        the store yet). Which of them has a run, and which waits on Matt, is the engine's ``queue_status``.
        """
        actor(request)
        from .processing_queue import queued_packages
        result = queue_call(queued_packages, available(), limit=limit)
        if not isinstance(result, dict):
            return result
        return result | {"packages": [with_queue_workflow_id(request, entry) for entry in result["packages"]]}

    @router.get("/processing-queue/schedule", tags=["processing-queue"])
    def processing_queue_schedule(request: Request):
        """Read the queue's 15-minute switch. Requires a signed-in session; read-only.

        Output: ``{schedule_id, exists, enabled, every_minutes, next_runs, recent_runs, running, note}``. Effects: one
        Temporal describe.
        """
        actor(request)
        return queue_schedule(request).status()

    @router.post("/processing-queue/schedule/enable", tags=["processing-queue"])
    def enable_processing_queue(request: Request):
        """Matt switches the queue's 15-minute run on (Temporal unpause). Requires Matt's identity (403 otherwise).

        Output: the schedule state. Effects: creates the schedule if it does not exist yet, then unpauses it with a
        note naming him. Each run starts a batch of queued packages up to their next pause.
        """
        subject = owner(request)
        return queue_schedule(request).enable(subject)

    @router.post("/processing-queue/schedule/disable", tags=["processing-queue"])
    def disable_processing_queue(request: Request):
        """Matt switches the queue's 15-minute run off (Temporal pause). Requires Matt's identity (403 otherwise).

        Output: the schedule state. Effects: pauses the schedule, so it starts nothing and costs nothing; runs already
        started go on and wait on him at their pauses.
        """
        subject = owner(request)
        return queue_schedule(request).disable(subject)

    @router.post("/processing-queue/run-now", status_code=202, tags=["processing-queue"])
    def run_processing_queue_now(request: Request):
        """Matt runs the queue once, now, whether the switch is on or off. Requires Matt's identity (403 otherwise).

        Output: ``{triggered, schedule}``. Effects: one Temporal schedule trigger with overlap SKIP, so it never runs
        while another queue run is going; the run starts the next batch of queued packages.
        """
        subject = owner(request)
        return queue_schedule(request).run_now(subject)

    return router
