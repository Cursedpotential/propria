"""Verify source-pinned read-only package inspection with synthetic dependencies."""
import asyncio
import json
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.repo import context_packages_pg as repo
from app.runtime import context_packages as runtime
from app.service import context_packages as service
from app.service.proffer_errors import ProfferError

VERSION = "00000000-0000-4000-8000-000000000004"
HANDLE = "human-" + VERSION
SOURCE = {"source_ref": "fixture://human.xml", "source_version_ref": VERSION,
          "revision": 1, "source_type": "smsbackuprestore_xml"}


@pytest.fixture
def readers(monkeypatch):
    """Bind synthetic version and readers without database or engine writes."""
    monkeypatch.setattr(service, "_matter", lambda: "approved-matter")
    monkeypatch.setattr(repo, "source", lambda matter, handle: dict(SOURCE))
    monkeypatch.setattr(repo, "counts", lambda version: {"metadata": 0, "documents": 1})
    monkeypatch.setattr(repo, "corrections", lambda *args: [])
    monkeypatch.setattr(repo, "correction_heads", lambda *args: {})
    monkeypatch.setattr(repo, "candidates", lambda *args: ([], 0))
    monkeypatch.setattr(repo, "metadata", lambda *args: [])
    monkeypatch.setattr(repo, "members", lambda *args: [{"id": "object-one", "fields": {"object": {"id": "object-one", "object_uri": "fixture://original", "byte_length": 4}}}])
    async def engine(path, request, **kwargs):
        """Return an exact native preview or one retained chunk page."""
        if "/content?" in path:
            return {"bundle_ref": "bundle:one", "items": [{"text": "retained text", "source_locator": "record:0"}], "next_offset": None}
        return {"preview_handle": HANDLE, **SOURCE, "manifest_ref": "manifest:one",
                "stages": [{"records": 1, "chunks": 1}]}
    monkeypatch.setattr(service, "_engine", engine)


def test_read_only_snapshot_has_no_capabilities(readers):
    """Require actual retained content and locators while withholding all writes."""
    result = asyncio.run(service.snapshot(HANDLE, "chunks", None, None))
    assert result["items"][0]["fields"]["text"] == "retained text"
    assert result["items"][0]["source_refs"][0]["source_version_ref"] == VERSION
    assert result["capabilities"] == []
    assert all(item["capabilities"] == [] for item in result["items"])


def test_native_version_mismatch_is_rejected(readers, monkeypatch):
    """Reject a valid handle returning a foreign native source before paging it."""
    async def foreign(*args, **kwargs):
        return {"preview_handle": HANDLE, **SOURCE, "source_version_ref": "foreign"}
    monkeypatch.setattr(service, "_engine", foreign)
    with pytest.raises(ProfferError, match="differs"):
        asyncio.run(service.snapshot(HANDLE, "records", None, None))


def test_unsupported_ai_is_explicit_before_reads(monkeypatch):
    """Keep missing AI engine transport outside this human-only release."""
    monkeypatch.setattr(repo, "source", lambda *args: pytest.fail("unsupported source was queried"))
    with pytest.raises(ProfferError, match="native human"):
        asyncio.run(service.snapshot("context-source:ai", "chunks", None, None))


def test_retained_members_select_only_object_metadata(monkeypatch):
    """Catch whole-object projection that would leak inline source bytes."""
    queries = []
    def query(sql, params):
        queries.append(sql)
        assert "to_jsonb(o)" not in sql and "inline_bytes" not in sql
        for column in ("id", "storage_class", "object_uri", "content_sha256", "byte_length", "immutable_at", "created_at"):
            assert "o." + column in sql
        return [{"fields": {"object": {"id": "retained", "byte_length": 4}}}]
    monkeypatch.setattr(repo.pg, "_query", query)
    assert "inline_bytes" not in json.dumps(repo.members(VERSION, "", 50))
    assert "source_version_id=%(version)s::uuid" in queries[0]


def test_package_router_exposes_get_only(readers):
    """Assert mutation requests cannot reach any unfinished writer."""
    app = FastAPI()
    app.include_router(runtime.router)
    client = TestClient(app)
    response = client.get("/api/context/packages/" + HANDLE + "?section=documents")
    assert response.status_code == 200
    assert "inline_bytes" not in response.text
    assert response.json()["items"][0]["fields"]["object"]["object_uri"] == "fixture://original"
    for suffix in ("/review", "/retry"):
        for method in (client.post, client.patch, client.delete):
            assert method("/api/context/packages/" + HANDLE + suffix).status_code in (404, 405)
    assert all(route.methods == {"GET"} for route in runtime.router.routes)


def test_cursor_is_bound_to_exact_version(readers):
    """Reject a cursor issued for another source version rather than mixing pages."""
    cursor = service._cursor({"version": "foreign"}, 50)
    with pytest.raises(ProfferError, match="Cursor"):
        asyncio.run(service.snapshot(HANDLE, "chunks", cursor, None))
