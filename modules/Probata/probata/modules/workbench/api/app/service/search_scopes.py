"""The four stage scopes of the one search: which Unity catalog files a search may return.

Matt, 2026-11-16 09:24 (docs/OWNER-RULES.md "Search module and its scopes"): one search module on the Unity index,
four scopes named by stage, each "the same Unity catalog filtered to the files at that stage":

- ``file_system``: every file in ``casevault.index.files`` (bulk, unsorted, in place). No filter.
- ``platform``: files in packages Matt adopted into containers. Membership is Container Studio's record in SurrealDB
  ``propria.platform`` (``package.members[*].file`` and the ``member`` overflow table). A catalog row counts when its
  ``current_location`` is a member's ``b2:<bucket>/<key>`` or its sha1 is a member's sha1 (a consolidated file keeps
  its content). Folders and prefixes never decide membership (owner 2026-11-05).
- ``analysis`` and ``evidence``: no stage record exists yet (no analysis-approval flag; no ``evidence`` namespace,
  checked live 2026-11-16), so these raise ``ScopeNotAvailable`` naming what is missing.

Byline: Claude Code · Opus 5.5 · 2026-11-16
"""

from __future__ import annotations

import base64
from typing import Any

import httpx

from app.config import settings
from app.service import search_cache
from app.service.search_catalog import (
    _TIMEOUT,
    _delta_options,
    _file_row,
    _locator,
    _read_secret,
    _required,
    _table_location,
)

SCOPES = ("file_system", "platform", "analysis", "evidence")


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
        return ("Vector hits are the nearest 100 over the whole index, then filtered to adopted files, "
                "so fewer than the limit can come back.")
    return None


async def platform_members() -> dict[str, set[str]]:
    """Read every adopted package member's file pointer from SurrealDB ``propria.platform``.

    Output: ``{"locations": {"b2:<bucket>/<key>", ...}, "sha1": {...}}``. Side effects: one read-only SQL call with
    the search login (``search_surreal_*``, database ``search_platform_db``). Members without a file pointer
    (record-pointer members) add nothing. Raises RuntimeError naming the failing step.
    """
    label = "platform scope"
    surreal = _required(settings.search_surreal_url, label, "search_surreal_url")
    password = _read_secret(settings.search_surreal_pass_file, label, "search_surreal_pass_file")
    basic = base64.b64encode(f"{settings.search_surreal_user}:{password}".encode()).decode()
    sql = "SELECT VALUE members.*.file FROM package; SELECT VALUE file FROM member;"
    headers = {"Authorization": f"Basic {basic}", "Accept": "application/json",
               "Surreal-NS": settings.search_surreal_ns, "Surreal-DB": settings.search_platform_db}
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            answer = await client.post(f"{surreal}/sql", headers=headers, content=sql)
    except httpx.HTTPError as error:
        raise RuntimeError(f"{label}: SurrealDB unreachable at {surreal}/sql: {error or type(error).__name__}") from error
    if answer.status_code >= 400:
        raise RuntimeError(f"{label}: SurrealDB answered {answer.status_code}: {answer.text[:300]}")
    files: list[dict[str, Any]] = []
    for statement in answer.json():
        if statement.get("status") != "OK":
            raise RuntimeError(f"{label}: membership read failed: {str(statement.get('result'))[:300]}")
        for value in statement.get("result") or []:
            files.extend(value if isinstance(value, list) else [value])  # package rows give a list of files
    found: dict[str, set[str]] = {"locations": set(), "sha1": set()}
    for file in files:
        if not isinstance(file, dict):
            continue
        if file.get("bucket") and file.get("key"):
            found["locations"].add(f"b2:{file['bucket']}/{file['key']}")
        if file.get("sha1"):
            found["sha1"].add(str(file["sha1"]).lower())
    return found


def member_rows_sync(members: dict[str, set[str]]) -> list[dict[str, Any]]:
    """Catalog rows (search row shape plus ``file_id``) for the adopted members, from Unity ``casevault.index.files``.

    Synchronous: callers run it in a thread. Reads the local cache when built, else a filtered read of the Delta
    table on B2. Every copy whose location or sha1 matches is returned. Raises RuntimeError naming the step.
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
            items = DeltaTable(location, storage_options=_delta_options()).to_pyarrow_dataset().to_table(
                columns=columns, filter=expression).to_pylist()
        except Exception as error:  # deltalake raises its own error types
            raise RuntimeError(f"{label}: reading Delta table {location} failed: {error}") from error
    return [{**_file_row(item), "file_id": item.get("file_id")} for item in items]


def in_members(row: dict[str, Any], members: dict[str, set[str]]) -> bool:
    """True when a search row is an adopted member's file, by its current path or its sha1."""
    sha1 = (row.get("sha1") or "").lower()
    return row.get("path") in members["locations"] or bool(sha1 and sha1 in members["sha1"])


def name_match(row: dict[str, Any], words: str) -> bool | None:
    """None when *words* is not in the row's path (ignoring case); else True for an exact file name, False otherwise."""
    wanted = words.strip().lower()
    path = (row.get("path") or "").lower()
    if wanted not in path:
        return None
    return path.endswith("/" + wanted) or (row.get("filename") or "").lower() == wanted
