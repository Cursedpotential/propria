"""Read adopted Studio membership and current B2 locations from the private Platform API.

Inputs: PROPRIA_PLACEMENT_PLATFORM_URL and the existing package ID. Outputs:
verified read pins retaining saved membership identity. Effects: metadata reads
only. Current processing uses the Platform's existing membership/location
resolver; legacy direct-store helpers remain historical compatibility code.
Container Studio remains the sole membership owner; nothing here writes.

Byline: Codex · GPT-6 · 2026-11-13.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlsplit

from temporalio.exceptions import ApplicationError

SOURCE_ROLE = "container_source"


def configured() -> bool:
    """Report the existing private Platform URL used by source-location workers."""
    return bool(os.environ.get("PROPRIA_PLACEMENT_PLATFORM_URL", "").strip())


@asynccontextmanager
async def studio_session():
    """Open one database-level session on Container Studio's namespace and database.

    Inputs: the CS_DB_* settings. Output: a connected AsyncSurreal client. Effects: one
    connection, closed on exit. Raises a non-retryable error naming the missing setting.
    """
    from surrealdb import AsyncSurreal

    if not all(
        os.environ.get(key)
        for key in (
            "CS_DB_URL",
            "CS_DB_NAMESPACE",
            "CS_DB_DATABASE",
            "CS_DB_USERNAME",
            "CS_DB_PASSWORD_FILE",
        )
    ):
        raise ApplicationError(
            "Set CS_DB_URL, CS_DB_NAMESPACE, CS_DB_DATABASE, CS_DB_USERNAME and "
            "CS_DB_PASSWORD_FILE so the worker can read Container Studio membership",
            non_retryable=True,
        )
    env = os.environ
    client = AsyncSurreal(env["CS_DB_URL"])
    await client.connect()
    try:
        await client.signin(
            {
                "namespace": env["CS_DB_NAMESPACE"],
                "database": env["CS_DB_DATABASE"],
                "username": env["CS_DB_USERNAME"],
                "password": Path(env["CS_DB_PASSWORD_FILE"]).read_text().strip(),
            }
        )
        await client.use(env["CS_DB_NAMESPACE"], env["CS_DB_DATABASE"])
        yield client
    finally:
        await client.close()


def rows_of(result) -> list[dict]:
    """Normalise one statement's result to a list of rows.

    Inputs: the SDK's answer for a single statement. Output: list of dicts. Effects: none.
    """
    if isinstance(result, list) and result and isinstance(result[0], list):
        result = result[0]
    return [row for row in (result or []) if isinstance(row, dict)]


async def select(client, sql: str, variables: dict) -> list[dict]:
    """Run one read-only statement. Inputs: client, SurrealQL and variables. Output: rows."""
    return rows_of(await client.query(sql, variables))


def pin_of(row: dict) -> tuple[str | None, int | None]:
    """Return (B2 version, size) recorded on an occurrence row, either of which may be absent."""
    payload = row.get("payload") or {}
    meta = payload.get("metadata") or {}
    version = payload.get("version_id") or meta.get("version_id") or meta.get("provider_version_id")
    size = payload.get("size") if payload.get("size") is not None else meta.get("size")
    return (version if version and version != "null" else None), size


async def legacy_package_members(package_id: str) -> dict | None:
    """List one Container Studio package's members with the pins of the original they live in.

    Inputs: a ``pkg_…`` package ID. Output: None when Container Studio has no such package,
    otherwise {container_id, members[]} where each member is {path, member_id, occurrence_id "",
    version_id "", b2_version, source_ref, byte_length, source_kind "", record_pointer, role}.
    A member that is a slice of a shared original (``record_pointer`` set, no pins of its own)
    takes the B2 version and size of the container's ``container_source`` row for the same URI.
    Effects: read-only. Raises a non-retryable error naming a member with no pinned B2 version.
    """
    async with studio_session() as client:
        packages = await select(
            client,
            "SELECT * FROM cs_package WHERE unit_id = $package LIMIT 1;",
            {"package": package_id},
        )
        if not packages:
            return None
        container_id = packages[0]["container_id"]
        occurrences = await select(
            client,
            "SELECT * FROM cs_occurrence WHERE package_id = $package "
            "ORDER BY path, record_pointer;",
            {"package": package_id},
        )
        uris = sorted({row["uri"] for row in occurrences if row.get("uri")})
        sources = await select(
            client,
            "SELECT * FROM cs_occurrence WHERE container_id = $container AND role = $role "
            "AND uri IN $uris;",
            {"container": container_id, "role": SOURCE_ROLE, "uris": uris},
        )
    originals = {row["uri"]: pin_of(row) for row in sources}
    members, seen = [], set()
    for row in occurrences:
        uri, path = row.get("uri"), row.get("path")
        if (
            not uri
            or not path
            or (row.get("payload") or {}).get("kind") in ("directory", "symlink")
        ):
            continue
        if (path, row.get("record_pointer")) in seen:
            continue
        seen.add((path, row.get("record_pointer")))
        version, size = pin_of(row)
        if version is None or size is None:
            version, size = originals.get(uri, (None, None))
        if not version or size is None:
            raise ApplicationError(
                f"Container Studio member {path} has no pinned B2 version and size",
                non_retryable=True,
            )
        members.append(
            {
                "path": path,
                "member_id": path,
                "occurrence_id": "",
                "version_id": "",
                "b2_version": version,
                "source_ref": uri,
                "byte_length": int(size),
                "source_kind": "",
                "record_pointer": row.get("record_pointer"),
                "role": row.get("role"),
            }
        )
    return {"container_id": container_id, "members": members}


def platform_origin() -> str:
    """Return the validated private Platform origin from PROPRIA_PLACEMENT_PLATFORM_URL, or raise non-retryable."""
    base = os.environ.get("PROPRIA_PLACEMENT_PLATFORM_URL", "").strip().rstrip("/")
    parsed = urlsplit(base)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path.strip("/")
        or parsed.query
        or parsed.fragment
    ):
        raise ApplicationError(
            "Set PROPRIA_PLACEMENT_PLATFORM_URL to the existing private Platform origin",
            non_retryable=True,
        )
    return base


async def container_home_folder(container_id: str) -> str:
    """Read one container's STORED home folder from the Platform (``<ctr_id>`` for a container created before Name + ID).

    Input: container ID. Output: the folder name under ``vault/propria-containers/``. Effects: one metadata GET.
    Never derives a folder from a label: the Platform returns what was stored at creation (Matt 2026-11-23 08:36).
    """
    import httpx

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(30, connect=10), follow_redirects=False
        ) as client:
            response = await client.get(
                platform_origin() + "/v1/studio/containers/" + quote(container_id, safe="") + "/home"
            )
    except httpx.RequestError as exc:
        raise ApplicationError(
            "Cannot reach the Platform container-home reader: " + type(exc).__name__
        ) from None
    data = response.json() if response.status_code == 200 else {}
    if data.get("container_id") != container_id or not data.get("home_folder"):
        raise ApplicationError(
            f"Platform did not return a home folder for {container_id} (HTTP {response.status_code})",
            non_retryable=400 <= response.status_code < 500,
        )
    return data["home_folder"]


async def package_members(package_id: str) -> dict | None:
    """Read exact adopted member locations from the existing private Platform API.

    Inputs: current Studio package ID. Output: committed members and verified B2
    read pins, retaining saved source identity. Effects: metadata HTTP read only;
    the Platform's publication/Unity resolver owns location resolution. No old
    candidate-table fallback or invented provider version is permitted.
    """
    import httpx

    base = platform_origin()
    try:
        async with httpx.AsyncClient(
            # No read limit: a package not yet in its home is moved first and the answer comes when the move
            # finished (Matt 2026-11-23 17:03); the step's own budget bounds the wait.
            timeout=httpx.Timeout(None, connect=10), follow_redirects=False
        ) as client:
            response = await client.get(
                base + "/v1/studio/packages/" + quote(package_id, safe="") + "/processing-input"
            )
    except httpx.RequestError as exc:
        raise ApplicationError(
            "Cannot reach the Platform source-location reader: " + type(exc).__name__
        ) from None
    if response.status_code != 200:
        try:
            body = response.json()
            detail = body.get("detail") if isinstance(body, dict) else None
        except ValueError:
            detail = None
        raise ApplicationError(
            str(
                detail
                or "Platform source-location read failed with HTTP " + str(response.status_code)
            ),
            non_retryable=400 <= response.status_code < 500,
        )
    data = response.json()
    if (
        not isinstance(data, dict)
        or data.get("contract") != "container-studio.processing-input/v1"
        or data.get("package_id") != package_id
    ):
        raise ApplicationError(
            "Platform processing input returned a different package or contract", non_retryable=True
        )
    return data


async def member_pin(package_id: str, path: str) -> dict | None:
    """Find one member of a Container Studio package by path, with its original's pins.

    Inputs: package ID and member path. Output: the member dict from package_members plus
    container_id, or None when the package or path is unknown. Effects: read-only.
    """
    listing = await package_members(package_id)
    if listing is None:
        return None
    for member in listing["members"]:
        if member["path"] == path:
            return {**member, "container_id": listing["container_id"]}
    return None
