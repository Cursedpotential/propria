"""Verify message corrections against real embedded SurrealDB and the actual reader routes."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager

import pytest
import pytest_asyncio
from fastapi import FastAPI, HTTPException, Request
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from surrealdb import AsyncSurreal, RecordID

from casebible_index.context import ContextBatch, ContextStore
from casebible_index.investigation import context_reader, message_review
from casebible_index.investigation.context_reader import Selection
from casebible_index.investigation.unit_catalog import SCOPE, identity

pytestmark = pytest.mark.asyncio
SELECTION = Selection("message-review-fixture", "fixture-phone-a", "fixture-export-v1", "parse-1")
MATTER = "message-review-fixture"
RECORD = {
    "native_id": "sms:0",
    "ordinal": 0,
    "kind": "sms",
    "content": "See you at six.",
    "locator": {"kind": "sbv_source_position", "source_pos": "sms:0", "parser_version": "1"},
    "native": {
        "sbv_record": {
            "Sender": "Source sender",
            "Recipients": [{"Identity": "Source recipient"}],
            "Metadata": {"type": "1"},
            "Raw": "untouched original",
        }
    },
}


def edit(
    revision=0,
    *,
    sender="Corrected sender",
    validation="confirmed",
    reason="Checked original export",
):
    """Build a bounded operator command without overriding source or actor identity."""
    return message_review.MessageReviewEdit(
        expected_revision=revision,
        overrides={"sender": sender, "direction": "outgoing"},
        validation=validation,
        reason=reason,
    )


@pytest_asyncio.fixture
async def store():
    """Open an isolated real engine; never mutate a shared database or create a container."""
    async with AsyncSurreal("mem://") as db:
        repository = ContextStore(db)
        await repository.initialize_schema()
        await repository._query(message_review.SCHEMA)
        yield repository


async def test_save_reopen_history_restore_and_immutable_record(store):
    original = json.dumps(RECORD, sort_keys=True)
    saved = await message_review.save_review(store, MATTER, "operator-a", SELECTION, RECORD, edit())
    assert saved["revision"] == 1
    assert saved["original"]["sender"] == "Source sender"
    assert saved["effective"] == {
        "sender": "Corrected sender",
        "recipients": ["Source recipient"],
        "direction": "outgoing",
    }
    assert saved["edited_by"] == "operator-a"
    reopened = await message_review.read_review(ContextStore(store._db), MATTER, SELECTION, RECORD)
    assert reopened == saved
    retry = await message_review.save_review(
        store, MATTER, "operator-a", SELECTION, RECORD, edit(1)
    )
    assert retry["revision"] == 1
    reset = message_review.MessageReviewEdit(
        expected_revision=1, overrides={}, validation="unreviewed", reason="Restore source mapping"
    )
    restored = await message_review.save_review(
        store, MATTER, "operator-b", SELECTION, RECORD, reset
    )
    assert restored["revision"] == 2 and restored["effective"] == restored["original"]
    history = await message_review.read_history(store, MATTER, SELECTION, RECORD, None, 1)
    assert [r["revision"] for r in history["items"]] == [2]
    older = await message_review.read_history(
        store, MATTER, SELECTION, RECORD, history["next_before_revision"], 1
    )
    assert older["items"][0]["revision"] == 1 and older["next_before_revision"] is None
    assert older["items"][0]["edited_by"] == "operator-a"
    assert json.dumps(RECORD, sort_keys=True) == original


async def test_stale_and_concurrent_writers_cannot_overwrite(store):
    outcomes = await asyncio.gather(
        *[
            message_review.save_review(store, MATTER, actor, SELECTION, RECORD, edit(sender=actor))
            for actor in ("first operator", "second operator")
        ],
        return_exceptions=True,
    )
    assert sum(isinstance(result, dict) for result in outcomes) == 1
    conflict = next(result for result in outcomes if isinstance(result, Exception))
    assert isinstance(conflict, HTTPException) and conflict.status_code == 409
    history = await message_review.read_history(store, MATTER, SELECTION, RECORD, None, 10)
    assert len(history["items"]) == 1
    with pytest.raises(HTTPException) as stale:
        await message_review.save_review(store, MATTER, "stale", SELECTION, RECORD, edit())
    assert stale.value.status_code == 409


async def test_rerun_keeps_overlay_but_other_source_and_message_do_not_share_it(store):
    await message_review.save_review(store, MATTER, "operator", SELECTION, RECORD, edit())
    rerun = Selection(SELECTION.unit_id, SELECTION.occurrence_id, SELECTION.version_id, "parse-2")
    moved_ordinal = RECORD | {"ordinal": 8, "locator": RECORD["locator"] | {"parser_version": "2"}}
    assert (await message_review.read_review(store, MATTER, rerun, moved_ordinal))["revision"] == 1
    other_phone = Selection(SELECTION.unit_id, "fixture-phone-b", SELECTION.version_id, "parse-1")
    assert (await message_review.read_review(store, MATTER, other_phone, RECORD))["revision"] == 0
    same_text = RECORD | {"native_id": "sms:1", "locator": {"source_pos": "sms:1"}, "ordinal": 1}
    assert (await message_review.read_review(store, MATTER, SELECTION, same_text))["revision"] == 0
    changed = RECORD | {
        "native": {"sender": "New parser mapping", "recipients": ["Other recipient"]}
    }
    review = await message_review.read_review(store, MATTER, rerun, changed)
    assert review["validation"] == "needs_review" and review["issues"]


async def test_confirmation_requires_participants_and_rejects_arbitrary_native_edits(store):
    missing = RECORD | {"native": {}}
    with pytest.raises(HTTPException) as invalid:
        await message_review.save_review(store, MATTER, "operator", SELECTION, missing, edit())
    assert invalid.value.status_code == 422
    for extra in ({"actor": "someone"}, {"content": "rewrite original"}, {"source_ref": "other"}):
        with pytest.raises(ValidationError):
            message_review.MessageReviewEdit(**(edit().model_dump() | extra))
    with pytest.raises(ValidationError):
        message_review.MessageReviewEdit(
            expected_revision=0,
            overrides={"recipients": [""]},
            validation="unreviewed",
            reason="check",
        )


@pytest_asyncio.fixture
async def client(store, monkeypatch):
    """Wire the production router to a real engine and signed-in fixture actor.

    Database wiring is test configuration; no store/parser/HTTP result is mocked. The
    fixture identity middleware represents an authenticated operator, not production login proof.
    """
    data = ContextBatch(
        source={
            "matter_id": MATTER,
            **{k: v for k, v in SELECTION.payload().items() if k != "generation_id"},
            "source_kind": "human_messaging",
            "attribution": "first_party",
            "source_ref": "b2://fixture/phone.xml",
        },
        generation={"generation_id": "parse-1", "parser_id": "fixture", "parser_version": "1"},
        records=[RECORD],
    )
    await store.ingest_batch(data)
    await store._query("DEFINE TABLE context_unit_catalog SCHEMALESS;")
    await store._query(
        "CREATE ONLY $id CONTENT $row;",
        {
            "id": RecordID("context_unit_catalog", identity([SCOPE, MATTER, SELECTION.unit_id])),
            "row": {
                "revision": 1,
                "payload_json": json.dumps(
                    {"versions": {"fixture": {"selection": SELECTION.payload()}}}
                ),
            },
        },
    )

    @asynccontextmanager
    async def session(subject):
        yield store, None, None

    monkeypatch.setattr(context_reader, "graph_session", session)
    app = FastAPI()

    @app.middleware("http")
    async def fixture_login(request: Request, call_next):
        if request.headers.get("X-Fixture-Login") == "yes":
            request.state.subject_uid = "fixture-operator"
        return await call_next(request)

    app.include_router(context_reader.router)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://fixture",
        headers={"X-Propria-Subject": "fixture-operator", "X-Propria-Matter-Id": MATTER},
    ) as http:
        yield http, store


async def test_review_survives_database_close_and_reopen(tmp_path):
    database = "surrealkv://" + str(tmp_path / "review-store")
    async with AsyncSurreal(database) as db:
        store = ContextStore(db)
        await store.initialize_schema()
        await store._query(message_review.SCHEMA)
        await message_review.save_review(
            store, MATTER, "durable-operator", SELECTION, RECORD, edit()
        )
    async with AsyncSurreal(database) as db:
        await db.use("intake", "context")
        reopened = await message_review.read_review(ContextStore(db), MATTER, SELECTION, RECORD)
        assert reopened["revision"] == 1
        assert reopened["effective"]["sender"] == "Corrected sender"


async def test_real_routes_save_reload_page_projection_and_scope_guards(client):
    http, store = client
    params = SELECTION.payload()
    route = "/context/reader/records/0/review"
    read = await http.get(route, params=params)
    assert read.status_code == 200 and read.json()["review"]["revision"] == 0
    denied = await http.patch(route, params=params, json=edit().model_dump())
    assert denied.status_code == 403
    saved = await http.patch(
        route, params=params, json=edit().model_dump(), headers={"X-Fixture-Login": "yes"}
    )
    assert saved.status_code == 200, saved.text
    reread = await http.get(route, params=params)
    assert reread.json()["review"]["effective"]["sender"] == "Corrected sender"
    page = await http.get("/context/reader/records", params=params)
    assert page.status_code == 200, page.text
    assert page.json()["items"][0]["message_data"]["revision"] == 1
    assert page.json()["items"][0]["native"] == RECORD["native"]
    history = await http.get(route + "/history", params=params)
    assert (
        history.status_code == 200 and history.json()["items"][0]["edited_by"] == "fixture-operator"
    )
    assert (await http.get(route, params=params | {"version_id": "wrong"})).status_code == 404
    assert (await http.get(route, params=params | {"generation_id": "wrong"})).status_code == 404
    assert (await http.get(route, params=params | {"actor": "other"})).status_code == 422
    assert (await http.get(route.replace("/0/", "/99/"), params=params)).status_code == 404
    native = await store.list_records(
        MATTER, SELECTION.occurrence_id, SELECTION.version_id, "parse-1"
    )
    assert (
        native["items"][0]["content"] == RECORD["content"]
        and "message_data" not in native["items"][0]
    )
