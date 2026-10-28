"""Exercise exact selected-source mapping; synthetic seams do not claim live acceptance."""

from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from app.service import workspace_selection as service
from app.service.source_inspection import SourceInspectionError
from app.types.source_roots import SourceRoot
from app.types.workspace_selection import WorkspaceSelectionRequest


@pytest.fixture
def mapping(monkeypatch):
    """Provide exact source and duplicate occurrence responses without external mutations."""
    pin = {"provider": "b2", "bucket": "fixture", "key": "prefix/file.json", "version_id": "original-v1"}
    candidate = {"unit_id": "unit", "revision": "9007199254740993", "receipt_id": "receipt", "member_id": "member"}
    state = {"candidates": [candidate], "authorized": 0, "pin": pin, "candidate": candidate}
    monkeypatch.setattr(service, "SOURCE_ROOTS", {"root": SourceRoot("root", "Test", "fixture", "b2://fixture/prefix/", False, "b2", "prefix/")})
    monkeypatch.setattr(service, "read_source_version", lambda source: SimpleNamespace(provider_version_id="original-v1"))

    async def lookup(method, path, **kwargs):
        assert method == "GET"
        assert parse_qs(urlsplit(path).query) == {key: [value] for key, value in pin.items()}
        return {"candidates": state["candidates"], "truncated": False}

    async def authorize(unit_id, revision, receipt_id, **kwargs):
        state["authorized"] += 1
        received = {"member_id": "member", "source": state["pin"]}
        final = {"member_id": "member", "location": {**pin, "key": "final/file.json", "version_id": "final-v2"}}
        return {"unit_id": unit_id, "revision": int(revision), "member_revision": 1, "members": [received]}, {"receipt_id": receipt_id, "unit_id": unit_id, "member_revision": 1, "members": [final]}

    monkeypatch.setattr(service, "placement_request", lookup)
    monkeypatch.setattr(service, "authorize_workspace_source", authorize)
    source = {"root_id": "root", "key": "file.json", "source_ref": "b2://fixture/prefix/file.json", "expected_byte_length": 12, "expected_etag": "etag"}
    return state, source


@pytest.mark.asyncio
async def test_mapping_preserves_revision_and_received_source(mapping):
    """Received source pins can reopen their finalized package without conflating final versions."""
    state, source = mapping
    result = await service.resolve_workspace_selection(WorkspaceSelectionRequest(source=source), mode="LIVE")
    assert result["status"] == "resolved"
    assert result["unit"]["revision"] == "9007199254740993"
    assert result["receipt"]["member_revision"] == "1"
    assert state["authorized"] == 1


@pytest.mark.asyncio
async def test_absent_and_ambiguous_mapping_never_guess(mapping):
    """Missing and multiple occurrences remain explicit until an exact existing choice is made."""
    state, source = mapping
    state["candidates"] = []
    assert (await service.resolve_workspace_selection(WorkspaceSelectionRequest(source=source), mode="LIVE"))["status"] == "unmapped"
    state["candidates"] = [state["candidate"], {**state["candidate"], "unit_id": "other"}]
    assert (await service.resolve_workspace_selection(WorkspaceSelectionRequest(source=source), mode="LIVE"))["status"] == "ambiguous"
    assert state["authorized"] == 0
    result = await service.resolve_workspace_selection(WorkspaceSelectionRequest(source=source, candidate=state["candidate"]), mode="LIVE")
    assert result["status"] == "resolved"


@pytest.mark.asyncio
async def test_changed_member_pin_is_not_silently_rebound(mapping):
    """A catalog change between lookup and receipt read cannot change the selected source version."""
    state, source = mapping
    state["pin"] = {**state["pin"], "version_id": "different-version"}
    with pytest.raises(SourceInspectionError, match="membership changed"):
        await service.resolve_workspace_selection(WorkspaceSelectionRequest(source=source), mode="LIVE")
