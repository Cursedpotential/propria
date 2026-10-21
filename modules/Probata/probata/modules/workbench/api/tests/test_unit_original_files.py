"""Verify original-file membership, paging and existing reader reuse with fixtures.

Inputs: synthetic provider responses. Outputs: assertions. No real source reads.
"""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.runtime.imported_unit_assets import router
from app.service import imported, imported_unit_files as files
from app.types.source_roots import SourceRoot

ROOT = SourceRoot("fixture", "Fixture", "test", "b2://test/export/", False, "b2", "export/")
KEY = "messages/inbox/chat_01/message_7.json"
DIR = "b2://test/export/messages/inbox/chat_01"


@pytest.fixture
def original_scope(monkeypatch):
    selected = {"id": "selected", "export_key": ROOT.source_ref(KEY)}
    async def resolve(*args):
        return {"source_id": "selected", "root": DIR, "members": [selected], "membership_basis": "registered_facebook_folder"}
    async def exports():
        return [selected], True
    monkeypatch.setattr(files.imported_units, "resolve", resolve)
    monkeypatch.setattr(imported, "_exports", exports)
    monkeypatch.setattr(files.store, "SOURCE_ROOTS", {"fixture": ROOT})
    monkeypatch.setattr(files, "read_all", lambda: [])
    monkeypatch.setattr(imported, "_iso", lambda value: value.isoformat() if value else None)
    return selected


@pytest.mark.asyncio
async def test_original_listing_includes_unimported_siblings_and_nested_media(original_scope, monkeypatch):
    seen = []
    stamp = datetime(2020, 1, 1, tzinfo=timezone.utc)
    def listing(**kwargs):
        seen.append(kwargs)
        return {"Contents": [{"Key": KEY, "Size": 90, "ETag": '"first"', "LastModified": stamp},
                             {"Key": KEY.replace("7.json", "8.json"), "Size": 91, "ETag": '"second"'}],
                "CommonPrefixes": [{"Prefix": "messages/inbox/chat_01/photos/"}],
                "IsTruncated": True, "NextContinuationToken": "page-two"}
    monkeypatch.setattr(files.store, "list_source_objects", listing)
    result = await files.files("selected", "", None, 2)
    assert seen[0]["prefix"] == "messages/inbox/chat_01/"
    assert [x["import_state"] for x in result["items"]] == ["registered", "not_registered"]
    assert result["items"][1]["imported_source_id"] is None
    assert result["folders"][0]["folder"] == "photos/"
    assert not result["complete"] and result["next_cursor"]
    await files.files("selected", "", result["next_cursor"], 2)
    assert seen[-1]["continuation_token"] == "page-two"
    with pytest.raises(imported.ImportedError):
        await files.files("selected", "photos", result["next_cursor"], 2)


@pytest.mark.asyncio
async def test_partial_listing_without_cursor_is_not_reported_complete(original_scope, monkeypatch):
    monkeypatch.setattr(files.store, "list_source_objects", lambda **kwargs: {"IsTruncated": True})
    with pytest.raises(imported.ImportedError) as error:
        await files.files("selected", "", None, 30)
    assert error.value.status == 502


@pytest.mark.asyncio
@pytest.mark.parametrize("folder", ["../other", "/absolute", "photos/../../other", "photos\\x", "./photos"])
async def test_directory_scope_is_not_lost(original_scope, monkeypatch, folder):
    monkeypatch.setattr(files.store, "list_source_objects", lambda **kwargs: pytest.fail("out of unit listing"))
    with pytest.raises(imported.ImportedError) as error:
        await files.files("selected", folder, None, 30)
    assert error.value.status == 422


@pytest.mark.asyncio
async def test_saved_ancestor_units_remain_visible_without_changing_message_scope(original_scope, monkeypatch):
    marks = [{"unit_root": "b2://test/export", "unit_type": "directory", "label": "Whole export"},
             {"unit_root": DIR, "unit_type": "directory", "label": "Conversation"},
             {"unit_root": "b2://test/export-other", "unit_type": "directory", "label": "Not related"}]
    monkeypatch.setattr(files, "read_all", lambda: marks)
    result = await files.file_scope("selected")
    assert result["directory"] == DIR
    assert [x["label"] for x in result["ancestor_units"]] == ["Whole export", "Conversation"]
    assert result["scope"]["members"] == [original_scope]


@pytest.mark.asyncio
async def test_original_preview_never_uses_same_name_in_another_unit(original_scope, monkeypatch):
    monkeypatch.setattr(files, "preview_locator", lambda *args: pytest.fail("outside locator inspected"))
    with pytest.raises(imported.ImportedError) as error:
        await files.preview_file("selected", DIR.replace("chat_01", "chat_02") + "/photos/a.jpg", None)
    assert error.value.status == 422


def test_reader_reuse_pins_original_without_hashing(original_scope, monkeypatch):
    calls = []
    monkeypatch.setattr(files.store, "head_source_object", lambda *args: {"ContentLength": 123, "ETag": '"etag"', "VersionId": "v-123"})
    def preview(request, *, mode):
        calls.append((request, mode))
        return SimpleNamespace(model_dump=lambda **kw: {"preview_url": "/api/proffer/source-content?root_id=fixture&key=photos/a.jpg", "provider_version_id": request.expected_provider_version_id})
    monkeypatch.setattr(files, "preview_source", preview)
    result = files.preview_locator(DIR + "/photos/a.jpg")
    assert result["status"] == "available"
    request, mode = calls[0]
    assert request.expected_byte_length == 123 and request.expected_etag == '"etag"'
    assert request.expected_provider_version_id == "v-123" and mode == "LIVE"
    assert "not a comparison" in result["version_basis"]


@pytest.mark.parametrize("code,status", [("404", "missing"), ("AccessDenied", "unavailable"), ("SlowDown", "unavailable")])
def test_missing_and_provider_failure_are_distinct(original_scope, monkeypatch, code, status):
    cause = RuntimeError("provider")
    cause.response = {"Error": {"Code": code}}
    def head(*args):
        raise RuntimeError("sanitized") from cause
    monkeypatch.setattr(files.store, "head_source_object", head)
    result = files.preview_locator(DIR + "/photos/a.jpg")
    assert result["status"] == status


def test_incomplete_provider_metadata_is_explicit(original_scope, monkeypatch):
    monkeypatch.setattr(files.store, "head_source_object", lambda *args: {})
    assert files.preview_locator(DIR + "/photos/a.jpg")["status"] == "unavailable"


def test_routes_retain_get_only_and_validate_coordinates(original_scope, monkeypatch):
    app = FastAPI()
    app.include_router(router, prefix="/api/imported")
    client = TestClient(app)
    assert all(route.methods == {"GET"} for route in router.routes)
    assert client.get("/api/imported/sources/selected/unit/files?limit=0").status_code == 422
    assert client.get("/api/imported/sources/selected/unit/records/not-a-uuid/attachments/abc").status_code == 422
    assert client.post("/api/imported/sources/selected/unit/files").status_code == 405
