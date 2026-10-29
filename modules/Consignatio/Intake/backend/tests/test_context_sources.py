"""Test GET /context/sources backed by real ContextStore.list_sources.

Covers scope isolation, deterministic bounded pagination, and DB failure handling.
"""

from __future__ import annotations

import json

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from surrealdb import AsyncSurreal

from casebible_index.context import ContextStore, ContextStoreError
from casebible_index.context.api import router
from casebible_index.context.models import SourceVersion

pytestmark = pytest.mark.asyncio

TOKEN = "context-test-service-token-0123456789"
MATTER_A = "test-matter-a"
MATTER_B = "test-matter-b"


def source(
    *,
    matter_id: str = MATTER_A,
    occurrence_id: str = "source-a",
    version_id: str = "source-v1",
    source_ref: str = "b2://fixture/source.json",
    source_kind: str = "ai_conversation",
    attribution: str = "owner_ai",
) -> SourceVersion:
    """Build a minimal valid SourceVersion for testing."""
    return SourceVersion(
        matter_id=matter_id,
        unit_id="unit-a",
        occurrence_id=occurrence_id,
        version_id=version_id,
        source_ref=source_ref,
        source_kind=source_kind,
        attribution=attribution,
    )


async def ingest_sources(store: ContextStore, sources: list[SourceVersion]) -> None:
    """Ingest sources directly via register_source (no generation/records needed for list test)."""
    for src in sources:
        await store.register_source(src)


@pytest_asyncio.fixture
async def client(tmp_path, monkeypatch):
    """Bind the router to a disposable real database and a test-only service credential."""
    credential = tmp_path / "token"
    credential.write_text(TOKEN)
    monkeypatch.setenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", str(credential))
    async with AsyncSurreal("mem://") as db:
        store = ContextStore(db)
        await store.initialize_schema()
        app = FastAPI()
        app.include_router(router)
        app.state.context_store = store
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {TOKEN}"},
        ) as session:
            yield session, store


async def test_list_sources_returns_empty_when_none_exist(client):
    session, _ = client
    response = await session.get("/context/sources", params={"matter_id": MATTER_A})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["items"] == []
    assert data["next_after_key"] is None


async def test_list_sources_scope_isolation(client):
    session, store = client
    # Ingest sources for matter A and matter B
    await ingest_sources(
        store,
        [
            source(matter_id=MATTER_A, occurrence_id="source-a", version_id="v1"),
            source(matter_id=MATTER_A, occurrence_id="source-b", version_id="v1"),
            source(matter_id=MATTER_B, occurrence_id="source-a", version_id="v1"),
        ],
    )

    # Query matter A - should only see A's sources
    response = await session.get("/context/sources", params={"matter_id": MATTER_A})
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    for item in data["items"]:
        assert item["source"]["matter_id"] == MATTER_A
        assert item["source"]["occurrence_id"] in {"source-a", "source-b"}

    # Query matter B - should only see B's sources
    response = await session.get("/context/sources", params={"matter_id": MATTER_B})
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["source"]["matter_id"] == MATTER_B
    assert data["items"][0]["source"]["occurrence_id"] == "source-a"

    # Query unknown matter - empty result
    response = await session.get("/context/sources", params={"matter_id": "unknown"})
    assert response.status_code == 200
    assert response.json()["items"] == []


async def test_list_sources_deterministic_order(client):
    session, store = client
    # Ingest in random order; list should return deterministic order by occurrence_id, version_id
    await ingest_sources(
        store,
        [
            source(matter_id=MATTER_A, occurrence_id="source-c", version_id="v2"),
            source(matter_id=MATTER_A, occurrence_id="source-a", version_id="v1"),
            source(matter_id=MATTER_A, occurrence_id="source-b", version_id="v1"),
            source(matter_id=MATTER_A, occurrence_id="source-a", version_id="v2"),
        ],
    )

    response = await session.get("/context/sources", params={"matter_id": MATTER_A})
    assert response.status_code == 200
    data = response.json()
    occurrences = [item["source"]["occurrence_id"] for item in data["items"]]
    versions = [item["source"]["version_id"] for item in data["items"]]
    # Ordered by occurrence_id, then version_id
    assert occurrences == ["source-a", "source-a", "source-b", "source-c"]
    assert versions == ["v1", "v2", "v1", "v2"]


async def test_list_sources_pagination_bounded(client):
    session, store = client
    # Ingest 7 sources
    await ingest_sources(
        store,
        [
            source(matter_id=MATTER_A, occurrence_id=f"source-{i}", version_id="v1")
            for i in range(7)
        ],
    )

    # Page size 3
    seen = []
    cursor = None
    for _ in range(10):
        params = {"matter_id": MATTER_A, "limit": 3}
        if cursor:
            params["after_key"] = cursor
        response = await session.get("/context/sources", params=params)
        assert response.status_code == 200, response.text
        data = response.json()
        assert len(data["items"]) <= 3, "Page size must not exceed limit"
        seen.extend(item["source"]["occurrence_id"] for item in data["items"])
        cursor = data["next_after_key"]
        if cursor is None:
            break

    assert len(seen) == 7
    # Verify deterministic order preserved across pages
    assert seen == [f"source-{i}" for i in range(7)]


async def test_list_sources_cursor_format_and_roundtrip(client):
    session, store = client
    await ingest_sources(
        store,
        [
            source(matter_id=MATTER_A, occurrence_id="source-a", version_id="v1"),
            source(matter_id=MATTER_A, occurrence_id="source-b", version_id="v1"),
        ],
    )

    # First page with limit=1
    response = await session.get("/context/sources", params={"matter_id": MATTER_A, "limit": 1})
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    cursor = data["next_after_key"]
    assert cursor is not None
    # Cursor retains opaque source identifiers without delimiter collisions.
    parts = json.loads(cursor)
    assert len(parts) == 3
    assert parts[0] == "source-a"
    assert parts[1] == "v1"
    assert len(parts[2]) == 64  # SHA256 hex

    # Second page using cursor
    response = await session.get(
        "/context/sources", params={"matter_id": MATTER_A, "limit": 1, "after_key": cursor}
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["source"]["occurrence_id"] == "source-b"
    assert data["next_after_key"] is None


async def test_list_sources_invalid_limit_rejected(client):
    session, _ = client
    for bad_limit in (0, 201, -1):
        response = await session.get(
            "/context/sources", params={"matter_id": MATTER_A, "limit": bad_limit}
        )
        assert response.status_code == 422, f"Limit {bad_limit} should be rejected"


async def test_list_sources_invalid_cursor_is_rejected(client):
    """Malformed cursors never silently restart or hide retained sources."""
    session, store = client
    await ingest_sources(store, [source()])
    for cursor in ("not-a-valid-cursor", "[]", '["occ","ver","bad"]', ""):
        response = await session.get(
            "/context/sources", params={"matter_id": MATTER_A, "after_key": cursor}
        )
        assert response.status_code == 422, response.text


async def test_list_sources_missing_credential_never_reads(client, monkeypatch):
    session, store = client
    # Ingest a source first
    await ingest_sources(store, [source()])

    # Remove credential
    monkeypatch.delenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE")
    response = await session.get("/context/sources", params={"matter_id": MATTER_A})
    assert response.status_code == 503


async def test_list_sources_wrong_credential_never_reads(client):
    session, store = client
    await ingest_sources(store, [source()])

    response = await session.get(
        "/context/sources",
        params={"matter_id": MATTER_A},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert response.status_code == 401


async def test_list_sources_db_failure_returns_503(client, monkeypatch):
    """Simulate a database failure by breaking the store's _query method."""
    session, store = client

    async def failing_query(*args, **kwargs):
        raise ContextStoreError("Simulated database failure")

    monkeypatch.setattr(store, "_query", failing_query)

    response = await session.get("/context/sources", params={"matter_id": MATTER_A})
    assert response.status_code == 503
    assert "Context database operation failed" in response.text


async def test_list_sources_includes_exact_locators(client):
    session, store = client
    src = source(
        matter_id=MATTER_A,
        occurrence_id="exact-occurrence",
        version_id="exact-version",
        source_ref="b2://bucket/path/to/source.json",
        source_kind="human_messaging",
        attribution="first_party",
    )
    await ingest_sources(store, [src])

    response = await session.get("/context/sources", params={"matter_id": MATTER_A})
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    item = data["items"][0]
    # Verify source_key is present and matches the digest
    assert "source_key" in item
    assert len(item["source_key"]) == 64
    # Verify exact locators are returned
    assert item["source"]["occurrence_id"] == "exact-occurrence"
    assert item["source"]["version_id"] == "exact-version"
    assert item["source"]["source_ref"] == "b2://bucket/path/to/source.json"
    assert item["source"]["source_kind"] == "human_messaging"
    assert item["source"]["attribution"] == "first_party"
    # Verify matter_id is included in response
    assert item["source"]["matter_id"] == MATTER_A


async def test_list_sources_store_method_validates_inputs():
    """Unit test for ContextStore.list_sources input validation."""
    from surrealdb import AsyncSurreal

    async with AsyncSurreal("mem://") as db:
        store = ContextStore(db)
        await store.initialize_schema()

        # Valid inputs should not raise
        await store.list_sources(MATTER_A, after_key=None, limit=50)
        await store.list_sources(MATTER_A, after_key=json.dumps(["occ", "ver", "a" * 64]), limit=10)

        # Invalid limit type
        with pytest.raises(ValueError, match="Page size must be an integer"):
            await store.list_sources(MATTER_A, limit="50")
        with pytest.raises(ValueError, match="Page size must be an integer from 1 to 200"):
            await store.list_sources(MATTER_A, limit=0)
        with pytest.raises(ValueError, match="Page size must be an integer from 1 to 200"):
            await store.list_sources(MATTER_A, limit=201)

        # Invalid cursor type
        with pytest.raises(ValueError, match="Cursor must be a string key or None"):
            await store.list_sources(MATTER_A, after_key=123)


async def test_list_sources_cursor_preserves_delimiters_and_versions(client):
    """Opaque IDs with punctuation and Unicode round-trip across one-row pages."""
    session, store = client
    sources = [
        source(occurrence_id="source|\u03b1", version_id=version)
        for version in ("v|1", "v|2", "v|3")
    ]
    await ingest_sources(store, sources)
    cursor = None
    seen = []
    for _ in range(4):
        params = {"matter_id": MATTER_A, "limit": 1}
        if cursor is not None:
            params["after_key"] = cursor
        response = await session.get("/context/sources", params=params)
        assert response.status_code == 200, response.text
        page = response.json()
        seen.extend(item["source"]["version_id"] for item in page["items"])
        cursor = page["next_after_key"]
        if cursor is None:
            break
    assert seen == ["v|1", "v|2", "v|3"]
