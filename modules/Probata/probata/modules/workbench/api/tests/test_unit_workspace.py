"""Validate source-return authority and authenticated subject propagation at the BFF seam."""

import copy

import pytest
from app.service import unit_workspace as service
from app.service.source_inspection import SourceInspectionError
from app.types.source_roots import SourceRoot


@pytest.mark.asyncio
async def test_original_requires_exact_receipt_pins_and_allowlisted_root(monkeypatch):
    """A pointer cannot redirect source return to a different version or unconfigured bucket."""
    original = {
        "provider": "b2",
        "bucket": "fixture",
        "key": "allowed/folder/source.json",
        "provider_version_id": "v-exact",
    }
    workspace = {"members": [{"member_id": "member", "originals": [original]}]}
    receipt = {
        "unit_id": "unit",
        "receipt_id": "receipt",
        "members": [
            {
                "member_id": "member",
                "verified": True,
                "bytes": 13,
                "location": {
                    "provider": "b2",
                    "bucket": "fixture",
                    "key": original["key"],
                    "version_id": "v-exact",
                },
            }
        ],
    }

    async def read_workspace(*args, **kwargs):
        return copy.deepcopy(workspace)

    async def read_receipt(*args, **kwargs):
        return copy.deepcopy(receipt)

    inspected = []

    def preview(request, *, mode):
        inspected.append(request)
        return request

    monkeypatch.setattr(service, "workspace_request", read_workspace)
    monkeypatch.setattr(service, "placement_request", read_receipt)
    monkeypatch.setattr(service, "preview_source", preview)
    monkeypatch.setattr(
        service,
        "SOURCE_ROOTS",
        {
            "fixture": SourceRoot(
                "fixture",
                "Synthetic",
                "fixture",
                "b2://fixture/allowed/",
                False,
                "b2",
                "allowed/",
            )
        },
    )
    result = await service.workspace_original("actor", "unit", "8", "receipt", "member")
    assert result.key == "folder/source.json"
    assert result.expected_provider_version_id == "v-exact"
    assert result.expected_byte_length == 13
    receipt["members"][0]["location"]["version_id"] = "different"
    with pytest.raises(SourceInspectionError, match="pins differ"):
        await service.workspace_original("actor", "unit", "8", "receipt", "member")
    receipt["members"][0]["location"]["version_id"] = "v-exact"
    monkeypatch.setattr(service, "SOURCE_ROOTS", {})
    with pytest.raises(SourceInspectionError, match="outside"):
        await service.workspace_original("actor", "unit", "8", "receipt", "member")
    assert len(inspected) == 1


@pytest.mark.asyncio
async def test_invalid_revision_and_dev_fail_before_auth_or_network(monkeypatch):
    """Unsafe floating revisions and Dev writes never dispatch a workspace operation."""

    def forbidden(*args):
        raise AssertionError("must not read credentials")

    monkeypatch.setattr(service, "workspace_headers", forbidden)
    for revision, mode in [("8.0", "LIVE"), ("9223372036854775808", "LIVE"), ("8", "DEV")]:
        with pytest.raises(SourceInspectionError):
            await service.workspace_request(
                "actor", "unit", revision, "receipt", publish=True, mode=mode
            )
