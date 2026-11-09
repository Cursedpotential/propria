"""Read a Container Studio package's members straight from Container Studio's hosted store.

# STUB: bridge until Container Studio's listing API (container-studio.listing/v1, owned by the
# cs-create session) is deployed. Remove this module and read the listing instead the moment it
# lands; tracked in modules/Consignatio/docs/URGENT-TODO.md ("engine reads the container listing").

Inputs: CS_DB_URL, CS_DB_NAMESPACE, CS_DB_DATABASE, CS_DB_USERNAME and CS_DB_PASSWORD_FILE (the
same database login the Platform API's Container Studio uses). Outputs: member pins in the shape
PackageProcessWorkflow consumes. Effects: read-only SELECTs on ``cs_package`` and ``cs_occurrence``.
Container Studio stays the one owner of membership (owner, 2026-11-09 12:40); nothing here writes.

_Byline: Claude Code · Opus 5.5 · 2026-11-09_
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from temporalio.exceptions import ApplicationError

SOURCE_ROLE = "container_source"


def configured() -> bool:
    """Report whether the Container Studio login is configured.

    Inputs: environment. Output: True when every CS_DB_* setting is present. Effects: none.
    """
    keys = (
        "CS_DB_URL",
        "CS_DB_NAMESPACE",
        "CS_DB_DATABASE",
        "CS_DB_USERNAME",
        "CS_DB_PASSWORD_FILE",
    )
    return all(os.environ.get(key) for key in keys)


@asynccontextmanager
async def studio_session():
    """Open one database-level session on Container Studio's namespace and database.

    Inputs: the CS_DB_* settings. Output: a connected AsyncSurreal client. Effects: one
    connection, closed on exit. Raises a non-retryable error naming the missing setting.
    """
    from surrealdb import AsyncSurreal

    if not configured():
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


async def package_members(package_id: str) -> dict | None:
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
