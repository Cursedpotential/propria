"""Message annotation revisions preserve original records and explicit contact associations."""
import asyncio
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import cell_routes, sms_export, sms_routes


def test_annotations_preserve_exact_native_and_normalized_records(monkeypatch):
    records = {"message:fixture", "sms_raw:fixture", "facebook_raw:fixture"}
    active_contacts = {"person:fixture"}
    revisions = []
    calls = []

    async def sql(statement, **variables):
        calls.append((statement, variables))
        if statement.startswith("SELECT VALUE id FROM type::record($message_id)"):
            record = variables["message_id"]
            return [[record] if record in records else []]
        if statement.startswith("SELECT VALUE id FROM type::record($contact_id)"):
            contact = variables["contact_id"]
            return [[contact] if contact in active_contacts else []]
        if statement.startswith("SELECT id, name, canonical_name FROM person"):
            return [[{"id": "person:fixture", "name": "Fixture Contact", "canonical_name": "Fixture Contact"}]]
        if "FROM context_source_annotation" in statement:
            return [[dict(row) for row in revisions if row["source_key"] in variables["ids"]]]
        assert statement.startswith("CREATE context_source_annotation CONTENT ")
        revisions.append(dict(variables["record"]))
        return [[]]

    monkeypatch.setattr(sms_routes, "_sql", sql)
    monkeypatch.setattr(cell_routes, "owner", lambda request: SimpleNamespace(subject="fixture-owner"))
    app = FastAPI()
    sms_routes.register_sms_routes(app)
    with TestClient(app) as client:
        get = lambda record: client.get("/v1/sms/annotation", params={"message_id": record})
        save = lambda record, revision, **fields: client.patch("/v1/sms/annotation", json={
            "message_id": record, "expected_revision": revision, "important": True,
            "sentiment": "neutral", "disputed": False, "notes": "fixture note", **fields,
        })
        raw = "sms_raw:fixture"
        assert get(raw).json()["revision"] == 0
        assert get("person:fixture").status_code == 422
        assert get("sms_raw:absent").status_code == 404
        assert save(raw, 0, contact_id="person:absent").status_code == 422
        first = save(raw, 0, reviewed=True, case_relevant=True, display_name="Display", contact_id="person:fixture")
        assert first.status_code == 200
        assert first.json()["reviewed"] is True
        assert first.json()["case_relevant"] is True
        assert first.json()["display_name"] == "Display"
        assert first.json()["contact_id"] == "person:fixture"
        assert first.json()["contact_name"] == "Fixture Contact"
        assert first.json()["revision"] == 1
        assert get("message:fixture").json()["revision"] == 0
        assert save(raw, 0, reviewed=False).status_code == 409
        # Old client omits the new fields; all remain intact.
        second = save(raw, 1).json()
        assert second["reviewed"] is True and second["case_relevant"] is True
        assert second["display_name"] == "Display" and second["contact_id"] == "person:fixture"
        # Explicit false/empty values clear the overlay without changing RAW.
        third = save(raw, 2, reviewed=False, case_relevant=False, display_name="", contact_id="").json()
        assert third["revision"] == 3
        assert third["reviewed"] is False and third["case_relevant"] is False
        assert third["display_name"] == "" and third["contact_id"] == ""
        assert get(raw).json() == third
        assert save("message:fixture", 0, reviewed=True).json()["revision"] == 1
        contacts = client.get("/v1/sms/contacts", params={"q": "Fixture"})
        assert contacts.status_code == 200 and contacts.json()["items"][0]["id"] == "person:fixture"
    items = [{"id": "sms_raw:fixture", "sender": "Native Raw"},
             {"id": "message:fixture", "sender": "Normalized"},
             {"id": "facebook_raw:fixture", "sender": "Other"}]
    asyncio.run(sms_routes._attach_message_notes(items))
    assert items[0]["annotation"]["revision"] == 3
    assert items[1]["annotation"]["reviewed"] is True
    assert "annotation" not in items[2]
    assert [row["sender"] for row in items] == ["Native Raw", "Normalized", "Other"]
    assert len(revisions) == 4
    assert all(row["edited_by"] == "fixture-owner" for row in revisions)
    assert all("contact_name" not in row for row in revisions)
    assert not any(statement.startswith(("UPDATE ", "DELETE ")) for statement, _ in calls)
    assert records == {"message:fixture", "sms_raw:fixture", "facebook_raw:fixture"}


def test_export_contact_uses_overlay_then_existing_name_then_sender():
    assert sms_export._export_contact_name({"sender": "Native"}, {}) == "Native"
    assert sms_export._export_contact_name({"sender": "Native", "contact_name": "Known"}, {}) == "Known"
    assert sms_export._export_contact_name({"sender": "Native",
                                            "annotation": {"contact_name": "Linked"}}, {}) == "Linked"
    assert sms_export._export_contact_name({"sender": "Native", "contact_name": "Known",
                                            "annotation": {"display_name": "Overlay"}}, {}) == "Overlay"
