"""Local-first Container Studio API for the TanStack React workspace and Propria consumers.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only from detectors; legacy Accept removed; no detection
> on startup or on a read)_

The browser NEVER connects to SurrealDB directly or receives DB credentials. The
backend is bound to loopback by default; remote publication needs an authenticated
reverse proxy.

Detection runs only when Matt starts it (owner, 2026-11-11 22:59: "Studio shouldn't be detecting until I point it at
a root to detect. Or send it on a search for a particular pattern."): a POST naming the root or the pattern he picked
(``/api/scans``, ``/api/reassemble``, ``/api/reassemble/ai-chat``, ``/api/takeout/sets/propose``,
``/api/sms/sets/propose``, ``/api/sms/sets/census``, ``/api/candidates/rescan``). Starting the app and every GET detect, reassemble, propose and
read source bytes for detection never. What a detection finds is a candidate (owner, 22:52-22:55): it is written to
the candidate tables only and its results are named candidates.
"""

from __future__ import annotations

import json
import asyncio
import os
import io
import re
import zipfile
import yaml
from contextlib import ExitStack, asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal, Mapping

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, field_validator

from .locations import primary_root_id, primary_source_root, primary_storage_scheme
from .engine import discover
from .storage import LocalStorage
from .manifest import package_manifest
from .metadata_paths import CELL_METADATA, package_metadata_prefix
from .workspace import WorkspaceConfig, SurrealWorkspace, WorkspaceUnavailable, UNIT_CONTRACT
from .catalog import WorkbenchSearchClient, search_client
from .mount_listing import SEARCH_CAP, VaultListing
from .quality import CopyQualityGate, CopyQualityUnavailable, QualityMemo, filter_storage, mark_members


class ScanRequest(BaseModel):
    root_id: str
    subpath: str = Field(default="", max_length=4096)
    provider: Literal[
        "auto",
        "phone",
        "snapchat",
        "facebook",
        "google_takeout",
        "ai_chat",
        "sms_backup",
        "generic",
    ] = "auto"
    inspect_zip: bool = False
    recursive: bool = True


class ReassembleRequest(BaseModel):
    root_id: str
    subpath: str = Field(default="", max_length=4096)
    provider: Literal[
        "auto",
        "phone",
        "snapchat",
        "facebook",
        "google_takeout",
        "ai_chat",
        "sms_backup",
        "generic",
    ] = "auto"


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
    """Map scan root IDs to the B2 key prefix that holds the same tree (env ``CS_SUPERINDEX_PREFIXES_JSON``).

    Not a catalog read: it only names where a mounted folder sits in the bucket, so rows, URIs and IDs keep one spelling.
    The setting and function names are historical; renaming the env var needs a deploy (follow-up, Matt decides).
    """
    env = environ if environ is not None else os.environ
    try:
        obj = json.loads(env.get("CS_SUPERINDEX_PREFIXES_JSON") or "{}")
    except ValueError as exc:
        raise ValueError(
            "CS_SUPERINDEX_PREFIXES_JSON must be an object of root ID to key prefix"
        ) from exc
    # An empty prefix names the whole bucket (a root mounted at the bucket's top, 2026-11-21: every search hit
    # resolves through it). Longer prefixes still win wherever both match (``SourceLocations.local_for_key``).
    return {str(k): (str(v).rstrip("/") + "/" if str(v).strip("/") else "") for k, v in obj.items()}


def superindex_prefix(
    root_id: str, roots: Mapping[str, Path], prefixes: Mapping[str, str]
) -> str | None:
    """Resolve the configured B2 key prefix for an authorized root or its expanded child.

    Inputs: the requested root ID, resolved authorized mount roots and configured key prefixes.
    Output: its exact prefix, or the nearest parent's prefix plus the matching relative folder;
    None means no authorized mapping. Read-only. Use after resolve_scoped for folder scans.
    Child inheritance requires both root-ID ancestry and matching mount paths, so an unrelated
    root or a differently mounted alias cannot gain catalog access by sharing a name prefix.
    """
    from .preview import prefix_base

    if root_id in roots:
        primary = primary_source_root()
        if root_id == primary.root_id:
            return primary.key_prefix
    if root_id in prefixes and prefix_base(roots, root_id) is not None:
        return prefixes[root_id]
    if root_id not in roots:
        return None
    for parent_id in sorted(prefixes, key=len, reverse=True):
        if not root_id.startswith(parent_id + "/"):
            continue
        relative = root_id[len(parent_id) + 1 :]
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
    """Name a scanned folder by its place in the vault, so every scan of one folder lands on the same container IDs.

    Container and package IDs derive from this, so two scans of one export land on one container instead of
    two (propria-5c, 2026-11-04).
    """
    return f"vault:{root_id}/{sub}".rstrip("/") + ("" if recursive else "#top-level-files")


def takeout_sets_bucket_wide(report, catalog, scope_prefix: str) -> list[dict]:
    """For each Takeout export in a report, find every part of its set across the bucket and list what is missing.

    Inputs: a discovery report, a ``VaultListing`` and the scanned key prefix. Output: one ``takeout_set``
    finding per export (parts in this folder, parts elsewhere with their keys, highest part number anywhere the
    search module lists, missing part names, suspect tiny parts, ``truncated`` when the search returned its cap of
    100 rows), attached to its container. The sets are read from the members' file names
    (``takeout-<stamp>-<job>-<NNN>``); parts elsewhere come from the shared search, by name. Read-only. Parts found
    elsewhere stay candidates: names match, bytes are not compared; POST /api/takeout/sets/propose builds the
    whole set as one container.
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
            hits = catalog.find_name_prefix(f"takeout-{set_key(stem, series)}-")
            truncated = len(hits) >= SEARCH_CAP
            for row in hits:
                hit = takeout_part(row["key"].rsplit("/", 1)[-1])
                if not hit or hit[0] != stem or hit[1] != series:
                    continue
                if row.get("size") is not None and row["size"] < SUSPECT_PART_BYTES:
                    suspect.append(row["key"])
                if not row["key"].startswith(scope_prefix):
                    elsewhere.setdefault(hit[2], []).append(row["key"])
            top = max([*here, *elsewhere] or [0])
            missing = [n for n in range(1, top + 1) if n not in here and n not in elsewhere]
            out.append(
                {
                    "code": "takeout_set",
                    "container_id": c.id,
                    "stem": stem,
                    "job": series,
                    "set": set_key(stem, series),
                    "parts_here": len(here),
                    "parts_elsewhere": sum(len(v) for v in elsewhere.values()),
                    "highest_part": top,
                    "truncated": truncated,
                    "missing_parts": [part_name(stem, series, n) for n in missing],
                    "suspect_parts": suspect,
                    "paths": [
                        f"part {n:03d}: {k}" for n, keys in sorted(elsewhere.items()) for k in keys
                    ]
                    + [f"part {n:03d}: not found by a name search of the file index" for n in missing],
                    "detail": f"{len(here)} parts in this folder, {len(elsewhere)} more part numbers elsewhere "
                    f"in the file index, {len(missing)} of {top} not found by a name search of the file index"
                    + (f" (the search returned its cap of {SEARCH_CAP} rows, so more may exist)" if truncated else "")
                    + (f", {len(suspect)} under {SUSPECT_PART_BYTES} bytes" if suspect else ""),
                }
            )
    return out


class TakeoutSetRequest(BaseModel):
    """Propose one Google Takeout part set (``<stamp>-<job>``) as one container, from the whole vault."""

    root_id: str = Field(default_factory=primary_root_id, min_length=1, max_length=200)
    set: str = Field(pattern=r"^\d{8}T\d{6}Z(?:-\d+)?$")


class SmsSetRequest(BaseModel):
    """Propose one folder of SMS Backup & Restore backups as one candidate container (sms_sets.py)."""

    root_id: str = Field(default_factory=primary_root_id, min_length=1, max_length=200)
    folder: str = Field(default="", max_length=2000)


class CandidateRescanRequest(BaseModel):
    """Re-run today's detectors on stored candidates (locations.rescan_candidates). ``apply`` has no default."""

    apply: bool
    container_ids: list[str] = Field(default_factory=list, max_length=1000)
    unity: bool = True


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
    from .storage_config import ACTIVE_STORAGE_SCHEMES, ROOTS_ENV, parse_source_roots

    registered = parse_source_roots(env[ROOTS_ENV]) if env.get(ROOTS_ENV) else {}
    active = set(ACTIVE_STORAGE_SCHEMES) | {
        root_id for root_id, root in registered.items() if root.scheme in ACTIVE_STORAGE_SCHEMES
    }
    raw = env.get("CS_SCAN_ROOTS_JSON") or "{}"
    try:
        obj = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            "CS_SCAN_ROOTS_JSON must contain an object of name to absolute folder"
        ) from exc
    if not isinstance(obj, dict):
        raise ValueError("CS_SCAN_ROOTS_JSON must be an object")
    roots: dict[str, Path] = {}
    for name, value in obj.items():
        if name not in active:
            continue
        if not isinstance(value, str):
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
        root_id: path
        for root_id, path in roots.items()
        if not any(
            root_id.startswith(parent_id + "/")
            and parent_path.joinpath(*root_id[len(parent_id) + 1 :].split("/")) == path
            and path.is_relative_to(parent_path)
            for parent_id, parent_path in roots.items()
            if parent_id != root_id
        )
    }


def resolve_scoped(
    roots: Mapping[str, Path], root_id: str, subpath: str = ""
) -> tuple[str, str, Path]:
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
    if (
        raw.startswith("/")
        or re.match(r"^[A-Za-z]:", raw)
        or any(p == ".." for p in parts)
        or "\x00" in raw
    ):
        raise PermissionError("Subpath must be relative and stay inside the root")
    base = roots[root_id]
    target = base.joinpath(*parts) if parts else base
    resolved = target.resolve()
    if resolved != base and not resolved.is_relative_to(base):
        raise PermissionError("Subpath resolves outside the authorized root")
    return root_id, "/".join(parts), resolved


def list_folder(folder: Path, sub: str, *, workers: int = 32) -> list[dict]:
    """List current mounted children, directories first, without retaining stale placements."""
    from concurrent.futures import ThreadPoolExecutor
    import stat as statmod

    names = os.listdir(folder)

    def one(name: str) -> dict:
        try:
            st = os.lstat(folder / name)
            is_dir, size = (
                statmod.S_ISDIR(st.st_mode),
                (None if statmod.S_ISDIR(st.st_mode) else st.st_size),
            )
        except OSError:
            is_dir, size = False, None
        return {
            "name": name,
            "path": f"{sub}/{name}" if sub else name,
            "kind": "dir" if is_dir else "file",
            "size": size,
        }

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(names) or 1))) as pool:
        entries = list(pool.map(one, names))
    entries.sort(key=lambda e: (e["kind"] != "dir", e["name"].lower()))
    return entries


def create_app(
    *,
    config: WorkspaceConfig | None = None,
    workspace: SurrealWorkspace | None = None,
    scan_roots: Mapping[str, str | Path] | None = None,
    home_writer=None,
    volumes=None,
    package_decoder=None,
    placed_preview_reader=None,
    package_delivery=None,
    source_resolver=None,
    folder_readers=None,
    format_registry=None,
    quality_lookup=None,
    search_reader=None,
) -> FastAPI:
    """Build the Container Studio API.

    ``quality_lookup`` (2026-11-24): keys -> Unity copy-quality rows (``WorkbenchSearchClient.quality``, the default);
    every listing, expansion and preview goes through one ``quality.CopyQualityGate`` built on it, so bad copies stay
    out of everything Container Studio shows (Matt 2026-11-24 16:05).

    Inputs: workspace config, an optional workspace instance and scan roots. ``package_decoder`` is the host's
    AI-conversation decoder for ``/api/documents/packages/{id}/turns`` (the Platform API passes Probata's
    ``decode_native_conversations`` wrapper; None answers 501 there). ``source_resolver`` (2026-11-16, task
    studioproc): the host's Unity file-index resolver (``pins`` module contract) that adoption and the location repair
    use to pin members to their real B2 key and version; None keeps members unpinned with the reason.
    ``placed_preview_reader`` opens a relocated whole Package file at its verified provider version.
    ``format_registry`` (2026-11-21): the format registry file whose IDs are the package types Matt assigns
    (``package_types.PackageTypes``); None uses ``CS_FORMAT_REGISTRY_FILE``.
    Output: the FastAPI app. Side effects: none
    until the lifespan connects; connecting detects nothing. The legacy Accept (stage, outbox, platform accept) is
    retired (owner approved, 2026-11-11): a container comes into being only through ``POST /api/containers``.
    """
    config = config or WorkspaceConfig.load()
    ws = workspace or SurrealWorkspace(config)
    roots = {
        str(k): Path(v).expanduser().resolve()
        for k, v in (scan_roots.items() if scan_roots is not None else configured_roots().items())
    }
    # Scan roots must not include embedded workspace files: scans only catalog
    # source files, and backend writes may never land under original exports.
    if config.mode == "embedded":
        for label, folder in roots.items():
            dbpath = config.embedded_path
            if (
                dbpath == folder
                or dbpath.is_relative_to(folder)
                or folder.is_relative_to(dbpath)
                or config.data_dir == folder
                or config.data_dir.is_relative_to(folder)
            ):
                raise ValueError(
                    "Embedded workspace directory cannot be inside scanned source root: " + label
                )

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

    app = FastAPI(
        title="Container Studio API",
        version="0.3.2a1",
        lifespan=lifespan,
        description="Read-only source scans Matt starts, candidates from them, and the containers he creates.",
    )

    # One memo per app, so the tree, preview and raw requests of one page share one Unity lookup (2026-11-25: a cold
    # lookup reads the Delta table, about 3 s); its limits are in copy_quality.yaml. Failures are never remembered.
    quality = QualityMemo(quality_lookup or (lambda keys: search_client().quality(keys)))

    def gate() -> CopyQualityGate:
        """The copy-quality filter for one request (a fresh ``SourceLocations``, so its stat cache is per request)."""
        from .locations import SourceLocations, retired_key_prefixes
        from .preview import mount_aliases

        if primary_storage_scheme() != "b2":
            # The old quality index contains B2 keys, not native Drive or Linode versions.
            return CopyQualityGate(quality, lambda _root: None, lambda _uri: None)
        prefixes = superindex_prefixes()
        place = SourceLocations(roots=roots, prefixes=prefixes, mount_aliases=mount_aliases(),
                                retired_prefixes=retired_key_prefixes())
        return CopyQualityGate(quality, lambda root_id: superindex_prefix(root_id, roots, prefixes),
                               place.key_for_uri)

    app.state.copy_quality_gate = gate

    from .vault_preview import vault_preview_router

    app.include_router(vault_preview_router(roots, gate))

    app.state.protected_paths = [str(value) for value in roots.values()] + [str(config.data_dir)]
    if config.embedded_path is not None:
        app.state.protected_paths.append(str(config.embedded_path))

    def available() -> SurrealWorkspace:
        if getattr(app.state, "database_error", None):
            raise HTTPException(503, detail=app.state.database_error)
        return ws

    from .membership_api import membership_router

    from .package_types import PackageTypes

    membership = membership_router(available, config, roots, home_writer, volumes, source_resolver=source_resolver,
                                   package_types=PackageTypes(format_registry), gate=gate)
    app.include_router(membership)
    # The host's approval workflow reaches the stored-decision runner here (Claude Code · Opus 5.5 · 2026-11-16).
    app.state.proposal_runner = membership.proposal_runner
    # The host sets hooks["move"] so an approval starts the move (Matt 2026-11-23; Claude Code · Opus 5.5).
    app.state.membership_hooks = membership.hooks

    # Container and package documents (shape C), read nested; the same builder serves the Platform API's /v1/studio.
    # Byline: Claude Code · Opus 5.5 · 2026-11-11.
    from .documents_api import documents_router

    app.include_router(
        documents_router(
            available,
            operation_prefix="studio",
            roots=roots,
            prefixes=superindex_prefixes,
            decoder=package_decoder,
            gate=gate,
        ),
        prefix="/api",
    )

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
        body = {
            "status": status,
            "version": "0.3.2a1",
            "unit_contract": UNIT_CONTRACT,
            "database": config.public(),
            "runtime": ws.runtime_status(),
            "error": error,
        }
        return JSONResponse(body, status_code=200 if status == "ready" else 503)

    @app.get("/api/settings")
    def settings():
        return {
            "database": config.public(),
            "runtime": ws.runtime_status(),
            "available": getattr(app.state, "database_error", None) is None,
            "security": {
                "browser_database_credentials": False,
                "source_files_read_only": True,
                "migration": "explicit_snapshot_export_import",
                "direct_platform_writes": False,
                "detection": "only_when_started",
            },
        }

    @app.get("/api/scan-roots")
    def scan_roots_list():
        """List authorized browser mount choices once, with current availability.

        No inputs. Returns root IDs, names and exists flags without database access or
        source writes. An unreachable mount remains listed as unavailable. Redundant
        child aliases stay authorized for existing deep links.
        """
        return [
            {"id": key, "name": key, "exists": os.path.isdir(value)}
            for key, value in sorted(visible_scan_roots(roots).items())
        ]

    @app.get("/api/tree")
    def tree(root: str, path: str = "", limit: int = Query(5000, ge=1, le=20000)):
        """List one folder inside an authorized root: its subfolders first, then its files.

        Inputs: ``root`` (a root ID from /api/scan-roots) and ``path`` (relative subpath, empty for the root).
        Output: ``{root, path, entries: [{name, path, kind, size}], truncated}``. Read-only; one directory
        read per call, so the UI expands the tree a folder at a time. Refuses paths outside the root.
        """
        try:
            root_id, sub, folder = resolve_scoped(roots, root, path)
            reader = (folder_readers or {}).get(root_id)
            if reader is not None:
                entries = reader(sub, limit)
            else:
                if not folder.is_dir():
                    raise HTTPException(404, detail="Folder not found: " + (sub or root_id))
                entries = list_folder(folder, sub)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(404, detail="Folder not found: " + (path or root)) from exc
        except OSError as exc:
            raise HTTPException(503, detail="Source storage is unavailable: " + root) from exc
        # Bad copies stay out (Matt 2026-11-24 16:05): files Unity marks excluded (registry copy_quality.yaml) are not
        # listed; ``excluded_bad_copies`` counts them. A failed lookup lists nothing (502), like the scan.
        try:
            hidden, excluded = gate().paths(root_id, [e["path"] for e in entries if e["kind"] == "file"])
        except CopyQualityUnavailable as exc:
            raise HTTPException(502, str(exc)) from None
        entries = [e for e in entries if e["kind"] != "file" or e["path"] not in hidden]
        return {
            "root": root_id,
            "path": sub,
            "entries": entries[:limit],
            "truncated": len(entries) > limit,
            "count": len(entries),
            "excluded_bad_copies": excluded,
        }

    def found(report, outcome, label: str, **extra) -> dict:
        """The answer of a detection Matt started: what it suggested, always named candidates."""
        return {
            "candidate_containers": len(report.containers),
            "candidate_packages": len(report.packages),
            "unresolved": len(report.unresolved),
            "persisted": outcome,
            "source_files_modified": False,
            "source_label": label,
            "candidate_container_ids": [c.id for c in report.containers],
            **extra,
        }

    @app.post("/api/scans")
    def scan(request: ScanRequest):
        """Scan one authorized folder Matt picked, read-only, and save what it suggests as candidates.

        Input: ScanRequest. Output: counts, ``candidate_container_ids`` (open each with GET
        /api/candidates/candidate_containers/{id}) and ``scope_findings`` (findings that belong to no candidate, such
        as unassigned files). Side effect: writes the candidate tables (cs_*) only; never a container or a package;
        never touches source files.
        """
        try:
            root_id, sub, target = resolve_scoped(roots, request.root_id, request.subpath)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc) + "; configure CS_SCAN_ROOTS_JSON") from exc
        if not target.is_dir():
            raise HTTPException(404, detail="Source folder is unavailable: " + (sub or root_id))
        label = (f"{root_id}/{sub}" if sub else root_id) + (
            "" if request.recursive else " (files directly here)"
        )
        # Bad copies stay out (Matt 2026-11-24 16:05): files Unity marks excluded by the copy-quality policy
        # (scrambled, zero-filled, empty; registry copy_quality.yaml) are hidden before any detector sees them, so they
        # are never listed, offered or placed; the answer carries only their counts. A root with no B2 key prefix has
        # no Unity rows to check, and says so.
        storage = LocalStorage(target, recursive=request.recursive)
        base = (superindex_prefix(root_id, roots, superindex_prefixes())
                if primary_storage_scheme() == "b2" else None)
        prefix = None if base is None else base + (sub + "/" if sub else "")
        excluded: dict = {"error": f"No copy-quality index for this storage root: {root_id}"}
        if prefix is not None:
            try:
                storage, excluded = filter_storage(storage, prefix, quality)
            except Exception as exc:
                raise HTTPException(502, "Copy-quality lookup failed, so the scan did not run (bad copies must stay "
                                         f"out): {exc}") from None
        report = discover(
            storage,
            provider=request.provider,
            inspect_zip=request.inspect_zip,
            source_id=location_identity(root_id, sub, recursive=request.recursive),
        )
        quality_marks = (mark_members(report, prefix, quality) if prefix is not None
                   else {"error": excluded["error"]})
        outcome = available().save_report(report, source_label=label)
        return found(
            report,
            outcome,
            label,
            excluded_bad_copies=excluded,
            copy_quality=quality_marks,
            scope_findings=[
                {**row, "paths": row.get("paths", [])[:200]}
                for row in report.unresolved
                if not row.get("container_id")
            ],
        )

    @app.get("/api/superindex")
    def superindex_status():
        """Say whether the platform's one search module (Unity index) is configured.

        Reads GET /v1/search/status on the Platform API (no store probe). Output: {configured, backend, modes,
        scopes, source}, or {configured: False, backend, error, source} when the call fails. The route keeps its old
        path for the screen; the Superindex itself is dead (Matt 2026-11-16). Byline: Claude Code · Opus 5.5 · 2026-11-16
        """
        try:
            client = search_client()
            caps = client.capabilities()
            return {
                "configured": bool(caps.get("configured", caps.get("unity_configured"))),
                "backend": caps.get("backend", "propria_search"),
                "modes": {kind: True for kind in caps.get("kinds", [])},
                "scopes": caps.get("scopes", {}),
                "source": "platform_api_v1_search",
            }
        except Exception as exc:
            return {"configured": False, "backend": "propria_search", "error": str(exc),
                    "source": "platform_api_v1_search"}

    @app.get("/api/search")
    def search_catalog(
        request: Request,
        q: str = Query(..., min_length=1, max_length=4096, description="Search query"),
        kind: str = Query("both", pattern="^(vectors|names|both)$", description="Search kind"),
        limit: int = Query(20, ge=1, le=100, description="Max results per side"),
        scope: str = Query(
            "external", pattern="^(file_system|external|platform|cells|analysis|evidence)$", description="Search scope"
        ),
    ):
        """Search through the shared Platform stage search.

        Inputs: q, kind, per-side limit, stage scope. Output: {items, count, query, kind, scope}, items in the one
        search shape {match, score, path, filename, sha1, size, media_type, source, ...}.
        """
        try:
            if search_reader is not None:
                return {**search_reader(request, q, kind, limit, scope), "query": q, "kind": kind}
            rows = search_client().search(q, kind, limit, scope)
            return {"items": rows, "count": len(rows), "query": q, "kind": kind, "scope": scope}
        except HTTPException:
            raise
        except Exception as exc:
            answer = getattr(exc, "response", None)  # an httpx status error keeps the search module's own answer
            if answer is not None and answer.status_code in (422, 501):
                raise HTTPException(answer.status_code, answer.json().get("detail", str(exc))) from None
            raise HTTPException(502, f"Search module call failed: {exc}") from None

    @app.get("/api/search/copies")
    def search_copies(
        sha1: str | None = Query(None, min_length=8, max_length=64),
        md5: str | None = Query(None, min_length=8, max_length=64),
        limit: int = Query(200, ge=1, le=1000),
    ):
        """Return every recorded copy of one content by hash via the Workbench API."""
        if not sha1 and not md5:
            raise HTTPException(422, "Pass sha1 or md5")
        try:
            answer = search_client().copies_answer(sha1=sha1, md5=md5, limit=limit)
            return {**answer, "count": len(answer.get("items") or [])}
        except Exception as exc:
            raise HTTPException(502, f"Workbench copies lookup failed: {exc}") from None

    def vault_listing(root_id: str):
        """Resolve the authorized mount and its key prefix before starting any walk."""
        from .preview import prefix_base

        prefix = superindex_prefix(root_id, roots, superindex_prefixes())
        if prefix is None:
            raise HTTPException(409, detail=f"No storage prefix configured for root {root_id}")
        base = prefix_base(roots, root_id)
        if base is None:
            raise HTTPException(
                409,
                detail=f"No scan root on the vault mount matches {root_id} (CS_SCAN_ROOTS_JSON)",
            )
        return VaultListing(base, key_prefix=prefix, quality=quality), prefix, base

    takeout_listings: dict[str, list] = {}  # each root's Takeout part names, walked once per process or on ?refresh

    @app.get("/api/takeout/sets")
    def takeout_sets(
        root_id: str = Query(default_factory=primary_root_id, min_length=1, max_length=200),
        refresh: bool = Query(False, description="Walk the folder again instead of using this process's last walk"),
    ):
        """List Google Takeout part sets under a root Matt names, from a directory walk (no bytes read, nothing written).

        Walks the root's mount folder for the ``takeout-<stamp>-<job>-NNN`` name pattern, once per process (``refresh``
        walks again); no detector runs and no file is opened. Output: per set (``<stamp>-<job>``): parts present,
        highest part, missing part names, suspect tiny parts, extra copies, the folders its parts sit in and its size.
        Matt picks a set to propose next.
        """
        from .takeout_sets import takeout_census

        catalog, prefix, _ = vault_listing(root_id)
        if refresh or root_id not in takeout_listings:
            takeout_listings[root_id] = catalog.takeout_parts()
        census = takeout_census(takeout_listings[root_id], key_prefix=prefix)
        return {
            "root_id": root_id,
            "prefix": prefix,
            "count": len(census),
            "parts": sum(entry["parts"] for entry in census),
            "bytes": sum(entry["bytes"] for entry in census),
            "sets": [{k: v for k, v in entry.items() if k != "keys"} for entry in census],
        }

    @app.post("/api/takeout/sets/propose")
    def takeout_set_propose(request: TakeoutSetRequest):
        """Suggest one Takeout set Matt picked as one candidate container holding one whole package of every part.

        HARD RULE (2026-11-16): products are named as metadata, never made packages; detectors only detect.

        Runs the owner's grouping and Takeout detector over the set's parts as the directory walk lists them; only each
        part's ZIP central directory and export index are read from the read-only vault mount. The candidate's ID is the
        same whichever time the set is proposed. Side effect: writes the candidate tables only; never moves or
        changes a source. Matt confirms account, parts and gaps first (bulk-intake requirement 7).
        """
        from .takeout_sets import propose_takeout_set

        catalog, prefix, base = vault_listing(request.root_id)

        def opener(rel: str):
            path = base.joinpath(*rel.split("/")).resolve()
            if path != base and not path.is_relative_to(base):
                raise PermissionError("Catalog path leaves the vault mount: " + rel)
            return open(path, "rb")

        try:
            report, stats = propose_takeout_set(
                catalog.takeout_parts(),
                set_name=request.set,
                key_prefix=prefix,
                bucket=catalog.bucket,
                opener=opener,
                lookup=catalog.find_name,
                identity=location_identity(request.root_id, "") + "#takeout-sets",
            )
        except KeyError as exc:
            raise HTTPException(
                404, detail=f"No Takeout part named takeout-{request.set}-NNN under {prefix}"
            ) from exc
        label = f"scan:{request.root_id} Takeout {request.set}"
        outcome = available().save_report(report, source_label=label)
        return found(report, outcome, label, stats=stats)

    def vault_opener(base: Path):
        """An opener for a path relative to a root's mount folder that refuses to leave it."""

        def opener(rel: str):
            path = base.joinpath(*rel.split("/")).resolve()
            if path != base and not path.is_relative_to(base):
                raise PermissionError("Catalog path leaves the vault mount: " + rel)
            return open(path, "rb")

        return opener

    sms_jobs: dict[str, dict] = {}
    sms_reads: dict[
        tuple, dict
    ] = {}  # each backup's own header fields, read once per process (key, size, modtime)
    sms_census_runs: dict[str, dict] = {}
    sms_listings: dict[str, list] = {}  # each root's SMS file names from one directory walk, per process

    def unlocked(rows: list, prefix: str, base: Path) -> list:
        """The listed SMS files minus every file of a provisional Takeout, before the detector reads any of them.

        Matt 2026-11-18 08:50-08:52: "you don't run detectors inside of a takeout"; "while it's provisionally a
        takeout. Nothing else scans it." Inputs: the walk's rows, the root's key prefix and mount folder. Output: the
        rows outside every stored Takeout candidate (``locations.takeout_locked_files``). Reads the candidate rows
        and stats their files; writes nothing. Used by the census and the in-process proposal. Claude Code · Opus
        5.5 · 2026-11-20 (task smsflow).
        """
        from .locations import SourceLocations, retired_key_prefixes, takeout_locked_files
        from .preview import mount_aliases
        from .sms_sets import outside_takeouts

        locations = SourceLocations(roots=roots, prefixes=superindex_prefixes(), mount_aliases=mount_aliases(),
                                    retired_prefixes=retired_key_prefixes())
        return outside_takeouts(rows, key_prefix=prefix, base=Path(base).resolve(),
                                locked=takeout_locked_files(available(), locations))

    def sms_pending(root_id: str):
        """The cached directory listing of a root's SMS backups and those whose header this process has not read yet.

        Returns (rows, pending, prefix, base); rows is None when no walk has happened yet for the root: a GET never
        walks the vault, the census POST does.
        """
        from .sms_sets import NAME

        _, prefix, base = vault_listing(root_id)
        rows = sms_listings.get(root_id)
        if rows is None:
            return None, [], prefix, base
        pending = [
            r
            for r in rows
            if NAME.match(r["key"].rsplit("/", 1)[-1])
            and (r["key"], r.get("size"), r.get("modtime")) not in sms_reads
        ]
        return rows, pending, prefix, base

    @app.post("/api/sms/sets/census", status_code=202)
    def sms_sets_census(root_id: str = Query(default_factory=primary_root_id, min_length=1, max_length=200)):
        """Start reading each SMS Backup & Restore file's header under a root Matt names (his scan for that pattern).

        In the background: walk the root's mount folder for ``sms-*.xml`` / ``calls-*.xml`` names (the detector's own
        directory scan, no catalog), then read each backup's own header on the read-only vault mount (the root
        element and its attributes from at most 64 KB; no record is read), once per process. Message counts, people
        and dates come from the Go SBV summary that ContainerStudioSmsProposeWorkflow stores on the candidate
        (docstring corrected by Claude Code · Opus 5.5 · 2026-11-23, task sbvsummary). Files of a provisional Takeout are left out before anything is read (``unlocked``; Matt 2026-11-18
        08:52). Returns 202 with ``state`` (running, finished or failed); GET /api/sms/sets shows the people. Nothing
        is written. Detection runs only when Matt starts it (owner, 2026-11-11 22:59), so this POST is the only way
        the walk and the reading start.
        """
        import threading
        from .sms_sets import census

        catalog, prefix, base = vault_listing(root_id)
        run = sms_census_runs.get(root_id)
        if not run or run.get("state") != "running":
            run = sms_census_runs[root_id] = {"state": "running", "to_read": None}

            def read_owners():
                try:
                    sms_listings[root_id] = unlocked(catalog.sms_backups(), prefix, base)
                    rows, pending, _, _ = sms_pending(root_id)
                    run.update(to_read=len(pending))
                    census(rows, key_prefix=prefix, opener=vault_opener(base), reads=sms_reads)
                    run.update(state="finished")
                except Exception as exc:  # noqa: BLE001 - reported on the next call
                    run.update(state="failed", error=f"{type(exc).__name__}: {exc}")

            threading.Thread(target=read_owners, name="sms-census-" + root_id, daemon=True).start()
        return {
            "root_id": root_id,
            "prefix": prefix,
            "state": run["state"],
            "to_read": run.get("to_read"),
            "error": run.get("error"),
        }

    @app.get("/api/sms/sets")
    def sms_sets(
        response: Response, root_id: str = Query(default_factory=primary_root_id, min_length=1, max_length=200)
    ):
        """Every SMS Backup & Restore file under a root grouped by person, from what Matt's census has read.

        Reading a GET never walks the vault or starts reading source files (owner, 2026-11-11 22:59). Until the census
        has walked the folder and read every backup's header this answers 202 with ``state`` (``not_started``,
        ``running`` or ``failed``) and ``to_read``; start it with POST /api/sms/sets/census. When every file is read the
        answer lists the people and their backups, each with the owner number, message count and backup date from the
        file's own header. Nothing is written. Owner decision 2026-11-05 22:21 EST.
        """
        from .sms_sets import census

        rows, pending, prefix, base = sms_pending(root_id)
        if rows is None or pending:
            run = sms_census_runs.get(root_id) or {"state": "not_started"}
            response.status_code = 202
            return {
                "root_id": root_id,
                "prefix": prefix,
                "state": run["state"],
                "to_read": run.get("to_read") if rows is None else len(pending),
                "error": run.get("error"),
                "start": "POST /api/sms/sets/census?root_id=" + root_id,
            }
        result = census(rows, key_prefix=prefix, opener=vault_opener(base), reads=sms_reads)
        return {
            "root_id": root_id,
            "prefix": prefix,
            "state": "ready",
            "files": len(result["files"]),
            "groups": sorted(result["groups"].values(), key=lambda p: -p["bytes"]),
            "backups": result["files"],
        }

    def detection_workflow(http: Request):
        """The host's Temporal detection service (``app.state.detection_workflow``), or None where the host has none.

        Duck-typed so the kit never imports Temporal (the same arrangement as ``app.state.proposal_workflow``,
        membership_api.py): ``start_sms(root_id, folder) -> dict`` starts ContainerStudioSmsProposeWorkflow on the Go
        engine and returns ``{state, workflow_id, run_id, root_id, folder}``; ``start_rescan(apply, container_ids,
        unity) -> dict`` starts ContainerStudioCandidatesRescanWorkflow; ``status(workflow_id) -> dict`` reads the
        run (``state`` and, once finished, ``result`` or ``error``). It raises HTTPException (503 when Temporal is not
        configured or cannot be reached, 400 for a workflow ID it does not own). The Platform API sets it
        (server/studio/detection.py). Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
        """
        return getattr(http.app.state, "detection_workflow", None)

    @app.post("/api/sms/sets/propose", status_code=202)
    def sms_set_propose(request: SmsSetRequest, http: Request):
        """Suggest one folder of SMS backups Matt picked as one candidate container, in the background.

        Where the host runs Temporal (the Platform API), this starts ContainerStudioSmsProposeWorkflow on the Go
        engine and returns ``{state, workflow_id, run_id, root_id, folder}``; nothing runs in this request. Elsewhere
        (the desktop's embedded store, the tests) it starts a job in this process and returns its ID. Either way GET
        /api/sms/sets/jobs/{id} reports it. The detection takes the backups in the named folder, skipping every file
        of a provisional Takeout, then the SMS Backup detector reads the root element of each one. No record is read,
        hashed or indexed. One whole candidate package per backup file with its ``attachments/`` folder. Side effect:
        writes the candidate tables only; never moves a source. The candidate's ID is the same each time the folder
        is proposed. Agents may start it (owner 2026-11-16 11:13: "You should be able to start a flow"); creating
        the container and adopting stay Matt's. Workflow start: Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
        """
        service = detection_workflow(http)
        if service is not None:
            return service.start_sms(request.root_id, request.folder)
        import threading
        import uuid
        from datetime import datetime, timezone
        from .sms_sets import census, propose_group

        catalog, prefix, base = vault_listing(request.root_id)
        job_id = uuid.uuid4().hex[:16]
        job = sms_jobs[job_id] = {
            "id": job_id,
            "folder": request.folder,
            "root_id": request.root_id,
            "state": "running",
            "started_at": datetime.now(timezone.utc).isoformat(),
        }

        def run():
            try:
                rows = sms_listings.get(request.root_id)
                if rows is None:
                    rows = sms_listings[request.root_id] = catalog.sms_backups()
                # A provisional Takeout is locked from every other detector (Matt 2026-11-18 08:52); checked again
                # here because a Takeout candidate may have been saved since the census walked the folder.
                rows = unlocked(rows, prefix, base)
                result = census(rows, key_prefix=prefix, opener=vault_opener(base), reads=sms_reads)
                report, stats = propose_group(
                    rows,
                    result,
                    group=request.folder,
                    key_prefix=prefix,
                    bucket=catalog.bucket,
                    opener=vault_opener(base),
                    identity=location_identity(request.root_id, "") + "#sms-sets",
                )
                label = f"scan:{request.root_id} SMS Backup & Restore {request.folder or '(root)'}"
                outcome = available().save_report(report, source_label=label)
                job.update(state="finished", **found(report, outcome, label, stats=stats))
            except KeyError:
                job.update(
                    state="failed",
                    error=f"No SMS Backup & Restore files in folder {request.folder!r} under {prefix}",
                )
            except (
                Exception
            ) as exc:  # the job reports every failure; nothing is half-written silently
                job.update(state="failed", error=f"{type(exc).__name__}: {exc}")

        threading.Thread(target=run, name="sms-set-" + job_id, daemon=True).start()
        return job

    @app.get("/api/sms/sets/jobs/{job_id}")
    def sms_set_job(job_id: str, http: Request):
        """The state of one SMS set proposal: a job of this process, or the Go engine's workflow run.

        Input: the ID the propose route returned (``workflow_id`` where the host runs Temporal). Output: for a
        workflow, ``{workflow_id, run_id, state, result | error}`` read from Temporal (``state`` running, completed,
        failed, ...; ``result`` is the step's summary of candidate references); for a job, the job (running, finished
        with its candidate, or failed with the reason). Read-only.
        """
        if job_id in sms_jobs:
            return sms_jobs[job_id]
        service = detection_workflow(http)
        if service is not None:
            return service.status(job_id)
        raise HTTPException(404, detail="No such SMS set job in this process (jobs end with a restart)")

    @app.post("/api/candidates/rescan", status_code=202)
    def candidates_rescan(request: CandidateRescanRequest, http: Request):
        """Re-run today's detectors on stored candidate containers over their sources' current locations.

        This route replaces the CLI command ``container-studio candidates rescan`` (hand-run on 2026-11-17). Where the
        host runs Temporal (the Platform API) it starts ContainerStudioCandidatesRescanWorkflow on the Go engine and
        returns ``{state, workflow, workflow_id, run_id}``; GET /api/candidates/rescan/{workflow_id} reads the run.
        Elsewhere (desktop, tests) it runs the same library call in this request and returns its result.
        Input: ``apply`` (required: False is a dry run that writes nothing), ``container_ids`` (default every
        candidate), ``unity`` (look up unresolved sources in Unity; default True). Effects with ``apply``: each
        rescanned candidate's rows are replaced. A provisional Takeout is re-detected only by the Takeout detector
        and a candidate with a file inside one is left as it is (Matt 2026-11-18 08:52). Created containers, adopted
        packages and source files are never touched. Agents may start it (owner 2026-11-16 11:13). Claude Code ·
        Opus 5.5 · 2026-11-20 (task smsflow).
        """
        service = detection_workflow(http)
        if service is not None:
            return service.start_rescan(request.apply, request.container_ids, request.unity)
        from .locations import SourceLocations, rescan_candidates, retired_key_prefixes, unity_copies_finder
        from .preview import mount_aliases

        locations = SourceLocations(roots=roots, prefixes=superindex_prefixes(), mount_aliases=mount_aliases(),
                                    retired_prefixes=retired_key_prefixes())
        return rescan_candidates(available(), locations, apply=request.apply,
                                 container_ids=request.container_ids or None,
                                 finder=unity_copies_finder() if request.unity else None,
                                 quality=quality if request.unity else None)

    @app.get("/api/candidates/rescan/{workflow_id}")
    def candidates_rescan_run(workflow_id: str, http: Request):
        """The state of one rescan run on the Go engine: ``{workflow_id, run_id, state, result | error}``. Read-only.

        Only where the host runs Temporal; elsewhere the rescan answered in its own request and this is 404.
        """
        service = detection_workflow(http)
        if service is None:
            raise HTTPException(404, detail="This host runs the rescan in the request; there is no run to read")
        return service.status(workflow_id)

    @app.post("/api/reassemble")
    def reassemble_scope(request: ReassembleRequest):
        """Detect one folder Matt picked from its directory scan, then look elsewhere for what its indexes expect (C2).

        Input: root ID, subpath and provider. The folder's file list and sizes come from a walk of its mount folder
        (the same scan as POST /api/scans); bytes are read only for the indexes a detector opens, from the read-only
        vault mount. Every file a candidate's own index expects but the folder lacks is looked up by name through the
        platform's one search module (``/v1/search``, at most 100 rows per name): a hit becomes a
        found_elsewhere_candidate finding, a miss an expected_not_found finding. SHA-1 and B2 version are not known
        from a mount; adoption pins them from the shared search. Output: the same shape as POST /api/scans plus
        ``stats``. Side effect: writes the candidate tables only; never moves or changes a source. Pick it over
        /api/scans when split exports should be reassembled.
        """
        from .reassembly import reassemble

        try:
            root_id, sub, folder = resolve_scoped(roots, request.root_id, request.subpath)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        base = superindex_prefix(root_id, roots, superindex_prefixes())
        if base is None:
            raise HTTPException(
                409,
                detail=f"No storage prefix configured for root {root_id}",
            )
        prefix = base + (sub + "/" if sub else "")
        catalog = VaultListing(folder, key_prefix=prefix, quality=quality)
        rows = catalog.scan()
        if not rows:
            raise HTTPException(404, detail="The folder lists no files: " + (sub or root_id))

        def opener(rel: str):
            path = (folder / rel).resolve()
            if not path.is_relative_to(folder):
                raise PermissionError("Catalog path leaves the scanned folder: " + rel)
            return open(path, "rb")

        label = f"{root_id}/{sub}" if sub else root_id
        report, stats = reassemble(
            rows,
            opener=opener,
            lookup=catalog.find_name,
            scope=prefix,
            provider=request.provider,
            identity=location_identity(root_id, sub),
            root_name=(sub or str(folder)).rstrip("/").rpartition("/")[2],
        )
        report.unresolved.extend(takeout_sets_bucket_wide(report, catalog, prefix))
        for rel in report.relationships:
            if rel.get("type") == "FOUND_ELSEWHERE_CANDIDATE":
                report.unresolved.append(
                    {
                        "code": "found_elsewhere_candidate",
                        "container_id": rel.get("container_id"),
                        "name": rel.get("name"),
                        "expected_by": rel.get("expected_by"),
                        "candidates": rel.get("candidates"),
                        "detail": rel.get("basis"),
                    }
                )
        stats["excluded_bad_copies"] = catalog.excluded  # counted by VaultListing.rows (Matt 2026-11-24 16:05)
        stats["copy_quality"] = mark_members(report, prefix, quality)
        outcome = available().save_report(report, source_label="scan:" + label)
        return found(
            report,
            outcome,
            "scan:" + label,
            stats=stats,
            scope_findings=[
                {**row, "paths": row.get("paths", [])[:200]}
                for row in report.unresolved
                if not row.get("container_id")
            ],
        )

    @app.post("/api/reassemble/ai-chat")
    def reassemble_selected_ai_scope(request: SelectedAiChatRequest):
        """Detect the native ChatGPT JSON exports Matt selected in one intact catalog folder.

        Inputs: root_id, nonempty subpath, selected_paths relative to that folder.
        Output: candidate counts, candidate container IDs, selected paths and record counts.
        Side effect: save_report writes the candidate tables only; source files stay untouched. The full folder
        inventory, original ZIPs and other representations stay with the candidate, but only selected JSON
        produces candidate packages. Triage them, then create a container and adopt them into it. Any invalid
        selection or incomplete detection fails before anything is saved.
        """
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
        base = superindex_prefix(root_id, roots, superindex_prefixes())
        if base is None:
            raise HTTPException(409, detail="No storage prefix configured for root " + root_id)
        prefix = base + sub + "/"
        try:
            rows = VaultListing(folder, key_prefix=prefix, quality=quality).scan(limit=2_000_000)
        except RuntimeError:
            raise HTTPException(
                422, detail="Select a narrower export folder; the folder listing is incomplete"
            ) from None
        if not rows:
            raise HTTPException(404, detail="The folder lists no files: " + sub)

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
                rows,
                selected_paths=request.selected_paths,
                opener=opener,
                identity=location_identity(root_id, sub),
                root_name=folder.name,
                scope=prefix,
            )
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (OSError, ValueError, ReadLimit) as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        label = "scan:" + root_id + "/" + sub
        outcome = workspace.save_report(report, source_label=label)
        return found(report, outcome, label, stats=stats, scope_findings=[])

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
            raise HTTPException(
                404, detail=exc.args[0] if exc.args else "Unknown container"
            ) from exc

    @app.get("/api/packages")
    def packages(
        container_id: str | None = None,
        selection: str | None = None,
        limit: int = Query(3000, ge=1, le=10000),
    ):
        """Candidate packages for triage (rows of the candidate table), optionally of one candidate container.

        Read-only. Each row is a candidate until Matt adopts it into a container he created; the adopted copy is read
        with GET /api/documents/packages. Pick /api/candidates/candidate_packages for paged candidate summaries.
        """
        try:
            return available().list_packages(
                container_id=container_id, selection=selection, limit=limit
            )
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

    def checked_members(members: list[dict]) -> tuple[list[dict], dict]:
        """``gate().members`` with a failed lookup answered 502 (nothing is shown unchecked)."""
        try:
            return gate().members(members)
        except CopyQualityUnavailable as exc:
            raise HTTPException(502, detail=str(exc)) from None

    def shown(unit: dict) -> dict:
        """A stored package, container or selection without the members whose file Unity marks excluded.

        Matt 2026-11-24 16:05: Container Studio never pulls bad copies up. Display only: the stored membership is not
        changed (what a package does about a bad dependent file is Matt's open decision). ``excluded_bad_copies``
        carries the counts.
        """
        kept, summary = checked_members(list((unit.get("payload") or {}).get("members") or []))
        return {**unit, "payload": {**(unit.get("payload") or {}), "members": kept}, "excluded_bad_copies": summary}

    def tree_of(unit: dict, **options) -> dict:
        """``preview.unit_tree`` over the shown members, with the hidden counts."""
        from .preview import unit_tree

        visible = shown(unit)
        return {**unit_tree(visible, roots, superindex_prefixes(), **options),
                "excluded_bad_copies": visible["excluded_bad_copies"]}

    def refuse_bad_member(unit: dict, path: str) -> None:
        """409 when the member at ``path`` is a file Unity marks excluded, so a bad copy is never opened."""
        same = [m for m in (unit.get("payload") or {}).get("members") or [] if m.get("path") == path]
        _kept, summary = checked_members(same[:1])
        if summary["members_hidden"]:
            raise HTTPException(409, detail=f"This copy is {', '.join(summary['by_quality'])}; Container Studio "
                                            "keeps bad copies out (copy_quality.yaml)")

    @app.get("/api/packages/{package_id}/tree")
    def package_tree_route(package_id: str, archives: bool = False):
        """List a package's files as they sit in its container, ZIP entries included (kind, size, B2 version).

        Read-only: stats and ZIP central-directory reads through the vault mount; nothing is copied.
        Pick it to show the package view's file tree; /preview and /raw take its member and entry.
        ``archives=true`` also lists every entry of a ZIP the package only names a record inside (one conversation
        of ``conversations.json``), so the whole ZIP can be reviewed before adoption (Claude Code · Opus 5.5 ·
        2026-11-12).
        """
        unit = _package_or_404(package_id)
        delivery = package_delivery(unit) if package_delivery else None
        if delivery:
            return delivery.tree(shown(unit))
        reader = placed_preview_reader
        if hasattr(reader, "for_tree"):
            reader = reader.for_tree()
        return tree_of(unit, list_archives=archives, placed_reader=reader)

    def archive_page(unit: dict, member: str, offset: int, *, placed_reader=None):
        from .preview import PinnedPreviewUnavailable, package_archive_page
        refuse_bad_member(unit, member)
        try:
            return package_archive_page(unit, member, offset, roots, superindex_prefixes(),
                                        placed_reader=placed_reader)
        except PinnedPreviewUnavailable as exc:
            raise HTTPException(exc.status, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(404, detail="ZIP member not found") from exc
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            raise HTTPException(422, detail="ZIP directory is not readable") from exc

    @app.get("/api/packages/{package_id}/tree/archive")
    def package_archive_tree_route(package_id: str, member: str, offset: int = Query(ge=0)):
        """Read more of an included ZIP directory without extracting it or expanding package scope."""
        unit = _package_or_404(package_id)
        if package_delivery and package_delivery(unit):
            raise HTTPException(409, "Open the original archive to browse it")
        return archive_page(unit, member, offset, placed_reader=placed_preview_reader)

    def unit_preview(unit: dict, path: str, entry: str, page: int, *, placed_reader=None):
        """Return one page of a text-like package file (text, markdown, JSON, CSV, HTML source).

        Inputs: ``path`` (a package member), optional ``entry`` (a file inside that member ZIP) and
        ``page``. Refuses anything that is not a member of the package or that resolves outside the
        authorized sources. Reads from the placement pin or the read-only mount.
        """
        from .preview import PinnedPreviewUnavailable, preview_text

        refuse_bad_member(unit, path)
        try:
            return preview_text(
                unit, path, entry, page, roots, superindex_prefixes(), placed_reader=placed_reader
            )
        except PinnedPreviewUnavailable as exc:
            raise HTTPException(exc.status, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc

    @app.get("/api/packages/{package_id}/preview")
    def package_preview(package_id: str, path: str, response: Response, entry: str = "",
                        page: int = Query(1, ge=1, le=100000), version: str = "", messages: bool = False):
        """Return a preview page or the exact range Workbench reads directly from the file host."""
        unit = _package_or_404(package_id)
        delivery = package_delivery(unit) if package_delivery else None
        if delivery:
            response.headers["Cache-Control"] = "private, no-store"
            member = delivery_member(unit, path)
            response.headers["X-Source-Version-Id"] = delivery.item(member)["commit"]
            return delivery.open(member, version, entry, page=page, messages=messages)

        @contextmanager
        def open_placed(package, member):
            with placed_preview_reader(package, member) as source:
                response.headers["X-Source-Version-Id"] = source[2]
                yield source

        reader = open_placed if placed_preview_reader is not None else None
        return unit_preview(unit, path, entry, page, placed_reader=reader)

    def unit_raw(unit: dict, path: str, entry: str, *, placed_reader=None, range_header=None):
        """Stream one package file or one ZIP entry for the preview pane (images, PDF, audio, video).

        Plain files are served with HTTP range support straight from the read-only mount; a ZIP entry is
        streamed from its archive. Over the preview cap it answers 413 'Too large to preview, N MB'.
        Same membership and containment checks as /preview.
        """
        from fastapi.responses import FileResponse, StreamingResponse
        from starlette.background import BackgroundTask
        from .preview import PinnedPreviewUnavailable, preview_raw, placed_raw

        refuse_bad_member(unit, path)
        headers = {
            "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; media-src 'self'; style-src 'unsafe-inline'; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        }
        try:
            with ExitStack() as resources:
                opened = placed_raw(unit, path, entry, placed_reader, resources, range_header)
                if opened:
                    stream, media, status, range_headers = opened
                    cleanup = resources.pop_all()
                    return StreamingResponse(stream, media_type=media, status_code=status,
                                             headers={**headers, **range_headers},
                                             background=BackgroundTask(cleanup.close))
            local, stream, media, size = preview_raw(
                unit, path, entry, roots, superindex_prefixes()
            )
        except PinnedPreviewUnavailable as exc:
            raise HTTPException(exc.status, detail=str(exc),
                                headers=getattr(exc, "headers", None)) from exc
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc
        if local is not None:
            return FileResponse(
                local, media_type=media, headers=headers, content_disposition_type="inline"
            )
        return StreamingResponse(
            stream,
            media_type=media,
            headers={**headers, **({"Content-Length": str(size)} if size is not None else {})},
        )

    def delivery_member(unit, path):
        refuse_bad_member(unit, path)
        matches = [m for m in unit["payload"]["members"] if m["path"] == path]
        if len(matches) != 1:
            raise HTTPException(404, "No unique file in this Package")
        return matches[0]

    @app.get("/api/packages/{package_id}/raw")
    def package_raw(package_id: str, path: str, request: Request, entry: str = "", version: str = ""):
        """Stream one package member or archive entry from the source; reads only."""
        unit = _package_or_404(package_id)
        delivery = package_delivery(unit) if package_delivery else None
        if delivery:
            return delivery.open(delivery_member(unit, path), version, entry)
        return unit_raw(unit, path, entry, placed_reader=placed_preview_reader,
                        range_header=request.headers.get("range"))

    def selection_unit(proposal_id: str, selection_id: str) -> dict:
        from .proposals import ProposalStore
        unit = ProposalStore(available()).selection_preview_unit(proposal_id, selection_id)
        if unit is None:
            raise HTTPException(404, detail="Selection is not part of this proposal")
        return unit

    @app.get("/api/proposals/{proposal_id}/selections/{selection_id}/tree")
    def selection_tree(proposal_id: str, selection_id: str):
        """Browser file tree for the stored proposal selection, not a live expansion."""
        return tree_of(selection_unit(proposal_id, selection_id))

    @app.get("/api/proposals/{proposal_id}/selections/{selection_id}/tree/archive")
    def selection_archive_tree(proposal_id: str, selection_id: str, member: str, offset: int = Query(ge=0)):
        return archive_page(selection_unit(proposal_id, selection_id), member, offset)

    @app.get("/api/proposals/{proposal_id}/selections/{selection_id}/preview")
    def selection_preview(proposal_id: str, selection_id: str, path: str, entry: str = "", page: int = Query(1, ge=1, le=100000)):
        return unit_preview(selection_unit(proposal_id, selection_id), path, entry, page)

    @app.get("/api/proposals/{proposal_id}/selections/{selection_id}/raw")
    def selection_raw(proposal_id: str, selection_id: str, path: str, entry: str = ""):
        return unit_raw(selection_unit(proposal_id, selection_id), path, entry)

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
        return tree_of(_container_files_or_404(container_id))

    @app.get("/api/containers/{container_id}/preview")
    def container_preview(
        container_id: str, path: str, entry: str = "", page: int = Query(1, ge=1, le=100000)
    ):
        """Preview one container file: a page of text, or a table, email, SQLite or DOCX view (see handlers.py).

        Same checks as the package preview: the file must belong to the container (or be an entry in one of its
        archives) and resolve under an authorized root. Nothing is written to server disk.
        """
        from .preview import preview_text

        files = _container_files_or_404(container_id)
        refuse_bad_member(files, path)
        try:
            return preview_text(
                files,
                path,
                entry,
                page,
                roots,
                superindex_prefixes(),
            )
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

        files = _container_files_or_404(container_id)
        refuse_bad_member(files, path)
        try:
            local, stream, media, size = preview_raw(files, path, entry, roots, superindex_prefixes())
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc
        headers = {
            "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; media-src 'self'; style-src 'unsafe-inline'; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        }
        if local is not None:
            return FileResponse(
                local, media_type=media, headers=headers, content_disposition_type="inline"
            )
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
        package_ids = manifest["package_ids"]
        if len(package_ids) > 10000 or len(manifest["source_occurrences"]) > 30000:
            raise HTTPException(413, detail="Bundle exceeds maximum synchronous export; use CLI")
        output = io.BytesIO()
        with zipfile.ZipFile(
            output, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as archive:
            archive.writestr(
                f"{CELL_METADATA}/manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
            )
            archive.writestr(
                f"{CELL_METADATA}/container.yaml",
                yaml.safe_dump(manifest["container"], sort_keys=False, allow_unicode=True),
            )
            for package_id in package_ids:
                if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", package_id):
                    raise HTTPException(400, detail="Unsafe package ID")
                data = available().package_manifest(package_id)
                folder = package_metadata_prefix(package_id)
                archive.writestr(
                    folder + "manifest.json", json.dumps(data, ensure_ascii=False, indent=2) + "\n"
                )
                archive.writestr(
                    folder + "package.yaml",
                    yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
                )
            archive.writestr(
                f"{CELL_METADATA}/inventory.jsonl",
                "".join(
                    json.dumps(x, ensure_ascii=False) + "\n" for x in manifest["source_occurrences"]
                ),
            )
        return Response(
            content=output.getvalue(),
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="container-studio-{container_id}-sidecars.zip"'
            },
        )

    @app.get("/api/roster")
    def roster():
        return available().roster()

    @app.get("/api/findings")
    def findings(limit: int = Query(2000, ge=1, le=10000)):
        return available().list_findings(limit=limit)

    @app.post("/api/triage")
    def triage(request: TriageRequest):
        try:
            return available().triage(
                request.package_ids, request.action, actor=request.actor, reason=request.reason
            )
        except KeyError as exc:
            raise HTTPException(404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc

    # The legacy Accept (GET /api/units/{id}/bundle, POST /api/platform/stage/{id}, GET /api/platform/outbox[/{id}],
    # POST /api/platform/accept/{id}) is removed (owner approved retiring it, 2026-11-11): it processed candidates and
    # moved files. A container comes into being only through POST /api/containers; packages through adoption.

    # In dev, use Vite at localhost:5173. In a packaged build, serve built
    # React app if available, with SPA fallback and no arbitrary source paths.
    ui_path = Path(__file__).resolve().parents[2] / "web" / "dist"
    if ui_path.is_dir():
        from fastapi.staticfiles import StaticFiles
        from fastapi.responses import FileResponse

        app.mount("/assets", StaticFiles(directory=ui_path / "assets"), name="assets")

        @app.api_route(
            "/{path:path}",
            methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            include_in_schema=False,
        )
        def spa(path: str, request: Request):
            """Serve the UI for GET; any unknown API path, or a non-GET elsewhere, is 404 (a removed route is gone)."""
            if path.startswith("api/") or request.method != "GET":
                raise HTTPException(404, detail="Unknown API route")
            return FileResponse(ui_path / "index.html")
    else:

        @app.get("/")
        def index_missing():
            return JSONResponse(
                {
                    "message": "Build the TanStack UI with cd web && npm install && npm run build",
                    "api": "/docs",
                    "database": config.public(),
                }
            )

    return app


def __getattr__(name: str):
    """Build ``app`` only when asked for it, so importing this module has no side effects.

    ``container-studio serve`` uses ``create_app`` as a factory; ``propria_containerkit.api:app``
    still works for callers that name it.
    """
    if name == "app":
        return create_app()
    raise AttributeError(name)
