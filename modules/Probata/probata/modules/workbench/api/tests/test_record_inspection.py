"""Synthetic read-contract checks for retained-source comparison and message context.

These tests mock PG/provider results; they do not prove live SQL or corpus completeness.
Inputs: fixture identities only. Outputs: assertions. Effects: no external writes.
"""
from copy import deepcopy
from uuid import UUID
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.runtime.record_inspection import router
from app.service import imported, imported_units, imported_unit_assets
from app.repo import record_inspection_pg as pg

RID = str(UUID(int=1))
GID = str(UUID(int=11))
GID2 = str(UUID(int=12))
HISTORY = str(UUID(int=99))
KEY1 = "b2://fixture/export/messages/inbox/thread/message_1.json"
KEY2 = "b2://fixture/export/messages/inbox/thread/message_2.json"


@pytest.fixture
def setup(monkeypatch):
    record = {"id": RID, "generation_id": GID, "record_type": "message",
              "source_version_id": str(UUID(int=21)), "record_ordinal": 1,
              "occurred_at": None, "source_key": KEY1, "export_key": KEY1,
              "normalized_payload": {"content": {"body": "Synthetic text"}},
              "preview_handle": None, "current_generation": True, "read_at": "2026-10-18T00:00:00Z"}
    scope = {"source_id": "unit", "root": KEY1.rsplit("/", 1)[0],
             "membership_basis": "registered_facebook_folder", "inventory": [
                 {"generation_id": GID}, {"generation_id": GID2}], "members": [
                 {"id": "one", "export_key": KEY1, "file_name": "message_1.json", "owner": "Fixture A"},
                 {"id": "two", "export_key": KEY2, "file_name": "message_2.json", "owner": "Fixture A"}]}
    seen = {"lineage": [], "context": [], "media": []}

    async def resolve(source_id):
        if source_id != "unit":
            raise imported.ImportedError("Unknown source", 404)
        return deepcopy(scope)

    async def selected(source_id, record_id):
        if source_id != "unit" or record_id != RID:
            raise imported.ImportedError("Record is not in this unit", 404)
        return deepcopy(record)

    def parents(matter, record_id, generation, after, limit):
        seen["lineage"].append((matter, record_id, generation, after, limit))
        rows = [{"lineage_id": str(UUID(int=101 + i)), "raw_record_id": str(UUID(int=201 + i)),
                 "raw_source_version_id": str(UUID(int=301 + i)), "raw_source_key": KEY1,
                 "raw_record": {"native_fields": {"body": "Synthetic text", "empty": None}},
                 "lineage": {"id": str(UUID(int=101 + i))}, "normalized_record_id": RID,
                 "normalized_generation_id": GID, "total_links": 3} for i in range(3)]
        return [row for row in rows if after is None or row["lineage_id"] > after][:limit + 1]

    def neighbors(matter, generations, selected_id, pivot, whole_unit, radius):
        seen["context"].append((matter, generations, selected_id, pivot, whole_unit, radius))
        if pivot not in {RID, str(UUID(int=2))}:
            return []
        return [{"id": str(UUID(int=i + 1)), "generation_id": generations[min(i, len(generations) - 1)],
                 "source_version_id": str(UUID(int=21 + i)), "record_ordinal": i + 1,
                 "source_key": KEY1 if i == 0 else KEY2, "export_key": KEY1 if i == 0 else KEY2,
                 "conv": "message_1.json", "projection_kind": "first_party",
                 "position": 10 + i, "total_records": 40, "body": "Synthetic context"} for i in range(2)]

    async def media(source, result):
        seen["media"].append(source)
        return result

    monkeypatch.setattr(imported_units, "resolve", resolve)
    monkeypatch.setattr(imported_units, "get_record", selected)
    monkeypatch.setattr(imported, "live_matter", lambda: "fixture-matter")
    monkeypatch.setattr(imported, "_people", lambda: {})
    monkeypatch.setattr(imported, "_message", lambda row, people, owner: {
        "id": row["id"], "body": row["body"], "owner_used": owner,
        "attribution": {"generation_id": row["generation_id"]}})
    monkeypatch.setattr(imported_unit_assets, "attach_to_page", media)
    monkeypatch.setattr(pg, "lineage_page", parents)
    monkeypatch.setattr(pg, "context_window", neighbors)
    app = FastAPI()
    app.include_router(router, prefix="/api/imported")
    return TestClient(app), record, scope, seen


def route(kind):
    """Return a fixture route; no generated identities enter production."""
    return f"/api/imported/sources/unit/unit/records/{RID}/{kind}"


def test_raw_parents_remain_separate_and_page_without_losing_total(setup):
    client, _, _, seen = setup
    first = client.get(route("lineage") + "?limit=1").json()
    assert first["total_links"] == 3 and len(first["items"]) == 1
    assert first["original_bytes_verified"] is False
    assert first["record"]["normalized_payload"]["content"]["body"] == "Synthetic text"
    second = client.get(route("lineage"), params={"after_id": first["next_cursor"], "generation_id": GID, "limit": 1}).json()
    assert second["items"][0]["raw_record_id"] != first["items"][0]["raw_record_id"]
    assert second["total_links"] == 3
    assert seen["lineage"][0][:3] == ("fixture-matter", RID, GID)


def test_missing_lineage_is_not_claimed_as_a_validated_match(setup, monkeypatch):
    client, _, _, _ = setup
    monkeypatch.setattr(pg, "lineage_page", lambda *args: [])
    data = client.get(route("lineage")).json()
    assert data["comparison_status"] == "no_retained_lineage"
    assert data["original_bytes_verified"] is False and data["total_links"] == 0


def test_generation_pin_prevents_wrong_parent_comparison(setup):
    client, _, _, seen = setup
    assert client.get(route("lineage"), params={"generation_id": HISTORY}).status_code == 409
    assert seen["lineage"] == []


def test_mismatched_pg_lineage_is_rejected(setup, monkeypatch):
    client, _, _, _ = setup
    monkeypatch.setattr(pg, "lineage_page", lambda *args: [{"normalized_record_id": RID, "normalized_generation_id": HISTORY}])
    assert client.get(route("lineage")).status_code == 502


def test_pg_failure_is_not_an_empty_success(setup, monkeypatch):
    client, _, _, _ = setup
    def unavailable(*args):
        raise imported.ImportedError("Fixture database unavailable", 503)
    monkeypatch.setattr(pg, "lineage_page", unavailable)
    assert client.get(route("lineage")).status_code == 503


def test_current_context_crosses_registered_parts_and_reuses_attachments(setup):
    client, _, _, seen = setup
    response = client.get(route("context"))
    assert response.status_code == 200
    data = response.json()
    assert data["scope"] == "current_unit" and data["generation_ids"] == [GID, GID2]
    assert [row["source"]["file_name"] for row in data["items"]] == ["message_1.json", "message_2.json"]
    assert data["previous_pivot"] == RID and data["next_pivot"] == str(UUID(int=2))
    assert seen["context"][0][4] is True and seen["media"] == ["unit"]


def test_historical_context_does_not_mix_current_generations(setup):
    client, record, _, seen = setup
    record["generation_id"] = HISTORY
    data = client.get(route("context")).json()
    assert data["scope"] == "historical_generation" and data["generation_ids"] == [HISTORY]
    assert seen["context"][0][4] is False


def test_non_facebook_context_keeps_the_native_conversation_scope(setup):
    client, _, scope, seen = setup
    scope["membership_basis"] = "registered_export"
    assert client.get(route("context")).json()["scope"] == "current_conversation"
    assert seen["context"][0][4] is False


def test_context_revision_does_not_mix_pages_after_new_import(setup):
    client, _, scope, seen = setup
    revision = client.get(route("context")).json()["revision"]
    scope["inventory"].append({"generation_id": HISTORY})
    assert client.get(route("context"), params={"revision": revision}).status_code == 409
    assert len(seen["context"]) == 1


def test_context_unknown_pivot_and_cross_unit_record_do_not_fabricate_results(setup):
    client, _, _, _ = setup
    assert client.get(route("context"), params={"pivot_id": str(UUID(int=999))}).status_code == 404
    assert client.get(route("lineage").replace(RID, str(UUID(int=999)))).status_code == 404


@pytest.mark.parametrize("suffix", ["context?radius=26", "context?radius=0", "context?revision=madeup", "lineage?limit=51", "lineage?after_id=bad"])
def test_read_parameters_are_typed_and_bounded(setup, suffix):
    client, _, _, _ = setup
    assert client.get(route(suffix)).status_code == 422


def test_sql_uses_exact_generation_lineage_and_no_temporal_repair(monkeypatch):
    statements = []
    monkeypatch.setattr(pg.pg, "_query", lambda sql, params: statements.append((sql, params)) or [])
    pg.lineage_page("fixture", RID, GID, None, 20)
    sql, values = statements[-1]
    assert "l.normalized_generation_id = n.normalized_generation_id" in sql
    assert "nv.matter_id = %(matter)s::uuid AND rv.matter_id = %(matter)s::uuid" in sql
    assert values["record"] == RID and values["generation"] == GID
    pg.context_window("fixture", [GID], RID, RID, False, 6)
    sql, values = statements[-1]
    assert "n.occurred_at ASC NULLS LAST, n.id ASC" in sql
    assert "sv.conv = anchor.conv" in sql and values["whole_unit"] is False
