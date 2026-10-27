"""Ensure existing placement.Unit and placement.Receipt are reused without invented PG IDs."""

from __future__ import annotations

import copy
import json

import pytest

from casebible_index.projections.placement_unit_bridge import (
    ExistingIntakePlacementReader,
    PlacementAcceptedReader,
    accepted_from_placement,
)
from casebible_index.projections.surrealfs_units import (
    UnitProjectionError,
    prepare_unit_projection,
)

UNIT = "unit-synthetic-001"


def accepted_pair():
    """Return the literal public placement contract's snake_case JSON shape."""
    source = {
        "unit_id": UNIT,
        "unit_slug": "synthetic",
        "identity_ref": "acquisition:fixture-1",
        "identity_verified": True,
        "content_version": "content-v1",
        "member_revision": 3,
        "revision": 8,
        "boundary": "atomic-package",
        "category": "exports",
        "package_format": "facebook_export",
        "decision_ref": "synthetic:declare",
        "members": [
            {
                "member_id": "member-1",
                "native_path": "messages/inbox/a/message_1.json",
                "required": True,
                "sha256": "a" * 64,
                "bytes": 56,
                "source": {"provider": "upload", "bucket": "", "key": "upload-sha",
                           "version_id": "upload-source-version"},
            },
            {
                "member_id": "member-2",
                "native_path": "messages/inbox/a/image_1.jpg",
                "required": False,
                "sha256": "",
                "bytes": 0,
                "source": {"provider": "upload", "bucket": "", "key": "missing-key",
                           "version_id": ""},
            },
        ],
        "final_home": {"provider": "b2", "bucket": "private-fixture",
                       "key": "casevault/exports/unit1", "version_id": ""},
        "final_members": [{
            "member_id": "member-1",
            "location": {"provider": "b2", "bucket": "private-fixture",
                         "key": "casevault/exports/unit1/messages/inbox/a/message_1.json",
                         "version_id": "4_fixture_exact-b2"},
            "sha256": "a" * 64, "bytes": 56, "verified": True,
        }],
    }
    receipt = {
        "receipt_id": "placement-receipt-1",
        "unit_id": UNIT,
        "member_revision": 3,
        "content_version": "content-v1",
        "home": copy.deepcopy(source["final_home"]),
        "members": copy.deepcopy(source["final_members"]),
    }
    return source, receipt


def test_reuses_opaque_stable_placement_ids_and_real_receipt():
    unit, receipt = accepted_pair()
    normalized = accepted_from_placement(unit, receipt)
    assert normalized["unit_id"] == UNIT
    assert normalized["revision"] == "8"
    assert normalized["pg_manifest_ref"] == receipt["receipt_id"]
    assert normalized["missing_member_refs"] == ["member-2"]
    plan = prepare_unit_projection(
        normalized, requested_unit_id=UNIT, requested_revision="8",
        base_path="/home/test/units",
    )
    assert plan.pinned_original_count == 1
    assert plan.unresolved_member_count == 1
    assert len(plan.files) == 3
    first = json.loads(plan.files[0][1])
    assert first["identity_domain"] == "source_placement"
    assert first["source_ref"] == "acquisition:fixture-1"
    assert first["source_version_ref"] == "content-v1"
    assert first["received_source"]["provider"] == "upload"
    assert first["originals"][0]["provider_version_id"] == "4_fixture_exact-b2"
    assert first["native_locator"] == "messages/inbox/a/message_1.json"
    assert first["read_mode"] == "source_return_via_authorized_resolver"
    manifest = json.loads(plan.files[-1][1])
    assert manifest["unit_metadata"]["boundary"] == "atomic-package"
    assert manifest["unit_metadata"]["category"] == "exports"
    assert manifest["unit_metadata"]["package_format"] == "facebook_export"
    assert manifest["unit_metadata"]["decision_ref"] == "synthetic:declare"
    assert manifest["member_revision"] == "3"
    assert manifest["content_version"] == "content-v1"
    assert "/unit-synthetic-001/revisions/8/" in plan.files[0][0]


@pytest.mark.parametrize("tamper", [
    lambda u, r: u.update(identity_verified=False),
    lambda u, r: r.update(unit_id="different-unit"),
    lambda u, r: r.update(member_revision=4),
    lambda u, r: r.update(content_version="other"),
    lambda u, r: u.update(final_home=None),
    lambda u, r: r["members"][0].update(verified=False),
    lambda u, r: r["members"][0]["location"].update(version_id=""),
    lambda u, r: r["members"][0].update(sha256="b" * 64),
    lambda u, r: u["members"][0].update(bytes=99),
    lambda u, r: r["members"].append(dict(r["members"][0])),
    lambda u, r: u["final_members"][0].update(verified=False),
    lambda u, r: u["members"][0].update(member_id="../escape"),
    lambda u, r: r["members"].append({
        "member_id": "unapproved-new", "location": {"provider": "b2", "bucket": "private-fixture",
        "key": "foreign", "version_id": "4_bad"}, "sha256": "a" * 64, "bytes": 56, "verified": True,
    }),
])
def test_tampered_placement_cannot_generate_an_accepted_projection(tamper):
    u, r = accepted_pair()
    tamper(u, r)
    with pytest.raises(UnitProjectionError):
        accepted_from_placement(u, r)


def test_required_member_without_a_verified_final_copy_is_rejected():
    u, r = accepted_pair()
    u["members"][1]["required"] = True
    with pytest.raises(UnitProjectionError):
        accepted_from_placement(u, r)


def test_no_source_version_in_received_origin_remains_explicitly_unresolved():
    u, r = accepted_pair()
    normalized = accepted_from_placement(u, r)
    plan = prepare_unit_projection(
        normalized, requested_unit_id=UNIT, requested_revision="8",
        base_path="/home/test/units",
    )
    second = json.loads(plan.files[1][1])
    assert second["originals"] == []
    assert second["received_source"]["key"] == "missing-key"
    assert second["received_source"]["provider_version_id"] is None
    assert second["source_availability"] == "requires_original_resolution"


def test_placement_reader_uses_existing_restricted_read_methods():
    """Verify read-only bridge uses exactly existing PG catalog operations."""
    import asyncio

    unit, receipt = accepted_pair()

    class ExistingPlacement:
        def __init__(self):
            self.requests = []

        async def read_unit(self, unit_id):
            self.requests.append(("read_unit", unit_id))
            return copy.deepcopy(unit)

        async def read_receipt(self, receipt_id):
            self.requests.append(("read_receipt", receipt_id))
            return copy.deepcopy(receipt)

    client = ExistingPlacement()
    reader = PlacementAcceptedReader(client, receipt["receipt_id"])
    snapshot = asyncio.run(reader.read_accepted_unit(UNIT, "8"))
    assert snapshot is not None
    assert snapshot["acceptance_state"] == "accepted"
    assert client.requests == [
        ("read_unit", UNIT), ("read_receipt", "placement-receipt-1")
    ]
    missing_revision = asyncio.run(reader.read_accepted_unit(UNIT, "9"))
    assert missing_revision is None
    assert client.requests[-1] == ("read_unit", UNIT)


def test_reuses_existing_intake_http_relay_without_new_client_or_writer(monkeypatch):
    """Prove only existing authenticated GET methods are called with exact IDs."""
    import asyncio

    import casebible_index.shared_placement as existing

    unit, receipt = accepted_pair()
    called = []

    async def fake_relay(method, path, body=None, *, mode="LIVE"):
        called.append((method, path, body, mode))
        if path == "/units/" + UNIT:
            return copy.deepcopy(unit)
        if path == "/receipts/placement-receipt-1":
            return copy.deepcopy(receipt)
        raise AssertionError("new/unknown placement endpoint invoked")

    monkeypatch.setattr(existing, "shared_placement_request", fake_relay)
    reader = PlacementAcceptedReader(
        ExistingIntakePlacementReader(mode="DEV"), receipt["receipt_id"]
    )
    saved = asyncio.run(reader.read_accepted_unit(UNIT, "8"))
    assert saved is not None and saved["pg_manifest_ref"] == "placement-receipt-1"
    assert called == [
        ("GET", "/units/unit-synthetic-001", None, "DEV"),
        ("GET", "/receipts/placement-receipt-1", None, "DEV"),
    ]


def test_relay_rejects_invalid_receipt_path_without_network_calls():
    """Reject path injection before the existing token-protected relay is invoked."""
    import asyncio

    relay = ExistingIntakePlacementReader(mode="LIVE")
    with pytest.raises(UnitProjectionError):
        asyncio.run(relay.read_receipt("../bad"))
    with pytest.raises(UnitProjectionError):
        asyncio.run(relay.read_unit("unsafe/member"))
