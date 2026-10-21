"""Bounded BFF placement acceptance with synthetic HTTP and exact receipt pins.

Inputs: synthetic shared service responses. Outputs: positive and fail-closed assertions.
Effects: no containers, database, source files or network. Choose for transport/admission.
"""

import asyncio
import sys
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from app.runtime.placement import router
from app.service.placement import admitted_source
from app.service.proffer_errors import ProfferError
from app.types.placement import AdmissionRequest


def proof():
    """Return one synthetic exact completed-member proof; no I/O or authority claim."""
    return AdmissionRequest(unit_id="unit-1", content_version="content-1", member_revision=2, receipt_id="receipt-1", member_ids=["member-1"])


def install_backend(monkeypatch, payload):
    """Install a bounded HTTP boundary double and collect exact requests for assertions."""
    calls = []

    async def request(method, path, **kwargs):
        """Capture one fake backend request; inputs: HTTP call; output: fixed JSON; no external effects."""
        calls.append((method, path, kwargs))
        return httpx.Response(200, json=payload)

    monkeypatch.setitem(sys.modules, "app.service.proffer", SimpleNamespace(_request=request, _json_payload=lambda r, _label: r.json()))
    import app.service
    monkeypatch.setattr(app.service, "proffer", sys.modules["app.service.proffer"], raising=False)
    return calls


def admitted_payload():
    """Return matching synthetic admission with one exact retained B2 provider version."""
    return {"receipt": proof().model_dump(exclude={"member_ids"}), "members": [{"member_id": "member-1", "verified": True, "location": {"provider": "b2", "bucket": "synthetic", "key": "native/a b.txt", "version_id": "version+1"}}]}


def test_admission_requires_proof_before_backend(monkeypatch):
    calls = install_backend(monkeypatch, {})
    with pytest.raises(ProfferError, match="Verified placement proof") as error:
        asyncio.run(admitted_source(None, "upload://" + "a" * 64))
    assert error.value.status_code == 409
    assert calls == []


def test_admission_binds_exact_selected_final_member(monkeypatch):
    calls = install_backend(monkeypatch, admitted_payload())
    pinned = "b2://synthetic/native/a%20b.txt?versionId=version%2B1"
    assert asyncio.run(admitted_source(proof(), pinned)) == pinned
    assert calls[0][0:2] == ("POST", "/reference-import/placement/admission")
    assert calls[0][2]["headers"] == {"X-Propria-Operating-Mode": "LIVE"}
    with pytest.raises(ProfferError, match="differs from the receipt"):
        asyncio.run(admitted_source(proof(), "b2://synthetic/native/a%20b.txt?versionId=newer"))


@pytest.mark.parametrize("mutation", ["unit", "content", "membership", "receipt", "member", "partial", "unversioned"])
def test_wrong_or_incomplete_proof_never_admits(monkeypatch, mutation):
    payload = admitted_payload()
    field = {"unit": "unit_id", "content": "content_version", "membership": "member_revision", "receipt": "receipt_id"}.get(mutation)
    if field:
        payload["receipt"][field] = "wrong"
    elif mutation == "member":
        payload["members"][0]["member_id"] = "wrong"
    elif mutation == "partial":
        payload["members"][0]["verified"] = False
    else:
        payload["members"][0]["location"]["version_id"] = ""
    install_backend(monkeypatch, payload)
    with pytest.raises(ProfferError):
        asyncio.run(admitted_source(proof(), "b2://synthetic/native/a%20b.txt?versionId=version%2B1"))


def test_routes_relay_shared_operation_without_case_scope(monkeypatch):
    calls = install_backend(monkeypatch, {"state": "incomplete", "plan": {"operation_id": "op-1"}})
    app = FastAPI()
    app.include_router(router, prefix="/api/proffer")

    async def exercise():
        """Read and recover one synthetic operation through the real BFF router."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/api/proffer/placement/operations/op-1")).status_code == 200
            assert (await client.post("/api/proffer/placement/operations/op-1/recover")).status_code == 200
            denied = await client.patch("/api/proffer/placement/units/unit-1", json={"unit_id": "other", "expected_revision": 1, "decision_ref": "owner"})
            assert denied.status_code == 409
    asyncio.run(exercise())
    assert [call[1] for call in calls] == ["/reference-import/placement/operations/op-1", "/reference-import/placement/operations/op-1/recover"]


def test_register_rejects_client_verified_identity(monkeypatch):
    calls = install_backend(monkeypatch, {})
    app = FastAPI()
    app.include_router(router, prefix="/api/proffer")

    async def exercise():
        """Send a caller truth boolean and ensure schema rejection precedes shared service I/O."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            result = await client.post("/api/proffer/placement/units", json={"identity_verified": True})
            assert result.status_code == 422
    asyncio.run(exercise())
    assert calls == []


def test_dev_placement_denied_before_backend_dispatch(monkeypatch):
    calls = install_backend(monkeypatch, {})
    app = FastAPI()
    app.include_router(router, prefix="/api/proffer")

    async def exercise():
        """Send explicit Dev placement to the real route and require a pre-dispatch conflict."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            result = await client.post("/api/proffer/placement/plans?mode=DEV", json={
                "operation_id": "op-1", "unit_id": "unit-1", "content_version": "v1",
                "member_revision": 1, "expected_revision": 1,
            })
            assert result.status_code == 409
            assert "isolated data workspace" in result.json()["detail"]
    asyncio.run(exercise())
    assert calls == []
