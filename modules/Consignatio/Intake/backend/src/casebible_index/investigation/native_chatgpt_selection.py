"""Resolve a native export from one committed Studio membership association."""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .native_chatgpt_delta import _location
from .unit_catalog import identity


class StudioNativeSelection(BaseModel):
    """Name saved membership and package revisions without accepting source coordinates."""

    model_config = ConfigDict(extra="forbid")
    container_id: str = Field(min_length=1, max_length=512)
    membership_revision: StrictInt = Field(ge=1)
    package_revision: StrictInt = Field(ge=1)


def studio_selection(bundle, command, matter, package_id, association_id):
    """Bind one included association to a verified Studio revision and native generation.

    Inputs: server-owned bundle, explicit revisions, matter and package/member IDs. Output:
    exact worker source pins and frozen metadata. Effects: none. Refuse unsupported ranges
    rather than expanding a selected conversation or archive member to its containing object.
    """
    from propria_containerkit.membership import CONTRACT, fingerprint

    if (
        bundle.get("contract") != CONTRACT
        or bundle.get("container_id") != command.container_id
        or bundle.get("membership_revision") != command.membership_revision
        or not bundle.get("membership_revision_id")
        or not bundle.get("membership_digest")
        or fingerprint({k: v for k, v in bundle.items() if k != "manifest_digest"})
        != bundle.get("manifest_digest")
    ):
        raise HTTPException(409, "Saved membership bundle failed revision or digest verification")
    package = next((p for p in bundle["packages"] if p["package_id"] == package_id), None)
    if not package or package["package_revision"] != command.package_revision:
        raise HTTPException(409, "The package revision does not belong to this membership snapshot")
    association = next(
        (
            a
            for a in bundle["included_associations"]
            if a["association_id"] == association_id
            and a["package_id"] == package_id
            and a["decision"] == "include"
        ),
        None,
    )
    if not association:
        raise HTTPException(404, "The selected member is not included in this package revision")
    source = association["source"]
    if source.get("internal_locator"):
        raise HTTPException(409, "Native processing does not yet support this saved record range")
    definition = package["definition"]
    native = definition.get("identity") or {}
    if definition.get("kind") != "ai_conversation" or native.get("format") != "chatgpt_native_json":
        raise HTTPException(
            409, "The selected package is not a detected native ChatGPT JSON export"
        )
    uri = source.get("source_locator")
    provider_version = source.get("provider_version")
    if (
        not isinstance(uri, str)
        or not uri.startswith("b2://")
        or not provider_version
        or provider_version == "null"
        or source.get("version_state") != "pinned"
    ):
        raise HTTPException(409, "The selected member needs an exact B2 provider version")
    occurrence = source["source_occurrence_id"]
    membership = {
        "container_id": command.container_id,
        "membership_revision_id": bundle["membership_revision_id"],
        "membership_digest": bundle["membership_digest"],
        "manifest_digest": bundle["manifest_digest"],
        "package_id": package_id,
        "package_revision": command.package_revision,
        "association_id": association_id,
        "source_identity_basis": source["identity_basis"],
        "upstream_source_version_id": source.get("source_version_id"),
    }
    generation = identity(
        [
            "native-chatgpt-membership-v1",
            matter,
            bundle["manifest_digest"],
            package_id,
            association_id,
            uri,
            provider_version,
        ]
    )
    return {
        "source_occurrence_id": occurrence,
        "source_version_id": provider_version,
        "source_uri": uri,
        "unit_id": package_id,
        "membership_revision": bundle["membership_revision_id"],
        "processing_generation": generation,
        "account_scope": "unresolved:" + occurrence,
    }, membership


def authorized_b2_source(uri, roots):
    """Resolve a pinned object only inside a configured Workbench original source root."""
    try:
        bucket, key = _location(uri, "b2")
        loc = urlsplit(uri)
        plain_bucket = loc.hostname == bucket
    except ValueError:
        raise HTTPException(403, "The original locator is not a valid B2 object") from None
    if (
        not plain_bucket
        or loc.path != "/" + key
        or any(ord(char) < 32 for char in key)
        or not any(
            root.scheme == "b2"
            and root.bucket == bucket
            and (not root.key_prefix or key.startswith(root.key_prefix.rstrip("/") + "/"))
            for root in roots
        )
    ):
        raise HTTPException(403, "The original is outside configured B2 source roots")
    return bucket, key


def reopen_selection(frozen, matter, unit_id, member_id, generation):
    """Authorize one stored generation against its original matter and selection identifiers."""
    if not isinstance(frozen, dict) or frozen.get("matter_id") != matter:
        raise HTTPException(404, "Native generation is unavailable in this selection")
    pins = frozen.get("pins") or {}
    if (
        frozen.get("member_id") != member_id
        or pins.get("unit_id") != unit_id
        or pins.get("processing_generation") != generation
    ):
        raise HTTPException(404, "Native generation is unavailable in this selection")
    return pins
