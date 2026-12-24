"""Workbench Timeline and Claims read route over analysis/main (MVP Phase 6).

UNIT LEVEL ONLY, STUBBED STORE: these tests replace the store client to check the SQL shape, binding, bounds and the
response contract. They are not live proof. Live proof waits for Phase 4's applied Analysis tables and Phase 5's rows
(analysis/main had zero tables on 2026-11-22).

Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
"""

from __future__ import annotations

from contextlib import asynccontextmanager

import pytest
from app import assembly
from app.repo import analysis_store
from app.runtime import analysis_timeline as runtime
from app.service import analysis_timeline as service
from app.types import analysis_timeline_names as names
from fastapi import FastAPI
from fastapi.testclient import TestClient

ALL_TABLES = {t: f"DEFINE TABLE {t}" for group in names.REQUIRED_TABLES.values() for t in group}
PIN = {"unit_id": "unit-1", "occurrence_id": "occ-1", "version_id": "ver-1", "generation": "a" * 64, "ordinal": 12, "conversation_id": "conv-1"}


class StubStore:
    """Answers INFO FOR DB with the given tables, then returns the queued rows; records every call."""

    def __init__(self, rows=None, tables=None, error=None):
        self.rows = rows or []
        self.tables = ALL_TABLES if tables is None else tables
        self.error = error
        self.calls: list[tuple[str, dict]] = []

    async def query(self, sql, params):
        self.calls.append((sql, dict(params)))
        if sql == "INFO FOR DB":
            return {"tables": self.tables}
        if self.error:
            raise self.error
        return self.rows


@pytest.fixture
def stub(monkeypatch):
    holder = {"store": StubStore()}

    @asynccontextmanager
    async def fake_open():
        yield holder["store"]

    monkeypatch.setattr(service, "open_store", fake_open)
    return holder


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(runtime.router)
    return TestClient(app)


def _event(**overrides):
    row = {
        "id": "event:01JABC", "description": "Pickup at the school", "resolution_state": "candidate",
        "occurred": {"start": "2025-03-01T05:00:00Z", "end": "2025-04-01T04:00:00Z", "precision": "month", "stated_words": "in March"},
        "occurred_stated": {"start": None, "end": None, "precision": "relative", "stated_words": "last month"},
        "occurred_start": "2025-03-01T05:00:00Z", "occurred_end": "2025-04-01T04:00:00Z",
        "said_at": "2025-04-10T14:00:00Z", "review_state": "candidate", "anchors": [dict(PIN, source="message:x")],
        "context_anchors": [{"platform": "chatgpt", "conversation": "c-native", "turn": "node-1", "generation": "b" * 64}],
        "accounts": [{"account": {"id": "claim:k1", "quote": "She picked them up", "review_state": "reviewed", "anchors": [PIN]},
                      "speaker": [{"who": "person:matt_salem", "name": "Matthew S. Salem"}], "conflicts": ["claim:k2"], "basis": "stated", "status": "reviewed"},
                     {"account": {"id": "recollection:r1", "quote": "I remember"}, "speaker": [{"who": "identifier:['phone', '+18105550123']", "name": None}],
                      "conflicts": [], "basis": "recalled", "status": "proposed"}],
        "participants": [{"who": "person:katrina_kinzel", "name": "Katrina Kinzel", "role": "driver", "status": "proposed"}],
        "applied_same_event": [], "reconciliations": [{"id": "event_reconciliation:1", "proposed_resolution": "same", "rationale": "x"}],
    }
    row.update(overrides)
    return row


def test_route_is_registered_behind_workbench_identity():
    assert runtime.router in assembly.WORKBENCH_ROUTERS


def test_events_page_binds_window_and_keeps_types_time_and_anchors(stub):
    stub["store"] = StubStore(rows=[_event()])
    response = _client().get("/api/timeline", params={"view": "events", "from": "2025-03-10", "to": "2025-03-20", "review": ["candidate"]})
    assert response.status_code == 200, response.text
    body = response.json()
    sql, params = stub["store"].calls[1]
    assert stub["store"].calls[0][0] == "INFO FOR DB"
    assert ("FROM event WHERE occurred_start != NONE AND occurred_start < <datetime> $to AND ((occurred_end != NONE AND occurred_end > "
            "<datetime> $from) OR (occurred_end = NONE AND occurred_start >= <datetime> $from))") in sql
    assert "review_state INSIDE $review" in sql and "ORDER BY occurred_start, id LIMIT $limit START $offset" in sql
    assert "<-(describes WHERE status != 'rejected')" in sql and "->same_event_as->event" in sql and "name: out.name" in sql
    assert "compared_event_refs.* CONTAINS $parent.id" in sql
    # a bare date is midnight Eastern, sent as UTC text; `to` exclusive
    assert params["from"] == "2025-03-10T04:00:00Z" and params["to"] == "2025-03-20T04:00:00Z"
    assert params["review"] == ["candidate"] and params["limit"] == 51 and params["offset"] == 0
    item = body["items"][0]
    assert body["contract"] == "workbench-analysis-timeline/v1" and body["store"] == {"namespace": "analysis", "database": "main"}
    assert item["kind"] == "event" and item["label"] == "event_candidate"
    assert item["time"]["occurred"]["precision"] == "month" and item["time"]["occurred_stated"]["stated_words"] == "last month"
    assert item["time"]["window_match"] == "overlaps", "a month-precision event is never claimed to sit inside a ten-day window"
    assert item["time"]["said_at"] == "2025-04-10T14:00:00Z", "statement time stays separate from event time"
    full, partial = item["anchors"]
    assert full["open"] == {"unit_id": "unit-1", "occurrence_id": "occ-1", "version_id": "ver-1", "generation_id": "a" * 64, "ordinal": 12, "conversation_id": "conv-1"}
    assert partial["open"] is None and partial["missing_pins"] == ["unit_id", "occurrence_id", "version_id", "ordinal"]
    assert partial["stored"]["conversation"] == "c-native", "native chat ids are kept as stored"
    first, second = item["accounts"]
    assert first["account_kind"] == "claim" and first["speakers"] == [{"ref": "person:matt_salem", "kind": "person", "name": "Matthew S. Salem"}]
    assert first["conflicts"] == [{"ref": "claim:k2", "kind": "claim", "name": None}] and first["account"]["anchors"][0]["open"]["ordinal"] == 12
    assert second["account_kind"] == "recollection" and second["speakers"][0]["kind"] == "identifier", "no placeholder person"
    assert item["participants"][0]["who"] == {"ref": "person:katrina_kinzel", "kind": "person", "name": "Katrina Kinzel"}
    assert body["truncated"] is False and body["next_cursor"] is None and body["evidence_promoted"] is False


def test_request_values_are_bound_never_interpolated(stub):
    hostile = "x' OR 1=1; DELETE event; --"
    response = _client().get("/api/timeline", params={"view": "claims", "container": hostile, "package": hostile, "conversation": hostile})
    assert response.status_code == 200, response.text
    sql, params = stub["store"].calls[1]
    assert hostile not in sql and params["container"] == hostile and params["conversation"] == hostile
    assert "context_anchors.*.conversation CONTAINS $conversation" in sql


def test_claims_axes_keep_statement_time_and_event_time_apart(stub):
    stub["store"] = StubStore(rows=[{"id": "claim:k1", "quote": "q", "kind_label": "ai_context", "said_at": "2025-03-05T12:00:00Z",
                                     "occurred_start": None, "speakers": [{"who": "identifier:x", "speaker_role": "sender", "status": "reviewed"}]}])
    said = _client().get("/api/timeline", params={"view": "claims", "axis": "said", "from": "2025-03-01T00:00:00Z", "to": "2025-04-01T00:00:00Z"})
    sql, params = stub["store"].calls[-1]
    assert "said_at != NONE AND said_at < <datetime> $to AND said_at >= <datetime> $from" in sql and "ORDER BY said_at, id" in sql
    item = said.json()["items"][0]
    assert item["label"] == "attributed_claim" and item["kind_label"] == "ai_context" and item["time"]["axis"] == "said"
    assert item["time"]["window_match"] == "within" and item["speakers"][0]["who"]["kind"] == "identifier"
    _client().get("/api/timeline", params={"view": "claims", "from": "2025-03-01T00:00:00Z"})
    sql, params = stub["store"].calls[-1]
    assert "occurred_start != NONE" in sql and "(occurred_end = NONE AND occurred_start >= <datetime> $from)" in sql and "said_at" not in sql.split("FROM claim")[1]
    assert "to" not in params


def test_undated_view_never_dates_an_item(stub):
    response = _client().get("/api/timeline", params={"view": "undated", "kind": "claim", "from": "2025-01-01", "to": "2025-02-01"})
    sql, params = stub["store"].calls[1]
    assert "FROM claim WHERE occurred_start = NONE" in sql and "ORDER BY id" in sql and "from" not in params and "to" not in params
    assert response.json()["window"]["applies"] is False and response.json()["kind"] == "claims"


def test_place_subject_preserves_typed_uuid_and_rejects_display_name():
    identifier = "12345678-1234-1234-1234-123456789abc"
    for subject in (identifier, f"person:`{identifier}`", f"person:⟨{identifier}⟩"):
        request = service.build_request(view="places", subject=subject)
        assert request.subject == identifier
    with pytest.raises(service.TimelineError) as exc:
        service.build_request(view="places", subject="Example Person")
    assert exc.value.status_code == 422


def test_place_lanes_bind_the_subject_and_keep_basis_meaning(stub):
    assert _client().get("/api/timeline", params={"view": "places"}).status_code == 422
    stub["store"] = StubStore(rows=[{"id": "timeline_entry:1", "lane": "believed", "start": "2025-03-02T15:00:00Z", "basis": "claim:k1",
                                     "place_name": "School", "mismatches": [{"out": "timeline_entry:2", "basis": "differs", "review_state": "candidate"}]}])
    response = _client().get("/api/timeline", params={"view": "places", "subject": "person:katrina_kinzel", "lane": "believed", "from": "2025-03-01"})
    sql, params = stub["store"].calls[-1]
    assert "subject = type::record('person', $subject)" in sql and params["subject"] == "katrina_kinzel" and params["lane"] == "believed"
    assert "FROM timeline_entry" in sql and "->(lane_mismatch WHERE review_state != 'rejected')" in sql and "visited" not in sql
    item = response.json()["items"][0]
    assert item["kind"] == "timeline_entry" and item["label"] == "believed_place" and item["basis"] == {"ref": "claim:k1", "kind": "claim", "name": None}
    assert _client().get("/api/timeline", params={"view": "places", "subject": "Katrina Kinzel"}).status_code == 422


def test_pages_are_bounded_and_cursors_are_tied_to_their_query(stub):
    stub["store"] = StubStore(rows=[_event(id=f"event:{i}") for i in range(3)])
    first = _client().get("/api/timeline", params={"view": "events", "limit": 2}).json()
    assert len(first["items"]) == 2 and first["truncated"] is True and first["next_cursor"]
    _client().get("/api/timeline", params={"view": "events", "limit": 2, "cursor": first["next_cursor"]})
    assert stub["store"].calls[-1][1]["offset"] == 2
    other = _client().get("/api/timeline", params={"view": "events", "limit": 2, "review": ["reviewed"], "cursor": first["next_cursor"]})
    assert other.status_code == 400
    assert _client().get("/api/timeline", params={"view": "events", "limit": 201}).status_code == 422
    assert _client().get("/api/timeline", params={"view": "events", "cursor": "not-a-cursor"}).status_code == 400


def test_bad_windows_and_values_are_refused(stub):
    client = _client()
    assert client.get("/api/timeline", params={"from": "2025-03-02", "to": "2025-03-01"}).status_code == 422
    assert client.get("/api/timeline", params={"from": "2025-03-02T10:00:00"}).status_code == 422, "a datetime needs an offset"
    assert client.get("/api/timeline", params={"view": "everything"}).status_code == 422
    assert client.get("/api/timeline", params={"review": ["kept"]}).status_code == 422
    assert client.get("/api/timeline", params={"view": "claims", "axis": "recorded"}).status_code == 422
    assert stub["store"].calls == []


def test_unapplied_tables_and_store_failures_are_never_empty_lists(stub):
    stub["store"] = StubStore(tables={"event": "DEFINE TABLE event"})
    missing = _client().get("/api/timeline", params={"view": "events"})
    assert missing.status_code == 503 and "describes" in missing.json()["detail"] and "analysis/main" in missing.json()["detail"]
    stub["store"] = StubStore(error=RuntimeError("connection reset"))
    failed = _client().get("/api/timeline", params={"view": "events"})
    assert failed.status_code == 502 and "connection reset" in failed.json()["detail"]
    stub["store"] = StubStore(rows={"not": "a list"})
    assert _client().get("/api/timeline", params={"view": "events"}).status_code == 502


def test_unconfigured_store_names_the_missing_settings(monkeypatch):
    for name in ("ANALYSIS_SURREAL_URL", "ANALYSIS_SURREAL_USER", "ANALYSIS_SURREAL_PASSWORD", "ANALYSIS_SURREAL_PASSWORD_FILE"):
        monkeypatch.delenv(name, raising=False)
    response = _client().get("/api/timeline", params={"view": "events"})
    assert response.status_code == 503
    assert "ANALYSIS_SURREAL_URL" in response.json()["detail"] and "ANALYSIS_SURREAL_USER" in response.json()["detail"]


def test_reconciled_and_unresolved_events_keep_distinct_labels(stub):
    stub["store"] = StubStore(rows=[_event(resolution_state="reviewed_identity"), _event(id="event:2", resolution_state="unresolved"),
                                    _event(id="event:3", applied_same_event=["event:1"])])
    items = _client().get("/api/timeline", params={"view": "events"}).json()["items"]
    assert [item["label"] for item in items] == ["identity_reviewed_event", "unresolved_event", "reconciled_event"]
    assert [item["resolution_state"] for item in items] == ["reviewed_identity", "unresolved", "candidate"]


def test_month_interval_is_half_open_at_its_end():
    march = {"start": "2025-03-01T05:00:00Z", "end": "2025-04-01T04:00:00Z"}  # "in March", Eastern
    in_march = service.build_request(view="events", start="2025-03-01", end="2025-04-01")
    ten_days = service.build_request(view="events", start="2025-03-10", end="2025-03-20")
    assert service.window_match(march["start"], march["end"], in_march) == "within"
    assert service.window_match(march["start"], march["end"], ten_days) == "overlaps"
    assert service.window_match("2025-03-31T23:00:00Z", None, in_march) == "within", "a point is inside when from <= t < to"


def test_store_targets_analysis_main_explicitly(tmp_path):
    secret = tmp_path / "pw"
    secret.write_text("s3cret\n", encoding="utf-8")
    target = analysis_store.store_settings({"ANALYSIS_SURREAL_URL": "ws://surreal-analysis:8000", "ANALYSIS_SURREAL_USER": "workbench_reader",
                                            "ANALYSIS_SURREAL_PASSWORD_FILE": str(secret)})
    assert (target.namespace, target.database, target.password) == ("analysis", "main", "s3cret")
