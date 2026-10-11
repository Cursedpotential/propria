"""Pre-ingest boundary regression checks. Byline: Codex · 2026-09-20."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.repo import intake_discovery as repo
from app.runtime.intake_discovery import router
from app.service import intake_discovery as service


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_catalog_parameters_and_pagination_are_query_bound(monkeypatch):
    calls = []
    def query(sql, parameters):
        calls.append((sql, parameters))
        return [{"rel": "folder/a", "name": "a"}, {"rel": "folder/b", "name": "b"}]
    monkeypatch.setattr(repo, "_query", query)
    result = repo.catalog_page(parent="folder", query="a%_", limit=1)
    assert result["has_more"] and result["items"][0]["source_ref"] is None
    assert "a%_" not in calls[0][0]
    assert calls[0][1][2] == "a\\%\\_%"
    with pytest.raises(repo.DiscoveryError, match="Cursor"):
        repo.catalog_page(parent="other", query="a%_", cursor=result["next_cursor"])


@pytest.mark.parametrize("parent", ["../other", "/absolute", "a/../b", "a\\b"])
def test_parent_reference_rejects_traversal(parent):
    with pytest.raises(repo.DiscoveryError):
        repo.normalize_parent(parent)


def test_missing_catalog_is_not_empty_success(client, monkeypatch):
    monkeypatch.delenv("INTAKE_DISCOVERY_PG_PASSWORD_FILE", raising=False)
    response = client.get("/api/intake/discovery/tree")
    assert response.status_code == 503


def test_unsupported_filters_do_not_query_unscoped_backend(client):
    for params in ({"q": "term", "mode": "hybrid", "parent": "private"},
                   {"q": "term", "atomic_unit": "archive"},
                   {"q": "term", "file_type": "pdf"}):
        assert client.get("/api/intake/discovery/search", params=params).status_code == 422


@pytest.mark.asyncio
async def test_index_uses_intake_filesystem_endpoint_preserves_coverage(monkeypatch):
    calls = []
    async def upstream(path, payload):
        calls.append((path, payload))
        return {"collection": "IntakeCorpus", "hits": [{"object_id": "one", "source_path": "a.zip/chat.json", "filename": "chat.json", "source_id": "s", "document_id": "d", "chunk_id": "c", "text": "excerpt", "score": 1}]}
    monkeypatch.setattr(service, "_upstream", upstream)
    result = await service.search_index("term", "contents", 10)
    assert calls == [("/filesystem/search", {"query": "term", "mode": "keyword", "limit": 10})]
    assert result["coverage"] == "unknown" and not result["complete"]
    assert result["items"][0]["source_ref"] is None


@pytest.mark.asyncio
async def test_index_preserves_distinct_source_locators_without_inventing_ingest_refs(monkeypatch):
    """Keep distinct source occurrences even when their retrieved text is identical."""
    async def upstream(path, payload):
        return {"collection": "IntakeCorpus", "hits": [
            {"object_id": suffix, "source_path": "export/chat.json",
             "filename": "chat.json", "source_id": "source-" + suffix,
             "document_id": "document-" + suffix, "chunk_id": "chunk-" + suffix,
             "text": "same excerpt", "score": 1,
             "vault_key": "originals/" + suffix + "/chat.json",
             "resolution": resolution}
            for suffix, resolution in (("one", "resolved"), ("two", "unresolved"))
        ]}
    monkeypatch.setattr(service, "_upstream", upstream)
    result = await service.search_index("term", "hybrid", 10)
    assert result["collection"] == "IntakeCorpus"
    assert [item["vault_key"] for item in result["items"]] == [
        "originals/one/chat.json", "originals/two/chat.json"]
    assert [item["resolution"] for item in result["items"]] == ["resolved", "unresolved"]
    assert [item["source_id"] for item in result["items"]] == ["source-one", "source-two"]
    assert all(item["source_ref"] is None for item in result["items"])


def test_atomic_members_are_historical_not_ingest_refs(monkeypatch):
    monkeypatch.setattr(repo, "_query", lambda sql, params: [{
        "unit_id": 7, "key": "historical/a", "parent_unit_id": 3,
        "current_vault_keys": ["vault/a"], "current_links_truncated": False,
    }])
    result = repo.atomic_members(7)
    assert result["items"][0]["key"] == "historical/a"
    assert result["items"][0]["current_vault_keys"] == ["vault/a"]
    assert result["items"][0]["parent_unit_id"] == 3
    assert result["source_links_verified"] is False


def test_page_unit_lookup_exposes_truncation_without_dropping_known_rows(monkeypatch):
    calls = []
    rows = [{"key": f"vault/{index}", "unit_id": index, "unit_type": "recorded",
             "unit_root": "raw", "parent_unit_id": None} for index in range(801)]
    monkeypatch.setattr(repo, "_query", lambda sql, params: calls.append((sql, params)) or rows)
    result = repo.units_for_member_keys(["vault/a"])
    assert len(result["items"]) == 800
    assert result["items_truncated"] is True
    assert "LIMIT 801" in calls[0][0]


def test_unit_lookup_exposes_page_relation_truncation(client, monkeypatch):
    from app.runtime import intake_discovery as runtime
    monkeypatch.setattr(runtime, "units_for_roots", lambda _roots: {"items": []})
    monkeypatch.setattr(runtime, "units_for_member_keys", lambda _keys: {"items": [], "items_truncated": True})
    response = client.post("/api/intake/discovery/unit-lookup", json={"roots": [], "keys": ["vault/a"]})
    assert response.status_code == 200
    assert response.json()["members_truncated"] is True


def test_atomic_unit_reads_exact_id_and_distinguishes_not_found(monkeypatch):
    calls = []
    row = {"unit_id": 29, "unit_type": "atomic_export", "source": "recorded",
           "export_root": None, "service": None, "unit_root": "historical/root",
           "member_count": 2, "total_bytes": 12, "members_without_sha1": 1,
           "parent_unit_id": 7}
    monkeypatch.setattr(repo, "_query", lambda sql, params: calls.append((sql, params)) or [row])
    result = repo.atomic_unit(29)
    assert result["unit_id"] == 29 and result["parent_unit_id"] == 7
    assert calls[0][1] == (29,)
    assert "WHERE unit_id = %s" in calls[0][0]
    assert result["source_links_verified"] is False
    assert repo.atomic_unit(0)["unit_id"] == 29
    assert calls[1][1] == (0,)

    monkeypatch.setattr(repo, "_query", lambda *_: [])
    with pytest.raises(repo.DiscoveryError) as missing:
        repo.atomic_unit(30)
    assert missing.value.status == 404


def test_atomic_member_page_keeps_raw_key_and_all_bounded_join_candidates(monkeypatch):
    calls = []
    rows = [
        {"unit_id": 7, "key": "raw/a", "parent_unit_id": 2,
         "current_vault_keys": ["vault/a", "vault/a-copy"], "current_links_truncated": False},
        {"unit_id": 7, "key": "raw/b", "parent_unit_id": 2,
         "current_vault_keys": [], "current_links_truncated": False},
    ]
    monkeypatch.setattr(repo, "_query", lambda sql, params: calls.append((sql, params)) or rows)
    result = repo.atomic_members(7, limit=1)
    assert result["items"] == [rows[0]]
    assert result["items"][0]["key"] == "raw/a"
    assert result["items"][0]["current_vault_keys"] == ["vault/a", "vault/a-copy"]
    assert result["has_more"] and result["next_cursor"]
    assert calls[0][1] == (7, "", 2)
    assert "b2_key_recorded = members.key" in calls[0][0]
    assert "LIMIT 21" in calls[0][0]
    assert "LEFT JOIN raw_duck.atomic_units AS units" in calls[0][0]
    assert result["source_links_verified"] is False


def test_exact_unit_route_preserves_backend_not_found_and_unavailable(client, monkeypatch):
    from app.runtime import intake_discovery as runtime

    monkeypatch.setattr(runtime, "atomic_unit", lambda unit_id: {"unit_id": unit_id})
    response = client.get("/api/intake/discovery/units/29")
    assert response.status_code == 200 and response.json() == {"unit_id": 29}
    assert client.get("/api/intake/discovery/units/0").status_code == 200

    def missing(_unit_id):
        raise repo.DiscoveryError("Recorded atomic unit not found", 404)
    monkeypatch.setattr(runtime, "atomic_unit", missing)
    assert client.get("/api/intake/discovery/units/29").status_code == 404

    def unavailable(_unit_id):
        raise repo.DiscoveryError("Catalog unavailable", 503)
    monkeypatch.setattr(runtime, "atomic_unit", unavailable)
    assert client.get("/api/intake/discovery/units/29").status_code == 503


def test_substring_search_is_bounded_to_catalog_subtree_and_escaped(monkeypatch):
    calls = []
    monkeypatch.setattr(repo, "_query", lambda sql, params: calls.append((sql, params)) or [])
    result = repo.catalog_page(parent="source", query="Te%rm", mode="filename_substring")
    assert "ILIKE" in calls[0][0] and "Te%rm" not in calls[0][0]
    assert calls[0][1][:5] == ("source", "source/%", "", "%Te\\%rm%", "%Te\\%rm%")
    assert result["query_scope"]["mode"] == "filename_substring"


@pytest.mark.parametrize("cursor", ["!bad", "____", "eyJub3BlIjoxfQ=="])
def test_invalid_cursor_is_client_error(client, cursor):
    assert client.get("/api/intake/discovery/tree", params={"cursor": cursor}).status_code == 422


def test_configured_but_inaccessible_catalog_is_not_ready(monkeypatch):
    monkeypatch.setattr(service, "configured", lambda: True)
    monkeypatch.setattr(service, "index_url", lambda: "")
    def fail(*args):
        raise repo.DiscoveryError("unavailable")
    monkeypatch.setattr(service, "_query", fail)
    result = service.capabilities()
    assert result["catalog_configured"] and not result["tree"]
