"""Read routes over the container and package documents, shared by the kit and the Platform API.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (stage and processable filters 16:40)_

One builder, two mounts: the kit includes it at ``/api/documents`` (GUI, behind the Workbench sign-in when mounted
in the Platform API at ``/api/studio``); the Platform API includes it at ``/v1/studio`` (tailnet-open internal reads,
like ``server/studio/listing.py``), where its OpenAPI is what ContextForge registers as agent tools. Read-only:
these routes never write to the workspace.
"""
from __future__ import annotations

import asyncio
from pathlib import Path as FsPath
from typing import Callable, Literal, Mapping

from fastapi import APIRouter, Path, Query
from fastapi.responses import JSONResponse

from .studio_models import (ERRORS, TAG, ContainerPage, ContainerWithPackages, PackageDocument, PackagePage,
                            PackageTurns)

ID_PATTERN = r"^[A-Za-z0-9_.:-]{1,200}$"
Stage = Literal["created", "candidate"]
STAGE_HELP = ("created (default): only what Matt created: containers he created and packages he adopted into them. "
              "candidate: detector output (candidates, never containers), only when asked for.")


def error(status: int, code: str, message: str) -> JSONResponse:
    """The typed error envelope ``{error: {code, message}}`` with an HTTP status."""
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def documents_router(workspace: Callable[[], object], *, operation_prefix: str,
                     roots: Mapping[str, FsPath] | None = None, prefixes: Callable[[], Mapping[str, str]] | None = None,
                     decoder: Callable | None = None) -> APIRouter:
    """Build the document read routes over a workspace accessor.

    Inputs: ``workspace`` returns the connected SurrealWorkspace (or raises the host's own 503);
    ``operation_prefix`` keeps operationIds unique per mount (``studio`` for the kit, ``v1_studio`` for the
    Platform API); ``roots``/``prefixes`` locate package files on the read-only vault mount; ``decoder`` is the
    host's conversation decoder for the turns route (None: that route answers 501). Output: an APIRouter with four
    GET routes; the caller chooses the prefix. Effects: none until called; every route is read-only and runs its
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

    def read_turns(package_id: str, max_turns: int, stage: str):
        """Resolve the package's record range on the vault mount and decode it (runs in a worker thread)."""
        from .package_turns import UnsupportedPackage, package_turns, read_conversation
        package = workspace().package_document(package_id, member_limit=1, stage=stage)
        if package is None:
            return error(404, "package_not_found", f"No {stage} package {package_id}")
        try:
            read = read_conversation(package, roots or {}, prefixes() if prefixes else {})
            return package_turns(package, read, decoder, max_turns=max_turns)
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
                summary="List packages (select work for processing)")
    async def list_packages(
            container_id: str | None = Query(None, pattern=ID_PATTERN, description="Only this container's packages. "
                                             "With processable=true, Matt's created container: the packages adopted "
                                             "into it (owner_container_id)."),
            kind: str | None = Query(None, max_length=100, description="Package kind, e.g. ai_conversation."),
            tag: str | None = Query(None, max_length=100, description="Tag slug, e.g. ai-chat, chatgpt, context."),
            processed: bool | None = Query(None, description="false: not yet processed by the Brain; true: processed."),
            stage: Stage = Query("created", description=STAGE_HELP),
            processable: bool | None = Query(None, description="true: only packages processing may work: the "
                                             "container is created AND Matt adopted the package into it by a "
                                             "committed membership action. Candidates never are."),
            after: str = Query("", max_length=200, description="next_cursor of the previous page."),
            limit: int = Query(100, ge=1, le=1000)):
        """Page through package summaries, filtered by stage, processability, container, kind, tag and processing.

        Default ``stage=created``: only packages Matt adopted into a container he created; detector candidates come
        back only with ``stage=candidate``. Processing selects work with ``processable=true`` (owner, 2026-11-11
        16:36: "The container has to be created. Package has to be adopted."), for example
        ``processable=true&kind=ai_conversation&processed=false``. Each summary carries ``stage``, ``adopted``,
        ``processable``, the conversation's record range (``record_pointer``) inside its export (``source_uri``), its
        tags and its processing stamp. Ordered by package ID; follow ``next_cursor``. Read-only.
        """
        return await run("package_summaries", container_id=container_id, kind=kind, tag=tag, processed=processed,
                         after=after, limit=limit, stage=stage, processable=processable)

    @router.get("/documents/packages/{package_id}", response_model=PackageDocument, responses=ERRORS,
                operation_id=f"{operation_prefix}_get_package", summary="Get one package document")
    async def get_package(package_id: str = Path(pattern=ID_PATTERN),
                          member_limit: int = Query(500, ge=0, le=5000, description="Members to return at most."),
                          stage: Stage = Query("created", description=STAGE_HELP)):
        """Return one package: summary, detector identity and stats, and its members (files or record ranges).

        Members are capped at ``member_limit`` (``members_truncated`` says when cut). 404 when unknown. Read-only.
        """
        found = await run("package_document", package_id, member_limit=member_limit, stage=stage)
        return error(404, "package_not_found", f"No {stage} package {package_id}") if found is None else found

    @router.get("/documents/containers", response_model=ContainerPage, responses=ERRORS,
                operation_id=f"{operation_prefix}_list_containers", summary="List containers (created by default)")
    async def list_containers(stage: Stage = Query("created", description=STAGE_HELP),
                              provider: str | None = Query(None, max_length=100, description="Detector, e.g. ai_chat."),
                              after: str = Query("", max_length=200, description="next_cursor of the previous page."),
                              limit: int = Query(100, ge=1, le=1000)):
        """Page through container documents of one stage: by default only the containers Matt created.

        ``stage=candidate`` lists what detectors found (candidates, never containers), for the Sources card to show as
        candidates. Each row carries ``stage`` and its tags of the same stage. Ordered by ID; follow ``next_cursor``.
        Read-only.
        """
        return await run("container_summaries", stage=stage, provider=provider, after=after, limit=limit)

    @router.get("/documents/containers/{container_id}", response_model=ContainerWithPackages, responses=ERRORS,
                operation_id=f"{operation_prefix}_get_container", summary="Get a container with its packages nested")
    async def get_container(container_id: str = Path(pattern=ID_PATTERN),
                            package_limit: int = Query(5000, ge=1, le=20000),
                            stage: Stage = Query("created", description=STAGE_HELP)):
        """Return one container document (label, provider, home in ``vault/propria-containers/<id>/``, tags) with its
        package summaries read back nested through it, in one query.

        Detector containers and created (working) containers alike. 404 when unknown. Read-only.
        """
        found = await run("container_document", container_id, package_limit=package_limit, stage=stage)
        return error(404, "container_not_found", f"No {stage} container {container_id}") if found is None else found

    @router.get("/documents/packages/{package_id}/turns", response_model=PackageTurns, responses=ERRORS,
                operation_id=f"{operation_prefix}_get_package_turns", summary="Read a package's conversation turns")
    async def get_package_turns(package_id: str = Path(pattern=ID_PATTERN),
                                max_turns: int = Query(1024, ge=1, le=10000,
                                                       description="Text fields to decode at most; more is a 422."),
                                stage: Stage = Query("created", description=STAGE_HELP)):
        """Return one AI-conversation package's turns, read from its export and decoded by Probata's native decoder.

        The package's record range (``json:/[i]``, ``json:/conversations/[i]``, ``zip:/<member>#json:/[i]``) is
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
            return await asyncio.to_thread(read_turns, package_id, max_turns, stage)
        except WorkspaceUnavailable as exc:
            return error(503, "documents_unavailable", str(exc))

    return router
