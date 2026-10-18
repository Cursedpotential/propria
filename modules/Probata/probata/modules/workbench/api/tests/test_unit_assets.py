"""Check actual reference projection and unit-scoped attachment reads with fixtures.

Inputs: synthetic retained rows and exact source locators. Outputs: assertions.
No case data, provider calls, writes, processing jobs or schema changes occur.
"""
from copy import deepcopy
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.repo import imported_unit_assets_pg as repo
from app.service import imported, imported_unit_assets as assets
from app.types.unit_assets import descriptors, locate, opaque, reference_uri

SOURCE = "b2://fixture/export/messages/inbox/thread_01/message_7.json"
RID = "10000000-0000-0000-0000-000000000001"
RID2 = "10000000-0000-0000-0000-000000000002"
GEN = "20000000-0000-0000-0000-000000000001"


def retained(record_id=RID):
    """Return one retained raw attachment with exact normalization linkage.

    Input: synthetic normalized UUID. Output: isolated row fixture. Pure.
    """
    return {"id": record_id, "generation_id": GEN, "raw_attachments": [{
        "raw_record_id": "raw-1", "raw_source_version_id": "version-1", "raw_source_key": SOURCE,
        "native_attachments": [{"ordinal": 0, "name": "image.jpg", "mime": "image/jpeg", "uri": "photos/image.jpg"}],
        "metadata_attachments": [],
    }]}


@pytest.mark.parametrize("value,expected", [
    ("photos/image.jpg", "b2://fixture/export/messages/inbox/thread_01/photos/image.jpg"),
    ("messages/inbox/thread_01/photos/image.jpg", "b2://fixture/export/messages/inbox/thread_01/photos/image.jpg"),
    ("../../../shared/image.jpg", "b2://fixture/export/shared/image.jpg"),
    ("../../../../other/image.jpg", None),
    ("https://elsewhere.invalid/image.jpg", None), ("//elsewhere.invalid/x", None),
    ("data:image/png;base64,AAA", None), ("javascript:alert(1)", None),
    ("photos\\image.jpg", None), ("photos/100%25.jpg", "b2://fixture/export/messages/inbox/thread_01/photos/100%25.jpg"),
])
def test_reference_resolution_uses_full_export_location(value, expected):
    assert reference_uri(value, SOURCE) == expected


def test_activity_export_prefix_and_derived_member_reference():
    source = SOURCE.replace("/messages/", "/your_facebook_activity/messages/")
    expected = source.rsplit("/", 1)[0] + "/photos/a.png"
    assert reference_uri("messages/inbox/thread_01/photos/a.png", source) == expected
    assert reference_uri("your_facebook_activity/messages/inbox/thread_01/photos/a.png", source) == expected
    assert reference_uri("photos/image.jpg", SOURCE + ".derived/threads/x.ndjson") == reference_uri("photos/image.jpg", SOURCE)


def test_root_mapping_is_exact_and_never_uses_a_basename():
    broad = SimpleNamespace(root_ref="b2://fixture/", root_id="broad")
    narrow = SimpleNamespace(root_ref="b2://fixture/export/", root_id="narrow")
    root, key = locate(SOURCE, {"a": broad, "b": narrow})
    assert root.root_id == "narrow" and key == "messages/inbox/thread_01/message_7.json"
    for ref in ["b2://fixture-other/export/x", "b2://fixture/export/../other/x", "b2://fixture/export/"]:
        with pytest.raises(ValueError):
            locate(ref, {"b": narrow})


def test_each_raw_occurrence_survives_with_complete_native_metadata():
    row = retained()
    row["raw_attachments"].append(deepcopy(row["raw_attachments"][0]))
    row["raw_attachments"][1]["raw_record_id"] = "raw-2"
    row["raw_attachments"][0]["native_attachments"][0]["custom"] = {"nested": "keep"}
    result = descriptors(row)
    assert len(result) == 2 and result[0]["id"] != result[1]["id"]
    assert result[0]["metadata"]["custom"] == {"nested": "keep"}
    assert result[0]["record_id"] == RID and result[0]["generation_id"] == GEN


def test_legacy_metadata_and_unresolved_reference_are_not_dropped():
    row = retained()
    row["raw_attachments"][0].update(native_attachments=[], metadata_attachments=[{"filename": "external", "uri": "https://example.invalid/x"}, {"name": "without_uri"}])
    result = descriptors(row)
    assert len(result) == 2 and all(x["reference_status"] == "unresolved_locator" for x in result)
    assert result[0]["original_uri"] == "https://example.invalid/x"
    assert result[0]["basis"] == "native_metadata"


@pytest.mark.asyncio
async def test_inline_media_keeps_message_identity_and_uses_one_page_read(monkeypatch):
    seen = []
    monkeypatch.setattr(imported, "live_matter", lambda: "fixture")
    monkeypatch.setattr(repo, "records", lambda matter, ids: seen.append((matter, ids)) or [retained()])
    result = {"items": [{"id": RID, "body": "retain text", "attachments": 0, "attribution": {"generation_id": GEN}}]}
    result = await assets.attach_to_page("selected", result)
    item = result["items"][0]
    assert seen == [("fixture", [RID])]
    assert item["body"] == "retain text" and item["attachments"] == 1
    assert item["attachment_items"][0]["preview_href"].startswith(f"/api/imported/sources/selected/unit/records/{RID}/attachments/")
    assert item["attachment_read_status"] == "available"


@pytest.mark.asyncio
async def test_failed_or_mismatched_media_never_erases_messages(monkeypatch):
    monkeypatch.setattr(imported, "live_matter", lambda: "fixture")
    monkeypatch.setattr(repo, "records", lambda *args: [dict(retained(), generation_id="wrong")])
    result = await assets.attach_to_page("selected", {"items": [{"id": RID, "body": "keep", "attachments": 2, "attribution": {"generation_id": GEN}}]})
    assert result["items"][0]["body"] == "keep"
    assert result["items"][0]["attachment_read_status"] == "unavailable"
    assert result["items"][0]["attachments"] == 2


@pytest.mark.asyncio
async def test_gallery_filters_all_generation_members_before_pagination(monkeypatch):
    async def scope(*args):
        return {"members": [{"id": "a", "export_key": SOURCE}, {"id": "b", "export_key": "other"}],
                "inventory": [{"export_key": SOURCE, "generation_id": GEN, "conv": "conversation"},
                              {"export_key": "other", "generation_id": "other-gen", "conv": "conversation"}],
                "conversation": None, "generation_signature": "sig", "read_at": "fixture-time"}
    seen = []
    monkeypatch.setattr(assets.imported_units, "resolve", scope)
    monkeypatch.setattr(imported, "live_matter", lambda: "fixture")
    monkeypatch.setattr(repo, "page", lambda *args: seen.append(args) or [retained(), retained(RID2)])
    result = await assets.gallery("selected", None, "a", None, 1)
    assert seen[0][1] == [GEN] and len(result["items"]) == 1 and result["next_cursor"]
    await assets.gallery("selected", None, "a", result["next_cursor"], 1)
    assert seen[-1][2] == RID
    with pytest.raises(imported.ImportedError) as error:
        await assets.gallery("selected", None, "b", result["next_cursor"], 1)
    assert error.value.status == 409
    with pytest.raises(imported.ImportedError):
        await assets.gallery("selected", None, "unrelated", None, 1)


@pytest.mark.asyncio
async def test_attachment_preview_rechecks_record_and_raw_occurrence(monkeypatch):
    async def record(*args):
        assert args == ("selected", RID)
        return {"generation_id": GEN}
    monkeypatch.setattr(assets.imported_units, "get_record", record)
    monkeypatch.setattr(imported, "live_matter", lambda: "fixture")
    monkeypatch.setattr(repo, "records", lambda *args: [retained()])
    monkeypatch.setattr(assets, "preview_locator", lambda ref: {"status": "available", "descriptor": {"source_ref": ref}})
    result = await assets.preview("selected", RID, descriptors(retained())[0]["id"])
    assert result["descriptor"]["source_ref"].endswith("/thread_01/photos/image.jpg")
    with pytest.raises(imported.ImportedError) as error:
        await assets.preview("selected", RID, opaque(["unrelated", "native_fields", 0]))
    assert error.value.status == 404


def test_repository_query_retains_generation_and_matter_scope(monkeypatch):
    seen = []
    monkeypatch.setattr(repo.pg, "_query", lambda sql, args: seen.append((sql, args)) or [])
    repo.page("fixture", [GEN], RID, 5)
    sql, args = seen[0]
    assert "lineage.normalized_generation_id = n.normalized_generation_id" in sql
    assert "rv.matter_id = %(matter)s::uuid" in sql
    assert "raw.native_fields->'attachments'" in sql
    assert "ORDER BY n.id LIMIT %(limit)s" in sql and args["limit"] == 6
    assert args["generations"] == [GEN] and UUID(args["after"])
    assert repo.records("fixture", []) == []
    with pytest.raises(ValueError):
        repo.records("fixture", [RID] * 101)
