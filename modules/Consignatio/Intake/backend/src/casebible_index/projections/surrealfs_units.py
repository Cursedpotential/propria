"""Project existing authoritative atomic-unit metadata into a SurrealFS working tree.

Input is an already accepted, scope-checked PostgreSQL catalog snapshot obtained through
an injected authority reader. This adapter never discovers/accepts units or reads B2 bytes.
SurrealFS files contain source pointers and metadata, not copies of original files.
"""

from __future__ import annotations

import json
import re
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


_SAFE_UNIT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,299}$")


def _unit_id(value: object) -> str:
    """Retain established placement string IDs and canonical UUIDs without path injection."""
    if not isinstance(value, str) or value in {".", ".."} or not _SAFE_UNIT_ID.fullmatch(value):
        raise UnitProjectionError("invalid existing stable unit ID")
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError):
        return value  # Placement's existing stable IDs include non-UUID forms such as unit-foo.
    if parsed.int == 0 or str(parsed) != value:
        raise UnitProjectionError("noncanonical UUID unit ID")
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
    unit_id, revision = _unit_id(requested_unit_id), _revision(requested_revision)
    base_path = _path(base_path)
    if not isinstance(accepted, Mapping):
        raise UnitProjectionError("accepted catalog revision is unavailable")
    if accepted.get("unit_id") != unit_id or _revision(accepted.get("revision")) != revision:
        raise UnitProjectionError("PG accepted unit identity or revision changed")
    if accepted.get("acceptance_state") != "accepted":
        raise UnitProjectionError("unit is not an accepted catalog revision")
    members = accepted.get("members")
    if not isinstance(members, list):
        raise UnitProjectionError("authoritative membership list is unavailable")
    missing = _string_list(accepted.get("missing_member_refs", []), "missing member reference")
    authority_kind = _text(
        accepted.get("authority_kind", "accepted_pg_catalog_revision"), "authority kind", 128
    )
    studio = authority_kind == "container_studio_placement_receipt"
    ref_field = "studio_receipt_ref" if studio else "pg_manifest_ref"
    manifest_ref = _text(accepted.get(ref_field), "authoritative manifest ref")
    member_revision = accepted.get("member_revision")
    if member_revision is not None:
        member_revision = _revision(member_revision)
    content_version = accepted.get("content_version")
    if content_version is not None:
        content_version = _text(content_version, "content version")
    incoming_metadata = accepted.get("unit_metadata", {})
    if not isinstance(incoming_metadata, Mapping):
        raise UnitProjectionError("invalid authoritative unit metadata")
    metadata_fields = {
        "unit_slug", "boundary", "category", "package_format", "decision_ref", "identity_ref"
    }
    if studio:
        metadata_fields.update({
            "container_id", "membership_revision_id", "placement_plan_digest",
            "publication_receipt_id", "relocation_receipt_id",
        })
    if set(incoming_metadata) - metadata_fields:
        raise UnitProjectionError("unrecognized authoritative unit metadata")
    unit_metadata: dict[str, str] = {}
    for field, value in incoming_metadata.items():
        unit_metadata[field] = _text(value, field, 512)
    nested = [_unit_id(child) for child in _string_list(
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
        received_source = member.get("received_source")
        if received_source is not None:
            if not isinstance(received_source, Mapping):
                raise UnitProjectionError("invalid received source location")
            received_source = {
                "provider": _text(received_source.get("provider"), "received provider", 100),
                "bucket": received_source.get("bucket", ""),
                "key": _text(received_source.get("key"), "received source key"),
                "provider_version_id": (
                    _text(received_source["provider_version_id"], "received source version")
                    if received_source.get("provider_version_id")
                    else None
                ),
            }
            if (
                not isinstance(received_source["bucket"], str)
                or len(received_source["bucket"]) > 256
            ):
                raise UnitProjectionError("invalid received source bucket")
        pointer_path = f"members/{len(summaries):06d}.source.json"
        pointer = {
            "member_id": member_id,
            "identity_domain": _text(
                member.get("identity_domain", "registered_context_source"),
                "identity domain", 128,
            ),
            "source_ref": source_ref,
            "source_version_ref": source_version_ref,
            "source_kind": source_kind,
            "native_locator": native_locator,
            "originals": source_occurrences,
            "received_source": received_source,
            "read_mode": "source_return_via_authorized_resolver",
            "source_availability": (
                "version_reference_recorded" if source_occurrences
                else "requires_original_resolution"
            ),
        }
        files.append((f"{revision_root}/{pointer_path}", _json(pointer)))
        summaries.append({"member_id": member_id, "pointer": pointer_path})
    manifest = {
        "contract": "propria-surrealfs-studio-workspace-v1" if studio else "propria-surrealfs-unit-reference-v1",
        "unit_id": unit_id,
        "revision": revision,
        "acceptance_state": "accepted",
        ref_field: manifest_ref,
        "authority_kind": authority_kind,
        "member_revision": member_revision,
        "content_version": content_version,
        "unit_metadata": unit_metadata,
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
    unit_id, revision = _unit_id(unit_id), _revision(revision)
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


async def inspect_projected_unit(
    fs: WorkspaceFilesystem,
    authority: AcceptedUnitReader,
    *,
    unit_id: str,
    revision: str,
    base_path: str,
) -> UnitProjectionReceipt:
    """Cold-read one complete logical unit against its current accepted PG revision.

    Inputs: actor-scoped SurrealFS and accepted-catalog readers, exact unit/revision.
    Output: verified pointer counts; effects: reads only, never a B2 GET or writer.
    Choose for post-restart unit integrity inspection, not immediate publish receipts.
    """
    unit_id, revision = _unit_id(unit_id), _revision(revision)
    accepted = await authority.read_accepted_unit(unit_id, revision)
    if accepted is None:
        raise UnitProjectionError("accepted catalog unit/revision unavailable on readback")
    plan = prepare_unit_projection(
        accepted, requested_unit_id=unit_id, requested_revision=revision, base_path=base_path
    )
    verified = 0
    for path, expected in plan.files:
        if not await fs.exists(path):
            raise UnitProjectionError("persisted SurrealFS unit projection is incomplete")
        if await fs.read_text(path) != expected:
            raise UnitProjectionConflict("persisted SurrealFS unit differs from accepted catalog")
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
        status="verified",
    )


async def read_projected_member(
    fs: WorkspaceFilesystem,
    authority: AcceptedUnitReader,
    *,
    unit_id: str,
    revision: str,
    base_path: str,
    member_id: str,
) -> dict[str, Any]:
    """Read a selected original-source pointer only after exact PG/SurrealFS comparison.

    Inputs: authorized accepted catalog reader, persisted SurrealFS and stable member ID.
    Output: stored pointer with provider/version/native locator; effects: reads only.
    Choose for an operator's Open Original action; a separate authorized B2 resolver
    must verify current availability and return bytes for that exact provider version.
    """
    unit_id, revision = _unit_id(unit_id), _revision(revision)
    member_id = _text(member_id, "member ID", 512)
    accepted = await authority.read_accepted_unit(unit_id, revision)
    if accepted is None:
        raise UnitProjectionError("accepted catalog unit/revision unavailable on source return")
    plan = prepare_unit_projection(
        accepted, requested_unit_id=unit_id, requested_revision=revision, base_path=base_path
    )
    manifest_path, manifest_data = plan.files[-1]
    if not await fs.exists(manifest_path):
        raise UnitProjectionError("persisted SurrealFS manifest is incomplete")
    if await fs.read_text(manifest_path) != manifest_data:
        raise UnitProjectionConflict("persisted SurrealFS manifest differs from accepted catalog")
    for path, expected in plan.files[:-1]:
        pointer = json.loads(expected)
        if pointer["member_id"] != member_id:
            continue
        if not await fs.exists(path):
            raise UnitProjectionError("selected SurrealFS source pointer is absent")
        if await fs.read_text(path) != expected:
            raise UnitProjectionConflict("selected SurrealFS pointer differs from accepted catalog")
        return pointer
    raise UnitProjectionError("member is not in this accepted catalog revision")
