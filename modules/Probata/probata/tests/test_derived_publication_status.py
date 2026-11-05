"""Publication evidence must never manufacture catalog/index success from a workflow."""

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from server.catalog.publication import publication_status, register_publication_status

GEN = "a" * 64


def status(run, retained=None):
    return publication_status("unit", "member", GEN, run, retained)


def test_completed_processing_does_not_prove_retained_catalog_or_index():
    result = status({"state": "completed", "receipt": {"generation_id": GEN}})
    assert result["processing"]["state"] == "completed"
    assert result["retained"]["state"] == "unverified"
    for stage in ("source_catalog", "content_index", "derived_workspace"):
        assert result[stage]["state"] == "unknown"


def test_retained_headers_are_readable_independently_of_processing_state():
    result = status({"state": "running"}, {"generation_id": GEN, "conversations": [{"title": "private"}]})
    assert result["retained"]["state"] == "verified"
    assert result["retained"]["conversation_count"] == 1
    assert "private" not in str(result)
    assert result["source_catalog"]["state"] == "unknown"


@pytest.mark.parametrize("stage", ["receipt", "retained"])
def test_mismatched_generation_is_a_conflict(stage):
    run = {"receipt": {"generation_id": "b" * 64}} if stage == "receipt" else {}
    retained = {"generation_id": "b" * 64, "conversations": []} if stage == "retained" else None
    with pytest.raises(HTTPException) as error:
        status(run, retained)
    assert error.value.status_code == 409


def test_partial_retention_is_not_verified():
    run = {"receipt": {"generation_id": GEN, "counts": {"conversations": 2}}}
    with pytest.raises(HTTPException) as error:
        status(run, {"generation_id": GEN, "conversations": [{}]})
    assert error.value.status_code == 409


def test_verified_empty_is_distinct_from_unknown():
    result = status({"state": "completed", "receipt": {"generation_id": GEN, "counts": {"conversations": 0}}},
                    {"generation_id": GEN, "conversations": []})
    assert result["retained"]["conversation_count"] == 0
    assert result["retained"]["state"] == "verified"


@pytest.fixture
def api(monkeypatch):
    import sys
    from types import ModuleType

    identity = ModuleType("casebible_index.identity")
    native = ModuleType("casebible_index.investigation.native_chatgpt_api")
    calls = []

    def caller():
        raise HTTPException(401, "No session")

    async def run(**selection):
        calls.append(selection)
        return {"state": "completed", "receipt": {"generation_id": GEN}}

    async def reader(**selection):
        calls.append(selection)
        return {"generation_id": GEN, "conversations": []}

    identity.caller_with_matter = caller
    native.read_native_chatgpt_run = run
    native.read_native_chatgpt = reader
    monkeypatch.setitem(sys.modules, identity.__name__, identity)
    monkeypatch.setitem(sys.modules, native.__name__, native)
    app = FastAPI()
    register_publication_status(app)
    return app, caller, native, calls


def test_route_requires_session_and_exact_generation(api):
    app, caller, _, calls = api
    with TestClient(app) as client:
        path = f"/api/derived-publication/native-chatgpt/unit?member_id=member&generation_id={GEN}"
        assert client.get(path).status_code == 401
        assert calls == []
        app.dependency_overrides[caller] = lambda: "trusted-session"
        assert client.get(path.split("&generation_id=")[0]).status_code == 422
        response = client.get(path)
        assert response.status_code == 200
        assert len(calls) == 2
        assert all(call["who"] == "trusted-session" and call["generation_id"] == GEN for call in calls)


@pytest.mark.parametrize("code,expected", [(404, 200), (403, 403), (503, 503)])
def test_projection_absence_does_not_swallow_access_or_provider_failure(api, code, expected):
    app, caller, native, _ = api
    app.dependency_overrides[caller] = lambda: "trusted-session"

    async def failed(**selection):
        raise HTTPException(code, "read failed")

    native.read_native_chatgpt = failed
    with TestClient(app) as client:
        response = client.get(f"/api/derived-publication/native-chatgpt/unit?member_id=member&generation_id={GEN}")
    assert response.status_code == expected
    if code == 404:
        assert response.json()["retained"]["state"] == "unverified"
