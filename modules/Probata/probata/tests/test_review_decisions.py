"""The review decision API (server/review, E1 task S2): who may decide, store-then-send, failures, resends.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2)

The owner check is the real one (``propria_containerkit.membership_api.is_owner``; put ContainerStudio/src on
PYTHONPATH). The journal is an in-process recorder because no test database may be created (owner 2026-10-28) and
no DDL may reach the live database; the Temporal side is a recorder behind the one client protocol. The real
Temporal round trip (Update with validator, Update-ID dedupe, query) is in ``test_review_decisions_temporal.py``.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from server.review.models import decision_id
from server.review.routes import register_review_routes
from server.review.temporal_client import PendingList, PendingRun, SendError, SendResult

pytest.importorskip("propria_containerkit.membership_api")

RUN = "package-process-0123456789abcdef"
PARITY_RUN = "package-process-parity0e1"
MATT = {"x-test-subject": "keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620", "x-test-principal": "msalem85"}
AGENT = {
    "x-test-subject": "keycloak-sa:052b7b25-85e4-4112-a247-0302a3160c93",
    "x-test-principal": "keycloak-sa:propria-agents",
}
WORKBENCH_SA = {"x-test-subject": "keycloak-sa:aaaa", "x-test-principal": "keycloak-sa:propria-workbench-api"}
DEVICE = {"x-test-subject": "tailscale-device:tag:docker", "x-test-principal": "tag:docker"}
TESTER = {"x-test-subject": "keycloak-sa:bbbb", "x-test-principal": "keycloak-sa:propria-review-test"}
P1 = {
    "request_key": "p1-a",
    "file_key": "f0123456789abcdef01234567",
    "revision": 3,
    "approved_fields": ["device_holder", "platform"],
    "corrections": [
        {"field": "device_timezone", "value": "America/Detroit", "note": "phone was in Michigan"},
        {"field": "identifier_person", "target": "+18102689630", "value": "Katrina Kinzel"},
    ],
    "relevance": "relevant",
}


class Journal:
    """In-process stand-in for intake.package_review_decision; logs every call into the shared event list."""

    def __init__(self, events: list[str]) -> None:
        """Start empty; ``down`` makes insert raise JournalUnavailable."""
        self.rows: dict[str, dict[str, Any]] = {}
        self.events = events
        self.down = False

    async def insert(self, row: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """Store a new row with the table's defaults, or return the stored one (ON CONFLICT DO NOTHING)."""
        if self.down:
            from server.review.journal import JournalUnavailable

            raise JournalUnavailable("test: database down")
        self.events.append("insert")
        if row["decision_id"] in self.rows:
            return dict(self.rows[row["decision_id"]]), False
        stored = {
            **row,
            "delivery_state": "stored",
            "attempts": 0,
            "run_id": None,
            "outcome": None,
            "last_error": None,
            "decided_at": datetime(2026, 11, 16, 1, 0, tzinfo=UTC),
            "last_attempt_at": None,
            "applied_at": None,
        }
        self.rows[row["decision_id"]] = stored
        return dict(stored), True

    async def get(self, decision_id: str) -> dict[str, Any] | None:
        """Return a copy of one stored row, or None."""
        row = self.rows.get(decision_id)
        return dict(row) if row else None

    async def record_attempt(self, decision_id, *, state, run_id=None, outcome=None, error=None):
        """Record one send attempt as the UPDATE does: state, attempts + 1, run, outcome, error."""
        self.events.append(f"attempt:{state}")
        row = self.rows[decision_id]
        row.update(delivery_state=state, attempts=row["attempts"] + 1, last_error=error)
        if run_id is not None:
            row["run_id"] = run_id
        if outcome is not None:
            row["outcome"] = outcome
        return dict(row)


class Temporal:
    """Recorder behind the one Temporal client protocol; ``fail`` makes the next sends raise that SendError."""

    def __init__(self, journal: Journal, events: list[str]) -> None:
        """Watch the journal so a send can tell whether its decision was stored first."""
        self.journal = journal
        self.events = events
        self.sent: list[tuple[str, str, dict[str, Any], str]] = []
        self.fail: SendError | None = None

    async def send_decision(self, workflow_id, update_name, payload, update_id):
        """Record the Update and whether its decision was already stored; raise ``fail`` when set."""
        stored = self.journal.rows.get(update_id)
        self.events.append("send:" + ("stored" if stored else "NOT-STORED"))
        self.sent.append((workflow_id, update_name, payload, update_id))
        if self.fail is not None:
            raise self.fail
        return SendResult(outcome={"accepted": True, "file_key": payload.get("file_key")}, run_id="run-1")

    async def pending(self, workflow_id):
        """Answer one run's pending_reviews with a single P1 wait."""
        return PendingRun(workflow_id, "run-1", {"workflow_id": workflow_id, "reviews": [{"pause": "P1"}]})

    async def pending_all(self, limit):
        """Answer the running-runs listing with one run that waits on nothing."""
        return PendingList([PendingRun(RUN, "run-1", {"reviews": []}, started_at="2026-11-23T01:00:00+00:00")], truncated=False)


@pytest.fixture
def harness(monkeypatch):
    """The review routes on a bare app, a header-driven identity stand-in, a journal and a Temporal recorder."""
    monkeypatch.delenv("CS_OWNER_SUBJECTS", raising=False)
    events: list[str] = []
    journal = Journal(events)
    temporal = Temporal(journal, events)
    env = {"REVIEW_TEST_CLIENT_ID": "propria-review-test", "REVIEW_TEST_WORKFLOW_IDS": PARITY_RUN}
    app = FastAPI()

    @app.middleware("http")
    async def identity(request: Request, call_next):
        """Set the identity the Workbench middleware would (subject_uid, principal) from test headers."""
        if "x-test-subject" in request.headers:
            request.state.subject_uid = request.headers["x-test-subject"]
            request.state.principal = request.headers["x-test-principal"]
        return await call_next(request)

    register_review_routes(app, journal=lambda: journal, temporal=lambda: temporal, env=lambda: env)
    return {"client": TestClient(app), "journal": journal, "temporal": temporal, "events": events, "env": env}


def post(h, path: str, body: dict, headers: dict, run: str = RUN):
    """POST one decision body to a run's decision route as the identity in ``headers``."""
    return h["client"].post(f"/api/review/runs/{run}/{path}", json=body, headers=headers)


# --- who may decide ------------------------------------------------------------------------------------------------


def test_owner_decision_is_stored_then_sent_and_applied(harness):
    r = post(harness, "metadata-decision", P1, MATT)
    assert r.status_code == 200, r.text
    body = r.json()
    did = decision_id(RUN, "metadata", "p1-a")
    assert body["decision_id"] == did and body["delivery_state"] == "applied" and body["created"] is True
    assert body["is_test"] is False and body["run_id"] == "run-1" and "retry" not in body
    ((wf, update, payload, update_id),) = harness["temporal"].sent
    assert (wf, update, update_id) == (RUN, "metadata_decision", did)
    assert payload["decision_id"] == did and payload["decided_by"] == MATT["x-test-subject"]
    assert payload["file_key"] == P1["file_key"] and "request_key" not in payload and payload["test_mode"] is False
    row = harness["journal"].rows[did]
    assert row["delivery_state"] == "applied" and row["attempts"] == 1 and row["decided_principal"] == "msalem85"


def test_owner_strict_subjects_setting_is_honoured(harness, monkeypatch):
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "tailscale:matt.salemnet@gmail.com")
    assert post(harness, "metadata-decision", P1, MATT).status_code == 403
    tail = {"x-test-subject": "tailscale:matt.salemnet@gmail.com", "x-test-principal": "matt.salemnet@gmail.com"}
    assert post(harness, "metadata-decision", P1, tail).status_code == 200


@pytest.mark.parametrize("who", [AGENT, WORKBENCH_SA, DEVICE], ids=["agent", "workbench-service-account", "device"])
@pytest.mark.parametrize("run", [RUN, PARITY_RUN], ids=["real-run", "parity-run"])
def test_agents_service_accounts_and_devices_are_refused(harness, who, run):
    r = post(harness, "metadata-decision", P1, who, run=run)
    assert r.status_code == 403, r.text
    assert harness["journal"].rows == {} and harness["temporal"].sent == []


def test_no_identity_is_refused(harness):
    assert post(harness, "metadata-decision", P1, {}).status_code == 403
    assert harness["journal"].rows == {}


def test_test_client_decides_only_on_the_throwaway_run(harness):
    r = post(harness, "metadata-decision", P1, TESTER, run=PARITY_RUN)
    assert r.status_code == 200, r.text
    assert r.json()["is_test"] is True and harness["temporal"].sent[0][2]["test_mode"] is True
    r = post(harness, "metadata-decision", {**P1, "request_key": "p1-b"}, TESTER, run=RUN)
    assert r.status_code == 403
    assert len(harness["journal"].rows) == 1


def test_test_client_refused_when_not_configured(harness):
    harness["env"].pop("REVIEW_TEST_CLIENT_ID")
    assert post(harness, "metadata-decision", P1, TESTER, run=PARITY_RUN).status_code == 403
    assert harness["journal"].rows == {}


def test_owner_check_missing_answers_503_never_allows(harness, monkeypatch):
    monkeypatch.setitem(sys.modules, "propria_containerkit.membership_api", None)
    assert post(harness, "metadata-decision", P1, MATT).status_code == 503
    assert harness["journal"].rows == {}


# --- store first, then send -----------------------------------------------------------------------------------------


def test_store_then_send_ordering(harness):
    assert post(harness, "metadata-decision", P1, MATT).status_code == 200
    assert harness["events"] == ["insert", "send:stored", "attempt:applied"]


def test_journal_down_sends_nothing(harness):
    harness["journal"].down = True
    r = post(harness, "metadata-decision", P1, MATT)
    assert r.status_code == 503 and "nothing sent" in r.json()["detail"]
    assert harness["temporal"].sent == []


@pytest.mark.parametrize(
    ("kind", "status", "state"),
    [("unavailable", 503, "send_failed"), ("not_found", 404, "send_failed"), ("rejected", 409, "rejected")],
)
def test_update_failure_keeps_the_stored_decision(harness, kind, status, state):
    harness["temporal"].fail = SendError(kind, f"test: {kind}")
    r = post(harness, "metadata-decision", P1, MATT)
    assert r.status_code == status, r.text
    body = r.json()
    did = decision_id(RUN, "metadata", "p1-a")
    assert body["delivery_state"] == state and body["error"] == f"test: {kind}"
    assert body["retry"] == {"method": "POST", "path": f"/api/review/decisions/{did}/send"}
    row = harness["journal"].rows[did]
    assert row["delivery_state"] == state and row["attempts"] == 1 and row["payload"]["revision"] == 3


def test_retry_path_resends_the_stored_decision(harness):
    harness["temporal"].fail = SendError("unavailable", "test: down")
    did = post(harness, "metadata-decision", P1, MATT).json()["decision_id"]
    harness["temporal"].fail = None
    r = harness["client"].post(f"/api/review/decisions/{did}/send", headers=MATT)
    assert r.status_code == 200 and r.json()["delivery_state"] == "applied" and r.json()["attempts"] == 2
    first, second = harness["temporal"].sent
    assert first[2] == second[2] and first[3] == second[3] == did  # same payload, same Update ID
    assert harness["client"].post(f"/api/review/decisions/{did}/send", headers=AGENT).status_code == 403
    assert harness["client"].post("/api/review/decisions/dec_" + "0" * 32 + "/send", headers=MATT).status_code == 404


# --- idempotent resend -----------------------------------------------------------------------------------------------


def test_resending_the_same_body_is_idempotent(harness):
    first = post(harness, "metadata-decision", P1, MATT).json()
    second = post(harness, "metadata-decision", P1, MATT)
    assert second.status_code == 200
    assert second.json()["decision_id"] == first["decision_id"] and second.json()["created"] is False
    assert len(harness["temporal"].sent) == 1  # applied: the stored outcome is returned, nothing re-sent
    assert len(harness["journal"].rows) == 1


def test_resend_after_failure_reuses_the_update_id(harness):
    harness["temporal"].fail = SendError("unavailable", "test: down")
    post(harness, "metadata-decision", P1, MATT)
    harness["temporal"].fail = None
    r = post(harness, "metadata-decision", P1, MATT)
    assert r.status_code == 200 and r.json()["created"] is False and r.json()["attempts"] == 2
    assert harness["temporal"].sent[0][3] == harness["temporal"].sent[1][3]


def test_same_request_key_with_a_different_body_is_refused(harness):
    post(harness, "metadata-decision", P1, MATT)
    r = post(harness, "metadata-decision", {**P1, "revision": 4}, MATT)
    assert r.status_code == 409 and "different decision" in r.json()["detail"]
    assert len(harness["temporal"].sent) == 1


def test_test_client_cannot_resend_matts_decision(harness):
    post(harness, "metadata-decision", P1, MATT, run=PARITY_RUN)
    harness["temporal"].fail = None
    assert post(harness, "metadata-decision", P1, TESTER, run=PARITY_RUN).status_code == 403


# --- bodies --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        {**P1, "corrections": [{"field": "parser", "value": "x"}]},
        {**P1, "corrections": [{"field": "route", "value": "sbv"}]},
        {**P1, "format_id": "chatgpt_official_json"},
        {**P1, "decided_by": "someone-else"},
        {**P1, "corrections": [{"field": "identifier_person", "value": "Katrina Kinzel"}]},
        {**P1, "corrections": [{"field": "source_party", "value": "fourth"}]},
        {**P1, "corrections": [{"field": "source_type", "value": "first_party_messaging"}]},
        {**P1, "corrections": [{"field": "source_party", "value": "unresolved"}]},
        {**P1, "corrections": [{"field": "source_party", "value": "first", "raw_id": "+18102689630"}]},
        {**P1, "corrections": [{"field": "device_holder", "value": "Katrina Kinzel", "raw_id": "+18102689630"}]},
        {**P1, "approved_fields": ["platform"], "corrections": [{"field": "platform", "value": "Android"}]},
        {"request_key": "e", "file_key": "f1", "revision": 1},
        {**P1, "revision": "3"},
    ],
    ids=[
        "parser",
        "route",
        "format-id",
        "body-actor",
        "person-no-target",
        "bad-party",
        "party-in-type",
        "unresolved-no-raw-id",
        "raw-id-on-resolved",
        "raw-id-on-other-field",
        "both",
        "empty",
        "str-rev",
    ],
)
def test_metadata_body_refusals(harness, body):
    """Refuse format/parser/route fields, a body actor, a party folded into source_type and misplaced raw IDs."""
    assert post(harness, "metadata-decision", body, MATT).status_code == 422
    assert harness["journal"].rows == {}


@pytest.mark.parametrize("kind", ["messaging", "ai_chat", "document", "media", "other"])
def test_source_type_takes_the_registry_kinds(harness, kind):
    """Accept exactly the format registry's source_type values (the kind of source only)."""
    body = {
        "request_key": f"st-{kind}",
        "file_key": "f1",
        "revision": 1,
        "corrections": [{"field": "source_type", "value": kind}],
    }
    assert post(harness, "metadata-decision", body, MATT).status_code == 200


def test_source_party_unresolved_carries_the_raw_id(harness):
    """Accept source_party unresolved with its raw identifier, and send the raw_id to the run."""
    body = {
        "request_key": "sp-u",
        "file_key": "f1",
        "revision": 1,
        "corrections": [
            {"field": "source_party", "value": "unresolved", "raw_id": "+18102689630", "note": "holder not named yet"}
        ],
    }
    r = post(harness, "metadata-decision", body, MATT)
    assert r.status_code == 200, r.text
    sent = harness["temporal"].sent[0][2]["corrections"][0]
    assert sent == {
        "field": "source_party",
        "value": "unresolved",
        "raw_id": "+18102689630",
        "target": None,
        "note": "holder not named yet",
    }


def test_chunk_decision_with_speaker_and_date_corrections(harness):
    body = {
        "request_key": "p2-a",
        "file_key": "f0123456789abcdef01234567",
        "plan_revision": 1,
        "approve": True,
        "corrections": [
            {"kind": "speaker", "target": "turn:12", "value": "Katrina Kinzel", "scope": "identifier"},
            {"kind": "occurred_at", "target": "turn:12", "value": {"at": "2024-03-02T19:04:00-05:00"}, "scope": "item"},
        ],
        "relevance": [{"target": "chunk:3", "value": "relevant"}],
    }
    r = post(harness, "chunk-decision", body, MATT)
    assert r.status_code == 200, r.text
    assert harness["temporal"].sent[0][1] == "chunk_decision"
    assert harness["temporal"].sent[0][2]["corrections"][0]["scope"] == "identifier"


@pytest.mark.parametrize(
    "corrections,approve",
    [
        ([{"kind": "chunk_boundary", "target": "chunk:2", "value": {"split_at": 7}}], True),
        ([{"kind": "speaker", "target": "turn:1", "value": "Matt Salem", "scope": "file"}], False),
        ([{"kind": "occurred_at", "target": "turn:1", "value": "x", "scope": "identifier"}], False),
        ([{"kind": "segment_boundary", "target": "seg:1", "value": "x", "scope": "file"}], False),
    ],
    ids=["boundary-with-approve", "speaker-file-scope", "date-identifier-scope", "segment-file-scope"],
)
def test_chunk_body_refusals(harness, corrections, approve):
    body = {"request_key": "p2", "file_key": "f1", "plan_revision": 1, "approve": approve, "corrections": corrections}
    assert post(harness, "chunk-decision", body, MATT).status_code == 422


def test_candidate_decision_and_refusals(harness):
    body = {
        "request_key": "p3-a",
        "batch_key": "batch-1",
        "revision": 2,
        "ticked": ["c1", "c2"],
        "rejected": ["c3"],
        "corrections": [{"candidate": "c1", "field": "stance", "value": "uncertain"}],
        "flags": {"c2": {"hindsight": True, "note": "learned 2025-03"}},
        "relevance": {"c1": "relevant"},
        "conflicts": [{"conflict": "k1", "action": "keep_unresolved"}],
    }
    r = post(harness, "candidate-decision", body, MATT)
    assert r.status_code == 200, r.text
    assert harness["temporal"].sent[0][1] == "candidate_decision"
    bad = [
        {**body, "request_key": "x1", "rejected": ["c1"]},
        {**body, "request_key": "x2", "corrections": [{"candidate": "c1", "field": "kind", "value": "evidence"}]},
        {**body, "request_key": "x3", "corrections": [{"candidate": "c1", "field": "parser", "value": "x"}]},
        {"request_key": "x4", "batch_key": "b", "revision": 1},
    ]
    for b in bad:
        assert post(harness, "candidate-decision", b, MATT).status_code == 422, b


def test_only_package_runs(harness):
    assert post(harness, "metadata-decision", P1, MATT, run="container-accept-v2-abc").status_code == 400
    assert harness["journal"].rows == {}


# --- reads -----------------------------------------------------------------------------------------------------------


def test_lookup_route_returns_the_workflow_contract(harness):
    did = post(harness, "metadata-decision", P1, MATT).json()["decision_id"]
    r = harness["client"].get(f"/v1/reviews/decisions/{did}")
    assert r.status_code == 200
    body = r.json()
    assert {k: body[k] for k in ("decision_id", "workflow_id", "pause", "file_key", "batch_key", "revision")} == {
        "decision_id": did,
        "workflow_id": RUN,
        "pause": "metadata",
        "file_key": P1["file_key"],
        "batch_key": None,
        "revision": 3,
    }
    assert body["actor_subject"] == MATT["x-test-subject"] and body["actor_kind"] == "owner"
    assert body["stored_at"] == "2026-11-16T01:00:00+00:00"
    assert body["payload"] == harness["temporal"].sent[0][2]
    assert harness["client"].get("/v1/reviews/decisions/dec_" + "f" * 32).status_code == 404


def test_pending_lists_for_any_signed_in_caller(harness):
    r = harness["client"].get("/api/review/pending", params={"workflow_id": RUN}, headers=AGENT)
    assert r.status_code == 200 and r.json()["runs"][0]["pending"]["reviews"] == [{"pause": "P1"}]
    r = harness["client"].get("/api/review/pending", headers=MATT)
    assert r.status_code == 200 and r.json() == {
        "runs": [{"workflow_id": RUN, "run_id": "run-1", "pending": {"reviews": []}, "error": None,
                  "started_at": "2026-11-23T01:00:00+00:00"}],
        "truncated": False,
    }
    assert harness["client"].get("/api/review/pending").status_code == 403
    assert harness["client"].get("/api/review/pending", params={"workflow_id": "x"}, headers=MATT).status_code == 400


# --- the final commit, reject and restart (task gates, Claude Code · Opus 5.5 · 2026-11-16) -------------------------

COMMIT = {"request_key": "c-1", "file_key": "f0123456789abcdef01234567", "revision": 1, "commit": True}


def test_commit_decision_is_matts_and_is_stored_then_sent(harness):
    """Owner 2026-11-16 11:13: "final commit to stores stops at me": Matt's commit is stored, then sent."""
    r = post(harness, "commit-decision", COMMIT, MATT)
    assert r.status_code == 200, r.text
    assert r.json()["pause"] == "commit" and r.json()["update_name"] == "commit_decision"
    assert harness["events"][:2] == ["insert", "send:stored"]
    _, name, payload, _ = harness["temporal"].sent[0]
    assert name == "commit_decision" and payload["commit"] is True and payload["file_key"] == COMMIT["file_key"]


@pytest.mark.parametrize("who", [AGENT, WORKBENCH_SA, DEVICE])
def test_agents_never_commit_or_reject(harness, who):
    for body in (COMMIT, {**COMMIT, "commit": False, "reject": True, "request_key": "c-2"}):
        assert post(harness, "commit-decision", body, who).status_code == 403
    assert harness["temporal"].sent == [] and harness["journal"].rows == {}


@pytest.mark.parametrize(
    "body",
    [
        {**COMMIT, "commit": False},
        {**COMMIT, "reject": True},
        {**COMMIT, "format": "sms_xml"},
    ],
)
def test_commit_body_is_exactly_one_of_commit_and_reject(harness, body):
    assert post(harness, "commit-decision", body, MATT).status_code == 422


def test_reject_at_p1_and_p2_carries_nothing_else(harness):
    reject_p1 = {
        "request_key": "r-1",
        "file_key": P1["file_key"],
        "revision": 3,
        "reject": True,
        "reason": "wrong holder",
    }
    assert post(harness, "metadata-decision", reject_p1, MATT).status_code == 200
    assert (
        post(
            harness, "metadata-decision", {**reject_p1, "request_key": "r-2", "approved_fields": ["platform"]}, MATT
        ).status_code
        == 422
    )
    reject_p2 = {"request_key": "r-3", "file_key": P1["file_key"], "plan_revision": 1, "reject": True}
    assert post(harness, "chunk-decision", reject_p2, MATT).status_code == 200
    assert (
        post(harness, "chunk-decision", {**reject_p2, "request_key": "r-4", "approve": True}, MATT).status_code == 422
    )


def test_a_p1_body_without_reject_hashes_as_before(harness):
    """Bodies stored before the reject field existed must still resend idempotently: unset reject is not stored."""
    from server.review.models import BODIES, decision_content

    content = decision_content(BODIES["metadata"].model_validate(P1))
    assert "reject" not in content and "reason" not in content


def test_restart_is_open_to_agents_and_never_stored(harness):
    """Owner 11:16: "reject should be restartable if its conditions are corrected"; an agent may restart."""
    body = {"request_key": "rs-1", "file_key": P1["file_key"], "stage": "chunks", "reason": "segmenter fixed"}
    r = harness["client"].post(f"/api/review/runs/{RUN}/restart", json=body, headers=AGENT)
    assert r.status_code == 200, r.text
    assert r.json()["requested_by"] == AGENT["x-test-subject"] and r.json()["restart_id"].startswith("rst_")
    _, name, payload, update_id = harness["temporal"].sent[0]
    assert name == "restart_stage" and payload["stage"] == "chunks" and payload["request_id"] == update_id
    assert payload["requested_by"] == AGENT["x-test-subject"]
    assert harness["journal"].rows == {}, "a restart is not a decision and is not stored"
    again = harness["client"].post(f"/api/review/runs/{RUN}/restart", json=body, headers=AGENT)
    assert again.json()["restart_id"] == r.json()["restart_id"], "a resend reuses the Update ID"


def test_restart_refusals(harness):
    body = {"request_key": "rs-2", "file_key": P1["file_key"]}
    client = harness["client"]
    assert client.post(f"/api/review/runs/{RUN}/restart", json=body).status_code == 403
    assert (
        client.post(f"/api/review/runs/{RUN}/restart", json={**body, "stage": "parse"}, headers=AGENT).status_code
        == 422
    )
    assert client.post("/api/review/runs/container-x/restart", json=body, headers=AGENT).status_code == 400
    harness["temporal"].fail = SendError("rejected", "file is not rejected")
    refused = client.post(f"/api/review/runs/{RUN}/restart", json=body, headers=MATT)
    assert refused.status_code == 409 and "not rejected" in refused.json()["error"]
