"""Open actor-scoped SurrealFS unit readers using explicit database credentials.

Inputs are server-selected connection coordinates and an authenticated actor, never
request-supplied credentials. Connections do not create schemas, accept packages,
publish projections, retrieve B2 bytes, or expose the donor's mutation tools.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from .surrealfs_units import (
    AcceptedUnitReader,
    UnitProjectionError,
    UnitProjectionReceipt,
    WorkspaceFilesystem,
    inspect_projected_unit,
    read_projected_member,
)


@dataclass(frozen=True)
class SurrealWorkspaceBinding:
    """Bind an authenticated actor to one private home in an explicit domain database.

    Inputs: trusted endpoint, intake/analysis namespace, database, actor, DB login.
    Output: immutable validated binding. Effects: none; password excluded from repr.
    Choose at server composition, not from an untrusted model/tool argument payload.
    """

    endpoint: str
    namespace: str
    database: str
    actor: str
    username: str
    password: str = field(repr=False)
    auth_level: str = "database"

    def __post_init__(self) -> None:
        """Reject implicit namespaces, privileged actors and credentials embedded in URLs."""
        parsed = urlsplit(self.endpoint)
        if (
            parsed.scheme not in {"ws", "wss"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path != "/rpc"
        ):
            raise UnitProjectionError("expected an explicit credential-free WebSocket RPC URL")
        if self.namespace not in {"intake", "analysis", "propria"}:
            raise UnitProjectionError(
                "workspace namespace must be explicit intake, analysis or propria"
            )
        if self.namespace == "propria" and self.database != "platform":
            raise UnitProjectionError("working data in propria must use the platform database")
        if self.auth_level not in {"database", "namespace", "root"}:
            raise UnitProjectionError("workspace authentication level must be explicit")
        for label, value in (("database", self.database), ("actor", self.actor)):
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
                raise UnitProjectionError(f"invalid explicit workspace {label}")
        if self.actor.lower() == "root":
            raise UnitProjectionError("root is not an application workspace actor")
        if not self.username or not self.password:
            raise UnitProjectionError("explicit database credentials are required")

    @property
    def base_path(self) -> str:
        """Return the private actor's unit root without accepting a caller-selected path."""
        return f"/home/{self.actor}/units"


@dataclass(frozen=True)
class SurrealUnitWorkspaceReader:
    """Expose exact unit readback and source-pointer return without filesystem mutation.

    Inputs: authenticated donor filesystem, trusted PG authority and actor binding.
    Output: read-only service facade; effects occur only when a read method is called.
    Choose for Workbench/Activity consumers; source-byte retrieval remains separate.
    """

    _fs: WorkspaceFilesystem = field(repr=False)
    _authority: AcceptedUnitReader = field(repr=False)
    _binding: SurrealWorkspaceBinding = field(repr=False)

    async def inspect(self, unit_id: str, revision: str) -> UnitProjectionReceipt:
        """Read all persisted pointers against the current exact PG manifest, without repair."""
        return await inspect_projected_unit(
            self._fs,
            self._authority,
            unit_id=unit_id,
            revision=revision,
            base_path=self._binding.base_path,
        )

    async def member(self, unit_id: str, revision: str, member_id: str) -> dict[str, Any]:
        """Return an exact member pointer after PG and persisted-manifest comparison only."""
        return await read_projected_member(
            self._fs,
            self._authority,
            unit_id=unit_id,
            revision=revision,
            base_path=self._binding.base_path,
            member_id=member_id,
        )


@asynccontextmanager
async def open_surreal_unit_workspace(
    binding: SurrealWorkspaceBinding,
    authority: AcceptedUnitReader,
) -> AsyncIterator[SurrealUnitWorkspaceReader]:
    """Connect the real SurrealFS donor to one database-scoped, actor-bound unit reader.

    Inputs: server-selected binding and existing scope-checked PG acceptance reader.
    Output: read-only unit reader. Effects: sign in, select DB, close owned connection.
    Choose for cold runtime reads; schema provisioning and serialized publishing are
    separate deployment/Activity responsibilities. No schema runs on connection.
    """
    from surrealdb import AsyncSurreal
    from surrealfs import SurrealFs

    if authority is None:
        raise UnitProjectionError("a scoped accepted-unit authority is required")
    async with AsyncSurreal(binding.endpoint) as db:
        await db.signin(
            {
                "namespace": binding.namespace,
                "database": binding.database,
                "username": binding.username,
                "password": binding.password,
            }
        )
        await db.use(binding.namespace, binding.database)
        yield SurrealUnitWorkspaceReader(
            SurrealFs(db, user=binding.actor),
            authority,
            binding,
        )
