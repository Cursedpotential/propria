"""Message facet options use the saved table fields and match the server filters."""
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from server.api import cell_routes, sms_routes
from server.decider import needs_identity


def test_facets_are_actual_bounded_table_values(monkeypatch):
    calls = []

    async def sql(*statements, **variables):
        calls.append((statements, variables))
        if all(query.startswith("SELECT VALUE id") for query in statements):
            return [["sms_raw:found"], []]
        results = []
        for query in statements:
            if "SELECT contact_name AS value" in query:
                results.append([{"value": "Actual Name", "n": 20}, {"value": "person:opaque", "n": 5}])
            elif "SELECT sender_name AS value" in query:
                results.append([{"value": "Other Name", "n": 10}])
            elif "SELECT sender_number AS value" in query:
                results.append([{"value": "+15555550100", "n": 20}])
            elif "SELECT thread_key AS value" in query:
                results.append([{"value": "+15555550100, +15555550101", "n": 15},
                                {"value": "a" * 64, "n": 40}])
            elif "SELECT platform AS value" in query:
                results.append([{"value": "sms", "n": 20}])
            elif "SELECT device_name AS value" in query:
                results.append([{"value": "Actual Device", "n": 2}])
            elif "SELECT device_line AS value" in query:
                results.append([{"value": "+15555550199", "n": 1}])
            else:
                results.append([])
        return results

    monkeypatch.setattr(sms_routes, "_sql", sql)
    monkeypatch.setattr(cell_routes, "owner", lambda request: None)
    app = FastAPI()
    sms_routes.register_sms_routes(app)
    with TestClient(app) as client:
        def get(table, dimension, **query):
            return client.get(f"/v1/sms/tables/{table}/facets", params={"dimension": dimension, **query})
        raw = get("sms_raw", "contact", address="+15555550100")
        assert raw.status_code == 200, raw.text
        assert {item["value"] for item in raw.json()["items"]} == {
            "Actual Name", "Other Name", "+15555550100", "+15555550101"}
        statements, variables = calls[-1]
        assert all("thread_key = $facet_address" in statement for statement in statements)
        assert variables["facet_address"] == "+15555550100"
        assert variables["facet_limit"] == 101
        for item in raw.json()["items"]:
            assert item["value"] in sms_routes._workspace_filters("sms_raw", item["value"], "", "", "")[0]
        matched = get("sms_raw", "contact", q="actual", limit=1).json()
        assert matched["items"] == [{"value": "Actual Name", "label": "Actual Name"}]
        assert calls[-1][1]["facet_search"] == "actual"
        assert all("$facet_search" in query for query in calls[-1][0])
        assert get("sms_raw", "device").json()["items"] == [
            {"value": "Actual Device", "label": "Actual Device"},
            {"value": "+15555550199", "label": "+15555550199"}]
        assert get("message", "platform").json()["items"] == [{"value": "sms", "label": "sms"}]
        assert get("sms_raw", "platform").status_code == 422
        assert get("sms_raw", "direction").json()["items"] == [{"value": "received", "label": "Received"}]
        assert get("person", "contact").status_code == 404
        assert get("message", "contact", address="invalid").status_code == 404
        assert get("sms_raw", "invalid").status_code == 422
        assert get("sms_raw", "contact", limit=101).status_code == 422
        assert needs_identity("/v1/sms/tables/sms_raw/facets")
        def deny(request):
            raise HTTPException(403, "not owner")
        monkeypatch.setattr(cell_routes, "owner", deny)
        assert get("sms_raw", "contact").status_code == 403


def test_facebook_thread_ids_and_opaque_identifiers_are_not_phone_values():
    assert sms_routes._facet_values(["a" * 64, "person:someone", "Actual Name"]) == ["Actual Name"]
    assert sms_routes._facet_values("12345678901234567890", address=True) == []
    assert sms_routes._facet_values(["+15555550100", "person:fixture", "contact@example.com"], address=True) == [
        "+15555550100", "contact@example.com"]
