"""Local-first Unit API for the TanStack React workspace and Propria consumers.

The browser NEVER connects to SurrealDB directly or receives DB credentials. The
backend is bound to loopback by default; remote publication needs an authenticated
reverse proxy. Actual platform upsert is intentionally staged, not fabricated.
"""
from __future__ import annotations

import json
import asyncio
import os
import io
import re
import zipfile
import yaml
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Mapping

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .engine import discover
from .storage import LocalStorage
from .manifest import package_manifest
from .workspace import WorkspaceConfig, SurrealWorkspace, WorkspaceUnavailable, UNIT_CONTRACT


class ScanRequest(BaseModel):
    root_id: str
    subpath: str = Field(default="", max_length=4096)
    provider: Literal["auto", "phone", "snapchat", "facebook", "google_takeout", "generic"] = "auto"
    inspect_zip: bool = False


class TriageRequest(BaseModel):
    package_ids: list[str] = Field(min_length=1, max_length=500)
    action: Literal["keep", "exclude", "review", "priority", "pending"]
    actor: str = Field(default="operator", min_length=1, max_length=80)
    reason: str = Field(default="", max_length=500)


def configured_roots(environ: Mapping[str, str] | None = None) -> dict[str, Path]:
    env = environ if environ is not None else os.environ
    raw = env.get("CS_SCAN_ROOTS_JSON") or "{}"
    try:
        obj = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError("CS_SCAN_ROOTS_JSON must contain an object of name to absolute folder") from exc
    if not isinstance(obj, dict):
        raise ValueError("CS_SCAN_ROOTS_JSON must be an object")
    roots: dict[str, Path] = {}
    for name, value in obj.items():
        if not isinstance(name, str) or not isinstance(value, str) or not name.strip():
            raise ValueError("Invalid scan root name/path")
        # A value ending in "/*" adds one root per immediate subfolder, named "<name>/<subfolder>", so a large
        # tree (vault/v1) can be scanned one export folder at a time (owner, 2026-11-04).
        expand = value.endswith("/*")
        path = Path(value[:-2] if expand else value).expanduser()
        if not path.is_absolute():
            raise ValueError("Scan roots must be absolute")
        path = path.resolve()
        if expand:
            if path.is_dir():
                for child in sorted(path.iterdir(), key=lambda item: item.name.lower()):
                    if child.is_dir():
                        roots[f"{name}/{child.name}"] = child.resolve()
        else:
            roots[name] = path
    return roots


def resolve_scoped(roots: Mapping[str, Path], root_id: str, subpath: str = "") -> tuple[str, str, Path]:
    """Resolve an authorized root plus a relative subpath to a folder, refusing anything outside the root.

    Input: the configured roots, a root ID and a POSIX-style relative subpath. A legacy root ID such as
    ``vault-v1/Facebook Data`` resolves as root ``vault-v1`` plus that subpath.
    Output: ``(root_id, normalized_subpath, absolute_path)``. Raises PermissionError for an unknown root,
    an absolute path, a ``..`` segment, or a path that resolves (through links) outside the root.
    """
    if root_id not in roots:
        head, _, rest = root_id.partition("/")
        if head in roots and rest:
            root_id, subpath = head, rest + ("/" + subpath if subpath else "")
        else:
            raise PermissionError("Source root not authorized")
    raw = (subpath or "").replace("\\", "/")
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw) or any(p == ".." for p in parts) or "\x00" in raw:
        raise PermissionError("Subpath must be relative and stay inside the root")
    base = roots[root_id]
    target = base.joinpath(*parts) if parts else base
    resolved = target.resolve()
    if resolved != base and not resolved.is_relative_to(base):
        raise PermissionError("Subpath resolves outside the authorized root")
    return root_id, "/".join(parts), resolved


def create_app(*, config: WorkspaceConfig | None = None, workspace: SurrealWorkspace | None = None,
               scan_roots: Mapping[str, str | Path] | None = None) -> FastAPI:
    config = config or WorkspaceConfig.load()
    ws = workspace or SurrealWorkspace(config)
    roots = {str(k): Path(v).expanduser().resolve() for k, v in (
        scan_roots.items() if scan_roots is not None else configured_roots().items())}
    # Scan roots must not include embedded workspace files: scans only catalog
    # source files, and backend writes may never land under original exports.
    if config.mode == "embedded":
        for label, folder in roots.items():
            dbpath = config.embedded_path
            if (dbpath == folder or dbpath.is_relative_to(folder) or folder.is_relative_to(dbpath)
                    or config.data_dir == folder or config.data_dir.is_relative_to(folder)):
                raise ValueError("Embedded workspace directory cannot be inside scanned source root: " + label)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            try:
                await asyncio.to_thread(ws.connect)
            except WorkspaceUnavailable as exc:
                app.state.database_error = str(exc)
            else:
                app.state.database_error = None
            yield
        finally:
            # Close on the owning bridge loop, including after request failures.
            await asyncio.to_thread(ws.close)

    app = FastAPI(title="Container Studio Unit API", version="0.3.2a1", lifespan=lifespan,
        description="Read-only source scans, local SurrealDB working catalog and explicit platform handoff.")

    app.state.protected_paths = [str(value) for value in roots.values()] + [str(config.data_dir)]
    if config.embedded_path is not None:
        app.state.protected_paths.append(str(config.embedded_path))

    def available() -> SurrealWorkspace:
        if getattr(app.state, "database_error", None):
            raise HTTPException(503, detail=app.state.database_error)
        return ws

    @app.get("/api/health")
    def health():
        error = getattr(app.state, "database_error", None)
        return {"status": "database_unavailable" if error else "ready", "version": "0.3.2a1",
            "unit_contract": UNIT_CONTRACT, "database": config.public(), "runtime": ws.runtime_status(), "error": error}

    @app.get("/api/settings")
    def settings():
        return {"database": config.public(), "runtime": ws.runtime_status(),
            "available": getattr(app.state, "database_error", None) is None,
            "security": {"browser_database_credentials": False, "source_files_read_only": True,
                "migration": "explicit_snapshot_export_import", "direct_platform_writes": False}}

    @app.get("/api/scan-roots")
    def scan_roots_list():
        return [{"id": key, "name": key, "exists": value.is_dir()}
                for key, value in sorted(roots.items())]

    @app.get("/api/tree")
    def tree(root: str, path: str = "", limit: int = Query(5000, ge=1, le=20000)):
        """List one folder inside an authorized root: its subfolders first, then its files.

        Inputs: ``root`` (a root ID from /api/scan-roots) and ``path`` (relative subpath, empty for the root).
        Output: ``{root, path, entries: [{name, path, kind, size}], truncated}``. Read-only; one directory
        read per call, so the UI expands the tree a folder at a time. Refuses paths outside the root.
        """
        try:
            root_id, sub, folder = resolve_scoped(roots, root, path)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        if not folder.is_dir():
            raise HTTPException(404, detail="Folder not found: " + (sub or root_id))
        entries = []
        with os.scandir(folder) as it:
            for entry in it:
                try:
                    is_dir = entry.is_dir(follow_symlinks=False)
                    size = None if is_dir else entry.stat(follow_symlinks=False).st_size
                except OSError:
                    is_dir, size = False, None
                entries.append({"name": entry.name, "path": f"{sub}/{entry.name}" if sub else entry.name,
                                "kind": "dir" if is_dir else "file", "size": size})
        entries.sort(key=lambda e: (e["kind"] != "dir", e["name"].lower()))
        return {"root": root_id, "path": sub, "entries": entries[:limit], "truncated": len(entries) > limit,
                "count": len(entries)}

    @app.post("/api/scans")
    def scan(request: ScanRequest):
        """Scan one authorized folder read-only, persist the result and return what it found.

        Input: ScanRequest. Output: counts, ``container_ids`` (open each with GET /api/containers/{id}/view)
        and ``scope_findings`` (findings that belong to no container, such as unassigned files).
        Side effect: writes cs_* rows in the working database; never touches source files.
        """
        try:
            root_id, sub, target = resolve_scoped(roots, request.root_id, request.subpath)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc) + "; configure CS_SCAN_ROOTS_JSON") from exc
        if not target.is_dir():
            raise HTTPException(404, detail="Source folder is unavailable: " + (sub or root_id))
        label = f"{root_id}/{sub}" if sub else root_id
        report = discover(LocalStorage(target), provider=request.provider, inspect_zip=request.inspect_zip)
        outcome = available().save_report(report, source_label=label)
        return {"containers": len(report.containers), "packages": len(report.packages),
            "unresolved": len(report.unresolved), "persisted": outcome, "source_files_modified": False,
            "source_label": label, "container_ids": [c.id for c in report.containers],
            "scope_findings": [{**row, "paths": row.get("paths", [])[:200]} for row in report.unresolved
                               if not row.get("container_id")]}

    @app.get("/api/containers")
    def containers(limit: int = Query(1000, ge=1, le=5000)):
        return available().list_containers(limit=limit)

    @app.get("/api/containers/{container_id}")
    def container_detail(container_id: str):
        item = available().get_container(container_id)
        if not item:
            raise HTTPException(404, detail="Unknown container")
        return item

    @app.get("/api/containers/{container_id}/view")
    def container_view(container_id: str):
        """Return a container with its packages and findings for the Discovery results and the detail page."""
        try:
            return available().container_view(container_id)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc

    @app.get("/api/packages")
    def packages(container_id: str | None = None, selection: str | None = None,
                 limit: int = Query(3000, ge=1, le=10000)):
        try:
            return available().list_packages(container_id=container_id, selection=selection, limit=limit)
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc

    @app.get("/api/packages/{package_id}")
    def package_detail(package_id: str):
        item = available().get_package(package_id)
        if not item:
            raise HTTPException(404, detail="Unknown package")
        return item

    @app.get("/api/packages/{package_id}/manifest")
    def manifest_preview(package_id: str):
        try:
            return available().package_manifest(package_id)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, detail=str(exc)) from exc

    @app.get("/api/packages/{package_id}/manifest.yaml")
    def manifest_yaml(package_id: str):
        try:
            payload = available().package_manifest(package_id, as_yaml=True)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, detail=str(exc)) from exc
        return Response(content=payload, media_type="text/yaml")

    @app.get("/api/containers/{container_id}/manifest")
    def container_manifest(container_id: str):
        try:
            return available().container_manifest(container_id)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc

    @app.get("/api/containers/{container_id}/sidecars.zip")
    def sidecar_bundle(container_id: str):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", container_id):
            raise HTTPException(400, detail="Invalid container ID")
        try:
            manifest = available().container_manifest(container_id)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc
        package_ids = manifest['package_ids']
        if len(package_ids) > 10000 or len(manifest['source_occurrences']) > 30000:
            raise HTTPException(413, detail="Bundle exceeds maximum synchronous export; use CLI")
        output = io.BytesIO()
        with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            archive.writestr(".propria/manifest.json", json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
            archive.writestr(".propria/container.yaml", yaml.safe_dump(manifest['container'],sort_keys=False,allow_unicode=True))
            for package_id in package_ids:
                if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", package_id):
                    raise HTTPException(400, detail="Unsafe package ID")
                data = available().package_manifest(package_id)
                folder = f".propria/packages/{package_id}/"
                archive.writestr(folder+"manifest.json", json.dumps(data,ensure_ascii=False,indent=2)+"\n")
                archive.writestr(folder+"package.yaml",yaml.safe_dump(data,sort_keys=False,allow_unicode=True))
            archive.writestr(".propria/inventory.jsonl", "".join(json.dumps(x,ensure_ascii=False)+"\n" for x in manifest['source_occurrences']))
        return Response(content=output.getvalue(),media_type="application/zip",
            headers={"Content-Disposition":f'attachment; filename="container-studio-{container_id}-sidecars.zip"'})

    @app.get("/api/roster")
    def roster():
        return available().roster()

    @app.get("/api/findings")
    def findings(limit: int = Query(2000, ge=1, le=10000)):
        return available().list_findings(limit=limit)

    @app.post("/api/triage")
    def triage(request: TriageRequest):
        try:
            return available().triage(request.package_ids, request.action, actor=request.actor, reason=request.reason)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc

    @app.get("/api/units/{container_id}/bundle")
    def unit_bundle(container_id: str, kept_only: bool = True):
        try:
            return available().unit_bundle(container_id, kept_only=kept_only)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc

    @app.post("/api/platform/stage/{container_id}")
    def stage(container_id: str):
        try:
            return available().stage_for_platform(container_id)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc

    @app.get("/api/platform/outbox")
    def outbox():
        return available().list_outbox()

    # In dev, use Vite at localhost:5173. In a packaged build, serve built
    # React app if available, with SPA fallback and no arbitrary source paths.
    ui_path = Path(__file__).resolve().parents[2] / "web" / "dist"
    if ui_path.is_dir():
        from fastapi.staticfiles import StaticFiles
        from fastapi.responses import FileResponse
        app.mount("/assets", StaticFiles(directory=ui_path / "assets"), name="assets")

        @app.get("/{path:path}")
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, detail="Unknown API route")
            return FileResponse(ui_path / "index.html")
    else:
        @app.get("/")
        def index_missing():
            return JSONResponse({"message": "Build the TanStack UI with cd web && npm install && npm run build",
                "api": "/docs", "database": config.public()})

    return app


app = create_app()
