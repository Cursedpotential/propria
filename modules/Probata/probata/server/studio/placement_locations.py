"""Resolve active location receipts for already placed Studio files."""

from __future__ import annotations

import json

from propria_containerkit.locations import (
    primary_storage_bucket,
    primary_storage_scheme,
    upload_storage_bucket,
    upload_storage_scheme,
)

from propria_containerkit.storage_config import ACTIVE_STORAGE_SCHEMES

RECOVERY_KIND = "placement_storage_recovery"


def active_stores(env=None):
    return {
        (primary_storage_scheme(env), primary_storage_bucket(env)),
        (upload_storage_scheme(env), upload_storage_bucket(env)),
    }


def active_source_stores(env=None):
    """Native input accounts, not additional canonical destination stores."""
    from propria_containerkit.storage_config import drive_source_roots

    return active_stores(env) | {(root.scheme, root.bucket) for root in drive_source_roots(env).values()}


def recovery_key(association_id: str, key: str, version: str) -> tuple[str, str, str]:
    return association_id, key, version


def recovered_locations(membership, container_id: str) -> dict:
    rows = membership._rows(
        "cs_audit", "kind = $kind AND container_id = $cid", {"kind": RECOVERY_KIND, "cid": container_id}
    )
    locations = {}
    for row in sorted(rows, key=lambda item: item["published_at"]):
        receipt = json.loads(row["receipt_json"])
        locations[recovery_key(receipt["association_id"], receipt["previous_key"], receipt["previous_version"])] = (
            receipt["location"]
        )
    return locations


def working_location(member: dict, association_id: str, recoveries: dict, stores: set) -> dict | None:
    """A historical placement can be opened through a verified recovery of its exact bytes."""
    key, version = member["destination"], member["destination_version"]
    recovered = recoveries.get(recovery_key(association_id, key, version))
    if (recovered and recovered["storage_scheme"] in ACTIVE_STORAGE_SCHEMES
            and recovered["size"] == member["size"]):
        if (recovered["storage_scheme"], recovered["bucket"]) in stores:
            return dict(recovered)
    scheme = member.get("storage_scheme") or "b2"
    if scheme not in ACTIVE_STORAGE_SCHEMES or (scheme, member["bucket"]) not in stores:
        return None
    location = {
        "storage_scheme": scheme, "bucket": member["bucket"], "key": key,
        "version": version, "size": member["size"],
    }
    if member.get("destination_sha256"):
        location["sha256"] = member["destination_sha256"]
    return location
