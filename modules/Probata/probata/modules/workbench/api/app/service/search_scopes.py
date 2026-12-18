"""The four stage scopes of the one search (which Unity catalog files a search may return), plus ``code``.

``code`` is not a stage: it searches the platform's own code index, Unity ``platform_bldr.code.entries``, through
``app.service.search_code`` (bldrindex, 2026-11-16).

Matt, 2026-11-16 09:24 (docs/OWNER-RULES.md "Search module and its scopes"): one search module on the Unity index,
four scopes named by stage, each "the same Unity catalog filtered to the files at that stage":

- ``file_system``: every file in ``casevault.index.files`` (bulk, unsorted, in place). No filter.
- ``platform``: files in packages placed into containers. The registration is what container placement writes
  (``propria_containerkit.placement.PlacementStore.publish``, run by ``ContainerPlacementWorkflow`` through
  ``server/studio/placement.py``): one ``cs_audit`` record per published plan, ``kind = 'placement_publication'``, in
  Container Studio's store (SurrealDB ``container_studio``/``workspace``), whose ``receipt_json.members`` list each
  file's ``bucket``, source ``key``, container ``destination`` and ``sha1``. The newest publication per container
  counts. A catalog row is in scope when its location is a member's source or destination ``b2:<bucket>/<key>``, or
  its sha1 is a member's sha1. Folders and prefixes never decide membership (owner 2026-11-05).
- ``analysis`` and ``evidence``: no stage record exists yet (no analysis-approval flag; no ``evidence`` namespace,
  checked live 2026-11-16), so these raise ``ScopeNotAvailable`` naming what is missing.

Byline: Claude Code · Opus 5.5 · 2026-11-16
"""

from __future__ import annotations

import base64
import json
from typing import Any

import httpx

from app.config import settings
from app.service import search_cache
from app.service.search_catalog import (
    _QUALITY_COLUMNS,
    _TIMEOUT,
    _delta_options,
    _file_row,
    _locator,
    _read_secret,
    _required,
    _table_location,
)

# "code" (bldrindex, 2026-11-16) is not a stage: it searches the platform's own code index, Unity
# platform_bldr.code.entries (Matt 09:44: "before working on any function or schema or code or feature you pull the
# index first"), through app.service.search_code.
SCOPES = ("file_system", "platform", "analysis", "evidence", "code")


class ScopeNotAvailable(RuntimeError):
    """A scope whose stage record does not exist yet; routes answer 501 with this message."""


# STUB: analysis and evidence scopes. The stage records they filter by are not built: Matt's analysis approval is
# "really probably just a database flag" (2026-11-14 15:02) with no schema yet, and the evidence database is empty
# and absent (no `evidence` namespace on surreal-analysis, 2026-11-16). Tracked in modules/Consignatio/docs/URGENT-TODO.md.
_MISSING = {
    "analysis": "Analysis search is not available yet: there is no record of files Matt approved into analysis "
                "(the analysis approval flag has no schema yet). Use scope=platform or scope=file_system.",
    "evidence": "Evidence search is not available yet: the evidence database does not exist until Matt promotes "
                "something to evidence. Use scope=platform or scope=file_system.",
}


def check(scope: str) -> None:
    """Raise ValueError for an unknown scope and ScopeNotAvailable for a stage with no record yet; else return."""
    if scope not in SCOPES:
        raise ValueError(f"scope must be one of {SCOPES}, got {scope!r}")
    if scope in _MISSING:
        raise ScopeNotAvailable(_MISSING[scope])


def note(scope: str, kind: str) -> str | None:
    """A plain sentence on what a scoped result can leave out, for the response envelope; None when nothing."""
    if scope == "platform" and kind in ("vectors", "both"):
        return "Vector rows come only from placed files that have stored vectors; most files have none yet."
    if scope == "code":
        return ("Code index (Unity platform_bldr.code.entries): every word must match a name, path, kind or first "
                "docstring line; each row names the commit it was indexed from. kind is ignored.")
    return None


async def platform_members() -> dict[str, Any]:
    """Read the files container placement registered, from Container Studio's placement publications.

    Output: ``{"locations": {"b2:<bucket>/<key>", ...}, "sha1": {...}, "container": {location or sha1: ctr_id}}``,
    from the newest ``cs_audit`` ``placement_publication`` of each container (source key and container destination
    both count). Side effects: one read-only SQL call with the search login (``search_surreal_*``) on namespace
    ``search_studio_ns``, database ``search_studio_db``. Raises RuntimeError naming the failing step.
    """
    label = "platform scope"
    surreal = _required(settings.search_surreal_url, label, "search_surreal_url")
    password = _read_secret(settings.search_surreal_pass_file, label, "search_surreal_pass_file")
    basic = base64.b64encode(f"{settings.search_surreal_user}:{password}".encode()).decode()
    sql = ("SELECT container_id, published_at, receipt_json FROM cs_audit "
           "WHERE kind = 'placement_publication' ORDER BY published_at DESC;")
    headers = {"Authorization": f"Basic {basic}", "Accept": "application/json",
               "Surreal-NS": settings.search_studio_ns, "Surreal-DB": settings.search_studio_db}
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            answer = await client.post(f"{surreal}/sql", headers=headers, content=sql)
    except httpx.HTTPError as error:
        raise RuntimeError(f"{label}: SurrealDB unreachable at {surreal}/sql: {error or type(error).__name__}") from error
    if answer.status_code >= 400:
        raise RuntimeError(f"{label}: SurrealDB answered {answer.status_code}: {answer.text[:300]}")
    statement = (answer.json() or [{}])[0]
    if statement.get("status") != "OK":
        raise RuntimeError(f"{label}: placement publication read failed: {str(statement.get('result'))[:300]}")
    found: dict[str, Any] = {"locations": set(), "sha1": set(), "container": {}}
    seen: set[str] = set()
    for record in statement.get("result") or []:  # newest first: the first publication per container counts
        container = record.get("container_id") or ""
        if container in seen:
            continue
        seen.add(container)
        try:
            members = json.loads(record.get("receipt_json") or "{}").get("members") or []
        except ValueError:
            raise RuntimeError(f"{label}: publication of {container} has unreadable receipt_json") from None
        for member in members:
            bucket = member.get("bucket")
            names = [f"b2:{bucket}/{member[k]}" for k in ("key", "destination") if bucket and member.get(k)]
            sha1 = str(member.get("sha1") or "").lower()
            for name in names + ([sha1] if sha1 else []):
                found["container"].setdefault(name, container)
            found["locations"].update(names)
            if sha1:
                found["sha1"].add(sha1)
    return found


def member_vector_sql(embedding: list[float], members: dict[str, Any], limit: int) -> str:
    """SurrealQL that ranks only the placed files' stored vectors in ``propria.index``, in ``fn::vector_search``'s shape.

    Inputs: the query embedding, ``platform_members`` output and a row cap. Output: one SQL text whose last statement
    returns ``[{id, locators, model, distance, files}]`` ordered by cosine distance. The chunks are those whose
    ``chunk_file`` row has a member's sha1 or a member's B2 key as ``locator_path``; ranking is exact over them (no
    approximate cut-off). Read-only. Byline: Claude Code · Opus 5.5 · 2026-11-16
    """
    keys = sorted(location.split("/", 1)[1] for location in members["locations"] if "/" in location)
    return (
        f"LET $e = {json.dumps(embedding)}; LET $s = {json.dumps(sorted(members['sha1']))}; "
        f"LET $k = {json.dumps(keys)}; "
        "LET $ids = array::distinct((SELECT VALUE chunk FROM chunk_file WHERE sha1 IN $s OR locator_path IN $k)); "
        "RETURN (SELECT id, locators, model, vector::distance::cosine(embedding, $e) AS distance FROM $ids "
        f"ORDER BY distance LIMIT {int(limit)}).map(|$h: any| {{ id: meta::id($h.id), locators: $h.locators, "
        "model: $h.model, distance: $h.distance, files: (SELECT locator_path, sha1, catalog_original_location, "
        "file_id, catalog_version, match, candidates FROM chunk_file WHERE chunk = $h.id) });"
    )


def member_rows_sync(members: dict[str, Any]) -> list[dict[str, Any]]:
    """Catalog rows (search row shape plus ``file_id``, ``container_id``) for the placed members, from Unity.

    Synchronous: callers run it in a thread. Reads the local cache when built, else a filtered read of the Delta
    table in the registered catalog. Every copy whose location or sha1 matches is returned. Raises RuntimeError naming the step.
    """
    label = "platform scope"
    locations, hashes = sorted(members["locations"]), sorted(members["sha1"])
    if not locations and not hashes:
        return []
    unity = _required(settings.search_unity_url, label, "search_unity_url")
    cached = search_cache.cursor(_locator(unity))
    if cached is not None:
        items = search_cache.by_location(cached, locations, hashes)
    else:
        try:
            import pyarrow.dataset as ds
            from deltalake import DeltaTable
        except ImportError as error:
            raise RuntimeError(f"{label}: deltalake and pyarrow are required ({error}); install them") from error
        location = _table_location(unity, "files", label)
        if location is None:
            raise RuntimeError(f"{label}: Unity table casevault.index.files is not registered at {unity}")
        expression = None
        if locations:
            expression = ds.field("current_location").isin(locations)
        if hashes:
            by_hash = ds.field("sha1").isin(hashes)
            expression = by_hash if expression is None else (expression | by_hash)
        columns = ["file_id", "provider", "bucket", "key", "current_location", "sha1", "size", "media_type"]
        try:
            dataset = DeltaTable(location, storage_options=_delta_options()).to_pyarrow_dataset()
            columns += [c for c in _QUALITY_COLUMNS if c in dataset.schema.names]  # the main search's quality view
            items = dataset.to_table(columns=columns, filter=expression).to_pylist()
        except Exception as error:  # deltalake raises its own error types
            raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return [with_container({**_file_row(item), "file_id": item.get("file_id")}, members) for item in items]


def in_members(row: dict[str, Any], members: dict[str, Any]) -> bool:
    """True when a search row is a placed member's file, by its current path or its sha1."""
    sha1 = (row.get("sha1") or "").lower()
    return row.get("path") in members["locations"] or bool(sha1 and sha1 in members["sha1"])


def with_container(row: dict[str, Any], members: dict[str, Any]) -> dict[str, Any]:
    """The row plus ``container_id``: the container whose placement registered this file (by path, then sha1)."""
    owners = members.get("container") or {}
    return {**row, "container_id": owners.get(row.get("path") or "") or owners.get((row.get("sha1") or "").lower())}


def name_match(row: dict[str, Any], words: str) -> bool | None:
    """None when *words* is not in the row's path (ignoring case); else True for an exact file name, False otherwise."""
    wanted = words.strip().lower()
    path = (row.get("path") or "").lower()
    if wanted not in path:
        return None
    return path.endswith("/" + wanted) or (row.get("filename") or "").lower() == wanted
