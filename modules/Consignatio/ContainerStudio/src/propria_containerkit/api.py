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
from typing import Awaitable, Callable, Literal, Mapping

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, field_validator

from .engine import discover
from .storage import LocalStorage
from .manifest import package_manifest
from .workspace import WorkspaceConfig, SurrealWorkspace, WorkspaceUnavailable, UNIT_CONTRACT


class ScanRequest(BaseModel):
    root_id: str
    subpath: str = Field(default="", max_length=4096)
    provider: Literal["auto", "phone", "snapchat", "facebook", "google_takeout", "ai_chat", "sms_backup", "generic"] = "auto"
    inspect_zip: bool = False
    recursive: bool = True


class ReassembleRequest(BaseModel):
    root_id: str
    subpath: str = Field(default="", max_length=4096)
    provider: Literal["auto", "phone", "snapchat", "facebook", "google_takeout", "ai_chat", "sms_backup", "generic"] = "auto"


class SelectedAiChatRequest(BaseModel):
    """Explicit folder and exact original JSON members for manual AI detection."""
    model_config = {"extra": "forbid"}

    root_id: str = Field(min_length=1)
    subpath: str = Field(min_length=1, max_length=4096)
    selected_paths: list[str] = Field(min_length=1)

    @field_validator("selected_paths")
    @classmethod
    def validate_selected_paths(cls, value: list[str]) -> list[str]:
        """Reject ambiguous paths and duplicate ZIP or rendered representations."""
        from .manual_ai import selected_json_paths
        return selected_json_paths(value)


def superindex_prefixes(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Map scan root IDs to the Superindex key prefix that holds the same tree (CS_SUPERINDEX_PREFIXES_JSON)."""
    env = environ if environ is not None else os.environ
    try:
        obj = json.loads(env.get("CS_SUPERINDEX_PREFIXES_JSON") or "{}")
    except ValueError as exc:
        raise ValueError("CS_SUPERINDEX_PREFIXES_JSON must be an object of root ID to key prefix") from exc
    return {str(k): str(v).rstrip("/") + "/" for k, v in obj.items() if str(v).strip("/")}


def superindex_prefix(root_id: str, roots: Mapping[str, Path], prefixes: Mapping[str, str]) -> str | None:
    """Resolve a configured catalog prefix for an authorized root or its expanded child.

    Inputs: the requested root ID, resolved authorized mount roots and configured key prefixes.
    Output: its exact prefix, or the nearest parent's prefix plus the matching relative folder;
    None means no authorized mapping. Read-only. Use after resolve_scoped for folder scans.
    Child inheritance requires both root-ID ancestry and matching mount paths, so an unrelated
    root or a differently mounted alias cannot gain catalog access by sharing a name prefix.
    """
    from .preview import prefix_base

    if root_id in prefixes and prefix_base(roots, root_id) is not None:
        return prefixes[root_id]
    if root_id not in roots:
        return None
    for parent_id in sorted(prefixes, key=len, reverse=True):
        if not root_id.startswith(parent_id + "/"):
            continue
        relative = root_id[len(parent_id) + 1:]
        parts = relative.split("/")
        if any(part in ("", ".", "..") or "\\" in part or ":" in part for part in parts):
            continue
        base = prefix_base(roots, parent_id)
        if base is None:
            continue
        expected = base.joinpath(*parts).resolve()
        if expected == roots[root_id] and expected.is_relative_to(base):
            return prefixes[parent_id] + relative + "/"
    return None


def location_identity(root_id: str, sub: str, *, recursive: bool = True) -> str:
    """Name a scanned folder by its place in the vault, the same whether it is read from the mount or the Superindex.

    Container and package IDs derive from this, so a catalog scan and a byte scan of one export
    land on one container instead of two (propria-5c, 2026-11-04).
    """
    return f"vault:{root_id}/{sub}".rstrip("/") + ("" if recursive else "#top-level-files")


def takeout_sets_bucket_wide(report, catalog, scope_prefix: str) -> list[dict]:
    """For each Takeout export in a report, find every part of its set across the bucket and list what is missing.

    Inputs: a discovery report, a SuperindexCatalog and the scanned key prefix. Output: one ``takeout_set``
    finding per export (parts in this folder, parts elsewhere with their keys, highest part number anywhere,
    missing part names, suspect tiny parts), attached to its container. The sets are read from the members'
    file names (``takeout-<stamp>-<job>-<NNN>``). Read-only. Parts found elsewhere stay candidates: names
    match, bytes are not compared; POST /api/takeout/sets/propose builds the whole set as one container.
    """
    from pathlib import PurePosixPath
    from .grouping import takeout_part
    from .takeout_sets import SUSPECT_PART_BYTES, part_name, set_key
    out = []
    for c in report.containers:
        sets: dict[tuple[str, str], dict[int, str]] = {}
        for path in c.members:
            hit = takeout_part(PurePosixPath(path).name)
            if hit:
                sets.setdefault((hit[0], hit[1]), {})[hit[2]] = path
        for (stem, series), here in sorted(sets.items()):
            elsewhere: dict[int, list[str]] = {}
            suspect: list[str] = []
            for row in catalog.find_name_prefix(f"takeout-{set_key(stem, series)}-", limit=5000):
                hit = takeout_part(row["key"].rsplit("/", 1)[-1])
                if not hit or hit[0] != stem or hit[1] != series:
                    continue
                if row.get("size") is not None and row["size"] < SUSPECT_PART_BYTES:
                    suspect.append(row["key"])
                if not row["key"].startswith(scope_prefix):
                    elsewhere.setdefault(hit[2], []).append(row["key"])
            top = max([*here, *elsewhere] or [0])
            missing = [n for n in range(1, top + 1) if n not in here and n not in elsewhere]
            out.append({"code": "takeout_set", "container_id": c.id, "stem": stem, "job": series,
                        "set": set_key(stem, series),
                        "parts_here": len(here), "parts_elsewhere": sum(len(v) for v in elsewhere.values()),
                        "highest_part": top, "missing_parts": [part_name(stem, series, n) for n in missing],
                        "suspect_parts": suspect,
                        "paths": [f"part {n:03d}: {k}" for n, keys in sorted(elsewhere.items()) for k in keys]
                                 + [f"part {n:03d}: not found anywhere in the bucket" for n in missing],
                        "detail": f"{len(here)} parts in this folder, {len(elsewhere)} more part numbers elsewhere "
                                  f"in the bucket, {len(missing)} of {top} not found anywhere (Superindex listing)"
                                  + (f", {len(suspect)} under {SUSPECT_PART_BYTES} bytes" if suspect else "")})
    return out


def superindex_dsn(environ: Mapping[str, str] | None = None) -> str:
    """Return the read-only Superindex DSN from CS_SUPERINDEX_DSN, or from the file CS_SUPERINDEX_DSN_FILE names."""
    env = environ if environ is not None else os.environ
    dsn = env.get("CS_SUPERINDEX_DSN", "").strip()
    path = env.get("CS_SUPERINDEX_DSN_FILE", "").strip()
    if not dsn and path:
        try:
            dsn = Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            dsn = ""
    return dsn


class TakeoutSetRequest(BaseModel):
    """Propose one Google Takeout part set (``<stamp>-<job>``) as one container, from the whole vault."""
    root_id: str = Field(default="vault-v1", min_length=1, max_length=200)
    set: str = Field(pattern=r"^\d{8}T\d{6}Z(?:-\d+)?$")


class SmsSetRequest(BaseModel):
    """Propose one person's SMS Backup & Restore container (sms_sets.py), from the whole root."""
    root_id: str = Field(default="vault-v1", min_length=1, max_length=200)
    person: str = Field(min_length=1, max_length=300)


class TriageRequest(BaseModel):
    package_ids: list[str] = Field(min_length=1, max_length=500)
    action: Literal["keep", "exclude", "review", "priority", "pending"]
    actor: str = Field(default="operator", min_length=1, max_length=80)
    reason: str = Field(default="", max_length=500)


def configured_roots(environ: Mapping[str, str] | None = None) -> dict[str, Path]:
    """Resolve configured source mounts, retaining wildcard bases and safe child aliases.

    Input: CS_SCAN_ROOTS_JSON from the supplied environment or process environment.
    Output: authorized root IDs and absolute resolved paths. Reads directory names only;
    writes nothing. A wildcard base supports loose-file browsing while child aliases keep
    existing deep links valid. Links outside that configured base are never authorized.
    """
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
        # Wildcard child aliases preserve existing deep links; the base also exposes loose
        # files (Sources workflow plan, owner 2026-11-05).
        expand = value.endswith("/*")
        path = Path(value[:-2] if expand else value).expanduser()
        if not path.is_absolute():
            raise ValueError("Scan roots must be absolute")
        path = path.resolve()
        roots[name] = path
        if expand:
            if path.is_dir():
                for child in sorted(path.iterdir(), key=lambda item: item.name.lower()):
                    resolved_child = child.resolve()
                    if child.is_dir() and resolved_child.is_relative_to(path):
                        roots[f"{name}/{child.name}"] = resolved_child
    return roots


def visible_scan_roots(roots: Mapping[str, Path]) -> dict[str, Path]:
    """Return nonredundant browser roots without changing authorization or legacy aliases.

    Input: resolved authorized roots. Output: roots with descendant aliases omitted only
    when the same named location is reachable through a listed parent mount. No I/O or
    mutations; separately configured mounts at different locations remain visible.
    """
    return {
        root_id: path for root_id, path in roots.items()
        if not any(
            root_id.startswith(parent_id + "/")
            and parent_path.joinpath(*root_id[len(parent_id) + 1:].split("/")) == path
            and path.is_relative_to(parent_path)
            for parent_id, parent_path in roots.items() if parent_id != root_id
        )
    }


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


_TREE_CACHE: dict[tuple[str, str], tuple[float, list[dict]]] = {}
_TREE_TTL = 300.0


def list_folder(folder: Path, sub: str, *, workers: int = 32) -> list[dict]:
    """List one folder (folders first, then files) with sizes, statting entries in parallel.

    The B2 FUSE mount answers each stat with a round trip (about 70 ms) and does not report entry types
    in its directory listing, so 1,354 entries at the vault root took 99 s one at a time (live, 2026-11-04).
    Results are cached for five minutes per folder and root-relative subpath, because legacy
    child-root aliases and their parent root need different entry paths for the same folder. Read-only.
    """
    import time
    from concurrent.futures import ThreadPoolExecutor
    import stat as statmod
    key = (str(folder), sub)
    hit = _TREE_CACHE.get(key)
    if hit and time.monotonic() - hit[0] < _TREE_TTL:
        return hit[1]
    names = os.listdir(folder)

    def one(name: str) -> dict:
        try:
            st = os.lstat(folder / name)
            is_dir, size = statmod.S_ISDIR(st.st_mode), (None if statmod.S_ISDIR(st.st_mode) else st.st_size)
        except OSError:
            is_dir, size = False, None
        return {"name": name, "path": f"{sub}/{name}" if sub else name, "kind": "dir" if is_dir else "file", "size": size}

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(names) or 1))) as pool:
        entries = list(pool.map(one, names))
    entries.sort(key=lambda e: (e["kind"] != "dir", e["name"].lower()))
    if len(_TREE_CACHE) > 2000:
        _TREE_CACHE.clear()
    _TREE_CACHE[key] = (time.monotonic(), entries)
    return entries


def _warm(folder: Path) -> None:
    """Fill the tree cache for one root in the background; failures are left for the request to report."""
    try:
        if folder.is_dir():
            list_folder(folder, "")
    except OSError:
        pass


def create_app(*, config: WorkspaceConfig | None = None, workspace: SurrealWorkspace | None = None,
               scan_roots: Mapping[str, str | Path] | None = None,
               accept: Callable[[dict, str, str, str], Awaitable[dict]] | None = None,
               accept_status: Callable[[str], Awaitable[dict]] | None = None,
               home_writer=None, volumes=None, package_decoder=None) -> FastAPI:
    """Build the Container Studio Unit API.

    Inputs: workspace config, an optional workspace instance, scan roots, and ``accept``: the host platform's
    in-process Accept (bundle, bundle_hash, outbox_id, subject) -> receipt dict. The Probata Platform API passes
    its AcceptService.import_bundle (plan C4, D9); the standalone desktop build passes none and publishes over
    HTTP with PlatformPublisher. Optional accept_status reads the host's durable execution state.
    ``package_decoder`` is the host's AI-conversation decoder for ``/api/documents/packages/{id}/turns`` (the
    Platform API passes Probata's ``decode_native_conversations`` wrapper; None answers 501 there).
    Output: the FastAPI app. Side effects: none until the lifespan connects.
    """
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
            for folder in roots.values():
                # Warm each root's listing so the Discovery tree opens without waiting on the mount.
                asyncio.get_running_loop().run_in_executor(None, _warm, folder)
            yield
        finally:
            # Close on the owning bridge loop, including after request failures.
            await asyncio.to_thread(ws.close)

    app = FastAPI(title="Container Studio Unit API", version="0.3.2a1", lifespan=lifespan,
        description="Read-only source scans, local SurrealDB working catalog and explicit platform handoff.")

    from .vault_preview import vault_preview_router
    app.include_router(vault_preview_router(roots))

    app.state.protected_paths = [str(value) for value in roots.values()] + [str(config.data_dir)]
    if config.embedded_path is not None:
        app.state.protected_paths.append(str(config.embedded_path))

    def available() -> SurrealWorkspace:
        if getattr(app.state, "database_error", None):
            raise HTTPException(503, detail=app.state.database_error)
        return ws

    from .membership_api import membership_router
    app.include_router(membership_router(available, config, roots, home_writer, volumes))

    # Container and package documents (shape C), read nested; the same builder serves the Platform API's /v1/studio.
    # Byline: Claude Code · Opus 5.5 · 2026-11-11.
    from .documents_api import documents_router
    app.include_router(documents_router(available, operation_prefix="studio", roots=roots,
                                        prefixes=superindex_prefixes, decoder=package_decoder), prefix="/api")

    @app.get("/api/health")
    def health():
        """Report readiness from a real authenticated read, not from the connect-time flag.

        Reads the ``cs_meta:schema`` row. A failed read (for example a session the server signed out and the
        one re-sign-in could not restore) returns 503 ``database_unreadable`` so monitors see the fault.
        """
        error = getattr(app.state, "database_error", None)
        status = "database_unavailable" if error else "ready"
        if not error:
            try:
                ws._read("cs_meta", "schema")
            except Exception as exc:  # any failed read means reads are broken
                error, status = f"{type(exc).__name__}: {exc}", "database_unreadable"
        body = {"status": status, "version": "0.3.2a1", "unit_contract": UNIT_CONTRACT,
            "database": config.public(), "runtime": ws.runtime_status(), "error": error}
        return JSONResponse(body, status_code=200 if status == "ready" else 503)

    @app.get("/api/settings")
    def settings():
        return {"database": config.public(), "runtime": ws.runtime_status(),
            "available": getattr(app.state, "database_error", None) is None,
            "security": {"browser_database_credentials": False, "source_files_read_only": True,
                "migration": "explicit_snapshot_export_import", "direct_platform_writes": False}}

    @app.get("/api/scan-roots")
    def scan_roots_list():
        """List authorized browser mount choices once, with current availability.

        No inputs. Returns root IDs, names and exists flags without database access or
        source writes. Redundant child aliases stay authorized for existing deep links.
        """
        return [{"id": key, "name": key, "exists": value.is_dir()}
                for key, value in sorted(visible_scan_roots(roots).items())]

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
        entries = list_folder(folder, sub)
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
        label = (f"{root_id}/{sub}" if sub else root_id) + ("" if request.recursive else " (files directly here)")
        report = discover(LocalStorage(target, recursive=request.recursive), provider=request.provider,
                          inspect_zip=request.inspect_zip,
                          source_id=location_identity(root_id, sub, recursive=request.recursive))
        outcome = available().save_report(report, source_label=label)
        return {"containers": len(report.containers), "packages": len(report.packages),
            "unresolved": len(report.unresolved), "persisted": outcome, "source_files_modified": False,
            "source_label": label, "container_ids": [c.id for c in report.containers],
            "scope_findings": [{**row, "paths": row.get("paths", [])[:200]} for row in report.unresolved
                               if not row.get("container_id")]}

    @app.get("/api/superindex")
    def superindex_status():
        """Say whether catalog-first discovery is configured: a Superindex DSN and a key prefix per root."""
        prefixes = superindex_prefixes()
        return {"configured": bool(superindex_dsn()) and bool(prefixes), "prefixes": prefixes}

    def takeout_catalog(root_id: str):
        """The Superindex reader for a root's prefix and the mount folder that prefix maps to."""
        from .catalog import SuperindexCatalog
        from .preview import prefix_base
        dsn = superindex_dsn()
        if not dsn:
            raise HTTPException(503, detail="Takeout part sets need the Superindex: set CS_SUPERINDEX_DSN or "
                                            "CS_SUPERINDEX_DSN_FILE (a read-only si login)")
        prefix = superindex_prefix(root_id, roots, superindex_prefixes())
        if not prefix:
            raise HTTPException(409, detail=f"No Superindex prefix configured for root {root_id} (CS_SUPERINDEX_PREFIXES_JSON)")
        base = prefix_base(roots, root_id)
        if base is None:
            raise HTTPException(409, detail=f"No scan root on the vault mount matches {root_id} (CS_SCAN_ROOTS_JSON)")
        return SuperindexCatalog(dsn=dsn, key_prefix=prefix), prefix, base

    @app.get("/api/takeout/sets")
    def takeout_sets(root_id: str = Query("vault-v1", min_length=1, max_length=200)):
        """Every Google Takeout part set under a root, from the Superindex alone (no bytes read, nothing written).

        Output: per set (``<stamp>-<job>``): parts present, highest part, missing part names, suspect tiny parts,
        extra copies, the folders its parts sit in and its size. The owner picks a set to propose next.
        """
        from .takeout_sets import takeout_census
        catalog, prefix, _ = takeout_catalog(root_id)
        census = takeout_census(catalog.takeout_parts(), key_prefix=prefix)
        return {"root_id": root_id, "prefix": prefix, "count": len(census),
                "parts": sum(entry["parts"] for entry in census),
                "bytes": sum(entry["bytes"] for entry in census),
                "sets": [{k: v for k, v in entry.items() if k != "keys"} for entry in census]}

    @app.post("/api/takeout/sets/propose")
    def takeout_set_propose(request: TakeoutSetRequest):
        """Build one Takeout set as one container: every part from every folder, services as packages.

        Runs the owner's grouping and Takeout detector over the set's Superindex rows; only each part's ZIP
        central directory and export index are read from the read-only vault mount. The container ID is the
        same whichever time the set is proposed. Side effect: writes cs_* rows; never moves or changes a source.
        Nothing is accepted: the owner confirms account, parts and gaps first (bulk-intake requirement 7).
        """
        from .takeout_sets import propose_takeout_set
        catalog, prefix, base = takeout_catalog(request.root_id)

        def opener(rel: str):
            path = base.joinpath(*rel.split("/")).resolve()
            if path != base and not path.is_relative_to(base):
                raise PermissionError("Catalog path leaves the vault mount: " + rel)
            return open(path, "rb")

        try:
            report, stats = propose_takeout_set(
                catalog.takeout_parts(), set_name=request.set, key_prefix=prefix, bucket=catalog.bucket,
                opener=opener, lookup=catalog.find_name,
                identity=location_identity(request.root_id, "") + "#takeout-sets")
        except KeyError as exc:
            raise HTTPException(404, detail=f"No Takeout part named takeout-{request.set}-NNN under {prefix}") from exc
        label = f"si:{request.root_id} Takeout {request.set}"
        outcome = available().save_report(report, source_label=label)
        return {"containers": len(report.containers), "packages": len(report.packages),
                "unresolved": len(report.unresolved), "persisted": outcome, "source_files_modified": False,
                "source_label": label, "container_ids": [c.id for c in report.containers], "stats": stats}

    def vault_opener(base: Path):
        """An opener for a path relative to a root's mount folder that refuses to leave it."""
        def opener(rel: str):
            path = base.joinpath(*rel.split("/")).resolve()
            if path != base and not path.is_relative_to(base):
                raise PermissionError("Catalog path leaves the vault mount: " + rel)
            return open(path, "rb")
        return opener

    sms_jobs: dict[str, dict] = {}
    sms_reads: dict[tuple, dict] = {}  # each backup's own fields, read once per process (key, size, sha1, version)
    sms_census_runs: dict[str, dict] = {}

    @app.get("/api/sms/sets")
    def sms_sets(response: Response, root_id: str = Query("vault-v1", min_length=1, max_length=200)):
        """Every SMS Backup & Restore file under a root grouped by person, with each file's owner and how it was found.

        The file list comes from the Superindex; each backup's owner is read from its own fields on the read-only
        vault mount (at most 16 MB of an sms backup, the whole of a calls backup), once per process. When every file
        is already read the answer is immediate; otherwise the reading runs in the background and this returns 202
        with ``state: running`` (call again). Nothing is written. Owner decision 2026-11-05 22:21 EST.
        """
        import threading
        from .sms_sets import NAME, census
        catalog, prefix, base = takeout_catalog(root_id)
        rows = catalog.sms_backups()
        pending = [r for r in rows if ".derived/" not in r["key"] and NAME.match(r["key"].rsplit("/", 1)[-1])
                   and (r["key"], r.get("size"), r.get("sha1"), r.get("object_version_id")) not in sms_reads]
        run = sms_census_runs.get(root_id)
        if pending:
            if not run or run.get("state") != "running":
                run = sms_census_runs[root_id] = {"state": "running", "to_read": len(pending)}

                def warm():
                    try:
                        census(rows, key_prefix=prefix, opener=vault_opener(base), reads=sms_reads)
                        run.update(state="finished")
                    except Exception as exc:  # noqa: BLE001 - reported on the next call
                        run.update(state="failed", error=f"{type(exc).__name__}: {exc}")

                threading.Thread(target=warm, name="sms-census-" + root_id, daemon=True).start()
            response.status_code = 202
            return {"root_id": root_id, "prefix": prefix, "state": run["state"], "to_read": len(pending),
                    "error": run.get("error")}
        result = census(rows, key_prefix=prefix, opener=vault_opener(base), reads=sms_reads)
        return {"root_id": root_id, "prefix": prefix, "state": "ready", "files": len(result["files"]),
                "people": sorted(result["people"].values(), key=lambda p: -p["bytes"]), "backups": result["files"]}

    @app.post("/api/sms/sets/propose", status_code=202)
    def sms_set_propose(request: SmsSetRequest):
        """Build one person's SMS Backup & Restore container in the background: every backup of theirs from every folder.

        Starts a job and returns its ID; GET /api/sms/sets/jobs/{id} reports it. The job reads the census again, then
        the SMS Backup detector streams each of the person's backups once (tens of GB can take many minutes). One
        package per backup file, counterparts listed in its stats. Side effect: writes cs_* rows; never moves a source.
        The container ID is the same each time the person is proposed. Jobs live in this process only.
        """
        import threading
        import uuid
        from datetime import datetime, timezone
        from .sms_sets import census, propose_person
        catalog, prefix, base = takeout_catalog(request.root_id)
        job_id = uuid.uuid4().hex[:16]
        job = sms_jobs[job_id] = {"id": job_id, "person": request.person, "root_id": request.root_id,
                                  "state": "running", "started_at": datetime.now(timezone.utc).isoformat()}

        def run():
            try:
                rows = catalog.sms_backups()
                result = census(rows, key_prefix=prefix, opener=vault_opener(base), reads=sms_reads)
                report, stats = propose_person(rows, result, person=request.person, key_prefix=prefix,
                                               bucket=catalog.bucket, opener=vault_opener(base),
                                               identity=location_identity(request.root_id, "") + "#sms-sets")
                label = f"si:{request.root_id} SMS Backup & Restore {request.person}"
                outcome = available().save_report(report, source_label=label)
                job.update(state="finished", persisted=outcome, source_label=label, stats=stats,
                           containers=len(report.containers), packages=len(report.packages),
                           unresolved=len(report.unresolved), container_ids=[c.id for c in report.containers])
            except KeyError:
                job.update(state="failed", error=f"No SMS Backup & Restore files for {request.person!r} under {prefix}")
            except Exception as exc:  # the job reports every failure; nothing is half-written silently
                job.update(state="failed", error=f"{type(exc).__name__}: {exc}")

        threading.Thread(target=run, name="sms-set-" + job_id, daemon=True).start()
        return job

    @app.get("/api/sms/sets/jobs/{job_id}")
    def sms_set_job(job_id: str):
        """The state of one SMS set proposal job (running, finished with its container, or failed with the reason)."""
        if job_id not in sms_jobs:
            raise HTTPException(404, detail="No such SMS set job in this process (jobs end with a restart)")
        return sms_jobs[job_id]

    @app.post("/api/reassemble")
    def reassemble_scope(request: ReassembleRequest):
        """Catalog-first discovery of one folder from the Superindex, with bucket-wide reassembly (plan C2).

        Input: root ID, subpath and provider. The folder's listing, sizes, pinned B2 versions and SHA-1
        come from si.si_catalog_current; bytes are read only for the indexes a detector opens, from the
        read-only vault mount. Every file a container's own index expects but the folder lacks is looked
        up across the whole bucket: a hit becomes a found_elsewhere_candidate finding, a miss an
        expected_not_found finding. Output: the same shape as POST /api/scans plus ``stats``.
        Side effect: writes cs_* rows; never moves or changes a source. Pick it over /api/scans when
        the folder is in the Superindex and split containers should be reassembled.
        """
        from .catalog import CatalogQuery, SuperindexCatalog
        from .reassembly import reassemble
        dsn = superindex_dsn()
        if not dsn:
            raise HTTPException(503, detail="Catalog-first discovery needs CS_SUPERINDEX_DSN or CS_SUPERINDEX_DSN_FILE "
                                            "(a read-only si login)")
        try:
            root_id, sub, folder = resolve_scoped(roots, request.root_id, request.subpath)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        base = superindex_prefix(root_id, roots, superindex_prefixes())
        if not base:
            raise HTTPException(409, detail=f"No Superindex prefix configured for root {root_id} (CS_SUPERINDEX_PREFIXES_JSON)")
        prefix = base + (sub + "/" if sub else "")
        catalog = SuperindexCatalog(dsn=dsn, key_prefix=prefix)
        rows = list(catalog.scan(CatalogQuery(limit=2_000_000)))
        if not rows:
            raise HTTPException(404, detail="The Superindex lists no objects under " + prefix)

        def opener(rel: str):
            path = (folder / rel).resolve()
            if not path.is_relative_to(folder):
                raise PermissionError("Catalog path leaves the scanned folder: " + rel)
            return open(path, "rb")

        label = f"{root_id}/{sub}" if sub else root_id
        report, stats = reassemble(rows, opener=opener, lookup=catalog.find_name, scope=prefix,
                                   provider=request.provider, identity=location_identity(root_id, sub),
                                   root_name=(sub or str(folder)).rstrip("/").rpartition("/")[2])
        report.unresolved.extend(takeout_sets_bucket_wide(report, catalog, prefix))
        for rel in report.relationships:
            if rel.get("type") == "FOUND_ELSEWHERE_CANDIDATE":
                report.unresolved.append({"code": "found_elsewhere_candidate", "container_id": rel.get("container_id"),
                    "name": rel.get("name"), "expected_by": rel.get("expected_by"), "candidates": rel.get("candidates"),
                    "detail": rel.get("basis")})
        outcome = available().save_report(report, source_label="si:" + label)
        return {"containers": len(report.containers), "packages": len(report.packages),
            "unresolved": len(report.unresolved), "persisted": outcome, "source_files_modified": False,
            "source_label": "si:" + label, "container_ids": [c.id for c in report.containers], "stats": stats,
            "scope_findings": [{**row, "paths": row.get("paths", [])[:200]} for row in report.unresolved
                               if not row.get("container_id")]}

    @app.post("/api/reassemble/ai-chat")
    def reassemble_selected_ai_scope(request: SelectedAiChatRequest):
        """Manually detect selected native ChatGPT JSON exports in one intact catalog folder.

        Inputs: root_id, nonempty subpath, selected_paths relative to that folder.
        Output: discovery counts, container IDs, selected paths and record counts.
        Side effect: save_report writes through this backend's existing workspace only;
        source files stay untouched. The full folder inventory, original ZIPs and other
        representations remain in the container, but only selected JSON produces packages.
        Use normal triage, stage and outbox routes afterward. Automatic detectors are unchanged.
        Any invalid selection or incomplete detection fails before workspace persistence.
        """
        from .catalog import CatalogQuery, SuperindexCatalog
        from .manual_ai import reassemble_selected_ai_chat
        from .paths import safe_key
        from .reader import ReadLimit

        workspace = available()
        try:
            root_id, sub, folder = resolve_scoped(roots, request.root_id, request.subpath)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        if not sub:
            raise HTTPException(422, detail="Choose one export folder, not the entire scan root")
        dsn = superindex_dsn()
        if not dsn:
            raise HTTPException(503, detail="Catalog-first discovery needs CS_SUPERINDEX_DSN "
                                "or CS_SUPERINDEX_DSN_FILE (a read-only si login)")
        base = superindex_prefix(root_id, roots, superindex_prefixes())
        if not base:
            raise HTTPException(409, detail="No Superindex prefix configured for root " + root_id)
        prefix = base + sub + "/"
        catalog = SuperindexCatalog(dsn=dsn, key_prefix=prefix)
        rows = list(catalog.scan(CatalogQuery(limit=2_000_001)))
        if not rows:
            raise HTTPException(404, detail="The Superindex lists no objects under " + prefix)
        if len(rows) > 2_000_000:
            raise HTTPException(422, detail="Select a narrower export folder; catalog scope is incomplete")

        def opener(rel: str):
            """Open only an exact selected catalog member inside the authorized export folder."""
            safe_key(rel)
            if rel not in request.selected_paths:
                raise PermissionError("Source is not selected: " + rel)
            path = (folder / rel).resolve()
            if not path.is_relative_to(folder):
                raise PermissionError("Catalog path leaves the selected export folder: " + rel)
            return open(path, "rb")

        try:
            report, stats = reassemble_selected_ai_chat(
                rows, selected_paths=request.selected_paths, opener=opener,
                identity=location_identity(root_id, sub), root_name=folder.name, scope=prefix,
            )
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (OSError, ValueError, ReadLimit) as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        label = "si:" + root_id + "/" + sub
        outcome = workspace.save_report(report, source_label=label)
        return {
            "containers": len(report.containers), "packages": len(report.packages),
            "unresolved": len(report.unresolved), "persisted": outcome,
            "source_files_modified": False, "source_label": label,
            "container_ids": [container.id for container in report.containers],
            "stats": stats, "scope_findings": [],
        }

    @app.get("/api/containers")
    def containers(limit: int = Query(1000, ge=1, le=5000)):
        """List the containers a person created. Detector output is never listed here.

        A container exists only when a person creates one (``POST /api/containers``); a detector's rows are
        candidates, not containers (owner, 2026-11-09). Output: the ``cs_container`` rows whose ``record_kind``
        is ``working``; with none created the answer is ``[]``. Read-only. Pick ``/api/listing/containers`` for
        the same list with package and file counts.
        """
        return available().list_created_containers(limit=limit)

    def _created_or_404(container_id: str) -> dict:
        """Read one created container, or answer 404 for an unknown id or a detector row (a candidate)."""
        item = available().get_created_container(container_id)
        if not item:
            raise HTTPException(404, detail="Unknown container")
        return item

    @app.get("/api/containers/{container_id}")
    def container_detail(container_id: str):
        """Return one created container's row; 404 when it is unknown or only a detector found it."""
        return _created_or_404(container_id)

    @app.get("/api/containers/{container_id}/view")
    def container_view(container_id: str):
        """Return a created container with its packages and findings for the Workspace and the detail page.

        404 when the id is unknown or names a detector row (a candidate, not a container). Read-only.
        """
        _created_or_404(container_id)
        try:
            return available().container_view(container_id)
        except KeyError as exc:
            raise HTTPException(404, detail=exc.args[0] if exc.args else "Unknown container") from exc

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

    def _package_or_404(package_id: str) -> dict:
        item = available().get_package(package_id)
        if not item:
            raise HTTPException(404, detail="This package no longer exists (merged or removed)")
        return item

    @app.get("/api/packages/{package_id}/tree")
    def package_tree_route(package_id: str):
        """List a package's files as they sit in its container, ZIP entries included (kind, size, B2 version).

        Read-only: stats and ZIP central-directory reads through the vault mount; nothing is copied.
        Pick it to show the package view's file tree; /preview and /raw take its member and entry.
        """
        from .preview import package_tree
        return package_tree(_package_or_404(package_id), roots, superindex_prefixes())

    @app.get("/api/packages/{package_id}/preview")
    def package_preview(package_id: str, path: str, entry: str = "", page: int = Query(1, ge=1, le=100000)):
        """Return one page of a text-like package file (text, markdown, JSON, CSV, HTML source).

        Inputs: ``path`` (a package member), optional ``entry`` (a file inside that member ZIP) and
        ``page``. Refuses anything that is not a member of the package or that resolves outside the
        authorized roots. Streams from the read-only mount; nothing is written to server disk.
        """
        from .preview import preview_text
        try:
            return preview_text(_package_or_404(package_id), path, entry, page, roots, superindex_prefixes())
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc

    @app.get("/api/packages/{package_id}/raw")
    def package_raw(package_id: str, path: str, entry: str = ""):
        """Stream one package file or one ZIP entry for the preview pane (images, PDF, audio, video).

        Plain files are served with HTTP range support straight from the read-only mount; a ZIP entry is
        streamed from its archive. Over the preview cap it answers 413 'Too large to preview, N MB'.
        Same membership and containment checks as /preview.
        """
        from fastapi.responses import FileResponse, StreamingResponse
        from .preview import preview_raw
        try:
            local, stream, media, size = preview_raw(_package_or_404(package_id), path, entry, roots,
                                                     superindex_prefixes())
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc
        headers = {"Content-Security-Policy": "default-src 'none'; img-src 'self' data:; media-src 'self'; style-src 'unsafe-inline'; sandbox",
                   "X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"}
        if local is not None:
            return FileResponse(local, media_type=media, headers=headers, content_disposition_type="inline")
        return StreamingResponse(stream, media_type=media,
                                 headers={**headers, **({"Content-Length": str(size)} if size is not None else {})})

    def _container_files_or_404(container_id: str) -> dict:
        try:
            return available().container_files(container_id)
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc

    @app.get("/api/containers/{container_id}/tree")
    def container_tree_route(container_id: str):
        """List every file of a container as it sits, archive entries included, including files no package claims.

        Read-only: stats, ZIP central directories and TAR headers through the vault mount. The container view's
        file tree; /api/containers/{id}/preview and /raw take its member and entry (owner request 2026-11-04).
        """
        from .preview import unit_tree
        return unit_tree(_container_files_or_404(container_id), roots, superindex_prefixes())

    @app.get("/api/containers/{container_id}/preview")
    def container_preview(container_id: str, path: str, entry: str = "", page: int = Query(1, ge=1, le=100000)):
        """Preview one container file: a page of text, or a table, email, SQLite or DOCX view (see handlers.py).

        Same checks as the package preview: the file must belong to the container (or be an entry in one of its
        archives) and resolve under an authorized root. Nothing is written to server disk.
        """
        from .preview import preview_text
        try:
            return preview_text(_container_files_or_404(container_id), path, entry, page, roots, superindex_prefixes())
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc

    @app.get("/api/containers/{container_id}/raw")
    def container_raw(container_id: str, path: str, entry: str = ""):
        """Stream one container file or archive entry for the preview pane (images, PDF, audio, video).

        Plain files are served with range support from the read-only mount; an archive entry is streamed. Over the
        preview cap it answers 413. Same membership and containment checks as /preview.
        """
        from fastapi.responses import FileResponse, StreamingResponse
        from .preview import preview_raw
        try:
            local, stream, media, size = preview_raw(_container_files_or_404(container_id), path, entry, roots,
                                                     superindex_prefixes())
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc
        headers = {"Content-Security-Policy": "default-src 'none'; img-src 'self' data:; media-src 'self'; style-src 'unsafe-inline'; sandbox",
                   "X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"}
        if local is not None:
            return FileResponse(local, media_type=media, headers=headers, content_disposition_type="inline")
        if size is not None:
            headers["Content-Length"] = str(size)
        return StreamingResponse(stream, media_type=media, headers=headers)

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

    @app.get("/api/platform/outbox/{outbox_id}")
    async def outbox_status(outbox_id: str):
        """Read one staged item's status and reconcile a completed platform receipt.

        Input: a Studio outbox ID. Output: staged, submitted, failed with detail, or accepted with receipt.
        Effects: an idempotent acknowledgement when Temporal returns a verified receipt.
        Use for the selected item instead of polling every staged item.
        """
        row = await asyncio.to_thread(available().get_outbox, outbox_id)
        if row is None:
            raise HTTPException(404, detail="Unknown Studio outbox item")
        if row["state"] == "acknowledged":
            return {"state": "accepted", "outbox_id": outbox_id, "receipt": row["receipt"]}
        if accept_status is None:
            return {"state": "staged", "outbox_id": outbox_id}
        try:
            return await accept_status(outbox_id)
        except Exception as exc:
            raise HTTPException(getattr(exc, "status", 502), detail=str(exc)) from exc

    @app.post("/api/platform/accept/{container_id}")
    async def accept_container(container_id: str, request: Request):
        """Accept a container into the platform: stage its kept packages, then hand the bundle to the host.

        Inputs: container ID and the subject resolved by the host's authentication middleware. Output: the
        stage result plus the host's answer ({state: accepted|submitted, receipt?}). Side effects: one cs_outbox
        row (idempotent per bundle hash) and the host's Accept. 501 when no host Accept is wired (desktop: use
        `container-studio publish`), 404 for an unknown container, the host's status and message otherwise.
        """
        if accept is None:
            raise HTTPException(501, detail="No platform Accept in this build; publish with PlatformPublisher")
        subject = getattr(request.state, "subject_uid", "").strip()
        if not subject:
            raise HTTPException(403, detail="Container Studio Accept requires a signed-in Workbench session")
        try:
            staged = await asyncio.to_thread(available().stage_for_platform, container_id)
            row = await asyncio.to_thread(available().get_outbox, staged["outbox_id"])
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc
        if row["state"] == "acknowledged":
            return {"staged": staged, "state": "accepted", "receipt": row.get("receipt"), "idempotent": True}
        try:
            result = await accept(row["payload"], row["bundle_hash"], staged["outbox_id"], subject)
        except Exception as exc:  # the host's error carries its own status and a message naming the fix
            status = getattr(exc, "status", None) or getattr(exc, "status_code", None) or 502
            raise HTTPException(int(status), detail=str(getattr(exc, "detail", None) or exc)) from exc
        return {"staged": staged, **result}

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


def __getattr__(name: str):
    """Build ``app`` only when asked for it, so importing this module has no side effects.

    ``container-studio serve`` uses ``create_app`` as a factory; ``propria_containerkit.api:app``
    still works for callers that name it.
    """
    if name == "app":
        return create_app()
    raise AttributeError(name)
