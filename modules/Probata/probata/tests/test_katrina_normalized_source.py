"""Separate normalized source: exact registry, table/thread routing and evidence links."""

import asyncio
import base64
import json
import os
import subprocess

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from server.api import sms_export, sms_routes

TABLE = "katrina_message"
THREAD = "katrina_thread:fixture"
NATIVE = "katrina_sms_raw:fixture"
ROW = {
    "id": f"{TABLE}:fixture",
    "thread": THREAD,
    "date": "2026-01-01T00:00:00Z",
    "direction": "received",
    "sender": "Fixture",
    "body": "fictional",
    "source_record": NATIVE,
    "source_location": "fixture:source",
    "source_version": "v1",
    "cell_id": "ctr_abc123",
    "source_kind": "native_sms",
    "source_time_status": "native_epoch",
    "holder_direction_uncertain": True,
    "attachments": [{"path": "package/attachments/a.png", "mime": "image/png"}],
}


def test_registered_source_routes_keep_unified_and_raw_distinct(monkeypatch):
    from server.decider import needs_identity

    assert needs_identity(f"/v1/sms/tables/{TABLE}/records/fixture")
    assert needs_identity("/v1/sms/tables/message/records/fixture")
    assert not needs_identity("/v1/sms/tables/sms_raw/records/fixture")

    async def sql(*statements, **variables):
        if statements == ("INFO FOR DB;",):
            return [{"tables": {"message": "", TABLE: "", "katrina_sms_raw": ""}}]
        if statements[0].startswith("SELECT VALUE count()"):
            return [
                [
                    28152
                    if f"FROM {TABLE} " in s
                    else 162980
                    if "FROM message " in s
                    else 28152
                ]
                for s in statements
            ]
        if "GROUP BY thread" in statements[0]:
            assert f"FROM {TABLE} " in statements[0]
            assert "FROM katrina_thread" in statements[1]
            return [
                [{"thread": THREAD, "message_count": 1, "last_date": 1767225600}],
                [{"id": THREAD, "conversation_key": "fixture", "names": ["Fixture"]}],
            ]
        raise AssertionError(statements)

    async def page_sql(*statements, window=None, **kwargs):
        assert any(TABLE in s for s in statements) or window["table"] == TABLE
        assert all("FROM message " not in s for s in statements)
        if window:
            assert window["table"] == TABLE
        return [[ROW.copy()], [1]]

    async def notes(_ids):
        return {}

    monkeypatch.setattr(sms_routes, "_sql", sql)
    monkeypatch.setattr(sms_routes, "_message_sql", page_sql)
    monkeypatch.setattr(sms_routes, "_message_notes", notes)
    app = FastAPI()
    sms_routes.register_sms_routes(app)
    with TestClient(app) as client:
        tables = {
            row["id"]: row for row in client.get("/v1/sms/tables").json()["items"]
        }
        assert tables[TABLE] == {
            "id": TABLE,
            "label": "Katrina Device (Normalized)",
            "kind": "normalized",
            "total": 28152,
        }
        assert tables["message"]["total"] == 162980
        assert (
            client.get(f"/v1/sms/tables/{TABLE}/conversations").json()["items"][0][
                "address"
            ]
            == THREAD
        )
        page = client.get(f"/v1/sms/tables/{TABLE}/window", params={"offset": 0}).json()
        assert page["total"] == 1
        item = page["items"][0]
        assert item["source"]["record"] == NATIVE and item["source"]["version"] == "v1"
        assert item["source"]["raw_href"].startswith(
            "/v1/sms/tables/katrina_sms_raw/raw-records/"
        )
        assert item["attachments"][0]["href"].startswith(
            f"/v1/sms/tables/{TABLE}/attachments/"
        )
        assert item["holder_direction_uncertain"] is True
        assert (
            client.get(
                f"/v1/sms/tables/{TABLE}/messages", params={"address": THREAD}
            ).status_code
            == 200
        )
        assert (
            client.get(
                f"/v1/sms/tables/{TABLE}/messages", params={"address": "thread:fixture"}
            ).status_code
            == 404
        )
        key = base64.urlsafe_b64encode(ROW["id"].encode()).decode().rstrip("=")
        assert (
            client.get(f"/v1/sms/tables/{TABLE}/records/{key}").json()["id"]
            == ROW["id"]
        )
        assert client.get(f"/v1/sms/tables/message/records/{key}").status_code == 404
        old_cursor = (
            base64.urlsafe_b64encode(
                json.dumps([ROW["date"], "message:fixture"]).encode()
            )
            .decode()
            .rstrip("=")
        )
        assert (
            client.get(
                f"/v1/sms/tables/{TABLE}/window", params={"cursor": old_cursor}
            ).status_code
            == 422
        )


def test_separate_export_identity_evidence_and_ocr_guard(monkeypatch):
    async def page_sql(*statements):
        assert any(f"FROM {TABLE}" in s for s in statements)
        return [[ROW.copy()]]

    async def no_notes(_):
        return {}

    monkeypatch.setattr(sms_export, "_message_sql", page_sql)
    monkeypatch.setattr(sms_export, "_message_notes", no_notes)
    items = asyncio.run(
        sms_export._selected_items(
            sms_export.ExportRequest(table=TABLE, ids=[ROW["id"]])
        )
    )
    assert items[0]["source"]["record"] == NATIVE
    assert sms_export._source_identity(items[0]) == NATIVE
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            sms_export._attach_original_evidence(
                FastAPI(),
                [{"id": f"{TABLE}:ocr", "source": {"kind": "screenshot_ocr"}}],
            )
        )
    assert error.value.status_code == 409
    with pytest.raises(HTTPException):
        asyncio.run(
            sms_export._selected_items(
                sms_export.ExportRequest(table=TABLE, ids=["message:fixture"])
            )
        )


def test_index_and_datetime_scope(monkeypatch):
    async def sql(*statements):
        if statements == (f"INFO FOR TABLE {TABLE};",):
            return [{"indexes": {"katrina_message_body": "fixture"}}]
        assert statements == (f"INFO FOR INDEX katrina_message_body ON {TABLE};",)
        return [{"building": {"status": "ready"}}]

    monkeypatch.setattr(sms_routes, "_sql", sql)
    assert (
        asyncio.run(sms_routes._search_backend(TABLE, "fictional", "standard"))
        == "bm25"
    )
    assert "date" in sms_routes._single_scan_page(TABLE, "id,date", "", "date,id", 0, 5)
    assert "source_version" in sms_routes._normalized_columns(TABLE)


@pytest.mark.skipif(
    not os.getenv("PROPRIA_TEST_SURREAL_415_BIN"),
    reason="explicit isolated SurrealDB CLI required",
)
def test_exact_separate_projection_real_415():
    query = [
        "CREATE person:owner SET name='Fixture owner'; CREATE person:peer SET name='Fixture peer';",
        "CREATE run:r SET source_file_name='fixture.xml',source_b2_address='fixture:source';",
        "CREATE katrina_sms_raw:a SET run='r',address='+18105550101';",
        "CREATE katrina_thread:t SET counterparts=[person:peer];",
        "CREATE katrina_message:a SET date=d'2026-01-01T00:00:00Z',direction='received',sender=person:owner,recipients=[person:peer],source_holder=person:owner,source_run=run:r,source_cell='cell',source_version='v1',source_kind='native_sms',raw=katrina_sms_raw:a,thread=katrina_thread:t;",
        "CREATE katrina_message:ocr SET source_kind='screenshot_ocr',source_version='v2',source_time_status='ocr_unresolved',screenshot={unit_id:'fixture-image'};",
        f"RETURN {{separate_projection_fixture:(SELECT {sms_routes._normalized_columns(TABLE)} FROM {TABLE} ORDER BY id)}};",
    ]
    result = subprocess.run(
        [
            os.environ["PROPRIA_TEST_SURREAL_415_BIN"],
            "sql",
            "--endpoint",
            "mem://",
            "--namespace",
            "synthetic",
            "--database",
            "fixture",
            "--json",
            "--hide-welcome",
        ],
        input="\n".join(query) + "\n",
        text=True,
        capture_output=True,
        timeout=30,
        check=True,
    )
    matches = []
    for line in result.stdout.splitlines():
        try:
            data = json.loads(line)
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and "separate_projection_fixture" in item:
                matches.append(item["separate_projection_fixture"])
    assert len(matches) == 1, result.stdout[-4000:]
    items = sms_routes._timeline_items(matches[0], TABLE)
    assert items[0]["source"]["record"] == "katrina_sms_raw:a"
    assert (
        items[0]["source"]["version"] == "v1"
        and items[0]["holder_direction_uncertain"] is True
    )
    assert items[1]["source"]["kind"] == "screenshot_ocr"
    assert items[1]["date"] is None and items[1]["sender"] is None
    assert "raw_href" not in items[1]["source"]
