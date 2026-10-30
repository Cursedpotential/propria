"""Adapt the existing Case Vault placement unit and finalized receipt to SurrealFS.

This is a pure, read-only map, not a second catalog or an acceptance decision.
Callers must obtain both records through the existing restricted source_placement_api
reader. A finalized receipt proves earlier placement verification, not present B2 availability.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from .surrealfs_units import (
    UnitProjectionError,
    _revision,
    _text,
    _unit_id,
)


def _location(value: object, *, final: bool) -> dict[str, str]:
    """Normalize one existing placement.Location without synthesizing provider coordinates."""
    if not isinstance(value, Mapping):
        raise UnitProjectionError("missing recorded placement location")
    provider = _text(value.get("provider"), "location provider", 100)
    bucket = value.get("bucket", "")
    if not isinstance(bucket, str) or len(bucket) > 256 or "\x00" in bucket:
        raise UnitProjectionError("invalid recorded location bucket")
    key = _text(value.get("key"), "location key")
    version = value.get("version_id", "")
    if not isinstance(version, str) or len(version) > 1024:
        raise UnitProjectionError("invalid recorded location version")
    if final and (provider != "b2" or not bucket or not version.strip()):
        raise UnitProjectionError("final home has no exact B2 version pin")
    return {
        "provider": provider,
        "bucket": bucket,
        "key": key,
        "provider_version_id": version,
    }


def accepted_from_placement(
    unit: Mapping[str, Any],
    receipt: Mapping[str, Any],
) -> dict[str, Any]:
    """Build an accepted-unit read model from two actual Case Vault APIs.

    Inputs: server-authorized placement.Unit and placement.Receipt readbacks.
    Output: accepted-unit projection input for prepare_unit_projection.
    Effects: none. Use only after the current source-placement writer finalized
    a receipt; this function cannot authorize caller-supplied JSON by itself.
    """
    if not isinstance(unit, Mapping) or not isinstance(receipt, Mapping):
        raise UnitProjectionError("missing PG placement authority readback")
    unit_id = _unit_id(unit.get("unit_id"))
    if unit_id != receipt.get("unit_id"):
        raise UnitProjectionError("unit and finalized receipt identify different sources")
    revision = _revision(unit.get("revision"))
    member_revision = _revision(unit.get("member_revision"))
    if str(member_revision) != str(_revision(receipt.get("member_revision"))):
        raise UnitProjectionError("accepted membership revision differs from placement")
    content_version = _text(unit.get("content_version"), "unit content version")
    if receipt.get("content_version") != content_version:
        raise UnitProjectionError("final placement content version differs")
    receipt_id = _text(receipt.get("receipt_id"), "finalized receipt ID")
    if unit.get("identity_verified") is not True:
        raise UnitProjectionError("unverified unit identity is not an accepted package")
    identity_ref = _text(unit.get("identity_ref"), "existing source identity")
    if not isinstance(unit.get("members"), list):
        raise UnitProjectionError("accepted unit membership is missing")
    receipt_home = _location(receipt.get("home"), final=False)
    unit_home = _location(unit.get("final_home"), final=False)
    if receipt_home != unit_home or unit_home["provider"] != "b2":
        raise UnitProjectionError("final placement home changed")
    listed = unit.get("final_members")
    placed = receipt.get("members")
    if not isinstance(listed, list) or not isinstance(placed, list):
        raise UnitProjectionError("finalized member readback is missing")
    by_id: dict[str, dict[str, Any]] = {}
    for p in placed:
        if not isinstance(p, Mapping):
            raise UnitProjectionError("invalid finalized placement member")
        member_id = _text(p.get("member_id"), "member ID", 512)
        if member_id in by_id:
            raise UnitProjectionError("duplicate finalized receipt member")
        by_id[member_id] = dict(p)
    by_unit: dict[str, dict[str, Any]] = {}
    for p in listed:
        if not isinstance(p, Mapping):
            raise UnitProjectionError("invalid finalized catalog member")
        member_id = _text(p.get("member_id"), "member ID", 512)
        if member_id in by_unit:
            raise UnitProjectionError("duplicate finalized catalog member")
        by_unit[member_id] = dict(p)
    if by_id != by_unit:
        raise UnitProjectionError("receipt and catalog final member versions differ")
    mapped: list[dict[str, Any]] = []
    missing: list[str] = []
    seen: set[str] = set()
    for member in unit["members"]:
        if not isinstance(member, Mapping):
            raise UnitProjectionError("invalid authoritative member")
        member_id = _text(member.get("member_id"), "member ID", 512)
        if member_id in seen:
            raise UnitProjectionError("duplicate authoritative member")
        seen.add(member_id)
        native_path = _text(member.get("native_path"), "native path")
        placed_member = by_id.get(member_id)
        originals = []
        if placed_member is not None:
            if placed_member.get("verified") is not True:
                raise UnitProjectionError("accepted B2 final member was not independently verified")
            if (
                placed_member.get("sha256") != member.get("sha256")
                or placed_member.get("bytes") != member.get("bytes")
            ):
                raise UnitProjectionError("finalized member bytes differ from accepted source")
            originals.append(_location(placed_member.get("location"), final=True))
        else:
            if member.get("required") is True:
                raise UnitProjectionError("required native member absent from final placement")
            missing.append(member_id)
        received = _location(member.get("source"), final=False)
        mapped.append({
            "member_id": member_id,
            # These are actual placement.Unit identities, not fake context.source_version UUIDs.
            "source_ref": identity_ref,
            "source_version_ref": content_version,
            "source_kind": "placement_member",
            "identity_domain": "source_placement",
            "native_locator": native_path,
            "originals": originals,
            "received_source": received,
        })
    if set(by_id) != seen.intersection(by_id):
        raise UnitProjectionError("finalized receipt mentions a member outside the accepted unit")
    unit_metadata = {
        field: _text(unit.get(field), field, 512)
        for field in ("unit_slug", "boundary", "category", "decision_ref")
    }
    unit_metadata["identity_ref"] = identity_ref
    if unit.get("package_format"):
        unit_metadata["package_format"] = _text(
            unit["package_format"], "package format", 512
        )
    return {
        "unit_id": unit_id,
        "revision": revision,
        "unit_metadata": unit_metadata,
        "member_revision": member_revision,
        "content_version": content_version,
        "acceptance_state": "accepted",
        "authority_kind": "source_placement_receipt",
        "pg_manifest_ref": receipt_id,
        "nested_unit_ids": [],  # Existing placement.Unit has no invented parent/child contract.
        "missing_member_refs": missing,
        "members": mapped,
    }


class PlacementCatalogReadPort(Protocol):
    """Read authenticated source-placement API records from the existing catalog only."""

    async def read_unit(self, unit_id: str) -> Mapping[str, Any] | None:
        """Read one existing placement.Unit without creating or revising it."""

    async def read_receipt(self, receipt_id: str) -> Mapping[str, Any] | None:
        """Read a completed placement.Receipt using its existing immutable identifier."""


@dataclass(frozen=True)
class PlacementAcceptedReader:
    """Bridge existing PG placement read methods to the SurrealFS accepted-unit reader.

    Caller injects the already trusted finalized receipt ID from a placement
    transaction, never derives it from a source path or an arbitrary workbench label.
    """

    catalog: PlacementCatalogReadPort
    finalized_receipt_id: str

    def __post_init__(self) -> None:
        """Validate the exact receipt coordinate before scheduling any catalog read."""
        if self.catalog is None:
            raise UnitProjectionError("a scoped source-placement reader is required")
        _text(self.finalized_receipt_id, "finalized receipt ID")

    async def read_accepted_unit(
        self, unit_id: str, revision: str
    ) -> Mapping[str, Any] | None:
        """Return accepted metadata or None only for a confirmed absent unit/revision.

        Inputs are caller-authorized exact unit/revision and server-held receipt ID.
        Effects: two existing restricted API reads; no write, classification or B2 GET.
        """
        unit_id = _unit_id(unit_id)
        revision = _revision(revision)
        unit = await self.catalog.read_unit(unit_id)
        if unit is None:
            return None
        if _revision(unit.get("revision")) != revision:
            return None
        receipt = await self.catalog.read_receipt(self.finalized_receipt_id)
        if receipt is None:
            raise UnitProjectionError("finalized placement receipt unavailable")
        return accepted_from_placement(unit, receipt)


@dataclass(frozen=True)
class ExistingIntakePlacementReader:
    """Reuse the already installed authenticated Intake -> Go placement relay.

    Calls only existing GET /reference-import/placement/units and /receipts.
    No new HTTP client, token reader, table permission or service is created.
    """

    mode: str = "LIVE"

    def __post_init__(self) -> None:
        """Require an explicit supported operating-mode read context."""
        if self.mode not in {"LIVE", "DEV"}:
            raise UnitProjectionError("invalid source placement operating mode")

    async def read_unit(self, unit_id: str) -> Mapping[str, Any] | None:
        """Read an exact current unit through the reused shared placement service."""
        # The relay already validates and authenticates this path; check locally first.
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", _unit_id(unit_id)):
            raise UnitProjectionError("unit ID is not valid for the existing relay")
        from ..shared_placement import shared_placement_request

        return await shared_placement_request("GET", f"/units/{unit_id}", mode=self.mode)

    async def read_receipt(self, receipt_id: str) -> Mapping[str, Any] | None:
        """Read one finalized receipt through the same restricted source authority."""
        receipt_id = _text(receipt_id, "finalized receipt", 256)
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", receipt_id):
            raise UnitProjectionError("receipt ID is not valid for the existing relay")
        from ..shared_placement import shared_placement_request

        return await shared_placement_request("GET", f"/receipts/{receipt_id}", mode=self.mode)
