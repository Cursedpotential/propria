"""Fixture acceptance for the mixed-table SQLite export and exact raw evidence."""
import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import sms_export


def test_mixed_selection_preserves_exact_records_and_cleanup(monkeypatch, tmp_path):
    monkeypatch.setenv("SMS_EXPORT_DIR", str(tmp_path))

    async def selected(body):
        return [{"id": item, "date": "2026-01-01T00:00:00Z", "body": item, "attachments": [{"media_id": "fixture-image", "mime": "image/png", "href": "/fixture/attachment", "streamable": True}] if item.endswith(":first") else []}
                for item in body.ids]

    async def names(table, items):
        return {}

    async def originals(*statements):
        ids = ["sms_raw:first", "katrina_sms_raw:third"]
        found = next(item for item in ids if item in statements[0])
        return [[{"id": found, "body": "native original", "evidence_source_location": "fixture:cell/source",
                  "evidence_source_version": "fixture-version", "evidence_cell_id": "fixture-cell"}]]

    monkeypatch.setattr(sms_export, "_selected_items", selected)
    monkeypatch.setattr(sms_export, "_thread_names", names)
    monkeypatch.setattr(sms_export, "_message_sql", originals)
    from types import SimpleNamespace
    monkeypatch.setattr(sms_export, "_placement_service", lambda app: SimpleNamespace(workspace=object()))
    monkeypatch.setattr(sms_export, "_resolve_cell_original", lambda *_: (
        {"package": "fixture-package", "membership_revision": 1},
        {"operation": "fixture-operation", "commit": "fixture-version", "sha256": "fixture-digest"}))
    app = FastAPI()
    sms_export.register_sms_export_routes(app)
    with TestClient(app) as client:
        response = client.post("/v1/sms/exports", json={
            "table": "sms_raw", "evidence": True,
            "groups": [{"table": "sms_raw", "ids": ["sms_raw:first"]},
                       {"table": "katrina_sms_raw", "ids": ["katrina_sms_raw:third"]}]})
        assert response.status_code == 200, response.text
        export_id = response.json()["export_id"]
        payload = client.get(f"/v1/sms/exports/{export_id}").json()
        assert {item["id"] for item in payload["items"]} == {"sms_raw:first", "katrina_sms_raw:third"}
        assert all(item["source"]["version"] == "fixture-version" for item in payload["items"])
        with sqlite3.connect(tmp_path / f"{export_id}.db") as conn:
            assert conn.execute("SELECT count(*) FROM original_records").fetchone() == (2,)
            assert conn.execute("SELECT href FROM attachments").fetchone() == ("/fixture/attachment",)
        assert client.get(f"/v1/sms/exports/{export_id}/pack").status_code == 200
        evidence_html = client.get(f"/v1/sms/exports/{export_id}/download?format=html").text
        assert "Original raw record" in evidence_html and "fixture-version" in evidence_html
        assert "fixture-digest" in evidence_html and "fixture:cell/source" in evidence_html

        assert client.delete(f"/v1/sms/exports/{export_id}").status_code == 200
        assert client.get(f"/v1/sms/exports/{export_id}").status_code == 404



def test_original_reference_only_matches_verified_cell_member(monkeypatch):
    from fastapi import HTTPException
    from server.api.sms_routes import _resolve_cell_original
    from server.studio import cell_vault
    import pytest

    member = {"role": "original", "association_ids": ["fixture-occurrence"],
              "operation": "op-fixture", "commit": "placed-version", "path": "/cell/source.xml",
              "sha256": "a" * 64, "size": 100}
    move = {"package": "fixture-package", "library": "fixture-library", "members": [member]}
    previous = {"storage_scheme": "gdrive", "bucket": "fixture-bucket", "key": "source.xml",
                "version": "prior-version", "sha256": member["sha256"], "size": member["size"]}

    class FixtureVault:
        moves = {"fixture-package": move}
        verified = {member["operation"]: {"source": previous}}

        def __init__(self, workspace, cell):
            assert cell == "fixture-cell"

        def require_completed(self, package):
            assert package == "fixture-package"
            return move

    monkeypatch.setattr(cell_vault, "CellVault", FixtureVault)
    assert _resolve_cell_original(None, "fixture-cell", "seafile:fixture-library/cell/source.xml", "placed-version") == (move, member)
    assert _resolve_cell_original(None, "fixture-cell", "gdrive:fixture-bucket/source.xml", "prior-version") == (move, member)
    with pytest.raises(HTTPException) as error:
        _resolve_cell_original(None, "fixture-cell", "gdrive:fixture-bucket/source.xml", "wrong-version")
    assert error.value.status_code == 409
    previous["sha256"] = "b" * 64
    with pytest.raises(HTTPException) as error:
        _resolve_cell_original(None, "fixture-cell", "gdrive:fixture-bucket/source.xml", "prior-version")
    assert error.value.status_code == 409



def test_native_raw_fields_are_returned_without_inventing_missing_metadata():
    from server.api.sms_routes import _message_item

    native = _message_item("imessage_raw", "+15555550100", {
        "id": "imessage_raw:fixture", "body": "fixture",
        "direction": "inbound", "sender_name": "Fixture Contact", "sender_number": "+15555550100",
        "platform": "imessage", "device_name": "Fixture Device", "date_sort": 1767225600000,
        "source_location": "gdrive:fixture/source.zip", "source_version": "fixture-version",
    }, normalized=False)["message"]
    assert native["direction"] == "received"
    assert native["sender_number"] == "+15555550100"
    assert native["contact_name"] == "Fixture Contact"
    assert native["platform"] == "imessage" and native["device_name"] == "Fixture Device"
    assert "fixture-version" in native["source"]["href"]
    raw = _message_item("sms_raw", "+15555550101", {
        "id": "sms_raw:fixture", "type": "2", "body": "fixture"
    }, normalized=False)["message"]
    assert raw["direction"] == "sent"
    assert "platform" not in raw and "device_name" not in raw and "href" not in raw["source"]



def test_exact_source_dedup_and_snapshot_downloads(monkeypatch, tmp_path):
    from fastapi import HTTPException
    import pytest

    monkeypatch.setenv("SMS_EXPORT_DIR", str(tmp_path))
    raw = {"id": "sms_raw:first", "date": "2026-01-01T00:00:00Z", "body": "<b>sample</b>",
           "contact_name": "Fixture Person", "sender_number": "+15555550100", "direction": "received",
           "attachments": [{"media_id": "internal-media-id", "original_name": "abcdef0123456789abcdef0123456789.png",
                            "href": "/hidden/source", "mime": "image/png"}],
           "annotation": {"notes": "raw note"}, "source": {"record": "sms_raw:first", "version": "v1"}}
    normalized = {**raw, "id": "message:projection", "annotation": {"notes": "projection note"}}
    independent = {**raw, "id": "sms_raw:second", "source": {"record": "sms_raw:second", "version": "v1"}}
    records = {item["id"]: item for item in (raw, normalized, independent)}

    async def selected(body):
        return [dict(records[item]) for item in body.ids]

    async def names(table, items):
        return {}

    monkeypatch.setattr(sms_export, "_selected_items", selected)
    monkeypatch.setattr(sms_export, "_thread_names", names)
    app = FastAPI()
    sms_export.register_sms_export_routes(app)
    with TestClient(app) as client:
        response = client.post("/v1/sms/exports", json={
            "table": "message", "groups": [{"table": "message", "ids": ["message:projection"]},
            {"table": "sms_raw", "ids": ["sms_raw:first", "sms_raw:second"]}]})
        assert response.status_code == 200, response.text
        assert response.json()["message_count"] == 2
        assert response.json()["duplicates_removed"] == 1
        export_id = response.json()["export_id"]
        payload = client.get(f"/v1/sms/exports/{export_id}").json()
        projection = next(item for item in payload["items"] if item["id"] == "message:projection")
        assert set(projection["selected_record_ids"]) == {"message:projection", "sms_raw:first"}
        assert projection["selected_annotations"]["sms_raw:first"]["notes"] == "raw note"
        for fmt, media in (("json", "application/json"), ("html", "text/html"),
                           ("csv", "text/csv"), ("sqlite", "application/vnd.sqlite3")):
            download = client.get(f"/v1/sms/exports/{export_id}/download", params={"format": fmt})
            assert download.status_code == 200
            assert download.headers["content-type"].startswith(media)
            assert "attachment" in download.headers["content-disposition"]
            if fmt == "json":
                assert download.json() == payload
            elif fmt == "html":
                assert "&lt;b&gt;sample&lt;/b&gt;" in download.text and "<b>sample</b>" not in download.text
                assert '<time datetime="2026-01-01T00:00:00Z">Wed 12/31/2025 7:00 PM</time>' in download.text
                assert "Fixture Person" in download.text and "5555550100" in download.text and "+15555550100" not in download.text
                assert "Received" in download.text and "1 attachment" in download.text
                assert 'class="received"' in download.text and "2 messages" in download.text
                assert "<dt>From</dt><dd>Fixture Person (5555550100)</dd>" in download.text
                assert "<dt>To</dt><dd>Unknown</dd>" in download.text
                for internal in ("sms_raw:first", "message:projection", "v1", "raw note", "projection note",
                                 "internal-media-id", "abcdef0123456789abcdef0123456789", "/hidden/source"):
                    assert internal not in download.text
            elif fmt == "csv":
                assert "sms_raw:second" in download.text
            else:
                assert download.content.startswith(b"SQLite format 3")
        assert client.delete(f"/v1/sms/exports/{export_id}").status_code == 200
        assert client.get(f"/v1/sms/exports/{export_id}/download?format=json").status_code == 404

    with pytest.raises(HTTPException) as disagreement:
        sms_export._deduplicate_selection([raw, {**normalized, "source": {"record": "sms_raw:first", "version": "v2"}}])
    assert disagreement.value.status_code == 409



def test_html_message_time_eastern_weekday_and_precise_source():
    assert sms_export._html_message_time("2025-08-26T13:27:00.123Z") == (
        '<time datetime="2025-08-26T13:27:00.123Z">Tue 8/26/2025 9:27 AM</time>'
    )
    assert sms_export._html_message_time(None) == "Unknown timestamp"
    assert sms_export._html_message_time("2025-08-26T09:27:00") == '<time datetime="2025-08-26T09:27:00">Tue 8/26/2025 9:27 AM</time>'
    assert sms_export._html_message_time("<invalid>") == "Unknown timestamp"

def test_standard_html_metadata_omits_internal_labels_and_facebook_ids():
    name, fields = sms_export._standard_html_metadata({
        "table": "facebook_raw", "contact_name": "person:fixture", "sender": "a" * 64,
        "addresses": ["1234567890", "person:other"], "platform": "facebook",
        "device_name": "01234567-1234-1234-1234-0123456789ab",
    })
    assert name == "Unknown contact"
    assert fields == [("From", "Unknown"), ("To", "Unknown"), ("Platform", "facebook")]
    name, fields = sms_export._standard_html_metadata({
        "table": "sms_raw", "direction": "received", "sender": "+1 (555) 555-0100", "contact_name": "person:fixture",
        "annotation": {"display_name": "Human Name", "contact_id": "person:other"},
    })
    assert name == "Human Name"
    assert ("From", "Human Name (5555550100)") in fields
    assert ("To", "Unknown") in fields

def test_standard_html_party_roles_do_not_guess_owner():
    name, fields = sms_export._standard_html_metadata({
        "table": "sms_raw", "direction": "sent", "contact_name": "Peer Name",
        "device_line": "+15555550101", "addresses": ["+15555550102"]
    })
    assert name == "Peer Name"
    assert ("From", "5555550101") in fields
    assert ("To", "Peer Name (5555550102)") in fields
    _, fields = sms_export._standard_html_metadata({
        "table": "sms_raw", "direction": "received", "sender": "Actual Sender",
        "contact_name": "Group Name", "device_line": "+15555550101",
        "sender_number": "+15555550103"
    })
    assert ("From", "Actual Sender (5555550103)") in fields
    assert ("To", "5555550101") in fields

def test_standard_phone_display_only_formats_valid_nanp_and_explicit_blocked_dial():
    assert sms_export._print_phone("+1 (555) 555-0100") == "5555550100"
    assert sms_export._print_phone("*6715555550100") == "5555550100"
    assert sms_export._print_phone("+447700900001") == "+447700900001"
    assert sms_export._print_phone("675555550100") == ""
