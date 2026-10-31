"""Single approved case: configuration, scope verification and start under the one Live mode.

Byline: Codex · GPT-6.1-Sol · 2026-10-05.
Byline amendment: Codex · GPT-6.1-Sol · 2026-10-06 — separate policy stubs from scope transport tests.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

import httpx
import pytest
from app.config import settings
from app.runtime import case_identity, case_management, proffer as proffer_runtime
from app.service import case_scope, matter_mode, proffer, proffer_batch
from app.types.matter_mode import MatterMode
from app.types.proffer import ProfferStartRequest
from app.types.proffer_batch import ProfferBatchStartRequest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from main import app as production_app
from pydantic import TypeAdapter, ValidationError
from starlette.middleware.base import BaseHTTPMiddleware

MATTER = "11111111-1111-4111-8111-111111111111"
COURT = "22222222-2222-4222-8222-222222222222"
OTHER = "33333333-3333-4333-8333-333333333333"
HANDLE = "preview_handle_abcdefghijklmnopqrstuvwxyz"
PERSON = "44444444-4444-4444-8444-444444444444"
ALIAS = "55555555-5555-4555-8555-555555555555"


@pytest.fixture(autouse=True)
def canonical_case(monkeypatch):
    monkeypatch.setattr(settings, "proffer_matter_id", MATTER)
    monkeypatch.setattr(settings, "proffer_court_case_id", COURT)
    async def scope_header():
        return _header()
    monkeypatch.setattr(case_scope, "_read_scope", scope_header)
    yield


def _header(mode="LIVE"):
    return {"mode": mode, "matter": {"id": MATTER}, "court_case": {"id": COURT, "matter_id": MATTER},
            "people": [{"id": PERSON}], "source_versions": [{"id": OTHER}],
            "history": [], "probata_counts": [], "probata_unknowns": [], "dismissed": []}


def _app():
    app = FastAPI()

    @app.middleware("http")
    async def actor(request: Request, call_next):
        request.state.subject_uid = "subject-1"
        request.state.principal = "operator"
        return await call_next(request)

    app.include_router(case_identity.router)
    app.include_router(case_management.router)
    return app






@pytest.mark.parametrize("field", ["proffer_matter_id", "proffer_court_case_id"])
@pytest.mark.parametrize("value", ["", "not-a-uuid", "00000000-0000-0000-0000-000000000000",
                                 "deadbeef-dead-beef-dead-beefdeadbeef", "cafebabe-cafe-babe-cafe-babecafebabe"])
def test_missing_or_sentinel_configuration_fails_closed(monkeypatch, field, value):
    monkeypatch.setattr(settings, field, value)
    monkeypatch.setattr(settings, "proffer_real_matter_id", "")
    monkeypatch.setattr(settings, "proffer_real_court_case_id", "")
    with pytest.raises(matter_mode.MatterModeError) as error:
        resolver = matter_mode.configured_matter_id if field.endswith("matter_id") else matter_mode.configured_court_case_id
        resolver("LIVE")
    assert error.value.status_code == 503




def test_authoritative_header_rejects_a_wrong_non_sentinel_config(monkeypatch):
    monkeypatch.setattr(settings, "proffer_matter_id", OTHER)
    with pytest.raises(proffer.ProfferError) as error:
        asyncio.run(case_scope.verify_case_scope(_header()))
    assert error.value.status_code == 502




def test_scope_admission_uses_fresh_bounded_identity_read_without_full_page(monkeypatch):
    calls = []

    async def engine():
        calls.append("read")
        return {"mode": "LIVE", "matter": {"id": MATTER},
                "court_case": {"id": COURT, "matter_id": MATTER}}

    monkeypatch.setattr(case_scope, "_read_scope", engine)
    for _ in range(2):
        asyncio.run(case_scope.verify_case_scope())
    assert calls == ["read"] * 2


@pytest.mark.parametrize("parent", [None, OTHER])
def test_scope_missing_or_foreign_court_parent_blocks_read_and_mutation(monkeypatch, parent):
    async def engine():
        answer = _header()
        answer["court_case"]["matter_id"] = parent
        return answer

    monkeypatch.setattr(case_scope, "_read_scope", engine)
    client = TestClient(_app())
    assert client.post("/api/case-identity/people", json={}, headers={"Idempotency-Key": "scope-test"}).status_code == 502


def test_stray_mode_parameter_is_ignored_and_ids_preserved_case_people_and_source_ids(monkeypatch):
    async def engine(method, path, **kwargs):
        assert method == "GET"
        assert path in {"/case-identity", "/case-identity/scope"}
        return httpx.Response(200, json=_header(kwargs["params"]["mode"]))

    monkeypatch.setattr(proffer, "_request", engine)
    monkeypatch.setattr(case_identity.service, "_catalog_section", lambda _: {})
    client = TestClient(_app())
    responses = [client.get("/api/case-identity", params=params)
                 for params in ({}, {"mode": "LIVE"}, {"mode": "DEV"})]
    assert all(response.status_code == 200 for response in responses)
    views = [response.json() for response in responses]
    assert [view["mode"] for view in views] == ["LIVE"] * 3  # a stray mode parameter is ignored
    for key in ("matter", "court_case", "people", "source_versions"):
        assert all(view[key] == views[0][key] for view in views)




CASE_WRITES = [
    "/identifiers", f"/identifiers/{ALIAS}", f"/identifiers/{ALIAS}/delete",
    "/header", "/people", f"/people/{PERSON}", "/triage", "/placeholders",
    "/contact-people", f"/people/{PERSON}/merge",
]




@pytest.mark.parametrize("path", CASE_WRITES)
@pytest.mark.parametrize("params", [{}, {"mode": "LIVE"}, {"mode": "REAL"}])
def test_every_case_mutation_forwards_selected_canonical_policy(monkeypatch, path, params):
    calls = []

    async def engine(method, upstream, **kwargs):
        calls.append((method, upstream, kwargs))
        if method == "GET":
            return httpx.Response(200, json=_header())
        return httpx.Response(201, json={"ref": "receipt", "kind": "identity", "recorded_at": "now"})

    monkeypatch.setattr(proffer, "_request", engine)
    response = TestClient(_app()).post("/api/case-identity" + path, params=params,
                                      json={}, headers={"Idempotency-Key": "key"})
    assert response.status_code == 201
    posts = [call for call in calls if call[0] == "POST"]
    assert len(posts) == 1
    assert posts[0][1] == "/case-identity" + path
    assert posts[0][2]["params"] == {"mode": "LIVE"}
    assert posts[0][2]["headers"]["Idempotency-Key"] == "key"










def _start():
    return ProfferStartRequest(request_id="one", matter_id=MATTER, court_case_id=COURT,
                               source_ref="b2://salem-data/consignatio/casevault/source.xml", declared_format="xml",
                               parser_options_ref="parser-options://default")


def test_single_start_defaults_live_and_sends_explicit_durable_flag(monkeypatch):
    calls = []
    async def engine(method, path, **kwargs):
        calls.append((method, path, kwargs))
        if method == "GET":
            return httpx.Response(200, json={"preview_handle": HANDLE, "matter_id": MATTER, "operating_mode": "LIVE"})
        return httpx.Response(201, json={"preview_handle": HANDLE})
    monkeypatch.setattr(proffer, "_request", engine)
    result = asyncio.run(proffer.start(_start(), mode="LIVE"))
    assert result.matter_mode == "LIVE"
    assert calls[0][2]["json"]["operating_mode"] == "LIVE"
    assert "matter_mode" not in calls[0][2]["json"]
    assert calls[0][2]["json"]["matter_id"] == MATTER






@pytest.mark.parametrize("field", ["matter_id", "court_case_id"])
def test_wrong_single_start_case_scope_denies_before_dispatch(monkeypatch, field):
    monkeypatch.setattr(proffer, "_request", lambda *_args, **_kwargs: pytest.fail("dispatch forbidden"))
    request = _start().model_copy(update={field: UUID(OTHER)})
    with pytest.raises(proffer.ProfferError) as error:
        asyncio.run(proffer.start(request, mode="LIVE"))
    assert error.value.status_code == 409


def _case_route_requests(matter_id: str) -> list[tuple[str, str, dict | None]]:
    evidence_item_id = "88888888-8888-4888-8888-888888888888"
    source = {
        "lane": "evidence",
        "partition_key": "primary",
        "artifact_id": "33333333-3333-4333-8333-333333333333",
        "sha256": "a" * 64,
        "retrieval_ref": "hit-1",
    }
    return [
        ("POST", f"/api/matters/{matter_id}/court-cases", {"caption": "Configured case"}),
        ("POST", f"/api/matters/{matter_id}/knowledge/resolve", source),
        (
            "POST",
            f"/api/matters/{matter_id}/evidence-items",
            {
                "court_case_id": COURT,
                "source": {
                    **source,
                    "normalized_record_id": "44444444-4444-4444-8444-444444444444",
                },
                "title": "Draft evidence",
            },
        ),
        ("GET", f"/api/matters/{matter_id}/evidence-items", None),
        ("GET", f"/api/matters/{matter_id}/evidence-items/{evidence_item_id}", None),
        (
            "GET",
            f"/api/matters/{matter_id}/evidence-items/{evidence_item_id}/source-content",
            None,
        ),
        (
            "GET",
            f"/api/matters/{matter_id}/evidence-items/{evidence_item_id}/conversation-context",
            None,
        ),
        (
            "GET",
            f"/api/matters/{matter_id}/evidence-items/{evidence_item_id}/court-readiness",
            None,
        ),
        (
            "POST",
            f"/api/matters/{matter_id}/evidence-items/{evidence_item_id}/reviews",
            {"decision": "approved", "rationale": "Exact record reviewed."},
        ),
        ("GET", f"/api/matters/{matter_id}/evidence-items/{evidence_item_id}/reviews", None),
    ]


def _deny_all_case_management_upstream(monkeypatch) -> None:
    def forbidden(*args, **kwargs):
        raise AssertionError("case-management upstream must not run")

    for name in (
        "create_matter",
        "create_court_case",
        "resolve_knowledge_source",
        "create_evidence_item",
        "list_evidence_items",
        "get_evidence_detail",
        "get_original_source_content",
        "get_conversation_context",
        "get_court_readiness",
        "review_evidence_item",
        "list_evidence_reviews",
    ):
        monkeypatch.setattr(case_management.service, name, forbidden)



async def _case_header_request(method, path, **kwargs):
    assert (method, path) == ("GET", "/case-identity/scope")
    return httpx.Response(200, json=_header(kwargs.get("params", {}).get("mode", "LIVE")))


@pytest.mark.parametrize(("method", "path", "payload"), _case_route_requests(OTHER))
def test_arbitrary_matter_routes_deny_before_spine(monkeypatch, method, path, payload):
    _deny_all_case_management_upstream(monkeypatch)
    monkeypatch.setattr(proffer, "_request", _case_header_request)
    monkeypatch.setattr(case_management.service, "get_matter", lambda *_: pytest.fail("spine must not run"))
    response = TestClient(_app()).request(method, path, params={"mode": "LIVE"}, json=payload)
    assert response.status_code == 409


@pytest.mark.parametrize(("method", "path", "payload"),
                         [("GET", "/api/matters", None), ("POST", "/api/matters", {"title": "Unavailable"})]
                         + _case_route_requests(MATTER))
def test_unconfigured_case_denies_every_spine_route_before_dispatch(monkeypatch, method, path, payload):
    _deny_all_case_management_upstream(monkeypatch)
    monkeypatch.setattr(settings, "proffer_matter_id", "")
    monkeypatch.setattr(settings, "proffer_real_matter_id", "")
    monkeypatch.setattr(proffer, "_request", lambda *_args, **_kwargs: pytest.fail("engine must not run"))
    response = TestClient(_app()).request(method, path, params={"mode": "LIVE"}, json=payload)
    assert response.status_code == 503


def test_evidence_wrong_court_scope_and_matter_creation_deny_before_spine(monkeypatch):
    _deny_all_case_management_upstream(monkeypatch)
    monkeypatch.setattr(proffer, "_request", _case_header_request)
    method, path, payload = _case_route_requests(MATTER)[2]
    payload["court_case_id"] = OTHER
    client = TestClient(_app())
    response = client.request(method, path, params={"mode": "LIVE"}, json=payload)
    assert response.status_code == 409
    response = client.post("/api/matters?mode=LIVE", json={"title": "No alternate case"})
    assert response.status_code == 409
    assert "Matter creation is disabled" in response.json()["detail"]


def test_source_browser_reads_allowlisted_root_without_case_configuration(monkeypatch):
    """Keep B2 browsing independent of the fixed-case admission gate.

    Inputs: no configured matter/court and an allowlisted B2 root. Output: one
    delimiter-paged listing. Effects: mocked provider read only; choose this
    for Sources navigation, never for processing or promotion authorization.
    """
    from app.service import proffer_sources
    monkeypatch.setattr(settings, "proffer_matter_id", "")
    monkeypatch.setattr(settings, "proffer_real_matter_id", "")
    monkeypatch.setattr(settings, "proffer_court_case_id", "")
    calls = []

    def listed_page(**kwargs):
        """Record the selected root and preserve the opaque provider cursor."""
        calls.append(kwargs)
        return {"IsTruncated": True, "NextContinuationToken": "next-page", "Contents": [], "CommonPrefixes": [{"Prefix": "exports/"}]}

    monkeypatch.setattr(proffer_sources, "list_source_objects", listed_page)
    app = FastAPI()
    app.include_router(proffer_runtime.router)
    client = TestClient(app)
    response = client.get("/api/proffer/sources", params={"mode": "LIVE", "root_id": "b2-vault", "page_size": 25})
    assert response.status_code == 200
    assert response.json()["prefixes"][0]["prefix"] == "exports/"
    assert response.json()["continuation_token"] == "next-page"
    assert calls == [{"root_id": "b2-vault", "prefix": "", "continuation_token": None, "max_keys": 25}]
    unknown = client.get("/api/proffer/sources", params={"mode": "LIVE", "root_id": "unlisted"})
    assert unknown.status_code == 422
    assert len(calls) == 1


@pytest.mark.parametrize("foreign_primary", [False, True])
def test_matter_detail_admits_exact_engine_court_despite_multiple_spine_courts(monkeypatch, foreign_primary):
    timestamp = "2026-10-05T00:00:00Z"
    courts = [{"id": court, "matter_id": MATTER, "caption": "Court", "status": "active",
               "is_primary": foreign_primary if court == OTHER else not foreign_primary,
               "created_at": timestamp, "updated_at": timestamp} for court in (OTHER, COURT)]
    payload = {"id": MATTER, "title": "Case", "status": "active", "created_at": timestamp,
               "updated_at": timestamp, "court_cases": courts}
    monkeypatch.setattr(proffer, "_request", _case_header_request)
    monkeypatch.setattr(case_management.service, "get_matter", lambda *_: payload)
    response = TestClient(_app()).get(f"/api/matters/{MATTER}")
    assert response.status_code == 200
    assert response.json()["admitted_court_case_id"] == COURT
    assert [court["id"] for court in response.json()["court_cases"]] == [OTHER, COURT]


