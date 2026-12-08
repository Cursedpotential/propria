from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.studio import chat_passage_routes as routes

PIN = dict(package_id="p", occurrence_id="o", version_id="v", archive_member="a",
           generation_id="g", plan_ref="r", plan_revision=1, plan_digest="d")
SCOPE = {"person_id": "person:holder", "as_of": "2024-02-01T00:00:00Z"}
PIECE = dict(conversation_id="c", turn_id="t", field_pointer="/parts/0", start=2, end=5,
             chunk_start=0, chunk_end=3, role="user", time={})


def test_earlier_hit_reopens_only_its_verified_native_slice(monkeypatch):
    reads = []
    approved = SimpleNamespace(pin=PIN, chunks={"a": {}}, chunk_ids=["a"], exclusions={})

    class Source:
        def __init__(self, studio):
            pass

        async def approved(self, package_id, *, expected_pin=None):
            assert package_id == "p" and expected_pin in (None, PIN)
            return approved

        async def reopen(self, selected, chunk_id, *, exact_pieces, include_neighbors):
            assert selected is approved and chunk_id == "a" and not include_neighbors
            assert exact_pieces == [PIECE]
            return {"pieces": [{**PIECE, "turn": 2, "text": "old"}], "neighbors": []}

    async def coverage(_):
        return routes.ChatIndexCoverage(state="complete", expected=1, completed=1, failed=0, excluded=0, outstanding=0)

    async def go(op, pin, **fields):
        assert pin == PIN and fields["scope"] == SCOPE
        reads.append(op)
        if op == "search":
            return [{"passage": {"plan_pin": PIN, "chunk_id": "a", "text": "old", "pieces": [PIECE]},
                     "score": 0.02, "keyword_rank": 1}]
        if op == "corrections":
            return None
        assert op == "resolve" and fields["chunk_id"] == "a"
        return [PIECE]

    monkeypatch.setattr(routes, "ChatPassageSource", Source)
    monkeypatch.setattr(routes, "_coverage", coverage)
    monkeypatch.setattr(routes, "_go", go)
    app = FastAPI()
    app.include_router(routes.passage_router(None))
    client = TestClient(app)
    reply = client.post("/v1/ai-chats/p/passages/search", json={"query": "old", "scope": SCOPE})
    assert reply.status_code == 200, reply.text
    cite = reply.json()["hits"][0]["citation"]
    original = client.post("/v1/ai-chats/p/passages/open", json={"citation": cite, "scope": SCOPE})
    assert original.status_code == 200 and original.json()["pieces"][0]["text"] == "old"
    assert original.json()["neighbors"] == []
    assert client.post("/v1/ai-chats/p/passages/open", json={"citation": cite}).status_code == 409
    assert client.post("/v1/ai-chats/other/passages/open", json={"citation": cite, "scope": SCOPE}).status_code == 409
    related = client.post("/v1/ai-chats/p/passages/relations", json={"citation": cite, "scope": SCOPE})
    assert related.status_code == 200 and related.json() == []
    assert reads == ["search", "resolve", "corrections"]


def test_pending_p2_status_is_visible_without_reading_the_index(monkeypatch):
    class Pending:
        def __init__(self, _):
            pass

        async def approved(self, package_id):
            raise routes.ApprovedPlanPending()

    monkeypatch.setattr(routes, "ChatPassageSource", Pending)
    app = FastAPI()
    app.include_router(routes.passage_router(None))
    client = TestClient(app)
    assert client.get("/v1/ai-chats/p/index-status").json()["state"] == "awaiting_p2"
    reply = client.post("/v1/ai-chats/p/passages/search", json={"query": "old"}).json()
    assert reply["coverage"]["state"] == "awaiting_p2" and reply["hits"] == []
