"""Read routes over the container and package documents, shared by the kit and the Platform API.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (created/adopted only; candidate routes 22:56); turns record_pointer
> 2026-11-13_

One builder, two mounts: the kit includes it at ``/api/documents`` and ``/api/candidates`` (GUI, behind the
Workbench sign-in when mounted in the Platform API at ``/api/studio``); the Platform API includes it at
``/v1/studio`` (tailnet-open internal reads, like ``server/studio/listing.py``), where its OpenAPI is what
ContextForge registers as agent tools. Read-only: these routes never write to the workspace, and none of them
detects anything.

Detectors suggest; Matt selects (owner, 2026-11-11 22:52-22:55). ``/documents/containers`` and
``/documents/packages`` answer only the containers Matt created and the packages he adopted into them.
``/candidates/candidate_containers`` and ``/candidates/candidate_packages`` answer what detectors suggested, from the
candidate tables, and always name them candidates.
"""
from __future__ import annotations

import asyncio
from pathlib import Path as FsPath
from typing import Callable, Literal, Mapping

from fastapi import APIRouter, Path, Query
from fastapi.responses import JSONResponse

from .studio_models import (CANDIDATE_TAG, ERRORS, TAG, CandidateContainerPage, CandidateContainerWithPackages,
                            CandidatePackageDocument, CandidatePackagePage, ContainerPage, ContainerWithPackages,
                            PackageDocument, PackagePage, PackageTurns)

ID_PATTERN = r"^[A-Za-z0-9_.:-]{1,200}$"
MAX_MEMBERS = 20000  # members read for the turns route: a shared export carries one per conversation


def error(status: int, code: str, message: str) -> JSONResponse:
    """The typed error envelope ``{error: {code, message}}`` with an HTTP status."""
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def documents_router(workspace: Callable[[], object], *, operation_prefix: str,
                     roots: Mapping[str, FsPath] | None = None, prefixes: Callable[[], Mapping[str, str]] | None = None,
                     decoder: Callable | None = None, gate: Callable | None = None) -> APIRouter:
    """Build the document read routes over a workspace accessor.

    Inputs: ``workspace`` returns the connected SurrealWorkspace (or raises the host's own 503);
    ``operation_prefix`` keeps operationIds unique per mount (``studio`` for the kit, ``v1_studio`` for the
    Platform API); ``roots``/``prefixes`` locate package files on the read-only vault mount; ``decoder`` is the
    host's conversation decoder for the turns route (None: that route answers 501); ``gate`` returns the kit app's
    ``quality.CopyQualityGate`` (2026-11-24): a candidate package's members leave out files Unity marks excluded
    (Matt 2026-11-24 16:05), counted in ``excluded_bad_copies``; adopted packages are answered as stored (what a
    package does about a bad member is Matt's open decision). Output: an APIRouter with five
    GET document routes and four GET candidate routes; the caller chooses the prefix. Effects: none until called; every route is read-only and runs its
    work in a worker thread.
    """
    router = APIRouter(tags=[TAG])

    async def run(method: str, *args, **kwargs):
        """Call one workspace read in a thread; map unavailable documents to 503 and bad input to 422."""
        from .workspace import WorkspaceUnavailable
        try:
            ws = workspace()
            return await asyncio.to_thread(getattr(ws, method), *args, **kwargs)
        except WorkspaceUnavailable as exc:
            return error(503, "documents_unavailable", str(exc))
        except ValueError as exc:
            return error(422, "invalid_parameter", str(exc))

    def read_turns(package_id: str, max_turns: int, record_pointer: str | None = None):
        """Resolve one conversation of the adopted package on the vault mount and decode it (runs in a worker thread).

        A shared export is one package with one member per conversation (owner, 2026-11-13), so every member is read
        and ``record_pointer`` picks the conversation; a package with one conversation needs none.
        """
        from .package_turns import (RecordPointerRequired, UnsupportedPackage, package_turns, read_conversation)
        package = workspace().package_document(package_id, member_limit=MAX_MEMBERS)
        if package is None:
            return error(404, "package_not_found", f"No adopted package {package_id}")
        try:
            read = read_conversation(package, roots or {}, prefixes() if prefixes else {},
                                     record_pointer=record_pointer)
            return package_turns(package, read, decoder, max_turns=max_turns)
        except RecordPointerRequired as exc:
            return error(422, "record_pointer_required", str(exc))
        except UnsupportedPackage as exc:
            return error(422, "unsupported_package", str(exc))
        except PermissionError as exc:
            return error(403, "outside_authorized_roots", str(exc))
        except FileNotFoundError as exc:
            return error(404, "source_not_found", f"Export file not found on the vault mount: {exc}")
        except ValueError as exc:  # too large, bad JSON, pointer does not resolve, decoder refusal (ContentInvalid)
            return error(422, "unreadable_conversation", str(exc))

    @router.get("/documents/packages", response_model=PackagePage, responses=ERRORS,
                operation_id=f"{operation_prefix}_list_packages",
                summary="List adopted packages (select work for processing)")
    async def list_packages(
            container_id: str | None = Query(None, pattern=ID_PATTERN, description="Only the packages Matt adopted "
                                             "into this container he created."),
            kind: str | None = Query(None, max_length=100, description="Package kind, e.g. ai_conversation."),
            tag: str | None = Query(None, max_length=100, description="Tag slug, e.g. ai-chat, chatgpt, context."),
            processed: bool | None = Query(None, description="false: not yet processed by the Brain; true: processed."),
            processable: bool | None = Query(None, description="true (or omitted): every package here, since each "
                                             "was adopted by Matt into a container he created; false: none."),
            after: str = Query("", max_length=200, description="next_cursor of the previous page."),
            limit: int = Query(100, ge=1, le=1000)):
        """Page through the packages Matt adopted, filtered by container, kind, tag and processing state.

        Only packages Matt adopted into a container he created are answered (owner, 2026-11-11 22:52-22:55), so each
        one is processable (owner, 16:36: "The container has to be created. Package has to be adopted."); processing
        selects work with e.g. ``kind=ai_conversation&processed=false``. Candidates are never answered here: read them
        with ``/candidates/candidate_packages``. Each summary carries ``adopted``, ``processable``, the record range
        (``record_pointer``) inside its export (``source_uri``), its tags and its processing stamp. Ordered by package
        ID; follow ``next_cursor``. Read-only.
        """
        return await run("package_summaries", container_id=container_id, kind=kind, tag=tag, processed=processed,
                         after=after, limit=limit, processable=processable)

    @router.get("/documents/packages/{package_id}", response_model=PackageDocument, responses=ERRORS,
                operation_id=f"{operation_prefix}_get_package", summary="Get one adopted package")
    async def get_package(package_id: str = Path(pattern=ID_PATTERN),
                          member_limit: int = Query(500, ge=0, le=5000, description="Members to return at most.")):
        """Return one package Matt adopted: summary, detector identity and stats, and its members (files or ranges).

        Members are capped at ``member_limit`` (``members_truncated`` says when cut). 404 when no adopted package has
        that ID (a candidate is read with ``/candidates/candidate_packages/{id}``). Read-only.
        """
        found = await run("package_document", package_id, member_limit=member_limit)
        return error(404, "package_not_found", f"No adopted package {package_id}") if found is None else found

    @router.get("/documents/containers", response_model=ContainerPage, responses=ERRORS,
                operation_id=f"{operation_prefix}_list_created_containers",
                summary="List the containers Matt created")
    async def list_containers(after: str = Query("", max_length=200, description="next_cursor of the previous page."),
                              limit: int = Query(100, ge=1, le=1000)):
        """Page through the containers Matt created; empty until he creates one.

        Candidates are never answered here: read them with ``/candidates/candidate_containers``. Ordered by ID;
        follow ``next_cursor``. Read-only.
        """
        return await run("container_summaries", after=after, limit=limit)

    @router.get("/documents/containers/{container_id}", response_model=ContainerWithPackages, responses=ERRORS,
                operation_id=f"{operation_prefix}_get_container", summary="Get a created container with its packages")
    async def get_container(container_id: str = Path(pattern=ID_PATTERN),
                            package_limit: int = Query(5000, ge=1, le=20000)):
        """Return one container Matt created (label, home in ``vault/propria-containers/<id>/``, tags) with the
        packages he adopted read back nested through it, in one query.

        404 when no created container has that ID (a candidate is read with ``/candidates/candidate_containers/{id}``).
        Read-only.
        """
        found = await run("container_document", container_id, package_limit=package_limit)
        return error(404, "container_not_found", f"No created container {container_id}") if found is None else found

    @router.get("/candidates/candidate_containers", response_model=CandidateContainerPage, responses=ERRORS,
                tags=[CANDIDATE_TAG], operation_id=f"{operation_prefix}_list_candidate_containers",
                summary="List candidate containers (what detectors suggested)")
    async def list_candidate_containers(
            provider: str | None = Query(None, max_length=100, description="Detector, e.g. ai_chat."),
            after: str = Query("", max_length=200, description="next_cursor of the previous page."),
            limit: int = Query(100, ge=1, le=1000)):
        """Page through candidate containers: what Matt's scans suggested, for him to select from.

        Read from the candidate tables only; a candidate is not a container until Matt creates one and adopts its
        packages. Each row carries its candidate package count, where it was found and suggested tags. Ordered by
        ID; follow ``next_cursor``. Read-only; detects nothing.
        """
        return await run("candidate_container_summaries", provider=provider, after=after, limit=limit)

    @router.get("/candidates/candidate_containers/{candidate_container_id}",
                response_model=CandidateContainerWithPackages, responses=ERRORS, tags=[CANDIDATE_TAG],
                operation_id=f"{operation_prefix}_get_candidate_container",
                summary="Get a candidate container with its candidate packages")
    async def get_candidate_container(candidate_container_id: str = Path(pattern=ID_PATTERN),
                                      package_limit: int = Query(5000, ge=1, le=20000)):
        """Return one candidate container with the candidate packages a detector suggested in it.

        404 when no candidate has that ID. Read-only; detects nothing.
        """
        found = await run("candidate_container_document", candidate_container_id, package_limit=package_limit)
        return (error(404, "candidate_not_found", f"No candidate container {candidate_container_id}")
                if found is None else found)

    @router.get("/candidates/candidate_packages", response_model=CandidatePackagePage, responses=ERRORS,
                tags=[CANDIDATE_TAG], operation_id=f"{operation_prefix}_list_candidate_packages",
                summary="List candidate packages (what detectors suggested)")
    async def list_candidate_packages(
            candidate_container_id: str | None = Query(None, pattern=ID_PATTERN,
                                                       description="Only this candidate container's packages."),
            kind: str | None = Query(None, max_length=100, description="Package kind, e.g. ai_conversation."),
            provider: str | None = Query(None, max_length=100, description="Candidate detector provider."),
            name: str = Query("", max_length=200, description="Case-insensitive substring of the displayed name."),
            adoption: Literal["all", "available", "adopted"] = "all",
            sort: Literal["id", "name_asc", "name_desc", "files_asc", "files_desc"] = "id",
            group: Literal["none", "type"] = "none",
            after: str = Query("", max_length=200, description="next_cursor of the previous page."),
            limit: int = Query(100, ge=1, le=1000)):
        """Page through candidate packages, for Matt to select and adopt into a container he created.

        ``adopted_into`` names his container once he has adopted one. Candidates are never processed. Follow
        ``next_cursor`` with the same filters, sort and grouping. Read-only; detects nothing.
        """
        return await run("candidate_package_summaries", candidate_container_id=candidate_container_id, kind=kind,
                         provider=provider, name=name, adoption=adoption, sort=sort, group=group, after=after, limit=limit)

    @router.get("/candidates/candidate_packages/{candidate_package_id}", response_model=CandidatePackageDocument,
                responses=ERRORS, tags=[CANDIDATE_TAG], operation_id=f"{operation_prefix}_get_candidate_package",
                summary="Get one candidate package")
    async def get_candidate_package(candidate_package_id: str = Path(pattern=ID_PATTERN),
                                    member_limit: int = Query(500, ge=0, le=5000,
                                                              description="Members to return at most.")):
        """Return one candidate package: summary, detector identity and stats, and its members (capped).

        404 when no candidate package has that ID. Read-only; detects nothing.
        """
        found = await run("candidate_package_document", candidate_package_id, member_limit=member_limit)
        if found is None:
            return error(404, "candidate_not_found", f"No candidate package {candidate_package_id}")
        if gate is None or not isinstance(found, dict):
            return found
        from .quality import CopyQualityUnavailable
        try:
            kept, summary = await asyncio.to_thread(gate().members, list(found.get("members") or []))
        except CopyQualityUnavailable as exc:
            return error(502, "copy_quality_unavailable", str(exc))
        return {**found, "members": kept, "excluded_bad_copies": summary}

    @router.get("/documents/packages/{package_id}/turns", response_model=PackageTurns, responses=ERRORS,
                operation_id=f"{operation_prefix}_get_package_turns", summary="Read a package's conversation turns")
    async def get_package_turns(package_id: str = Path(pattern=ID_PATTERN),
                                max_turns: int = Query(1024, ge=1, le=10000,
                                                       description="Text fields to decode at most; more is a 422."),
                                record_pointer: str | None = Query(
                                    None, max_length=1000,
                                    description="The conversation to read, e.g. zip:/conversations.json#json:/[2]. "
                                                "Required when the package is a shared export holding several "
                                                "conversations (its members list them).")):
        """Return the turns of one conversation of an adopted AI-conversation package, decoded by Probata's decoder.

        A shared export (a ChatGPT ZIP, a ``conversations.json``) is one package with one member per conversation
        (owner, 2026-11-13): pass that member's ``record_pointer`` to pick the conversation; without it such a
        package answers 422 ``record_pointer_required`` listing the pointers. A package with one conversation needs
        none. The conversation's record range (``json:/[i]``, ``json:/conversations/[i]``, ``zip:/<member>#json:/[i]``) is
        resolved in the export on the read-only vault mount (read once, hashed, never copied); the conversation is
        decoded by ``server.analysis.ai_content.decode_native_conversations`` (ChatGPT selected path, Claude
        messages): one turn per non-empty text field, thinking and tool payloads without text left out. Each turn
        carries ``turn_id``, ``native_json_pointer`` (absolute in the export), ``package_id``, ``container_id`` and
        ``source_uri``, so a fact traces turn -> package -> container -> original file; ``source.sha256`` pins the
        bytes read. 422 for a package without a JSON record range (Markdown/HTML transcripts); 501 where the host
        has no decoder (desktop). Read-only; context only, never evidence.
        """
        if decoder is None:
            return error(501, "no_decoder", "This host has no conversation decoder; read turns through the "
                                            "Platform API (/v1/studio/documents/packages/{id}/turns)")
        from .workspace import WorkspaceUnavailable
        try:
            return await asyncio.to_thread(read_turns, package_id, max_turns, record_pointer)
        except WorkspaceUnavailable as exc:
            return error(503, "documents_unavailable", str(exc))

    return router
