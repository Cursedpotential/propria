"""Validate source-return authority and authenticated subject propagation at the BFF seam."""

import copy

import pytest
from app.service import unit_workspace as service
from app.service.source_inspection import SourceInspectionError
from app.types.source_roots import SourceRoot


def test_workspace_subject_accepts_only_a_verified_subject():
    """Only the middleware's subject reaches Intake; blank, oversized or control-character subjects are 401."""
    assert service.workspace_subject("actor") == "actor"
    for bad in ("", "x" * 513, "a\nb"):
        with pytest.raises(SourceInspectionError) as error:
            service.workspace_subject(bad)
        assert error.value.status_code == 401


@pytest.mark.asyncio
async def test_source_policy_precedes_workspace_network(monkeypatch):
    """The same operator source-root policy covers reads and preparation, including large revisions."""
    member = {
        "member_id": "member",
        "verified": True,
        "location": {"provider": "b2", "bucket": "fixture", "key": "allowed/file", "version_id": "v1"},
    }
    unit = {
        "unit_id": "unit",
        "identity_verified": True,
        "revision": 9007199254740993,
        "member_revision": 1,
        "content_version": "v1",
        "final_members": [member],
    }
    receipt = {
        "receipt_id": "receipt",
        "unit_id": "unit",
        "member_revision": 1,
        "content_version": "v1",
        "members": [member],
    }

    async def authority(method, path, **kwargs):
        return copy.deepcopy(unit if path.startswith("/units/") else receipt)

    monkeypatch.setattr(service, "placement_request", authority)
    monkeypatch.setattr(
        service,
        "SOURCE_ROOTS",
        {"fixture": SourceRoot("fixture", "Synthetic", "fixture", "b2://fixture/allowed/", False, "b2", "allowed/")},
    )
    monkeypatch.setenv("SOURCE_ROOTS_JSON", '[{"id":"fixture","label":"Synthetic","url":"b2://fixture/allowed/"}]')
    await service.authorize_workspace_source("unit", "9007199254740993", "receipt", mode="LIVE")
    for field, invalid in [
        ("unit_id", "other"),
        ("identity_verified", False),
        ("content_version", "other"),
        ("member_revision", 2),
    ]:
        saved = unit[field]
        unit[field] = invalid
        with pytest.raises(SourceInspectionError, match="no longer"):
            await service.authorize_workspace_source("unit", "9007199254740993", "receipt", mode="LIVE")
        unit[field] = saved
    with pytest.raises(SourceInspectionError, match="no longer"):
        await service.authorize_workspace_source("unit", "9007199254740993", "other-receipt", mode="LIVE")
    with pytest.raises(SourceInspectionError, match="no longer"):
        await service.authorize_workspace_source("unit", "9007199254740992", "receipt", mode="LIVE")

    async def forbidden(*args, **kwargs):
        raise AssertionError("out-of-root unit must not contact workspace")

    monkeypatch.setattr(service, "intake_workspace", forbidden)
    for key in ["allowed-other/file", "private/file", "allowed/../private/file", "allowed/"]:
        member["location"]["key"] = key
        for publish in [False, True]:
            with pytest.raises(SourceInspectionError, match="outside"):
                await service.workspace_request("actor", "unit", "9007199254740993", "receipt", publish=publish)


def test_existing_authentication_establishes_subject_and_rejects_spoofed_caller(monkeypatch):
    """Use the real middleware and workspace router to prove the existing operator boundary."""
    from app.config import Settings
    from app.runtime import auth, unit_workspace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    configured = Settings(_env_file=None)
    object.__setattr__(configured, "trusted_auth_proxy_cidrs", "192.0.2.10/32")
    object.__setattr__(configured, "tailnet_auth_bypass_enabled", False)
    monkeypatch.setattr(auth, "settings", configured)
    seen = []

    async def workspace(subject, *args, **kwargs):
        seen.append(subject)
        return {"status": "verified"}

    monkeypatch.setattr(unit_workspace, "workspace_request", workspace)
    app = FastAPI()
    app.middleware("http")(auth.authentication_middleware)
    app.include_router(unit_workspace.router)
    path = "/workspaces/units/unit/revisions/1?receipt_id=receipt"
    headers = {
        "X-Authentik-Uid": "operator-uid",
        "X-Authentik-Username": "operator",
        "X-Propria-Subject": "forged-victim",
    }
    with TestClient(app, client=("192.0.2.11", 50000)) as client:
        assert client.get(path, headers=headers).status_code == 403
    with TestClient(app, client=("192.0.2.10", 50000)) as client:
        assert client.get(path).status_code == 403
        assert client.get(path, headers=headers).status_code == 200
    assert seen == ["operator-uid"]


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

    monkeypatch.setattr(service, "workspace_subject", forbidden)
    for revision, mode in [("8.0", "LIVE"), ("9223372036854775808", "LIVE"), ("8", "DEV")]:
        with pytest.raises(SourceInspectionError):
            await service.workspace_request("actor", "unit", revision, "receipt", publish=True, mode=mode)


@pytest.mark.asyncio
async def test_workspace_request_calls_intake_in_process_and_checks_the_readback(monkeypatch):
    """After source authorization, Intake's own code opens/prepares the workspace; a mismatched readback is 502."""
    calls = []

    async def authorized(*args, **kwargs):
        return {}, {}

    async def intake(subject, unit_id, revision, receipt_id, unit, receipt, *, publish):
        calls.append((subject, unit_id, revision, receipt_id, publish))
        manifest = {"unit_id": unit_id, "revision": revision, "pg_manifest_ref": "receipt"}
        return {"status": "verified", "manifest": manifest, "members": []}

    monkeypatch.setattr(service, "authorize_workspace_source", authorized)
    monkeypatch.setattr(service, "intake_workspace", intake)
    data = await service.workspace_request("actor", "unit", "8", "receipt", publish=True)
    assert data["status"] == "verified"
    assert calls == [("actor", "unit", "8", "receipt", True)]
    with pytest.raises(SourceInspectionError) as error:
        await service.workspace_request("actor", "unit", "8", "other-receipt")
    assert error.value.status_code == 502


@pytest.mark.asyncio
async def test_intake_http_errors_keep_their_status(monkeypatch):
    """Intake's HTTPException becomes SourceInspectionError with the same status and the generic message."""
    import casebible_index.surrealfs_api as intake
    from casebible_index.projections import placement_unit_bridge
    from fastapi import HTTPException

    async def busy(*args, **kwargs):
        raise HTTPException(409, "Workspace preparation is busy; retry the same revision")

    monkeypatch.setattr(intake, "open_or_prepare_workspace", busy)
    monkeypatch.setattr(placement_unit_bridge, "accepted_from_placement", lambda unit, receipt: {})
    with pytest.raises(SourceInspectionError) as error:
        await service.intake_workspace("actor", "unit", "8", "receipt", {}, {}, publish=False)
    assert error.value.status_code == 409
    assert "preserve the same revision" in str(error.value.detail)
