"""Pin a selected source to its B2 object: the key its saved path names, then one B2 HEAD for version and size.

Matt 2026-12-02 12:44: "The package is exactly the file or directories or set of files that I select. When I say
this is a package, all the searching stops." The detectors and search already showed the best copy; adoption and the
move take exactly what was selected. This replaces the Unity file-index search (``source_index.py``, removed).

Contract (``propria_containerkit.pins``): ``resolver(sources) -> {observation_id: row | {"error": reason}}``. A row
has ``bucket``, ``key``, ``object_version_id``, ``size`` and ``resolution_basis`` ``selected_source``. The saved path
is read through the kit's one location map (``SourceLocations.key_for_uri``: ``b2://`` keys, and ``file://`` paths
under a scan root that has a key prefix). Reads only. Byline: Claude Code · Opus 5.5 · 2026-12-02.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

import httpx

SELECTED_SOURCE = "selected_source"


async def _heads(keys: dict[str, str], env: dict[str, str] | None = None, *,
                 scheme: str | None = None, bucket: str | None = None) -> dict[str, dict | None]:
    """One HEAD per distinct key with the selected account client: ``{key: {version, size} | None}``."""
    from casebible_index.object_store import configured_credentials, open_object_store
    from propria_containerkit.locations import primary_storage_bucket

    bucket = bucket or primary_storage_bucket(env)
    credentials = configured_credentials(scheme, bucket) if scheme else configured_credentials()
    async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=20)) as client:
        store = open_object_store(credentials, bucket, client, vault=True)
        return {key: await store.head_optional(key) for key in sorted(set(keys.values()))}


def resolve_selected(sources: list[dict], env: dict[str, str]) -> dict[str, dict]:
    """Each source's B2 object as selected: ``{observation_id: row | {"error"}}``. Never searches; never raises per source."""
    from propria_containerkit.locations import (
        SourceLocations,
        accepted_storage_schemes,
        primary_storage_bucket,
        upload_storage_bucket,
        upload_storage_scheme,
    )

    from propria_containerkit.locations import primary_storage_scheme
    from propria_containerkit.storage_config import authorized_drive_source, drive_source_roots

    bucket = primary_storage_bucket(env)
    primary_scheme = primary_storage_scheme(env)
    schemes = accepted_storage_schemes(env)
    locations = SourceLocations.from_environment(env)
    upload_scheme = upload_storage_scheme(env)
    upload_bucket = upload_storage_bucket(env)
    upload_root = locations.roots.get("linode") if upload_scheme == "linode" else None
    keys: dict[str, str] = {}
    uploads: dict[str, str] = {}
    drive_keys: dict[str, dict[str, str]] = {}
    drive_roots = drive_source_roots(env)
    result: dict[str, dict] = {}
    for source in sources:
        oid = source["observation_id"]
        uri = source.get("source_locator") or ""
        parsed = urlparse(uri)
        if upload_scheme == "linode" and parsed.scheme == upload_scheme:
            key = unquote(parsed.path).lstrip("/")
            if parsed.netloc == upload_bucket and key and not parsed.query and not parsed.fragment:
                uploads[oid] = key
            else:
                result[oid] = {"error": f"Selected file is outside the configured Linode upload bucket: {uri}"}
            continue
        if upload_root is not None and parsed.scheme == "file":
            local = Path(url2pathname(parsed.path)).resolve()
            root = upload_root.resolve()
            if local != root and local.is_relative_to(root):
                uploads[oid] = local.relative_to(root).as_posix()
                continue
        if parsed.scheme == "gdrive":
            key = unquote(parsed.path).lstrip("/")
            if parsed.query or parsed.fragment or not authorized_drive_source(parsed.netloc, key, env=env):
                result[oid] = {"error": "Selected file is outside the configured Google Drive source roots"}
            else:
                drive_keys.setdefault(parsed.netloc, {})[oid] = key
            continue
        if parsed.scheme in schemes and parsed.netloc != bucket:
            result[oid] = {"error": f"Selected file is outside bucket {bucket}: {uri}"}
            continue
        if primary_scheme == "gdrive" and parsed.scheme == "file":
            local = Path(url2pathname(parsed.path)).resolve()
            candidates = []
            for rid, root in drive_roots.items():
                if rid in locations.roots:
                    mount = locations.roots[rid].resolve()
                    if local != mount and local.is_relative_to(mount):
                        candidates.append((len(mount.parts), root, root.key_prefix + local.relative_to(mount).as_posix()))
            if not candidates:
                result[oid] = {"error": "Selected file does not belong to a configured Google Drive root"}
                continue
            depth = max(row[0] for row in candidates)
            matches = [(root, key) for size, root, key in candidates if size == depth]
            if len(matches) != 1:
                result[oid] = {"error": "Selected file belongs to ambiguous Google Drive roots"}
                continue
            root, key = matches[0]
            drive_keys.setdefault(root.bucket, {})[oid] = key
            continue
        if primary_scheme == "gdrive" and parsed.scheme != "gdrive":
            result[oid] = {"error": "Selected file has no exact Google Drive locator"}
            continue
        else:
            key = locations.key_for_uri(uri)
        if key and key != ".":
            keys[oid] = key
        else:
            result[oid] = {"error": f"Selected file's saved path names no storage key: {uri}"}
    for account, account_keys in drive_keys.items():
        heads = asyncio.run(_heads(account_keys, env, scheme="gdrive", bucket=account))
        for oid, key in account_keys.items():
            head = heads.get(key)
            result[oid] = ({"error": f"Selected file is unavailable at {key}"} if head is None else
                           {"bucket": account, "key": key, "object_version_id": head["version"], "size": head["size"],
                            "resolution_basis": SELECTED_SOURCE, "storage_scheme": "gdrive", "sha256": head["sha256"]})
    heads = asyncio.run(_heads(keys, env)) if keys else {}
    for oid, key in keys.items():
        head = heads.get(key)
        result[oid] = ({"error": f"Selected file is unavailable at {key}"} if head is None else
                       {"bucket": bucket, "key": key, "object_version_id": head["version"], "size": head["size"],
                        "resolution_basis": SELECTED_SOURCE,
                        "storage_scheme": primary_scheme,
                        **({"sha256": head["sha256"]} if primary_scheme == "gdrive" else {})})
    if uploads:
        heads = asyncio.run(_heads(uploads, env, scheme=upload_scheme, bucket=upload_bucket))
        for oid, key in uploads.items():
            head = heads.get(key)
            result[oid] = (
                {"error": f"Selected file has no exact version in Linode at {key}"}
                if not head or head["version"] == "null" else
                {"bucket": upload_bucket, "key": key, "object_version_id": head["version"], "size": head["size"],
                 "storage_scheme": upload_scheme, "resolution_basis": SELECTED_SOURCE}
            )
    return result


def selected_source_resolver(env: dict[str, str]):
    """The Container Studio source resolver for this host (``pins`` contract): ``resolve_selected`` bound to ``env``."""
    return lambda sources: resolve_selected(sources, env)
