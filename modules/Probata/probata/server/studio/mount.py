"""Mount Container Studio's Unit API in the Platform API and keep its working database connected.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (package_decoder for the turns route; legacy Accept removed)_

The kit (``propria_containerkit``, modules/Consignatio/ContainerStudio) is imported as a library. Its routes keep
their own /api/... paths under /api/studio. The backend serves no kit UI: the Workbench Source Package card owns
those screens (plan C3). Config is the kit's own CS_DB_* and CS_SCAN_ROOTS_JSON environment; the backend
requires CS_DB_MODE=hosted, since the shared working database is the hosted SurrealDB (plan D2).
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from server.studio.revision_reader import RevisionReader
from fastapi import FastAPI
from fastapi.responses import JSONResponse

if TYPE_CHECKING:
    from server.studio.live import LiveHub

log = logging.getLogger(__name__)

RETRY_DELAYS = (2.0, 5.0, 10.0, 30.0, 60.0)


# The format registry this module tracks (E1 §2g); its IDs are the package types (task searchpkg, 2026-11-21).
FORMAT_REGISTRY = str(Path(__file__).resolve().parents[2] / "registry" / "formats.yaml")


def source_folder_readers():
    """Read active Drive listings directly so a move is visible without waiting for mount caches."""
    import httpx
    from casebible_index.object_store import ObjectStoreError, configured_credentials, open_object_store
    from propria_containerkit.locations import primary_source_root, primary_storage_scheme

    if primary_storage_scheme() != "gdrive":
        return {}
    root = primary_source_root()

    async def listing(sub: str, limit: int) -> list[dict]:
        path = sub + "/" if sub else ""
        prefix = root.key_prefix + path
        entries = []
        marker = None
        async with httpx.AsyncClient(timeout=60) as client:
            drive = open_object_store(configured_credentials(root.scheme), root.bucket, client)
            while True:
                page = await drive.list_versions(prefix, key_marker=marker, max_keys=limit)
                for key, size in [(p.rstrip("/"), None) for p in page.prefixes] + [
                    (obj.key, obj.size) for obj in page.versions
                ]:
                    name = key.removeprefix(prefix)
                    if not name or name in (".", "..") or "/" in name or "\\" in name:
                        continue
                    entries.append({"name": name, "path": path + name,
                                    "kind": "dir" if size is None else "file", "size": size})
                marker = page.next_key_marker
                if not marker:
                    break
        return sorted(entries, key=lambda e: (e["kind"] != "dir", e["name"].lower()))

    def read(sub: str, limit: int) -> list[dict]:
        try:
            return asyncio.run(listing(sub, limit))
        except (ObjectStoreError, httpx.HTTPError) as exc:
            raise OSError("Cannot list the selected Drive folder") from exc

    return {root.root_id: read}


def unavailable_app(error: str) -> FastAPI:
    """Build a stand-in app that answers every /api/studio path with 503 and the reason.

    Inputs: the error text naming what to fix. Output: a FastAPI app. Side effects: none. Used when the kit is
    not installed or its configuration is invalid, so the Platform API still starts and the caller sees why.
    """
    stand_in = FastAPI(title="Container Studio (unavailable)")

    @stand_in.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def studio_unavailable(path: str) -> JSONResponse:
        """Answer any Container Studio path with 503 and the configuration or install error."""
        return JSONResponse({"status": "unavailable", "error": error, "path": "/" + path}, status_code=503)

    return stand_in


@dataclass
class StudioMount:
    """The mounted kit app plus the background task that connects (and reconnects) its workspace."""

    app: FastAPI
    workspace: Any = None
    target: str = ""
    error: str | None = None
    _task: asyncio.Task[None] | None = field(default=None, repr=False)
    _stopping: bool = field(default=False, repr=False)
    revisions: RevisionReader = field(default_factory=RevisionReader, init=False, repr=False)
    _idle_context: Any = field(default=None, init=False, repr=False)
    _vault_client: Any = field(default=None, init=False, repr=False)

    @asynccontextmanager
    async def reader_context(self):
        """Reuse one idle service session without queuing concurrent readers."""
        from casebible_index.context.runtime import connect_context_store

        idle, self._idle_context = self._idle_context, None
        if idle is None:
            manager = connect_context_store()
            store = await manager.__aenter__()
        else:
            manager, store = idle
        try:
            yield store
        except BaseException:
            with suppress(Exception):
                await manager.__aexit__(None, None, None)
            raise
        else:
            if self._stopping or self._idle_context is not None:
                await manager.__aexit__(None, None, None)
            else:
                self._idle_context = manager, store

    def vault_client(self):
        """Keep signed downloads streaming, retaining only idle connections."""
        import httpx

        if self._vault_client is None:
            self._vault_client = httpx.AsyncClient(
                timeout=300, limits=httpx.Limits(max_keepalive_connections=2, keepalive_expiry=60),
            )
        return self._vault_client


    @classmethod
    def from_environment(cls, environ: dict[str, str] | None = None) -> StudioMount:
        """Build the mount from CS_* environment, or a 503 stand-in that names what is missing.

        Inputs: environment mapping (default ``os.environ``). Output: a StudioMount. Side effects: imports the
        kit and reads CS_SCAN_ROOTS_JSON folders; never connects to SurrealDB (that runs in ``start``).
        """
        from server.studio.live import with_password_file

        resolved = with_password_file(os.environ if environ is None else environ)
        if isinstance(resolved, str):
            return cls._failed(f"Container Studio configuration is invalid: {resolved}")
        env = resolved
        mode = (env.get("CS_DB_MODE") or "").strip().lower()
        if mode != "hosted":
            return cls._failed(
                "Container Studio is not configured in the Platform API: set CS_DB_MODE=hosted, CS_DB_URL, "
                "CS_DB_USERNAME, CS_DB_PASSWORD (or CS_DB_PASSWORD_FILE) and CS_SCAN_ROOTS_JSON"
            )
        try:
            from propria_containerkit.api import configured_roots, create_app
            from propria_containerkit.workspace import SurrealWorkspace, WorkspaceConfig
        except ImportError as exc:
            return cls._failed(f"Container Studio package (propria_containerkit) is not installed in this image: {exc}")
        except (ValueError, OSError) as exc:
            # propria_containerkit.api builds a module-level app from the environment on import.
            return cls._failed(f"Container Studio configuration is invalid: {exc}")
        try:
            from propria_containerkit.unity import volume_from_environment
            from server.studio.home import home_writer

            # The kit's search client answers in this process (Matt 2026-11-25 00:02: previews took seconds because
            # each copy-quality lookup went out through the public front door and back). It imports the search module
            # on first use: the Workbench API's package is on sys.path only after this mount. Claude Code · Opus 5.5.
            from propria_containerkit.catalog import use_search_client
            from server.studio.search_client import InProcessSearchClient, search_from_studio

            use_search_client(InProcessSearchClient)
            config = WorkspaceConfig.load(env)
            workspace = SurrealWorkspace(config)
            from server.studio.documents import decode_conversation
            from server.studio.package_delivery import delivery_for
            from server.studio.source_location import selected_source_resolver

            # source_resolver (Claude Code · Opus 5.5 · 2026-11-16, task studioproc): adoption and the location repair
            # pin members to their real B2 key and version through Unity's file index, never a mount path.
            # format_registry (Claude Code · Opus 5.5 · 2026-11-21, task searchpkg): the package types Matt assigns are
            # the IDs of this module's format registry (registry/formats.yaml, in the image at /app/registry).
            app = create_app(config=config, workspace=workspace, scan_roots=configured_roots(env),
                             folder_readers=source_folder_readers(),
                             home_writer=home_writer(), volumes=volume_from_environment(env),
                             package_decoder=decode_conversation, source_resolver=selected_source_resolver(env),
                             package_delivery=lambda unit: delivery_for(workspace, unit),
                             format_registry=env.get("CS_FORMAT_REGISTRY_FILE") or FORMAT_REGISTRY,
                             search_reader=search_from_studio)
            from server.studio.placement import register_placement

            placement = register_placement(app, workspace, env)
            from server.studio.filesystem import register_filesystem

            register_filesystem(app, placement)
            from server.studio.file_browser import register_file_browser

            register_file_browser(app, env)
            # Approvals run as a Temporal workflow (S4, Claude Code · Opus 5.5 · 2026-11-16).
            from server.studio.approvals import register_proposal_workflow

            register_proposal_workflow(app, env)
            # Detections (the SMS folder proposal) run as Go workflows too (Claude Code · Opus 5.5 · 2026-11-20).
            from server.studio.detection import register_detection_workflow

            register_detection_workflow(app, env)
            # Matt's upload button: browser parts straight to B2, then ContainerStudioUploadPlaceWorkflow hashes and
            # places the batch as one package of his chosen type (Claude Code · Opus 5.5 · 2026-11-23, task upload).
            from server.studio.uploads import register_uploads

            register_uploads(app, workspace, env, format_registry=env.get("CS_FORMAT_REGISTRY_FILE") or FORMAT_REGISTRY)
            # The processing queue's 15-minute schedule: Matt's switch and run-now (Claude Code · Opus 5.5 ·
            # 2026-11-20, task queuebuild).
            from server.studio.queue import register_queue_schedule

            register_queue_schedule(app, env)
        except (ValueError, RuntimeError, ImportError) as exc:  # RuntimeError/ImportError: PLATFORM_API_URL unset or
            # the search module missing (InProcessSearchClient); the API keeps running and /api/studio says why.
            return cls._failed(f"Container Studio configuration is invalid: {exc}")
        target = f"{config.url} ({config.namespace}/{config.database})"
        app.state.database_error = f"Container Studio is connecting to its working database at {target}"
        return cls(app=app, workspace=workspace, target=target)

    @classmethod
    def _failed(cls, error: str) -> StudioMount:
        """Return a mount whose app is the 503 stand-in carrying ``error``."""
        log.warning("container studio mount unavailable: %s", error)
        return cls(app=unavailable_app(error), error=error)

    def start(self) -> None:
        """Start the background connect loop. No-op for a stand-in mount. Never blocks startup."""
        if self.workspace is not None and self._task is None:
            self._stopping = False
            self._task = asyncio.create_task(self._connect_loop(), name="container-studio-connect")

    async def _connect_loop(self) -> None:
        """Connect the kit's workspace, retrying with backoff; publish each failure as the kit's 503 reason."""
        from propria_containerkit.workspace import WorkspaceUnavailable

        attempt = 0
        while not self._stopping:
            try:
                await asyncio.to_thread(self.workspace.connect)
            except WorkspaceUnavailable as exc:
                delay = RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]
                self.app.state.database_error = (
                    f"Container Studio working database at {self.target} is unavailable: {exc} "
                    f"(retrying in {delay:.0f}s)"
                )
                log.warning("container studio connect failed: %s", exc)
                attempt += 1
                await asyncio.sleep(delay)
            else:
                self.app.state.database_error = None
                log.info("container studio connected to %s", self.target)
                return

    async def stop(self) -> None:
        """Stop the connect loop and close the workspace, bounded so shutdown never hangs on the database."""
        self._stopping = True
        self.revisions.close()
        idle, self._idle_context = self._idle_context, None
        if idle is not None:
            with suppress(Exception):
                await asyncio.wait_for(idle[0].__aexit__(None, None, None), timeout=10)
        client, self._vault_client = self._vault_client, None
        if client is not None:
            with suppress(Exception):
                await asyncio.wait_for(client.aclose(), timeout=10)
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await self._task
            self._task = None
        if self.workspace is not None:
            with suppress(Exception):
                await asyncio.wait_for(asyncio.to_thread(self.workspace.close), timeout=10)


def chain_lifespan(app: FastAPI, studio: StudioMount, hub: LiveHub,
                   stop_accept: Callable[[], Awaitable[None]] | None = None) -> None:
    """Wrap the app's existing lifespan so the studio connect loop and live hub start and stop with it.

    Inputs: the Platform API app, the studio mount, the live hub. Output: none. Side effects: replaces
    ``app.router.lifespan_context`` with one that runs the original first and then starts both background
    tasks; on shutdown they stop before the original exits.
    """
    original: Callable[[Any], AbstractAsyncContextManager[Any]] = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(target: Any) -> AsyncIterator[Any]:
        """Run the original lifespan, then start Container Studio and the live hub in the background."""
        async with original(target) as state:
            studio.start()
            hub.start()
            try:
                yield state
            finally:
                if stop_accept is not None:
                    await stop_accept()
                await hub.stop()
                await studio.stop()

    app.router.lifespan_context = lifespan
