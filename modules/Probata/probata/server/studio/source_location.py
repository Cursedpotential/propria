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
from urllib.parse import urlparse

import httpx

SELECTED_SOURCE = "selected_source"


async def _heads(keys: dict[str, str], env: dict[str, str] | None = None) -> dict[str, dict | None]:
    """One HEAD per distinct key with the configured primary storage client: ``{key: {version, size} | None}``."""
    from casebible_index.object_store import configured_credentials, open_object_store
    from propria_containerkit.locations import primary_storage_bucket

    credentials = configured_credentials()
    bucket = primary_storage_bucket(env)
    async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=20)) as client:
        store = open_object_store(credentials, bucket, client, vault=True)
        return {key: await store.head_optional(key) for key in sorted(set(keys.values()))}


def resolve_selected(sources: list[dict], env: dict[str, str]) -> dict[str, dict]:
    """Each source's B2 object as selected: ``{observation_id: row | {"error"}}``. Never searches; never raises per source."""
    from propria_containerkit.locations import SourceLocations, accepted_storage_schemes, primary_storage_bucket

    bucket = primary_storage_bucket(env)
    schemes = accepted_storage_schemes(env)
    locations = SourceLocations.from_environment(env)
    keys: dict[str, str] = {}
    result: dict[str, dict] = {}
    for source in sources:
        oid = source["observation_id"]
        uri = source.get("source_locator") or ""
        parsed = urlparse(uri)
        if parsed.scheme in schemes and parsed.netloc != bucket:
            result[oid] = {"error": f"Selected file is outside bucket {bucket}: {uri}"}
            continue
        key = locations.key_for_uri(uri)
        if key:
            keys[oid] = key
        else:
            result[oid] = {"error": f"Selected file's saved path names no B2 key: {uri}"}
    heads = asyncio.run(_heads(keys, env)) if keys else {}
    for oid, key in keys.items():
        head = heads.get(key)
        result[oid] = ({"error": f"Selected file is not in B2 at {key}"} if head is None else
                       {"bucket": bucket, "key": key, "object_version_id": head["version"], "size": head["size"],
                        "resolution_basis": SELECTED_SOURCE})
    return result


def selected_source_resolver(env: dict[str, str]):
    """The Container Studio source resolver for this host (``pins`` contract): ``resolve_selected`` bound to ``env``."""
    return lambda sources: resolve_selected(sources, env)
