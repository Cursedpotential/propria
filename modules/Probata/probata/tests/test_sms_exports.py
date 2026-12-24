"""Fixture acceptance for the mixed-table SQLite export and exact raw evidence."""
import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import sms_export


def test_mixed_selection_preserves_exact_records_and_cleanup(monkeypatch, tmp_path):
    monkeypatch.setenv("SMS_EXPORT_DIR", str(tmp_path))

    async def selected(body):
        return [{"id": item, "date": "2026-01-01T00:00:00Z", "body": item, "attachments": []}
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
        assert client.get(f"/v1/sms/exports/{export_id}/pack").status_code == 200
        assert client.delete(f"/v1/sms/exports/{export_id}").status_code == 200
        assert client.get(f"/v1/sms/exports/{export_id}").status_code == 404
