"""Exercise exact selected-source mapping; synthetic seams do not claim live acceptance."""

from types import SimpleNamespace

import pytest
from app.service import workspace_selection as service
from app.service.source_inspection import SourceInspectionError
from app.types.source_roots import SourceRoot
from app.types.workspace_selection import WorkspaceSelectionRequest


@pytest.fixture
def mapping(monkeypatch):
    """Provide exact received and delivered source pins for one Studio member."""
    pin = {"provider": "b2", "bucket": "fixture", "key": "prefix/file.json", "provider_version_id": "original-v1"}
    candidate = {"unit_id": "unit", "revision": "9007199254740993", "receipt_id": "receipt", "member_id": "member"}
    state = {"authorized": 0, "pin": pin, "candidate": candidate, "version": "original-v1"}
    monkeypatch.setattr(service, "SOURCE_ROOTS", {"root": SourceRoot("root", "Test", "fixture", "b2://fixture/prefix/", False, "b2", "prefix/")})
    monkeypatch.setattr(service, "read_source_version", lambda source: SimpleNamespace(provider_version_id=state["version"]))

    async def snapshot(unit_id, revision, receipt_id):
        assert (unit_id, revision, receipt_id) == (candidate["unit_id"], candidate["revision"], candidate["receipt_id"])
        state["authorized"] += 1
        delivered = {**pin, "key": "prefix/final/file.json", "provider_version_id": "final-v2"}
        return {
            "unit_id": unit_id,
            "revision": revision,
            "studio_receipt_ref": receipt_id,
            "authority_kind": "container_studio_placement_receipt",
            "members": [{"member_id": "member", "received_source": state["pin"], "originals": [delivered]}],
        }

    monkeypatch.setenv("SOURCE_ROOTS_JSON", '[{"id":"root","label":"Test","url":"b2://fixture/prefix/"}]')
    source = {"root_id": "root", "key": "file.json", "source_ref": "b2://fixture/prefix/file.json", "expected_byte_length": 12, "expected_etag": "etag"}
    return SimpleNamespace(workspace_snapshot=snapshot), state, source


@pytest.mark.asyncio
@pytest.mark.parametrize(("key", "version"), [("file.json", "original-v1"), ("final/file.json", "final-v2")])
async def test_mapping_preserves_revision_and_exact_source_version(mapping, key, version):
    """Received and delivered source pins can open the same finalized package."""
    reader, state, source = mapping
    state["version"] = version
    source = {**source, "key": key, "source_ref": f"b2://fixture/prefix/{key}"}
    result = await service.resolve_workspace_selection(reader, WorkspaceSelectionRequest(source=source, candidate=state["candidate"]))
    assert result["status"] == "resolved"
    assert result["selection"] == state["candidate"]
    assert result["candidates"] == [state["candidate"]]
    assert result["source"]["version_id"] == version
    assert state["authorized"] == 1


@pytest.mark.asyncio
async def test_missing_studio_selection_never_guesses(mapping):
    """Source metadata alone cannot substitute for an explicit Studio selection."""
    reader, state, source = mapping
    with pytest.raises(SourceInspectionError, match="Select a placed Container Studio package") as error:
        await service.resolve_workspace_selection(reader, WorkspaceSelectionRequest(source=source))
    assert error.value.status_code == 422
    assert state["authorized"] == 0


@pytest.mark.asyncio
async def test_changed_member_pin_is_not_silently_rebound(mapping):
    """A catalog change between lookup and receipt read cannot change the selected source version."""
    reader, state, source = mapping
    state["pin"] = {**state["pin"], "provider_version_id": "different-version"}
    with pytest.raises(SourceInspectionError, match="membership changed"):
        await service.resolve_workspace_selection(reader, WorkspaceSelectionRequest(source=source, candidate=state["candidate"]))
