import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import message_semantic_routes as routes
from server.decider import Decider, needs_identity, require_decider


def test_semantic_search_returns_only_verified_source_pointers(monkeypatch):
    calls = []

    async def read(body):
        calls.append(body.model_dump(exclude_none=True))
        return [
            {
                "thread": "thread:fixture",
                "distance": 0.2,
                "pieces_json": json.dumps(
                    [
                        {
                            "message": "message:fixture",
                            "raw": "sms_raw:fixture",
                            "pin": "a" * 64,
                            "source_version": "fictional-version-1",
                            "start": 0,
                            "end": 5,
                        }
                    ]
                ),
            }
        ]

    monkeypatch.setattr(routes, "_search_worker", read)
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[require_decider] = lambda: Decider("fixture", "fixture")
    client = TestClient(app)
    result = client.post("/v1/sms/semantic-search", json={"query": "bicycle"})
    assert result.status_code == 200
    assert result.json()["hits"][0]["pieces"][0]["raw"] == "sms_raw:fixture"
    assert calls == [{"query": "bicycle"}]
    assert needs_identity("/v1/sms/semantic-search", "POST")
    assert client.post("/v1/sms/semantic-search", json={"query": " "}).status_code == 422
    assert client.post("/v1/sms/semantic-search", json={"query": "x" * 2401}).status_code == 422
    app.dependency_overrides[require_decider] = lambda: Decider("fixture", "fixture", is_test=True)
    assert client.post("/v1/sms/semantic-search", json={"query": "bicycle"}).status_code == 403
    assert len(calls) == 1
