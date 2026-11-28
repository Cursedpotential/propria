"""Validate source-return authority and authenticated subject propagation at the BFF seam."""

import copy
from types import SimpleNamespace

import pytest
from app.service import unit_workspace as service
from app.service.source_inspection import SourceInspectionError
from app.types.source_roots import SourceRoot


@pytest.mark.asyncio
async def test_workspace_subject_accepts_only_a_verified_subject():
    """Only the middleware's subject reaches Intake; blank, oversized or control-character subjects are 401."""
    for bad in ("", "x" * 513, "a\nb"):
        with pytest.raises(SourceInspectionError) as error:
            await service.workspace_request(None, bad, "unit", "1", "receipt")
        assert error.value.status_code == 401


@pytest.mark.asyncio
async def test_source_policy_precedes_workspace_network(monkeypatch):
    """The same operator source-root policy covers reads and preparation, including large revisions."""
    original = {"provider": "b2", "bucket": "fixture", "key": "allowed/file", "provider_version_id": "v1"}
    snapshot = {
        "unit_id": "unit",
        "revision": "9007199254740993",
        "studio_receipt_ref": "receipt",
        "authority_kind": service.STUDIO_AUTHORITY,
        "members": [{"member_id": "member", "originals": [original]}],
    }

    async def authority(unit_id, revision, receipt_id):
        return copy.deepcopy(snapshot)

    reader = SimpleNamespace(workspace_snapshot=authority)
    monkeypatch.setattr(
        service,
        "SOURCE_ROOTS",
        {"fixture": SourceRoot("fixture", "Synthetic", "fixture", "b2://fixture/allowed/", False, "b2", "allowed/")},
    )
    monkeypatch.setenv("SOURCE_ROOTS_JSON", '[{"id":"fixture","label":"Synthetic","url":"b2://fixture/allowed/"}]')
    assert await service.authorize_workspace_source(reader, "unit", "9007199254740993", "receipt") == snapshot
    for field, invalid in [
        ("unit_id", "other"),
        ("authority_kind", "other"),
        ("members", []),
    ]:
        saved = snapshot[field]
        snapshot[field] = invalid
        with pytest.raises(SourceInspectionError, match="no longer"):
            await service.authorize_workspace_source(reader, "unit", "9007199254740993", "receipt")
        snapshot[field] = saved
    with pytest.raises(SourceInspectionError, match="no longer"):
        await service.authorize_workspace_source(reader, "unit", "9007199254740993", "other-receipt")
    with pytest.raises(SourceInspectionError, match="no longer"):
        await service.authorize_workspace_source(reader, "unit", "9007199254740992", "receipt")

    async def forbidden(*args, **kwargs):
        raise AssertionError("out-of-root unit must not contact workspace")

    monkeypatch.setattr(service, "intake_workspace", forbidden)
    for key in ["allowed-other/file", "private/file", "allowed/../private/file", "allowed/"]:
        original["key"] = key
        for publish in [False, True]:
            with pytest.raises(SourceInspectionError, match="outside"):
                await service.workspace_request(reader, "actor", "unit", "9007199254740993", "receipt", publish=publish)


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

    reader = object()

    async def workspace(receipts, subject, *args, **kwargs):
        assert receipts is reader
        seen.append(subject)
        return {"status": "verified"}

    monkeypatch.setattr(unit_workspace, "workspace_request", workspace)
    app = FastAPI()
    app.state.studio_processing_input = reader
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
    snapshot = {
        "unit_id": "unit",
        "revision": "8",
        "studio_receipt_ref": "receipt",
        "authority_kind": service.STUDIO_AUTHORITY,
        "members": [{"member_id": "member", "byte_length": 13, "originals": [original]}],
    }

    async def read_receipt(unit_id, revision, receipt_id):
        return copy.deepcopy(snapshot)

    async def read_workspace(subject, unit_id, revision, receipt_id, accepted, *, publish):
        assert not publish
        return {
            "status": "verified",
            "manifest": {"unit_id": unit_id, "revision": revision, "studio_receipt_ref": receipt_id},
            "members": [{"member_id": "member", "originals": [{**original, "provider_version_id": "other"}]}],
        }

    inspected = []

    def preview(request, *, mode):
        inspected.append(request)
        return request

    reader = SimpleNamespace(workspace_snapshot=read_receipt)
    monkeypatch.setattr(service, "intake_workspace", read_workspace)
    monkeypatch.setenv("SOURCE_ROOTS_JSON", '[{"id":"fixture","label":"Synthetic","url":"b2://fixture/allowed/"}]')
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
    result = await service.workspace_original(reader, "actor", "unit", "8", "receipt", "member")
    assert result.key == "folder/source.json"
    assert result.expected_provider_version_id == "v-exact"
    assert result.expected_byte_length == 13
    with pytest.raises(SourceInspectionError, match="not in the Studio placement receipt"):
        await service.workspace_original(reader, "actor", "unit", "8", "receipt", "other")
    monkeypatch.setattr(service, "SOURCE_ROOTS", {})
    with pytest.raises(SourceInspectionError, match="outside"):
        await service.workspace_original(reader, "actor", "unit", "8", "receipt", "member")
    assert len(inspected) == 1


@pytest.mark.asyncio
async def test_invalid_revision_fails_before_receipt_read():
    """Unsafe floating or oversized revisions never dispatch a workspace operation."""

    async def forbidden(*args):
        raise AssertionError("must not read the receipt")

    reader = SimpleNamespace(workspace_snapshot=forbidden)
    for revision in ("8.0", "9223372036854775808"):
        with pytest.raises(SourceInspectionError, match="Invalid exact workspace selection"):
            await service.workspace_request(reader, "actor", "unit", revision, "receipt", publish=True)


@pytest.mark.asyncio
async def test_workspace_request_calls_intake_in_process_and_checks_the_readback(monkeypatch):
    """After source authorization, Intake's own code opens/prepares the workspace; a mismatched readback is 502."""
    calls = []
    authorized_snapshot = {"studio_receipt_ref": "receipt"}

    async def authorized(*args, **kwargs):
        return authorized_snapshot

    async def intake(subject, unit_id, revision, receipt_id, snapshot, *, publish):
        assert snapshot is authorized_snapshot
        calls.append((subject, unit_id, revision, receipt_id, publish))
        manifest = {"unit_id": unit_id, "revision": revision, "studio_receipt_ref": "receipt"}
        return {"status": "verified", "manifest": manifest, "members": []}

    monkeypatch.setattr(service, "authorize_workspace_source", authorized)
    monkeypatch.setattr(service, "intake_workspace", intake)
    data = await service.workspace_request(None, "actor", "unit", "8", "receipt", publish=True)
    assert data["status"] == "verified"
    assert calls == [("actor", "unit", "8", "receipt", True)]
    with pytest.raises(SourceInspectionError) as error:
        await service.workspace_request(None, "actor", "unit", "8", "other-receipt")
    assert error.value.status_code == 502


@pytest.mark.asyncio
async def test_intake_http_errors_keep_their_status(monkeypatch):
    """Intake's HTTPException becomes SourceInspectionError with the same status and the generic message."""
    import casebible_index.surrealfs_api as intake
    from fastapi import HTTPException

    async def busy(*args, **kwargs):
        raise HTTPException(409, "Workspace preparation is busy; retry the same revision")

    monkeypatch.setattr(intake, "open_or_prepare_workspace", busy)
    with pytest.raises(SourceInspectionError) as error:
        await service.intake_workspace("actor", "unit", "8", "receipt", {}, publish=False)
    assert error.value.status_code == 409
    assert "preserve the same revision" in str(error.value.detail)
