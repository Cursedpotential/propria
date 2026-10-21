"""Exercise U10 contracts and recovery with a recording native-writer boundary.

These fixtures do not prove PostgreSQL persistence or deployed integration.
Inputs are synthetic source references; no source bodies or real case writes.
"""
import asyncio
import copy
import json
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.service import bulk_review as service
from app.service.proffer_errors import ProfferError
from app.types.bulk_review import Change, ReviewCommand, SaveSelection, SourcePin
from app.types.proffer import ProfferDecisionActor

ACTOR = ProfferDecisionActor(subject_uid="synthetic-owner", username="fixture-owner")


class Ledger:
    """Recording fixture for native writer CAS/replay, not a production repository."""
    def __init__(self):
        self.sources = [{"source_version_ref": str(UUID(int=i + 1)), "source_ref": f"fixture://source/{i}",
                         "declared_format": "chatgpt" if i == 0 else "smsbackuprestore_xml",
                         "provenance_class": "first_party_authored"} for i in range(23)]
        self.rows = {}
        self.keys = {}
        self.calls = []
        self.lose_response = False

    def source(self, matter, court, version):
        return next(row for row in self.sources if row["source_version_ref"] == version)

    def snapshot(self, matter, court, query):
        return [r for r in self.sources if query.source_versions is None or UUID(r["source_version_ref"]) in query.source_versions]

    def overlays(self, matter, court, version, item_id=None):
        return [r for (v, item), r in self.rows.items() if v == version and (item_id == item or (item_id is None and not item.startswith("u10:selection:")))]

    async def request(self, method, path, **kwargs):
        body, headers = kwargs["json"], kwargs["headers"]
        self.calls.append(copy.deepcopy((path, kwargs)))
        key = headers["Idempotency-Key"]
        exact = json.dumps(body, sort_keys=True)
        if key in self.keys:
            old, receipt = self.keys[key]
            if old != exact:
                raise ProfferError("Idempotency key conflict", 409)
            return httpx.Response(201, json=receipt)
        version, item = path.split("/")[-2], body["item_id"]
        prior = self.rows.get((version, item))
        if body["revision"] != (prior["correction_ref"] if prior else ""):
            raise ProfferError("Stale revision", 409)
        ref = str(uuid4())
        fields = {**(prior["corrected_value"]["fields"] if prior else {}), **body["fields"]}
        receipt = {"correction_ref": ref, "receipt_ref": "metadata-correction://" + ref}
        self.rows[(version, item)] = {**receipt, "field_key": "package:" + item,
                                    "corrected_value": {"fields": fields}, "actor_subject_uid": headers["X-authentik-uid"]}
        self.keys[key] = (exact, receipt)
        if self.lose_response:
            self.lose_response = False
            raise ProfferError("response lost after commit", 502)
        return httpx.Response(201, json=receipt)


@pytest.fixture
def ledger(monkeypatch):
    ledger = Ledger()
    monkeypatch.setattr(service.repo, "source", ledger.source)
    monkeypatch.setattr(service.repo, "snapshot", ledger.snapshot)
    monkeypatch.setattr(service.repo, "overlays", ledger.overlays)
    monkeypatch.setattr(service.proffer, "_request", ledger.request)
    monkeypatch.setattr(service, "_scope", lambda mode: ("fixture-matter", "fixture-court"))
    async def verify(mode):
        return None
    monkeypatch.setattr(service, "verify_case_scope", verify)
    return ledger


def command(ledger, index=0, **overrides):
    row = ledger.sources[index]
    body = {"command_id": uuid4(), "subject": SourcePin(source_version_ref=row["source_version_ref"], source_ref=row["source_ref"]),
            "kind": "mark", "field": "hindsight", "change": {"action": "set", "value": True}}
    body.update(overrides)
    return ReviewCommand(**body)


def apply(cmd, mode="LIVE"):
    return asyncio.run(service.apply_command(cmd, ACTOR, mode=mode))


def selection(ledger):
    return SaveSelection(selection_id=uuid4(), anchor_version=ledger.sources[0]["source_version_ref"],
                         query={}, excluded_versions=[ledger.sources[5]["source_version_ref"]])


def test_cross_page_saved_snapshot_reopens_without_requery(ledger):
    request = selection(ledger)
    saved = asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    assert saved.matched_count == 23 and len(saved.members) == 22
    assert saved.members[-1].source_version_ref == UUID(int=23)
    ledger.sources.append({**ledger.sources[-1], "source_version_ref": str(UUID(int=99))})
    reopened = asyncio.run(service.read_selection(request.anchor_version, request.selection_id, mode="LIVE"))
    replay = asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    assert reopened == replay == saved
    assert len(ledger.calls) == 1


def test_selection_lost_response_reconciles_committed_membership(ledger):
    request = selection(ledger)
    ledger.lose_response = True
    with pytest.raises(ProfferError):
        asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    ledger.sources.clear()
    saved = asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    assert len(saved.members) == 22 and len(ledger.calls) == 1


def test_selection_changed_request_same_id_is_conflict(ledger):
    request = selection(ledger)
    asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    request.excluded_versions = []
    with pytest.raises(ProfferError) as caught:
        asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    assert caught.value.status_code == 409


def test_overflow_and_unknown_exclusion_never_claim_partial_complete(ledger):
    request = selection(ledger)
    request.excluded_versions = [uuid4()]
    with pytest.raises(ProfferError):
        asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    ledger.sources *= 5
    with pytest.raises(ProfferError) as caught:
        asyncio.run(service.save_selection(request, ACTOR, mode="LIVE"))
    assert caught.value.status_code == 413 and not ledger.calls


def test_independent_marks_and_ai_rejection(ledger):
    for mark in ("hindsight", "known_original", "send_to_surreal"):
        assert apply(command(ledger, field=mark)).status == "applied"
    assert apply(command(ledger, field="evidence_candidate")).status == "rejected"
    assert apply(command(ledger, index=1, field="evidence_candidate")).status == "applied"
    state = asyncio.run(service.read_state(UUID(int=1), mode="LIVE"))
    assert len(state.fields) == 3
    assert all(v["value"] is True for v in state.fields.values())
    assert not state.evidence_candidate_eligible


def test_retry_after_committed_response_lost_is_same_revision(ledger):
    cmd = command(ledger)
    ledger.lose_response = True
    assert apply(cmd).status == "unknown"
    result = apply(cmd)
    assert result.status == "applied" and len(ledger.rows) == 1
    assert ledger.calls[0] == ledger.calls[1]


def test_changed_retry_and_stale_revision_rejected(ledger):
    cmd = command(ledger)
    assert apply(cmd).status == "applied"
    changed = cmd.model_copy(update={"change": Change(action="clear")})
    assert apply(changed).status == "rejected"
    assert apply(command(ledger)).status == "rejected"
    assert len(ledger.rows) == 1


@pytest.mark.parametrize("value", [0, False, None, ""])
def test_scalar_metadata_set_roundtrips_without_truthiness_loss(ledger, value):
    cmd = command(ledger, kind="metadata", field="confidence", change={"action": "set", "value": value})
    result = apply(cmd)
    state = asyncio.run(service.read_state(UUID(int=1), mode="LIVE"))
    assert state.fields["metadata:confidence"]["value"] == value
    assert type(state.fields["metadata:confidence"]["value"]) is type(value)
    assert state.fields["metadata:confidence"]["cleared"] is False
    clear = command(ledger, kind="metadata", field="confidence", expected_revision=result.revision, change={"action": "clear"})
    assert apply(clear).status == "applied"
    state = asyncio.run(service.read_state(UUID(int=1), mode="LIVE"))
    assert state.fields["metadata:confidence"]["cleared"] is True


def test_note_independent_from_mark_and_leave_does_not_write(ledger):
    assert apply(command(ledger, change={"action": "leave"})).status == "unchanged"
    assert not ledger.calls
    result = apply(command(ledger, note={"action": "set", "value": "return later"}))
    assert apply(command(ledger, expected_revision=result.revision, change={"action": "leave"}, note={"action": "clear"})).status == "applied"
    state = asyncio.run(service.read_state(UUID(int=1), mode="LIVE"))
    assert state.fields["mark:hindsight"]["value"] is True
    assert state.fields["mark:hindsight"]["note"] is None


def test_dev_stops_before_reader_or_writer(ledger):
    ledger.sources = []
    cmd = ReviewCommand(command_id=uuid4(), subject={"source_version_ref": uuid4(), "source_ref": "fixture://x"}, kind="mark", field="hindsight", change={"action": "set", "value": True})
    with pytest.raises(ProfferError) as caught:
        apply(cmd, "DEV")
    assert caught.value.status_code == 409 and not ledger.calls


def test_exact_source_pin_refused(ledger):
    cmd = command(ledger)
    cmd.subject.source_ref = "fixture://replaced"
    assert apply(cmd).status == "rejected" and not ledger.calls


@pytest.mark.parametrize("change", [{"action": "set"}, {"action": "leave", "value": None}, {"action": "clear", "value": False}])
def test_ambiguous_changes_rejected(change):
    with pytest.raises(ValidationError):
        Change(**change)


def test_unvalidated_passage_scope_and_unknown_filters_rejected(ledger):
    with pytest.raises(ValidationError):
        SourcePin(source_version_ref=uuid4(), source_ref="fixture://x", scope="passage", locator="turn-1")
    with pytest.raises(ValidationError):
        SaveSelection(selection_id=uuid4(), anchor_version=uuid4(), query={"unsupported": "filter"})


def test_generic_formats_cannot_impersonate_primary_sources(ledger):
    ledger.sources[1]["declared_format"] = "json"
    assert apply(command(ledger, index=1, field="evidence_candidate")).status == "rejected"


def test_structured_metadata_requires_typed_editor(ledger):
    with pytest.raises(ValidationError):
        command(ledger, kind="metadata", field="nested", change={"action": "set", "value": {"a": 1}})


def test_http_actor_and_dev_policy_are_enforced(ledger, monkeypatch):
    from fastapi import FastAPI, Request
    from fastapi.testclient import TestClient

    from app.runtime import operating_mode, review_overlays

    async def verify(mode):
        return None
    monkeypatch.setattr(operating_mode, "verify_case_scope", verify)
    app = FastAPI()
    app.include_router(review_overlays.router)
    body = command(ledger).model_dump(mode="json")
    # Pydantic defaults in nested Change are intentionally omitted by wire clients.
    body["note"] = {"action": "leave"}
    with TestClient(app) as client:
        assert client.post("/api/proffer/bulk-review/commands?mode=LIVE", json=body).status_code == 401

    app = FastAPI()
    app.include_router(review_overlays.router)

    @app.middleware("http")
    async def session(request: Request, call_next):
        request.state.subject_uid = ACTOR.subject_uid
        request.state.principal = ACTOR.username
        return await call_next(request)
    with TestClient(app) as client:
        for mode in ("DEV", "TEST"):
            assert client.post(f"/api/proffer/bulk-review/commands?mode={mode}", json=body).status_code == 409
        assert not ledger.calls
        response = client.post("/api/proffer/bulk-review/commands?mode=LIVE", json=body)
        assert response.status_code == 200 and response.json()["status"] == "applied"
        assert ledger.calls[0][1]["headers"]["X-authentik-uid"] == ACTOR.subject_uid
        assert client.post("/api/proffer/bulk-review/commands?mode=LIVE", json={**body, "actor": "forged"}).status_code == 422
