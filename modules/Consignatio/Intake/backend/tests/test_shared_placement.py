"""Exercise the thin Intake adapter using synthetic shared placement responses."""

import asyncio

import httpx
import pytest
from fastapi import FastAPI, HTTPException

from casebible_index import shared_placement as placement

TOKEN = "placement-test-service-token-0123456789"


def test_resume_context_preserves_unit_and_operation():
    assert placement.sources_resume_context("unit-1", "op-1") == "/sources?unit=unit-1&operation=op-1&mode=LIVE"


def test_outage_preserves_existing_and_missing_local_originals(monkeypatch, tmp_path):
    original = tmp_path / "original.txt"
    original.write_text("original received bytes")
    monkeypatch.delenv("PROFFER_PLACEMENT_URL", raising=False)
    for local_path in (original, tmp_path / "missing.txt"):
        with pytest.raises(HTTPException) as error:
            asyncio.run(placement.shared_placement_request("POST", "/units", {"members": [{"native_path": str(local_path)}]}))
        assert error.value.status_code == 503
    assert original.read_text() == "original received bytes"
    assert list(tmp_path.iterdir()) == [original]


def test_shared_operation_can_resume_without_local_moves(monkeypatch, tmp_path):
    original = tmp_path / "sms.xml"
    original.write_text("<smses/>")
    calls = []
    state = {"state": "incomplete", "plan": {"operation_id": "op-1", "unit": {"unit_id": "unit-1"}}, "members": [{"member_id": "sms", "verified": True}]}

    async def backend(method, path, body=None, *, mode="LIVE"):
        """Return the same synthetic shared journal through the real Intake router."""
        calls.append((method, path, body))
        assert mode == "LIVE"
        if path.endswith("/recover"):
            state.update(state="complete", receipt_id="receipt-1")
        return dict(state)

    monkeypatch.setattr(placement, "shared_placement_request", backend)
    credential = tmp_path / "service-token"
    credential.write_text(TOKEN)
    monkeypatch.setenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", str(credential))
    app = FastAPI()
    app.include_router(placement.router)
    auth = {"Authorization": f"Bearer {TOKEN}"}

    async def exercise():
        """Read interrupted state, recover same operation, then reread exact shared status."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            partial = await client.get("/placement/operations/op-1", headers=auth)
            assert partial.json()["state"] == "incomplete"
            recovered = await client.post("/placement/operations/op-1/recover", headers=auth)
            assert recovered.json()["receipt_id"] == "receipt-1"
            assert (await client.get("/placement/operations/op-1", headers=auth)).json()["state"] == "complete"
    asyncio.run(exercise())
    assert [path for _, path, _ in calls] == ["/operations/op-1", "/operations/op-1/recover", "/operations/op-1"]
    assert original.read_text() == "<smses/>"


def test_placement_requires_service_bearer(monkeypatch, tmp_path):
    credential = tmp_path / "service-token"
    credential.write_text(TOKEN)
    monkeypatch.setenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", str(credential))
    app = FastAPI()
    app.include_router(placement.router)

    async def exercise():
        """Missing and wrong bearer tokens are rejected before any relay is attempted."""
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/placement/operations/op-1")).status_code == 401
            wrong = await client.get("/placement/operations/op-1", headers={"Authorization": "Bearer wrong"})
            assert wrong.status_code == 401
    asyncio.run(exercise())


def test_adapter_rejects_unrelated_or_local_move_operations():
    with pytest.raises(HTTPException) as error:
        asyncio.run(placement.shared_placement_request("POST", "/organize/rename", {}))
    assert error.value.status_code == 422


def test_dev_placement_denied_before_configuration_or_local_io():
    for path in ("/units", "/plans", "/operations/op-1/execute", "/operations/op-1/recover"):
        with pytest.raises(HTTPException) as error:
            asyncio.run(placement.shared_placement_request("POST", path, {}, mode="DEV"))
        assert error.value.status_code == 409
