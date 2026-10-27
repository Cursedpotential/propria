"""Project existing authoritative atomic-unit metadata into a SurrealFS working tree.

Input is an already accepted, scope-checked PostgreSQL catalog snapshot obtained through
an injected authority reader. This adapter never discovers/accepts units or reads B2 bytes.
SurrealFS files contain source pointers and metadata, not copies of original files.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID


class UnitProjectionError(ValueError):
    """Reject malformed, unavailable, or conflicting source-backed projections."""


class UnitProjectionConflict(UnitProjectionError):
    """Reject a changed payload for an already published immutable unit revision."""


class AcceptedUnitReader(Protocol):
    """Read only catalog-accepted revisions using existing server-side source authority."""

    async def read_accepted_unit(self, unit_id: str, revision: str) -> Mapping[str, Any] | None:
        """Return verified PG unit/members for an exact revision, or None if unavailable."""


class WorkspaceFilesystem(Protocol):
    """Use the installed SurrealFS async file API without constructing DB credentials."""

    async def exists(self, path: str) -> bool:
        """Check whether a logical SurrealFS path exists."""

    async def mkdir(self, path: str) -> Any:
        """Create a folder in the caller-authenticated SurrealFS workspace."""

    async def read_text(self, path: str) -> str:
        """Read a file's complete text for byte-identical idempotency verification."""

    async def write_text(self, path: str, content: str) -> Any:
        """Write an immutable pointer document when the path does not exist."""


@dataclass(frozen=True)
class UnitProjectionPlan:
    """Prevalidated, deterministic pointer files for one accepted PG manifest revision."""

    unit_id: str
    revision: str
    manifest_ref: str
    base_path: str
    directories: tuple[str, ...]
    files: tuple[tuple[str, str], ...]
    member_count: int
    pinned_original_count: int
    unresolved_member_count: int


@dataclass(frozen=True)
class UnitProjectionReceipt:
    """Report SurrealFS readback only; never imply original B2 or PG write verification."""

    unit_id: str
    revision: str
    manifest_ref: str
    workspace_path: str
    files_verified: int
    member_count: int
    pinned_original_count: int
    unresolved_member_count: int
    status: str = "projected"


def _uuid(value: object) -> str:
    """Validate a canonical existing unit ID without inventing another source identity."""
    if not isinstance(value, str):
        raise UnitProjectionError("unit ID must be an existing UUID")
    try:
        result = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise UnitProjectionError("unit ID must be an existing UUID") from exc
    if result.int == 0 or str(result) != value:
        raise UnitProjectionError("unit ID must be a canonical nonzero UUID")
    return value


def _revision(value: object) -> str:
    """Preserve a positive exact PG revision without JS floating-point or path coercion."""
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
        raise UnitProjectionError("expected an exact positive manifest revision")
    if value.startswith("0") or int(value) < 1 or int(value) > 2**63 - 1:
        raise UnitProjectionError("invalid manifest revision")
    return value


def _text(value: object, name: str, limit: int = 4096) -> str:
    """Keep an existing reference literal; never derive original locators from names."""
    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
        or value != value.strip()
        or "\x00" in value
        or "\r" in value
        or "\n" in value
    ):
        raise UnitProjectionError(f"invalid {name}")
    return value


def _path(path: str) -> str:
    """Validate a privileged actor-scoped SurrealFS root without interpreting B2 keys."""
    if (
        not isinstance(path, str)
        or not path.startswith("/")
        or path == "/"
        or "//" in path
        or "\\" in path
        or any(p in {"", ".", ".."} for p in path.split("/")[1:])
        or any(ord(c) < 32 for c in path)
        or path.endswith("/")
    ):
        raise UnitProjectionError("invalid privileged SurrealFS base path")
    return path


def _json(value: object) -> str:
    """Render deterministic compact UTF-8 JSON for exact SurrealFS readback."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _string_list(value: object, name: str) -> list[str]:
    """Validate an existing catalog list without truncating or reclassifying its members."""
    if not isinstance(value, list):
        raise UnitProjectionError(f"{name} must be a list")
    return [_text(item, name) for item in value]


def prepare_unit_projection(
    accepted: Mapping[str, Any], *, requested_unit_id: str, requested_revision: str, base_path: str
) -> UnitProjectionPlan:
    """Build a fully checked SurrealFS plan from one PG-accepted readback.

    Inputs: trusted accepted PG read model, requested unit/revision, actor-scoped base path.
    Output: deterministic virtual pointer files and directories. Effects: none.
    Choose before any SurrealFS write; never use caller-submitted membership as authority.
    """
    unit_id, revision = _uuid(requested_unit_id), _revision(requested_revision)
    base_path = _path(base_path)
    if not isinstance(accepted, Mapping):
        raise UnitProjectionError("accepted catalog revision is unavailable")
    if accepted.get("unit_id") != unit_id or _revision(accepted.get("revision")) != revision:
        raise UnitProjectionError("PG accepted unit identity or revision changed")
    if accepted.get("acceptance_state") != "accepted":
        raise UnitProjectionError("unit is not an accepted catalog revision")
    manifest_ref = _text(accepted.get("pg_manifest_ref"), "authoritative manifest ref")
    members = accepted.get("members")
    if not isinstance(members, list):
        raise UnitProjectionError("authoritative membership list is unavailable")
    missing = _string_list(accepted.get("missing_member_refs", []), "missing member reference")
    nested = [_uuid(child) for child in _string_list(
        accepted.get("nested_unit_ids", []), "nested unit reference"
    )]
    if len(set(nested)) != len(nested) or unit_id in nested:
        raise UnitProjectionError("duplicate/self-referencing nested unit")
    root = f"{base_path}/{unit_id}"
    revision_root = f"{root}/revisions/{revision}"
    directories = (
        base_path,
        root,
        f"{root}/revisions",
        revision_root,
        f"{revision_root}/members",
        f"{root}/working",
        f"{root}/derived",
    )
    files: list[tuple[str, str]] = []
    summaries: list[dict[str, str]] = []
    seen: set[str] = set()
    pinned = 0
    unresolved = 0
    # Sorting by the authoritative member ID gives idempotent paths on retry.
    for member in sorted(members, key=lambda value: str(value.get("member_id", ""))):
        if not isinstance(member, Mapping):
            raise UnitProjectionError("invalid authoritative member")
        member_id = _text(member.get("member_id"), "authoritative member ID")
        if member_id in seen:
            raise UnitProjectionError("duplicate accepted member ID")
        seen.add(member_id)
        source_ref = _text(member.get("source_ref"), "registered source ref")
        source_version_ref = _text(member.get("source_version_ref"), "source version ref")
        source_kind = _text(member.get("source_kind"), "source kind", 128)
        native_locator = member.get("native_locator")
        if native_locator is not None:
            native_locator = _text(native_locator, "native locator")
        originals = member.get("originals", [])
        if not isinstance(originals, list):
            raise UnitProjectionError("original occurrences must be a list")
        source_occurrences = []
        original_keys = set()
        for occurrence in originals:
            if not isinstance(occurrence, Mapping):
                raise UnitProjectionError("invalid original occurrence")
            provider = _text(occurrence.get("provider"), "provider", 100)
            bucket = _text(occurrence.get("bucket"), "bucket", 256)
            key = _text(occurrence.get("key"), "original key")
            version = _text(occurrence.get("provider_version_id"), "provider version ID")
            original_key = (provider, bucket, key, version)
            if original_key in original_keys:
                raise UnitProjectionError("duplicate exact original occurrence")
            original_keys.add(original_key)
            # Preserve opaque native identifiers. These are pointers, not SurrealFS symlinks.
            source_occurrences.append(
                dict(provider=provider, bucket=bucket, key=key, provider_version_id=version)
            )
            pinned += 1
        if not source_occurrences:
            unresolved += 1
        pointer_path = f"members/{len(summaries):06d}.source.json"
        pointer = {
            "member_id": member_id,
            "source_ref": source_ref,
            "source_version_ref": source_version_ref,
            "source_kind": source_kind,
            "native_locator": native_locator,
            "originals": source_occurrences,
            "read_mode": "source_return_via_authorized_resolver",
            "source_availability": (
                "version_reference_recorded" if source_occurrences
                else "requires_original_resolution"
            ),
        }
        files.append((f"{revision_root}/{pointer_path}", _json(pointer)))
        summaries.append({"member_id": member_id, "pointer": pointer_path})
    manifest = {
        "contract": "propria-surrealfs-unit-reference-v1",
        "unit_id": unit_id,
        "revision": revision,
        "acceptance_state": "accepted",
        "pg_manifest_ref": manifest_ref,
        "members": summaries,
        "member_count": len(members),
        "missing_member_refs": missing,
        "nested_unit_ids": nested,
        "originals_are_copies": False,
        "source_return": "authorized B2/version resolver, not a SurrealFS file read",
    }
    # Add the manifest last: retries can finish earlier pointer files after interruption.
    files.append((f"{revision_root}/manifest.json", _json(manifest)))
    return UnitProjectionPlan(
        unit_id, revision, manifest_ref, root, directories, tuple(files),
        len(members), pinned, unresolved
    )


async def _mkdir_tree(fs: WorkspaceFilesystem, directory: str) -> None:
    """Create a known logical hierarchy, never interpreting raw provider object paths."""
    current = ""
    for part in directory.split("/")[1:]:
        current += "/" + part
        if not await fs.exists(current):
            await fs.mkdir(current)


async def project_accepted_unit(
    fs: WorkspaceFilesystem,
    authority: AcceptedUnitReader,
    *,
    unit_id: str,
    revision: str,
    base_path: str,
) -> UnitProjectionReceipt:
    """Write immutable, retry-safe logical pointers after re-reading PG acceptance.

    Inputs: authenticated SurrealFS, authoritative PG reader, exact identity and root.
    Output: verified projection receipt. Effects: SurrealFS folder/pointer creation only.
    Choose after accepted source-unit registration; never copy B2 bytes or replace PG authority.
    A caller must serialize writers for the same unit/revision; SurrealFS exposes no CAS here.
    """
    unit_id, revision = _uuid(unit_id), _revision(revision)
    accepted = await authority.read_accepted_unit(unit_id, revision)
    if accepted is None:
        raise UnitProjectionError("accepted PG unit or revision unavailable")
    plan = prepare_unit_projection(
        accepted, requested_unit_id=unit_id, requested_revision=revision, base_path=base_path
    )
    # Fail before writing any new pointer if this immutable revision already conflicts.
    # The caller still serializes concurrent publishers; SurrealFS has no CAS here.
    for path, payload in plan.files:
        if await fs.exists(path) and await fs.read_text(path) != payload:
            raise UnitProjectionConflict("same accepted revision projected with different data")
    for directory in plan.directories:
        await _mkdir_tree(fs, directory)
    verified = 0
    for path, payload in plan.files:
        if await fs.exists(path):
            if await fs.read_text(path) != payload:
                raise UnitProjectionConflict("same accepted revision projected with different data")
        else:
            await fs.write_text(path, payload)
        if await fs.read_text(path) != payload:
            raise UnitProjectionError("SurrealFS pointer readback differs from input")
        verified += 1
    return UnitProjectionReceipt(
        plan.unit_id,
        plan.revision,
        plan.manifest_ref,
        plan.base_path,
        verified,
        plan.member_count,
        plan.pinned_original_count,
        plan.unresolved_member_count,
    )
